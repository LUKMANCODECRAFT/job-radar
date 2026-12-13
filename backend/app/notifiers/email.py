import html
import logging
import smtplib
import ssl
from email.message import EmailMessage

from ..config import Settings
from ..models import Job

log = logging.getLogger(__name__)


MAX_EMAIL_ITEMS = 50


def build_message(settings: Settings, jobs: list[Job]) -> EmailMessage:
    esc = html.escape
    n = len(jobs)
    extra = max(0, n - MAX_EMAIL_ITEMS)
    jobs = jobs[:MAX_EMAIL_ITEMS]
    msg = EmailMessage()
    msg["Subject"] = f"{n} new job listing{'s' if n != 1 else ''} found"
    msg["From"] = settings.email_sender
    msg["To"] = settings.email_to

    text_lines = []
    rows = []
    for j in jobs:
        meta = " · ".join(x for x in (j.company, j.location, j.source) if x)
        text_lines.append(f"- {j.title}\n  {meta}\n  {j.url}")
        rows.append(
            f'<tr><td style="padding:10px 0;border-bottom:1px solid #eee">'
            f'<a href="{esc(j.url, quote=True)}" style="font-weight:600;color:#1a56db;text-decoration:none">{esc(j.title)}</a><br>'
            f'<span style="color:#555;font-size:13px">{esc(meta)}</span></td></tr>'
        )

    more_text = f"\n\n…and {extra} more. Open the dashboard to see them." if extra else ""
    more_html = f'<p style="color:#555">…and {extra} more. Open the dashboard to see them.</p>' if extra else ""

    msg.set_content(f"{n} new listing(s):\n\n" + "\n\n".join(text_lines) + more_text)
    msg.add_alternative(
        f"""<div style="font-family:Arial,Helvetica,sans-serif;max-width:560px">
<h2 style="margin:0 0 8px">{n} new listing{'s' if n != 1 else ''}</h2>
<table style="width:100%;border-collapse:collapse">{''.join(rows)}</table>{more_html}
</div>""",
        subtype="html",
    )
    return msg


def notify(settings: Settings, jobs: list[Job]) -> bool:
    """Send a single digest email. Returns True on success."""
    if not settings.email_enabled or not jobs:
        return False
    msg = build_message(settings, jobs)
    try:
        if settings.smtp_port == 465:
            with smtplib.SMTP_SSL(settings.smtp_host, settings.smtp_port, timeout=20,
                                  context=ssl.create_default_context()) as smtp:
                smtp.login(settings.smtp_user, settings.smtp_password)
                smtp.send_message(msg)
        else:
            with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=20) as smtp:
                smtp.starttls(context=ssl.create_default_context())
                smtp.login(settings.smtp_user, settings.smtp_password)
                smtp.send_message(msg)
        return True
    except Exception as exc:
        log.error("Email send failed: %s", exc)
        return False
