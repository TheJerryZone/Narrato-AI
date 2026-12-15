import logging
from dataclasses import dataclass
from html import escape
from urllib.parse import quote

from app.email.sender import EmailMessage, EmailNotConfiguredError, EmailSender

logger = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class EmailContent:
    subject: str
    text: str
    html: str


def verification_template(
    display_name: str, token: str, web_app_url: str
) -> EmailContent:
    link = f"{web_app_url.rstrip('/')}/verify-email?token={quote(token, safe='')}"
    name = escape(display_name)
    return EmailContent(
        subject="Verify your Narrato email",
        text=f"Hello {display_name},\n\nVerify your email: {link}\n",
        html=_html(
            "Verify your email",
            f"Hello {name}, confirm your email address to finish setting up Narrato.",
            link,
            "Verify email",
        ),
    )


def password_reset_template(
    display_name: str, token: str, web_app_url: str
) -> EmailContent:
    link = f"{web_app_url.rstrip('/')}/reset-password?token={quote(token, safe='')}"
    name = escape(display_name)
    return EmailContent(
        subject="Reset your Narrato password",
        text=f"Hello {display_name},\n\nReset your password: {link}\n",
        html=_html(
            "Reset your password",
            f"Hello {name}, use the link below to choose a new password.",
            link,
            "Reset password",
        ),
    )


def invitation_template(
    organization_name: str,
    role_name: str,
    inviter_name: str,
    token: str,
    web_app_url: str,
) -> EmailContent:
    link = f"{web_app_url.rstrip('/')}/invitations/accept?token={quote(token, safe='')}"
    organization = escape(organization_name)
    role = escape(role_name)
    inviter = escape(inviter_name)
    return EmailContent(
        subject=f"Invitation to {organization_name} on Narrato",
        text=(
            f"{inviter_name} invited you to {organization_name} as {role_name}.\n\n"
            f"Accept the invitation: {link}\n"
        ),
        html=_html(
            f"You are invited to {organization}",
            f"{inviter} invited you to join {organization} as {role}.",
            link,
            "Accept invitation",
        ),
    )


def as_message(to: str, content: EmailContent) -> EmailMessage:
    return EmailMessage(
        to=to,
        subject=content.subject,
        text=content.text,
        html=content.html,
    )


def _html(title: str, body: str, link: str, label: str) -> str:
    safe_title = escape(title)
    safe_link = escape(link, quote=True)
    safe_label = escape(label)
    return (
        '<div style="font-family:Arial,sans-serif;color:#172033;max-width:560px;'
        'margin:0 auto;padding:32px">'
        '<p style="color:#6757d9;font-weight:700;letter-spacing:.12em">NARRATO</p>'
        f'<h1 style="font-size:24px">{safe_title}</h1>'
        f'<p style="line-height:1.6">{body}</p>'
        f'<p><a href="{safe_link}" style="display:inline-block;padding:12px 18px;'
        'background:#6757d9;color:#fff;text-decoration:none;border-radius:8px">'
        f"{safe_label}</a></p></div>"
    )


async def deliver(
    sender: EmailSender,
    message: EmailMessage,
    *,
    user_id: str,
    kind: str,
) -> str:
    try:
        await sender.send(message)
    except EmailNotConfiguredError:
        return "disabled"
    except Exception as exc:
        logger.error(
            "email_delivery_failed user_id=%s kind=%s error_type=%s",
            user_id,
            kind,
            type(exc).__name__,
        )
        return "failed"
    return "sent"
