import asyncio
import smtplib
import ssl
from email.message import EmailMessage


class SMTPAdapter:
    def __init__(self, settings):
        self.settings = settings

    def _send(self, message: EmailMessage):
        cfg = self.settings
        factory = smtplib.SMTP_SSL if cfg.smtp_ssl else smtplib.SMTP
        kwargs = {"host": cfg.smtp_host, "port": cfg.smtp_port, "timeout": cfg.smtp_timeout}
        if cfg.smtp_ssl:
            kwargs["context"] = ssl.create_default_context()
        with factory(**kwargs) as smtp:
            smtp.ehlo()
            if cfg.smtp_starttls:
                smtp.starttls(context=ssl.create_default_context())
                smtp.ehlo()
            if cfg.smtp_user:
                smtp.login(cfg.smtp_user, cfg.smtp_password.get_secret_value())
            refused = smtp.send_message(message)
            if refused:
                raise smtplib.SMTPRecipientsRefused(refused)

    async def send(self, message):
        await asyncio.to_thread(self._send, message)
