# Logo Processor

A backend service that accepts a logo image, runs three computer vision transformations (silhouette, edge/border, grayscale) using OpenCV/Pillow/NumPy, and automatically emails all three output files as attachments.

---

## Setup

```bash
# 1. Clone / navigate to the project directory
cd logo-processor

# 2. Copy the environment variable template and fill in your values
cp .env.example .env

# 3. Install Python dependencies
pip install -r backend/requirements.txt
```

---

## Environment Variables

Edit `.env` (never commit it — it's in `.gitignore`):

| Variable           | Description                                    | Example                     |
|--------------------|------------------------------------------------|-----------------------------|
| `RECIPIENT_EMAIL`  | Email address to receive the processed images  | `you@example.com`           |
| `SENDER_EMAIL`     | Gmail address used to send the email           | `sender@gmail.com`          |
| `SENDER_PASSWORD`  | Gmail App Password (not your login password)   | `abcd efgh ijkl mnop`       |
| `SMTP_HOST`        | SMTP server hostname (default: smtp.gmail.com) | `smtp.gmail.com`            |
| `SMTP_PORT`        | SMTP port (default: 587)                       | `587`                       |

> **Gmail users:** Enable 2-Factor Authentication on your Google account, then generate an **App Password** at [myaccount.google.com/apppasswords](https://myaccount.google.com/apppasswords). Use that 16-character password as `SENDER_PASSWORD`.

---

## Running the App

```bash
cd backend
uvicorn main:app --reload --port 8000
```

Then open your browser at:

- **Frontend UI:** [http://localhost:8000/static/index.html](http://localhost:8000/static/index.html)  
  (or [http://localhost:8000](http://localhost:8000) — auto-redirects)
- **Interactive API Docs:** [http://localhost:8000/docs](http://localhost:8000/docs)

---

## Dependencies

```
fastapi              # Async web framework
uvicorn[standard]    # ASGI server
python-multipart     # Multipart form/file upload support
opencv-python-headless  # Computer vision (no GUI dependency)
Pillow               # Image I/O support
numpy                # Array operations
python-dotenv        # .env file loading
```

All from `backend/requirements.txt`. Install with:

```bash
pip install -r backend/requirements.txt
```

---

## API Reference

### `POST /process`

Upload a logo image for processing.

**Request:** `multipart/form-data` with a single field `file` (PNG or JPEG, ≤ 5 MB).

**Response (success — HTTP 200):**

```json
{
  "silhouette":   "generated",
  "border":       "generated",
  "grayscale":    "generated",
  "email_status": "sent",
  "job_id":       "550e8400-e29b-41d4-a716-446655440000"
}
```

**Response (error — HTTP 400):**

```json
{ "detail": "Unsupported file type: 'image/gif'. Only PNG and JPEG images are accepted." }
```

---

### `GET /outputs/{job_id}/{filename}`

Serve a processed output image.

- `filename` must be one of: `silhouette.png`, `border.png`, `grayscale.png`
- Returns the PNG image as `image/png`
- HTTP 404 if the job or file does not exist

---

## Folder Structure

```
logo-processor/
├── backend/
│   ├── main.py          # FastAPI app, route definitions
│   ├── processing.py    # CV transformation logic (grayscale, silhouette, border)
│   ├── email_service.py # Email sending via smtplib
│   ├── utils.py         # File validation (type + size)
│   └── requirements.txt
├── frontend/
│   └── index.html       # Single-page upload UI
├── outputs/             # Generated images (one UUID folder per request, gitignored)
├── .env.example         # Environment variable template
├── .gitignore
└── README.md
```

---

## Implementation Notes

### Computer Vision Transformations

| Output        | Algorithm                                                                                      |
|---------------|-----------------------------------------------------------------------------------------------|
| **Grayscale** | `cv2.COLOR_BGR2GRAY` → converted back to 3-channel for uniform PNG output                     |
| **Silhouette**| Alpha-channel mask (PNG) or luminance threshold >240 (JPEG) → `cv2.findContours` + filled draw|
| **Border**    | Morphological edge (dilate silhouette − original) combined with `cv2.Canny` internal edges    |

### Transparency Handling

For PNG images with transparency, the **alpha channel** is used as the foreground mask instead of luminance thresholding. Pixels with `alpha > 10` are treated as logo pixels.

### Large Image Handling

Images larger than 2000px on the longest side are automatically scaled down before processing to prevent memory issues and slow processing times.

### Email Delivery

Uses Python's built-in `smtplib` + `email.message.EmailMessage` — no external email library needed. STARTTLS is used for secure delivery. All 3 output files are attached as `image/png` MIME parts.

### Security

- Path traversal is prevented on the `/outputs/{job_id}/{filename}` endpoint by allowlisting valid filenames.
- Each request creates an isolated UUID-named output directory.

---

## Troubleshooting

| Problem | Solution |
|---|---|
| `email_status: "failed: ..."` | Check `.env` values; for Gmail, use an App Password (not your login password) |
| `Image processing failed` | Ensure the uploaded file is a valid, non-corrupted PNG or JPEG |
| Port already in use | Change `--port 8000` to another port in the uvicorn command |
| `ModuleNotFoundError` | Run `pip install -r backend/requirements.txt` |
