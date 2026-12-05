"""Email through any SMTP service (step 2 of the December brief, part C: My Bookings by email link).

Standard library only, so any provider works and nothing is added to requirements.txt. SMTP_URL holds the server and
its login: smtps://user:password@host:465 (TLS from the start) or smtp://user:password@host:587 (STARTTLS). MAIL_FROM
is the sender guests see. Without both, Fichua emails nothing and the pages that would send stay hidden.
"memory://" keeps messages in OUTBOX and prints them instead of sending them (tests and scripts/dev.py).
"""
from __future__ import annotations

import logging
import smtplib
import ssl
from email.message import EmailMessage
from email.utils import make_msgid, parseaddr
from urllib.parse import unquote, urlparse

from ..config import settings

log = logging.getLogger(__name__)
OUTBOX: list[EmailMessage] = []


def configured() -> bool:
    return bool(settings.smtp_url and settings.mail_from)


def send(to: str, subject: str, text: str) -> bool:
    """One plain-text message. False, never an exception, when it could not go."""
    if not configured():
        return False
    msg = EmailMessage()
    msg["From"], msg["To"], msg["Subject"] = settings.mail_from, to, subject
    msg["Message-ID"] = make_msgid(domain=parseaddr(settings.mail_from)[1].rpartition("@")[2] or None)
    msg.set_content(text)
    url = urlparse(settings.smtp_url)
    if url.scheme == "memory":
        OUTBOX.append(msg)
        print(f"[email not sent] To: {to}\nSubject: {subject}\n\n{text}", flush=True)
        return True
    try:
        context = ssl.create_default_context()
        if url.scheme == "smtps":
            server = smtplib.SMTP_SSL(url.hostname, url.port or 465, timeout=10, context=context)
        else:
            server = smtplib.SMTP(url.hostname, url.port or 587, timeout=10)
            server.starttls(context=context)
        with server:
            if url.username:
                server.login(unquote(url.username), unquote(url.password or ""))
            server.send_message(msg)
        return True
    except (OSError, smtplib.SMTPException) as e:  # the server's answer, never the login
        log.warning("Email to %s not sent: %s", to.rpartition("@")[2], type(e).__name__)
        return False
