"""
email_service.py — Email delivery of processed logo images via SMTP.

Uses Python's built-in smtplib + email modules (no extra dependencies).
All credentials are read from environment variables — never hardcoded.
"""

import os
import smtplib
from email.message import EmailMessage


def send_results_email(file_paths: dict) -> bool:
    """
    Send an email with the 3 processed images as attachments.

    Args:
        file_paths: dict mapping label (str) → absolute file path (str).
                    Expected keys: 'silhouette', 'border', 'grayscale'.

    Returns:
        True on success.

    Raises:
        ValueError: If any required environment variable is missing.
        smtplib.SMTPException: On SMTP-level errors.
    """
    recipient = os.getenv("RECIPIENT_EMAIL")
    sender    = os.getenv("SENDER_EMAIL")
    password  = os.getenv("SENDER_PASSWORD")
    host      = os.getenv("SMTP_HOST", "smtp.gmail.com")
    port      = int(os.getenv("SMTP_PORT", "587"))

    # Validate required env vars
    missing = [
        name for name, val in [
            ("RECIPIENT_EMAIL", recipient),
            ("SENDER_EMAIL", sender),
            ("SENDER_PASSWORD", password),
        ]
        if not val
    ]
    if missing:
        raise ValueError(
            f"Missing required environment variables: {', '.join(missing)}. "
            "Copy .env.example to .env and fill in your credentials."
        )

    # Build the email message
    msg = EmailMessage()
    msg["Subject"] = "Processed Logo Output Results"
    msg["From"]    = sender
    msg["To"]      = recipient
    msg.set_content(
        "Hello,\n\n"
        "Your logo has been processed. Please find the following 3 versions attached:\n"
        "  • silhouette.png — solid filled black shape on white background\n"
        "  • border.png     — outline/strokes only, no fills\n"
        "  • grayscale.png  — desaturated version of the original\n\n"
        "This email was sent automatically by the Logo Processor service.\n"
    )

    # Attach each output image
    for label, path in file_paths.items():
        if not os.path.exists(path):
            raise FileNotFoundError(f"Output file not found: {path}")
        with open(path, "rb") as f:
            msg.add_attachment(
                f.read(),
                maintype="image",
                subtype="png",
                filename=f"{label}.png",
            )

    # Send via STARTTLS
    with smtplib.SMTP(host, port) as smtp:
        smtp.ehlo()
        smtp.starttls()
        smtp.ehlo()
        smtp.login(sender, password)
        smtp.send_message(msg)

    return True
