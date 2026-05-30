"""
utils.py — File validation helpers for uploaded images.
"""

ALLOWED_TYPES = {"image/png", "image/jpeg"}
MAX_SIZE_BYTES = 5 * 1024 * 1024  # 5 MB


def validate_upload(content_type: str, file_bytes: bytes) -> tuple[bool, str]:
    """
    Validates the uploaded file's content type and size.

    Args:
        content_type: The MIME type reported by the client.
        file_bytes:   Raw bytes of the uploaded file.

    Returns:
        (True, "")             on success
        (False, error_message) on failure
    """
    if content_type not in ALLOWED_TYPES:
        return False, (
            f"Unsupported file type: '{content_type}'. "
            "Only PNG and JPEG images are accepted."
        )

    if len(file_bytes) > MAX_SIZE_BYTES:
        size_mb = len(file_bytes) / (1024 * 1024)
        return False, (
            f"File size ({size_mb:.2f} MB) exceeds the 5 MB limit."
        )

    return True, ""
