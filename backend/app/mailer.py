import logging
import smtplib
from email.message import EmailMessage

from .settings import get_settings

log = logging.getLogger("cash2cart.mail")


def send(to: str, subject: str, body: str) -> None:
    s = get_settings()
    if not s.smtp_host:
        if s.prod:
            log.warning("SMTP_HOST not set, mail to %s dropped", to)
        else:
            log.info("DEV MAIL to=%s subject=%s\n%s", to, subject, body)
        return
    msg = EmailMessage()
    msg["From"] = s.smtp_from
    msg["To"] = to
    msg["Subject"] = subject
    msg.set_content(body)
    with smtplib.SMTP(s.smtp_host, s.smtp_port) as smtp:
        smtp.starttls()
        if s.smtp_user:
            smtp.login(s.smtp_user, s.smtp_pass)
        smtp.send_message(msg)
