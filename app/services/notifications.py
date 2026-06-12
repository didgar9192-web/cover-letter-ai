"""Send email and SMS notifications with tailored resume links."""

from __future__ import annotations

import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

from app.config import settings


def send_email(to: str, subject: str, body: str) -> bool:
    if not settings.smtp_host or not settings.smtp_user:
        return False

    message = MIMEMultipart()
    message["From"] = settings.notification_from_email
    message["To"] = to
    message["Subject"] = subject
    message.attach(MIMEText(body, "plain"))

    with smtplib.SMTP(settings.smtp_host, settings.smtp_port) as server:
        server.starttls()
        server.login(settings.smtp_user, settings.smtp_password)
        server.send_message(message)
    return True


def send_sms(to: str, body: str) -> bool:
    if not settings.twilio_account_sid or not settings.twilio_auth_token:
        return False

    from twilio.rest import Client

    client = Client(settings.twilio_account_sid, settings.twilio_auth_token)
    client.messages.create(
        body=body[:1500],
        from_=settings.twilio_phone_number,
        to=to,
    )
    return True
