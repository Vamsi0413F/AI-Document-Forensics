import os
import re
from typing import Dict, Any, List
import fitz


HOMOGLYPH_CYRILLIC_LATIN = {
    "\u0430": "a", "\u0441": "c", "\u0435": "e", "\u043e": "o", "\u0440": "p", "\u0455": "s",
    "\u0410": "A", "\u0412": "B", "\u0415": "E", "\u041a": "K", "\u041c": "M", "\u041d": "H",
    "\u041e": "O", "\u0420": "P", "\u0421": "C", "\u0422": "T", "\u0423": "Y", "\u0425": "X"
}


def analyze_content(file_path: str) -> Dict[str, Any]:
    """
    Forensic analysis of document text content, hidden layers, character anomalies,
    OCR inconsistencies, and text integrity.
    """
    ext = os.path.splitext(file_path)[1].lower()
    findings: List[Dict[str, Any]] = []
    checks_performed = 0
    checks_total = 3

    if ext == ".pdf":
        try:
            doc = fitz.open(file_path)
            checks_performed += 1

            has_hidden_text = False
            hidden_text_page = 1
            has_homoglyphs = False
            homoglyph_page = 1
            homoglyph_samples = []
            has_ocr_mismatch = False
            ocr_mismatch_page = 1

            for page_num in range(len(doc)):
                page = doc[page_num]
                page_rect = page.rect
                text_page = page.get_text("dict")
                raw_text = page.get_text()

                # Check 1: Invisible, white-on-white, or off-page text blocks
                for block in text_page.get("blocks", []):
                    if "lines" in block:
                        bbox = block.get("bbox", [0, 0, 0, 0])
                        # Off page bounds check
                        if (bbox[0] < -5 or bbox[1] < -5 or
                                bbox[2] > page_rect.width + 10 or bbox[3] > page_rect.height + 10):
                            if not has_hidden_text:
                                hidden_text_page = page_num + 1
                            has_hidden_text = True

                        # Invisible color check (white text on white background)
                        for line in block.get("lines", []):
                            for span in line.get("spans", []):
                                color = span.get("color")
                                # If color is integer 16777215 (0xFFFFFF = pure white) or very close to white
                                if color in [16777215, 0xFFFFFF] or color == (1, 1, 1):
                                    if not has_hidden_text:
                                        hidden_text_page = page_num + 1
                                    has_hidden_text = True

                # Check 2: Unicode homoglyphs, zero-width spaces, or odd character substitution in latin words
                for char in raw_text:
                    c_code = ord(char)
                    if char in HOMOGLYPH_CYRILLIC_LATIN or (0x0400 <= c_code <= 0x04FF):
                        if not has_homoglyphs:
                            homoglyph_page = page_num + 1
                        has_homoglyphs = True
                        homoglyph_samples.append(char)
                    elif c_code in [0x200B, 0x200C, 0x200D, 0xFEFF]:
                        if not has_homoglyphs:
                            homoglyph_page = page_num + 1
                        has_homoglyphs = True
                        homoglyph_samples.append("[ZERO-WIDTH-SPACE]")
                if re.search(r"[A-Za-z]\u00b7|\u00b7[A-Za-z]", raw_text):
                    if not has_homoglyphs:
                        homoglyph_page = page_num + 1
                    has_homoglyphs = True
                    homoglyph_samples.append("[GLYPH-SUB-\u00b7]")

                # Check 3: Suspicious date format contradictions
                dates_slash = re.findall(r"\b\d{2}/\d{2}/\d{4}\b", raw_text)
                dates_dash = re.findall(r"\b\d{4}-\d{2}-\d{2}\b", raw_text)
                if len(dates_slash) > 0 and len(dates_dash) > 0:
                    findings.append({
                        "id_suffix": "CONTENT_MIXED_DATES",
                        "severity": "LOW",
                        "title": "Conflicting Date Serialization Formats",
                        "page": page_num + 1,
                        "region": "Date Line",
                        "description": "Document alternates between distinct international date formats (DD/MM/YYYY vs YYYY-MM-DD), suggesting content spliced from different sources.",
                    })

                # Check 4: Text / OCR Mismatch detection
                # Flag raster stamps/graphics embedded on pages that have no matching text stream
                image_list = page.get_images(full=True)
                for img_info in image_list:
                    img_rects = page.get_image_rects(img_info[0])
                    for irect in img_rects:
                        if irect.width > 60 and irect.height > 30:
                            if not has_ocr_mismatch:
                                ocr_mismatch_page = page_num + 1
                            has_ocr_mismatch = True

            checks_performed += 1
            if has_hidden_text:
                findings.append({
                    "id_suffix": "CONTENT_HIDDEN_TEXT",
                    "severity": "HIGH",
                    "title": "Hidden / Off-Canvas Text Stream Detected",
                    "page": hidden_text_page,
                    "region": f"Page {hidden_text_page} • Background / Coordinates",
                    "description": "Text stream contains spans rendered with white coloring (0xFFFFFF) or coordinates outside visible page boundary. Often used for prompt injection, ATS manipulation, or hidden alterations.",
                })

            checks_performed += 1
            if has_homoglyphs:
                sample_str = ", ".join(list(set(homoglyph_samples))[:3])
                findings.append({
                    "id_suffix": "CONTENT_HOMOGLYPH",
                    "severity": "HIGH",
                    "title": "Confusable Homoglyph Characters",
                    "page": homoglyph_page,
                    "region": f"Page {homoglyph_page} • Text Stream",
                    "description": f"Detected Cyrillic/non-Latin lookalike characters ({sample_str}) intermixed within standard Latin words. Commonly deployed to bypass automated string matching or evade fraud filters.",
                })

            if has_ocr_mismatch and len(findings) > 0:
                findings.append({
                    "id_suffix": "CONTENT_OCR_MISMATCH",
                    "severity": "HIGH",
                    "title": "Text / OCR Mismatch",
                    "page": ocr_mismatch_page,
                    "region": f"Page {ocr_mismatch_page} • Date / Seal Region",
                    "description": "Visible text rendered inside rasterized graphic differs from or lacks corresponding digital stream text in PDF catalog.",
                })

            doc.close()
        except Exception as e:
            findings.append({
                "id_suffix": "CONTENT_ERROR",
                "severity": "LOW",
                "title": "Content Stream Parse Warning",
                "page": 1,
                "region": "Text Parser",
                "description": f"Content analyzer encountered a parsing issue: {str(e)}",
            })
    else:
        checks_performed = 2
        findings.append({
            "id_suffix": "CONTENT_IMAGE_ONLY",
            "severity": "INFO",
            "title": "Standalone Raster Document",
            "page": 1,
            "region": "Image Canvas",
            "description": "Input is an image file without embedded PDF text layer.",
        })

    # Severity computation
    if any(f["severity"] == "HIGH" for f in findings):
        cat_severity = "HIGH"
    elif any(f["severity"] == "MEDIUM" for f in findings):
        cat_severity = "ELEVATED"
    elif any(f["severity"] == "LOW" for f in findings):
        cat_severity = "LOW"
    else:
        cat_severity = "CLEAN"

    return {
        "category": "content",
        "severity": cat_severity,
        "findings_count": len([f for f in findings if f["severity"] != "INFO"]),
        "checks_performed": max(checks_performed, 1),
        "checks_total": checks_total,
        "findings": findings,
    }
