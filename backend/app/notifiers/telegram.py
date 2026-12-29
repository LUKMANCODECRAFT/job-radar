import html
import logging

import httpx

from ..config import Settings
from ..models import Job

log = logging.getLogger(__name__)

API = "https://api.telegram.org/bot{token}/sendMessage"


def format_job(job: Job) -> str:
    esc = html.escape
    lines = [f"<b>{esc(job.title)}</b>"]
    meta = " · ".join(x for x in (job.company, job.location) if x)
    if meta:
        lines.append(esc(meta))
    footer = f"{esc(job.source)}"
    if job.posted_text:
        footer += f" · {esc(job.posted_text)}"
    lines.append(f"<i>{footer}</i>")
    lines.append(f'<a href="{esc(job.url, quote=True)}">View listing</a>')
    return "\n".join(lines)


def send_message(settings: Settings, text: str, client: httpx.Client | None = None) -> None:
    owns = client is None
    client = client or httpx.Client(timeout=15)
    try:
        resp = client.post(
            API.format(token=settings.telegram_bot_token),
            json={
                "chat_id": settings.telegram_chat_id,
                "text": text,
                "parse_mode": "HTML",
                "disable_web_page_preview": True,
            },
        )
        if resp.status_code != 200:
            # Never log the URL: it contains the bot token.
            raise RuntimeError(f"Telegram API returned {resp.status_code}: {resp.text[:200]}")
    finally:
        if owns:
            client.close()


def notify(settings: Settings, jobs: list[Job]) -> bool:
    """Send one message per job (capped), then a single line for the remainder.

    Returns True if at least the first message went out.
    """
    if not settings.telegram_enabled or not jobs:
        return False

    cap = max(1, settings.max_alerts_per_run)
    head, rest = jobs[:cap], jobs[cap:]
    sent = 0
    all_sent = True
    with httpx.Client(timeout=15) as client:
        for job in head:
            try:
                send_message(settings, format_job(job), client)
                sent += 1
            except Exception as exc:  # keep going: one bad message must not block the rest
                all_sent = False
                log.error("Telegram send failed: %s", exc)
        if rest and sent:
            try:
                send_message(settings, f"…and <b>{len(rest)}</b> more new listings. Open the dashboard to see them.", client)
            except Exception as exc:
                all_sent = False
                log.error("Telegram summary failed: %s", exc)
        elif rest:
            all_sent = False
    return all_sent
