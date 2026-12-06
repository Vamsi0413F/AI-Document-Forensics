import io
import os
import tempfile
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.encoders import jsonable_encoder
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from PIL import Image, ImageDraw

from pipeline.analyzer import analyze_document
from pipeline.report_generator import generate_markdown_report, generate_pdf_report
from storage.database import delete_case, get_case_by_id, get_recent_cases, init_db
from utils.file_handler import extract_document_pages_as_images, save_temp_file, validate_file

BASE_DIR = Path(__file__).resolve().parent
WEB_DIR = BASE_DIR / "web"
SAMPLE_DIR = BASE_DIR / "test_documents"

DEMO_FILES = {
    "certificate_2026": "Certificate_2026.pdf",
    "invoice_4582": "Invoice_4582.pdf",
    "certificate_genuine": "Certificate_Genuine.pdf",
}

app = FastAPI(title="VERIDOC — AI Document Forensics", version="1.0.0")
init_db()

if WEB_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(WEB_DIR)), name="static")


@app.get("/")
def serve_home():
    index_path = WEB_DIR / "index.html"
    if not index_path.exists():
        raise HTTPException(status_code=404, detail="Website frontend not found.")
    return FileResponse(str(index_path))


@app.get("/api/health")
def health_check():
    return {"status": "ok", "service": "veridoc-web"}


@app.post("/api/analyze")
async def analyze_upload(file: UploadFile = File(...)):
    filename = file.filename or "uploaded_document"
    file_bytes = await file.read()

    is_valid, err_msg = validate_file(filename, len(file_bytes))
    if not is_valid:
        raise HTTPException(status_code=400, detail=err_msg)

    try:
        temp_path = save_temp_file(file_bytes, filename)
        case = analyze_document(temp_path, original_filename=filename)
        return JSONResponse(content=jsonable_encoder(case))
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Analysis error: {exc}")


@app.post("/api/demo/{sample_key}")
def analyze_demo(sample_key: str):
    fname = DEMO_FILES.get(sample_key)
    if not fname:
        raise HTTPException(status_code=404, detail=f"Unknown demo sample '{sample_key}'.")

    fpath = SAMPLE_DIR / fname
    if not fpath.exists():
        raise HTTPException(status_code=404, detail=f"Sample file '{fname}' not found.")

    try:
        case = analyze_document(str(fpath), original_filename=fname)
        return JSONResponse(content=jsonable_encoder(case))
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Benchmark error: {exc}")


@app.get("/api/cases")
def list_cases(limit: int = 12):
    return {"cases": get_recent_cases(limit=limit)}


@app.get("/api/cases/{case_id}")
def fetch_case(case_id: int):
    case = get_case_by_id(case_id)
    if not case:
        raise HTTPException(status_code=404, detail="Case not found.")
    case["id"] = case_id
    return JSONResponse(content=case)


@app.delete("/api/cases/{case_id}")
def remove_case(case_id: int):
    delete_case(case_id)
    return {"deleted": True, "id": case_id}


def _resolve_case_file_path(case: dict) -> Optional[str]:
    doc_info = case.get("document", {})
    file_path = doc_info.get("file_path")
    if file_path and os.path.exists(file_path):
        return file_path
    filename = doc_info.get("filename")
    if filename:
        sample_candidate = SAMPLE_DIR / filename
        if sample_candidate.exists():
            return str(sample_candidate)
    return None


@app.get("/api/cases/{case_id}/page/{page_num}")
def render_case_page(case_id: int, page_num: int = 1, highlight: Optional[str] = None):
    case = get_case_by_id(case_id)
    if not case:
        raise HTTPException(status_code=404, detail="Case not found.")

    file_path = _resolve_case_file_path(case)
    if not file_path:
        raise HTTPException(status_code=404, detail="Source document file is no longer available on disk.")

    pages = extract_document_pages_as_images(file_path, max_pages=10)
    if not pages or page_num < 1 or page_num > len(pages):
        raise HTTPException(status_code=404, detail="Requested page out of range.")

    img = pages[page_num - 1].convert("RGB")
    regions = [r for r in case.get("regions", []) if r.get("page", 1) == page_num]

    if regions:
        draw = ImageDraw.Draw(img)
        for reg in regions:
            x = int(reg.get("x", 0))
            y = int(reg.get("y", 0))
            w = int(reg.get("width", 50))
            h = int(reg.get("height", 50))
            is_selected = bool(highlight and reg.get("id") == highlight)
            sev = reg.get("severity", "ELEVATED")
            color = (226, 84, 84) if sev == "HIGH" else (210, 105, 60)
            width = 5 if is_selected else 3
            draw.rectangle([x, y, x + w, y + h], outline=color, width=width)
            draw.rectangle([x, max(0, y - 22), x + 92, y], fill=color)
            draw.text((x + 6, max(2, y - 18)), str(reg.get("id", "Region")), fill=(255, 255, 255))

    buf = io.BytesIO()
    img.save(buf, format="PNG")
    buf.seek(0)
    return StreamingResponse(buf, media_type="image/png")


@app.get("/api/cases/{case_id}/export/{fmt}")
def export_case(case_id: int, fmt: str):
    case = get_case_by_id(case_id)
    if not case:
        raise HTTPException(status_code=404, detail="Case not found.")

    filename = case.get("document", {}).get("filename", f"case_{case_id}")
    fmt_lower = fmt.lower()

    if fmt_lower == "json":
        return JSONResponse(
            content=case,
            headers={"Content-Disposition": f'attachment; filename="VERIDOC_Report_{filename}.json"'},
        )
    if fmt_lower in ("md", "markdown"):
        md = generate_markdown_report(case)
        return PlainTextResponse(
            content=md,
            media_type="text/markdown",
            headers={"Content-Disposition": f'attachment; filename="VERIDOC_Report_{filename}.md"'},
        )
    if fmt_lower == "pdf":
        tmp_dir = tempfile.mkdtemp(prefix="veridoc_export_")
        out_path = os.path.join(tmp_dir, f"VERIDOC_Report_{filename}.pdf")
        generate_pdf_report(case, out_path)
        return FileResponse(
            out_path,
            media_type="application/pdf",
            filename=f"VERIDOC_Report_{filename}.pdf",
        )

    raise HTTPException(status_code=400, detail="Unsupported export format. Use pdf, markdown, or json.")
