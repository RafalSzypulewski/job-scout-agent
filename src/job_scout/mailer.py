"""Send the digest by email through Gmail."""

import smtplib
from email.message import EmailMessage

import markdown

GMAIL_SMTP_HOST = "smtp.gmail.com"
GMAIL_SMTP_PORT = 465


def build_message(digest_md: str, sender: str, to: str, subject: str) -> EmailMessage:
    """Plain-text Markdown with an HTML version, so the table and links render."""
    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = sender
    msg["To"] = to
    msg.set_content(digest_md)
    msg.add_alternative(markdown.markdown(digest_md, extensions=["tables"]), subtype="html")
    return msg


def send(msg: EmailMessage, user: str, password: str) -> None:
    with smtplib.SMTP_SSL(GMAIL_SMTP_HOST, GMAIL_SMTP_PORT) as smtp:
        smtp.login(user, password)
        smtp.send_message(msg)
