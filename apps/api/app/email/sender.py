import smtplib
import ssl
from dataclasses import dataclass
from email.message import EmailMessage as MimeMessage
from typing import Protocol

import anyio

from app.core.config import Settings


@dataclass(frozen=True, slots=True)
class EmailMessage:
    to: str
    subject: str
    text: str
    html: str


class EmailNotConfiguredError(Exception):
    pass


class EmailSender(Protocol):
    async def send(self, message: EmailMessage) -> None: ...


class DisabledEmailSender:
    async def send(self, message: EmailMessage) -> None:
        raise EmailNotConfiguredError()


class MemoryEmailSender:
    def __init__(self) -> None:
        self.messages: list[EmailMessage] = []

    async def send(self, message: EmailMessage) -> None:
        self.messages.append(message)


class SmtpEmailSender:
    def __init__(self, settings: Settings) -> None:
        if settings.smtp_host is None:
            raise ValueError("SMTP_HOST is required when EMAIL_BACKEND=smtp")
        self.host = settings.smtp_host
        self.port = settings.smtp_port
        self.username = settings.smtp_username
        self.password = (
            settings.smtp_password.get_secret_value()
            if settings.smtp_password
            else None
        )
        self.starttls = settings.smtp_starttls
        self.sender = settings.email_from

    async def send(self, message: EmailMessage) -> None:
        await anyio.to_thread.run_sync(self._send_sync, message)

    def _send_sync(self, message: EmailMessage) -> None:
        mime_message = MimeMessage()
        mime_message["From"] = self.sender
        mime_message["To"] = message.to
        mime_message["Subject"] = message.subject
        mime_message.set_content(message.text)
        mime_message.add_alternative(message.html, subtype="html")
        with smtplib.SMTP(self.host, self.port, timeout=10) as smtp:
            if self.starttls:
                smtp.starttls(context=ssl.create_default_context())
            if self.username and self.password:
                smtp.login(self.username, self.password)
            smtp.send_message(mime_message)
