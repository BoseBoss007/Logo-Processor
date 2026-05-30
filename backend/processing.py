"""
processing.py — Computer vision transformations using OpenCV, Pillow, and NumPy.

Three transformations are supported:
  • Grayscale  — desaturated version of the original image
  • Silhouette — solid filled black shape on a white background
  • Border     — outline/strokes only, no filled areas
"""

import cv2
import numpy as np
import os


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _decode_image(file_bytes: bytes) -> np.ndarray:
    """Decode raw bytes into an OpenCV BGR(A) numpy array."""
    arr = np.frombuffer(file_bytes, dtype=np.uint8)
    # IMREAD_UNCHANGED preserves the alpha channel for PNGs
    img = cv2.imdecode(arr, cv2.IMREAD_UNCHANGED)
    if img is None:
        raise ValueError("Could not decode the image. The file may be corrupted.")
    return img


def _resize_if_large(img: np.ndarray, max_dim: int = 2000) -> np.ndarray:
    """Resize so the longest side is at most max_dim pixels."""
    h, w = img.shape[:2]
    longest = max(h, w)
    if longest <= max_dim:
        return img
    scale = max_dim / longest
    new_w, new_h = int(w * scale), int(h * scale)
    return cv2.resize(img, (new_w, new_h), interpolation=cv2.INTER_AREA)


def _build_foreground_mask(img: np.ndarray) -> np.ndarray:
    """
    Returns a binary uint8 mask (255 = foreground, 0 = background).

    Strategy:
      - If the image has an alpha channel (BGRA), foreground pixels are those
        with alpha > 10.
      - Otherwise (BGR / grayscale / JPEGs with white backgrounds), foreground
        pixels are those whose grayscale value is < 240 (i.e. not near-white).
    """
    if img.ndim == 2:
        # Already grayscale
        gray = img
    elif img.shape[2] == 4:
        # BGRA — use the alpha channel as the primary mask
        alpha = img[:, :, 3]
        _, mask = cv2.threshold(alpha, 10, 255, cv2.THRESH_BINARY)
        return mask
    else:
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)

    # Luminance threshold: pixels brighter than 240 are treated as background
    _, mask = cv2.threshold(gray, 240, 255, cv2.THRESH_BINARY_INV)

    # Edge case: if the image is nearly all dark (all-black image), invert
    # threshold detection to avoid producing an all-white silhouette.
    if cv2.countNonZero(mask) > (mask.size * 0.95):
        _, mask = cv2.threshold(gray, 10, 255, cv2.THRESH_BINARY)

    return mask


# ---------------------------------------------------------------------------
# Three CV transformations
# ---------------------------------------------------------------------------

def generate_grayscale(img: np.ndarray) -> np.ndarray:
    """
    Convert a BGR(A) image to grayscale.
    Returns a 3-channel BGR image (so it can be saved uniformly as PNG).
    """
    if img.ndim == 2:
        gray = img
    elif img.shape[2] == 4:
        # Composite onto white before converting so transparency shows as white
        bgr = img[:, :, :3].astype(np.float32)
        alpha = img[:, :, 3:4].astype(np.float32) / 255.0
        white = np.ones_like(bgr, dtype=np.float32) * 255.0
        composited = (bgr * alpha + white * (1 - alpha)).astype(np.uint8)
        gray = cv2.cvtColor(composited, cv2.COLOR_BGR2GRAY)
    else:
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)

    # Convert back to 3-channel so all outputs are consistent PNGs
    return cv2.cvtColor(gray, cv2.COLOR_GRAY2BGR)


def generate_silhouette(img: np.ndarray) -> np.ndarray:
    """
    Produce a solid filled black shape on a white background.
    No internal detail — just the overall silhouette.
    """
    mask = _build_foreground_mask(img)

    # Fill all contours to close any interior holes
    canvas = np.ones((img.shape[0], img.shape[1]), dtype=np.uint8) * 255  # white
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    cv2.drawContours(canvas, contours, -1, 0, thickness=cv2.FILLED)  # black fill

    # Convert to 3-channel BGR for consistent output
    return cv2.cvtColor(canvas, cv2.COLOR_GRAY2BGR)


def generate_border(img: np.ndarray) -> np.ndarray:
    """
    Produce black outlines/strokes on a white background.
    No filled areas — only the edges of the shape.
    """
    mask = _build_foreground_mask(img)

    # Build the filled silhouette first, then extract its edges
    silhouette_canvas = np.zeros_like(mask)
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    cv2.drawContours(silhouette_canvas, contours, -1, 255, thickness=cv2.FILLED)

    # Morphological edge: dilate silhouette and XOR / subtract original
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
    dilated = cv2.dilate(silhouette_canvas, kernel, iterations=2)
    border_mask = cv2.subtract(dilated, silhouette_canvas)

    # Also run Canny on the original grayscale for internal detail edges
    if img.ndim == 2:
        gray_for_canny = img
    elif img.shape[2] == 4:
        gray_for_canny = cv2.cvtColor(img[:, :, :3], cv2.COLOR_BGR2GRAY)
    else:
        gray_for_canny = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)

    canny_edges = cv2.Canny(gray_for_canny, 50, 150)

    # Only keep internal Canny edges that are inside the foreground mask
    internal_edges = cv2.bitwise_and(canny_edges, silhouette_canvas)

    # Combine morphological border with internal Canny edges
    combined = cv2.bitwise_or(border_mask, internal_edges)

    # Paint result: black edges on white canvas
    canvas = np.ones_like(combined) * 255  # white
    canvas[combined > 0] = 0              # black where edges exist

    return cv2.cvtColor(canvas, cv2.COLOR_GRAY2BGR)


# ---------------------------------------------------------------------------
# Orchestrator
# ---------------------------------------------------------------------------

def process_image(file_bytes: bytes, output_dir: str) -> dict:
    """
    Decode the image, run all three transformations, save outputs, and
    return a dict mapping label → absolute file path.
    """
    # Decode
    img = _decode_image(file_bytes)

    # Optionally downscale very large images
    img = _resize_if_large(img, max_dim=2000)

    os.makedirs(output_dir, exist_ok=True)

    results = {}

    # --- Grayscale ---
    gray_img = generate_grayscale(img)
    gray_path = os.path.join(output_dir, "grayscale.png")
    cv2.imwrite(gray_path, gray_img)
    results["grayscale"] = gray_path

    # --- Silhouette ---
    silhouette_img = generate_silhouette(img)
    sil_path = os.path.join(output_dir, "silhouette.png")
    cv2.imwrite(sil_path, silhouette_img)
    results["silhouette"] = sil_path

    # --- Border ---
    border_img = generate_border(img)
    border_path = os.path.join(output_dir, "border.png")
    cv2.imwrite(border_path, border_img)
    results["border"] = border_path

    return results
