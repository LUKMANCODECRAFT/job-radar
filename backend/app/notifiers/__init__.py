from ..config import Settings
from ..models import Job
from . import email as email_notifier
from . import telegram as telegram_notifier


def dispatch(settings: Settings, jobs: list[Job]) -> dict[str, bool]:
    """Send alerts on every configured channel. Returns {channel: succeeded}."""
    results: dict[str, bool] = {}
    if settings.telegram_enabled:
        results["telegram"] = telegram_notifier.notify(settings, jobs)
    if settings.email_enabled:
        results["email"] = email_notifier.notify(settings, jobs)
    return results
