# VERIDOC — AI-Powered Document Forensics

[![Deploy to Render](https://render.com/images/deploy-to-render-button.svg)](https://render.com/deploy?repo=https://github.com/Vamsi0413F/AI-Document-Forensics)

> An AI-assisted document forensic screening platform that analyzes PDFs and images for content inconsistencies, formatting anomalies, metadata irregularities, suspicious visual regions, and other forensic indicators.

> **Forensic Principle:** VERIDOC does **not** claim to definitively classify a document as genuine or forged. Instead, it surfaces explainable forensic indicators, correlates multi-modal signals, and provides a structured manual verification workflow for human reviewers.

---

## Team

**Team Name:** Inception

| Member | Layer | Contribution |
| ------ | ----- | ------------ |
| Harish | Document Intelligence (`member1/`) | Document ingestion, PyMuPDF text & Tesseract OCR extraction, field parsing, and content consistency analysis |
| Abhijith | Forensic Analysis (`member2/`) | SHA-256 fingerprinting, formatting analysis, metadata extraction, and embedded visual element inspection |
| Rajaneesh | AI & Risk Engine (`member3/`) | Evidence normalization (`EVD-*`), Gemma 4 structured reasoning (`gemma-4-26b-a4b-it`), and unified pipeline orchestration |
| Vamsi krishna | Frontend & System Integration (`frontend/`, `pipeline/`, `analysis/`, `storage/`, `app.py`) | Streamlit dashboard, ELA & bounding-box visualizer, risk & hypothesis engine, SQLite case history, PDF/Markdown/JSON reports, testing, and deployment |

---

## Problem Statement

### The Problem
Digital documents such as certificates, invoices, identification records, and official letters can be altered with readily available editing tools. Manual verification requires inspecting text consistency, dates, IDs, fonts, metadata, embedded images, and file hashes—a slow process that does not scale and often misses subtle localized edits.

### Why We Chose This Problem
Document manipulation affects educational institutions, employers, financial workflows, and administrative systems. VERIDOC gives reviewers an automated, explainable first-level screening tool that highlights what deserves closer human inspection.

---

## Solution

VERIDOC accepts a PDF or image (`PDF`, `PNG`, `JPG`, `JPEG`) and runs independent forensic checks across:
- **Content & OCR Integrity** — extracts text (with Tesseract OCR fallback for scanned PDFs), checks field consistency, detects hidden/off-canvas white text, Cyrillic homoglyphs, and mixed date formats.
- **Formatting Forensics** — inspects font families, inline font switching, and baseline size jitter.
- **Metadata Forensics** — audits PDF Creator/Producer signatures, creation vs. modification timestamp gaps or inversions, stripped metadata, and image EXIF tags.
- **Visual Forensics & ELA** — performs Error Level Analysis (ELA) and inspects embedded raster objects to highlight suspicious bounding-box regions.
- **Cryptographic Fingerprinting** — computes SHA-256 and MD5 file hashes.
- **AI-Assisted Reasoning** — synthesizes evidence with Gemma 4 (with a deterministic offline fallback when no API key is configured).

---

## Innovation and Differentiation

VERIDOC separates:

**Evidence → Interpretation → Hypothesis → Human Verification**

Instead of a black-box real/fake score, every finding is preserved as a traceable evidence item (`E01`, `E02`, ...), mapped to tampering hypotheses, paired with benign explanations, and exported with an investigator checklist.

---

## Technical Implementation

### Architecture

```mermaid
flowchart TD
    A[User Uploads PDF / Image] --> B[Document Ingestion & Hashing]
    B --> C[Member 1: Text / OCR / Consistency]
    B --> D[Member 2: Format / Metadata / Visual / SHA-256]
    B --> E[Analysis Layer: ELA / Homoglyphs / Fonts]
    C --> F[Member 3 & 4: Evidence Aggregation]
    D --> F
    E --> F
    F --> G[Gemma 4 Reasoning / Offline Fallback]
    F --> H[Forensic Risk & Hypothesis Engine]
    G --> H
    H --> I[Streamlit Forensic Dashboard]
    I --> J[PDF / Markdown / JSON Export]
    I --> K[(SQLite Case History)]
```

### Repository Structure

```text
AI-Document-Forensics/
├── app.py                      # Streamlit entry point
├── requirements.txt            # Python dependencies
├── Dockerfile                  # Container build for web deployment
├── .env.example                # Environment variable template
├── member1/                    # Ingestion, PyMuPDF/OCR extraction, fields, consistency
├── member2/                    # SHA-256, formatting, metadata, visual elements
├── member3/                    # Evidence mapping, Gemma 4 reasoning, master pipeline
├── analysis/                   # ELA visual scanner, homoglyph/hidden-text, font & metadata checks
├── pipeline/                   # Unified orchestrator, risk engine, PDF/MD/JSON report generator
├── ai/                         # Gemma fallback reasoning engine
├── frontend/                   # Streamlit dashboard, components, and forensic dark theme
├── storage/                    # SQLite case history persistence
├── utils/                      # File validation, temp storage, hashing
├── test_documents/             # Benchmark sample generator & verification script
└── tests/                      # Unit & end-to-end pipeline tests
```

---

## Implementation During the Hackathon

- Built the 4-member modular pipeline (`member1` through `member3` + integrated `frontend/`, `pipeline/`, `analysis/`, `storage/`).
- Added scanned-PDF OCR fallback in `member1/extraction.py`, ELA bounding-box visualization in `analysis/visual.py`, SQLite case history in `storage/database.py`, and ReportLab PDF / Markdown / JSON report exports in `pipeline/report_generator.py`.
- Created calibrated benchmark documents (`Certificate_Genuine.pdf`, `Invoice_4582.pdf`, `Certificate_2026.pdf`) and automated tests in `tests/`.

---

## Open Source and AI Usage

- **Streamlit** (`streamlit`) — interactive web dashboard
- **PyMuPDF** (`pymupdf`) & **pdfplumber** — PDF parsing, rendering, metadata, and font-span inspection
- **Tesseract OCR** (`pytesseract`) & **Pillow** (`pillow`) — OCR fallback and image processing
- **OpenCV** (`opencv-python-headless`) & **NumPy** — Error Level Analysis (ELA) and contour bounding-box detection
- **ReportLab** (`reportlab`) — PDF forensic report generation
- **Google GenAI SDK** (`google-genai`) with **Gemma 4** (`gemma-4-26b-a4b-it`) — structured forensic reasoning over deterministic evidence (never fabricates observations; falls back cleanly to a deterministic reasoning matrix when `GEMINI_API_KEY` is unset)

---

## Setup and Usage

### Prerequisites
- Python 3.10+
- Tesseract OCR (`brew install tesseract` on macOS, or `apt-get install tesseract-ocr` on Linux)

### Local Setup

```bash
git clone https://github.com/Vamsi0413F/AI-Document-Forensics.git
cd AI-Document-Forensics

python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

### Environment Variables (Optional)
Copy `.env.example` to `.env`:

```bash
cp .env.example .env
```

- `GEMINI_API_KEY` — optional Google AI Studio key for Gemma 4 reasoning (runs offline deterministic fallback if omitted).
- `TESSERACT_CMD` — optional path to `tesseract` if not in `PATH`.

### Run the Website (FastAPI + HTML/CSS/JS)

```bash
uvicorn server:app --host 0.0.0.0 --port 8000
```

Open `http://localhost:8000`.

*(Legacy Streamlit UI is also still available via `streamlit run app.py`.)*

### Run Tests

```bash
python3 -m unittest discover -s tests -v
```

---

## Challenges and Learnings

- **Cross-module schema alignment:** Normalizing findings from Member 1, Member 2, Member 3, and local ELA/content analyzers into a single evidence schema (`E01..E0N`) without dropping bounding boxes or double-counting categories.
- **False-positive control:** Ensuring bold/italic style variants of the same font family and written date formats (`October 12, 2024`) do not trigger false tampering alerts on genuine documents.
- **Graceful AI degradation:** Designing the Gemma 4 reasoning layer so the deterministic forensic pipeline and dashboard remain fully functional even without an API key.

---

## Credits and License

Built by **Team Inception** for **Hacktoberfest Hack Day — Coimbatore 2026** (INIT CLUB × iDEA CLUB × MLH).

Licensed under the [MIT License](./LICENSE).
