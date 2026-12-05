import re
from datetime import UTC, datetime
from email.message import EmailMessage
from email.utils import format_datetime, formataddr
from html import escape
from zoneinfo import ZoneInfo


def render_invitation(job, settings):
    data = job.payload
    zone = ZoneInfo(data["timezone"])
    start = datetime.fromisoformat(data["starts_at"]).astimezone(zone)
    end = datetime.fromisoformat(data["ends_at"]).astimezone(zone)
    start_label = start.strftime("%d.%m.%Y в %H:%M")
    end_label = end.strftime("%d.%m.%Y в %H:%M")
    offset = start.strftime("%z")
    offset_end = end.strftime("%z")
    if offset_end == offset:
        zone_label = f"{data['timezone']} (UTC{offset[:3]}:{offset[3:]})"
    else:
        zone_label = f"{data['timezone']} (начало UTC{offset[:3]}:{offset[3:]}, окончание UTC{offset_end[:3]}:{offset_end[3:]})"
    title = re.sub(r"\s+", " ", data["title"]).strip()
    name = re.sub(r"\s+", " ", job.full_name).strip()
    url = settings.app_base_url.rstrip("/") + "/#meetings"
    rows = [
        ("Встреча", data["title"]),
        ("Начало", start_label),
        ("Окончание", end_label),
        ("Часовой пояс", zone_label),
        ("Зал", data["room"]),
        ("Офис", data["office"]),
    ]
    msg = EmailMessage()
    msg["Subject"] = "Вас добавили на встречу: " + title[:180]
    msg["From"] = settings.mail_from
    msg["To"] = formataddr((name, job.email))
    msg["Message-ID"] = f"<{job.id}@mesto.local>"
    msg["Date"] = format_datetime(datetime.now(UTC))
    msg.set_content(
        f"Здравствуйте, {job.full_name}!\n\nВас добавили в предстоящую встречу.\n\n"
        + "\n".join(f"{key}: {value}" for key, value in rows)
        + f"\n\nВаш календарь: {url}\n\nМесто — встречи вашей команды.\n"
    )
    details = "".join(
        f'<tr><th style="text-align:left;padding:9px;color:#64748b">{escape(k)}</th>'
        f'<td style="padding:9px">{escape(v)}</td></tr>'
        for k, v in rows
    )
    msg.add_alternative(
        f'<!doctype html><html lang="ru"><body style="font-family:Arial,sans-serif;background:#f7f8fb;color:#1d263b;padding:24px">'
        f'<main style="max-width:640px;margin:auto;background:white;padding:32px;border-radius:16px">'
        f'<p style="color:#3159ef;font-weight:bold;font-size:24px">место.</p><h1>Вас добавили на встречу</h1>'
        f'<p>Здравствуйте, {escape(job.full_name)}!</p><table style="border-collapse:collapse;width:100%">{details}</table>'
        f'<p><a href="{escape(url, quote=True)}" style="display:inline-block;padding:12px 20px;background:#3159ef;color:white;border-radius:8px;text-decoration:none">Открыть календарь</a></p>'
        f"</main></body></html>",
        subtype="html",
    )
    return msg
