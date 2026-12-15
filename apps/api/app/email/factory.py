from app.core.config import Settings
from app.email.sender import DisabledEmailSender, EmailSender, SmtpEmailSender


def build_email_sender(settings: Settings) -> EmailSender:
    if settings.email_backend == "smtp":
        return SmtpEmailSender(settings)
    return DisabledEmailSender()
