"""
main.py — FastAPI application entry point.

Routes:
  POST /process                        — upload + process + email
  GET  /outputs/{job_id}/{filename}    — serve a processed output file
  GET  /                               — redirect to the frontend
"""

import os
import uuid

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from dotenv import load_dotenv

# Load .env from the project root (one level above backend/)
load_dotenv(dotenv_path=os.path.join(os.path.dirname(__file__), "..", ".env"))

from processing import process_image
from email_service import send_results_email
from utils import validate_upload

# ---------------------------------------------------------------------------
# App setup
# ---------------------------------------------------------------------------

app = FastAPI(
    title="Logo Processor",
    description="Upload a logo image and receive silhouette, border, and grayscale variants via email.",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# Resolve paths relative to this file so the app works regardless of CWD
_BASE_DIR   = os.path.dirname(os.path.abspath(__file__))
_FRONTEND   = os.path.join(_BASE_DIR, "..", "frontend")
_OUTPUTS    = os.path.join(_BASE_DIR, "..", "outputs")

# Serve the frontend at /static
app.mount("/static", StaticFiles(directory=_FRONTEND), name="static")

# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

@app.get("/", include_in_schema=False)
async def root():
    """Redirect bare root to the frontend UI."""
    return RedirectResponse(url="/static/index.html")


@app.post("/process")
async def process(file: UploadFile = File(...)):
    """
    Accept an image upload, run 3 CV transformations, send results by email.

    Returns a JSON object with:
      - silhouette, border, grayscale — "generated" on success
      - email_status                  — "sent" or "failed: <reason>"
      - job_id                        — UUID identifying this job's output folder
    """
    # Read entire file into memory
    file_bytes = await file.read()

    # Validate file type and size
    is_valid, error = validate_upload(file.content_type, file_bytes)
    if not is_valid:
        raise HTTPException(status_code=400, detail=error)

    # Create an isolated output directory for this request
    job_id     = str(uuid.uuid4())
    output_dir = os.path.join(_OUTPUTS, job_id)
    os.makedirs(output_dir, exist_ok=True)

    # Run CV transformations
    try:
        paths = process_image(file_bytes, output_dir)
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"Image processing failed: {exc}",
        )

    # Send results by email (non-fatal if it fails)
    try:
        send_results_email(paths)
        email_status = "sent"
    except Exception as exc:
        email_status = f"failed: {exc}"

    return {
        "silhouette":    "generated",
        "border":        "generated",
        "grayscale":     "generated",
        "email_status":  email_status,
        "job_id":        job_id,
    }


@app.get("/outputs/{job_id}/{filename}")
async def get_output(job_id: str, filename: str):
    """
    Serve a processed output file.

    Security: only allow known filenames to prevent path traversal.
    """
    allowed_filenames = {"silhouette.png", "border.png", "grayscale.png"}
    if filename not in allowed_filenames:
        raise HTTPException(status_code=400, detail="Invalid filename requested.")

    # Prevent path traversal
    safe_job_id = os.path.basename(job_id)
    path = os.path.join(_OUTPUTS, safe_job_id, filename)

    if not os.path.exists(path):
        raise HTTPException(status_code=404, detail="File not found.")

    return FileResponse(path, media_type="image/png")
