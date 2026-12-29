import json

import httpx

from app.config import Settings
from app.models import Job
from app.notifiers import dispatch, email as email_notifier, telegram as tg


def make_job(title="Junior React Developer", company="Acme", url="https://x.test/j?a=1&b=2"):
    return Job(
        fingerprint=title, source="jobberman", title=title, company=company,
        location="Lagos", url=url, snippet="", posted_text="today", matched_keyword="react",
    )


def settings(**kw):
    return Settings(_env_file=None, **kw)


def test_telegram_message_escapes_html():
    text = tg.format_job(make_job(title="C++ <script> & React", company="A&B"))
    assert "&lt;script&gt;" in text and "A&amp;B" in text
    assert "<script>" not in text
    assert 'href="https://x.test/j?a=1&amp;b=2"' in text


def test_telegram_send_message_posts_expected_payload():
    captured = {}

    def handler(request: httpx.Request):
        captured["url"] = str(request.url)
        captured["body"] = json.loads(request.content)
        return httpx.Response(200, json={"ok": True})

    client = httpx.Client(transport=httpx.MockTransport(handler))
    tg.send_message(settings(telegram_bot_token="TOKEN", telegram_chat_id="42"), "hi", client)
    assert captured["url"] == "https://api.telegram.org/botTOKEN/sendMessage"
    assert captured["body"]["chat_id"] == "42" and captured["body"]["parse_mode"] == "HTML"


def test_telegram_error_message_does_not_leak_token():
    client = httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(401, text="Unauthorized")))
    try:
        tg.send_message(settings(telegram_bot_token="SECRET", telegram_chat_id="1"), "x", client)
    except RuntimeError as exc:
        assert "SECRET" not in str(exc)
    else:
        raise AssertionError("expected RuntimeError")


def test_telegram_caps_individual_messages_and_adds_summary(monkeypatch):
    sent = []
    monkeypatch.setattr(tg, "send_message", lambda s, text, client=None: sent.append(text))
    s = settings(telegram_bot_token="t", telegram_chat_id="1", max_alerts_per_run=3)
    ok = tg.notify(s, [make_job(title=f"Job {i}") for i in range(5)])
    assert ok is True
    assert len(sent) == 4  # 3 jobs + 1 summary
    assert "2</b> more" in sent[-1]


def test_telegram_partial_message_failure_returns_false(monkeypatch):
    sent = []

    def flaky_send(_settings, text, client=None):
        sent.append(text)
        if "Job 2" in text:
            raise RuntimeError("temporary failure")

    monkeypatch.setattr(tg, "send_message", flaky_send)
    s = settings(telegram_bot_token="t", telegram_chat_id="1", max_alerts_per_run=3)
    ok = tg.notify(s, [make_job(title=f"Job {i}") for i in range(3)])

    assert ok is False
    assert len(sent) == 3  # continue sending after one message fails


def test_telegram_summary_failure_returns_false(monkeypatch):
    sent = []

    def flaky_send(_settings, text, client=None):
        sent.append(text)
        if "more new listings" in text:
            raise RuntimeError("temporary failure")

    monkeypatch.setattr(tg, "send_message", flaky_send)
    s = settings(telegram_bot_token="t", telegram_chat_id="1", max_alerts_per_run=1)
    ok = tg.notify(s, [make_job(title=f"Job {i}") for i in range(2)])

    assert ok is False
    assert len(sent) == 2  # one job plus the failed remainder summary


def test_telegram_disabled_without_credentials():
    assert tg.notify(settings(), [make_job()]) is False


def test_email_message_contains_jobs_and_escapes():
    s = settings(smtp_user="me@x.com", smtp_password="pw", email_to="you@x.com")
    msg = email_notifier.build_message(s, [make_job(title="<b>Evil</b> Dev")])
    assert msg["To"] == "you@x.com" and msg["From"] == "me@x.com"
    html_body = msg.get_body(preferencelist=("html",)).get_content()
    assert "&lt;b&gt;Evil&lt;/b&gt;" in html_body and "<b>Evil</b>" not in html_body
    assert "Evil" in msg.get_body(preferencelist=("plain",)).get_content()


def test_email_caps_long_digests():
    s = settings(smtp_user="me@x.com", smtp_password="pw", email_to="you@x.com")
    msg = email_notifier.build_message(s, [make_job(title=f"Job {i}") for i in range(60)])
    assert "and 10 more" in msg.get_body(preferencelist=("plain",)).get_content()


def test_email_notify_uses_starttls_and_login(monkeypatch):
    calls = []

    class FakeSMTP:
        def __init__(self, host, port, timeout=None):
            calls.append(("connect", host, port))

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def starttls(self, context=None):
            calls.append(("starttls",))

        def login(self, u, p):
            calls.append(("login", u))

        def send_message(self, msg):
            calls.append(("send", msg["Subject"]))

    monkeypatch.setattr(email_notifier.smtplib, "SMTP", FakeSMTP)
    s = settings(smtp_user="me@x.com", smtp_password="pw", email_to="you@x.com", smtp_port=587)
    assert email_notifier.notify(s, [make_job()]) is True
    assert [c[0] for c in calls] == ["connect", "starttls", "login", "send"]


def test_email_failure_returns_false(monkeypatch):
    def boom(*a, **k):
        raise OSError("no route")

    monkeypatch.setattr(email_notifier.smtplib, "SMTP", boom)
    s = settings(smtp_user="me@x.com", smtp_password="pw", email_to="you@x.com")
    assert email_notifier.notify(s, [make_job()]) is False


def test_dispatch_reports_per_channel(monkeypatch):
    monkeypatch.setattr("app.notifiers.telegram_notifier.notify", lambda s, j: True)
    monkeypatch.setattr("app.notifiers.email_notifier.notify", lambda s, j: False)
    s = settings(telegram_bot_token="t", telegram_chat_id="1", smtp_user="u", smtp_password="p", email_to="e@x.com")
    assert dispatch(s, [make_job()]) == {"telegram": True, "email": False}
    assert dispatch(settings(), [make_job()]) == {}
