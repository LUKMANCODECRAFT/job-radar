"""Fill the database with clearly fake listings so you can see the dashboard populated
(handy for screenshots). Nothing here comes from a real job board.

    python seed_demo.py           # add demo rows
    python seed_demo.py --remove  # delete only the demo rows again
"""

import argparse
from datetime import timedelta

from sqlalchemy import delete, select

from app.database import SessionLocal, init_db, utcnow
from app.models import Job, Keyword, ScrapeRun

PREFIX = "demo-"

# (hours_ago, source, title, company, location, keyword, snippet, saved)
DEMO = [
    (0.3, "jobberman", "Junior React Developer", "Northwind Digital", "Abuja", "Junior React Developer",
     "Build customer-facing features in React and Tailwind with a small product team.", False),
    (1.5, "myjobmag", "Frontend Developer (React)", "Kora Labs", "Lagos", "Frontend Developer",
     "Hybrid role. You will own the component library and ship weekly.", False),
    (5, "jobberman", "React Developer", "Brightwell Technologies", "Remote", "React Developer",
     "Work with TypeScript, React Query and a REST API. Mentorship provided.", True),
    (9, "myjobmag", "Junior Frontend Engineer", "Savanna Systems", "Port Harcourt", "Frontend Developer",
     "Entry-level position for a developer with a strong portfolio.", False),
    (26, "jobberman", "Web Developer (Next.js)", "Orbit Commerce", "Lagos", "React Developer",
     "Maintain a Next.js storefront and improve Core Web Vitals.", False),
    (30, "jobberman", "Junior React Native Developer", "Ladder Mobile", "Abuja", "Junior React Developer",
     "Help build a mobile app used across West Africa.", False),
    (52, "myjobmag", "UI Developer", "Harbour Fintech", "Lagos", "Frontend Developer",
     "Turn designs into accessible, responsive interfaces.", True),
    (75, "jobberman", "React Developer Intern", "Delta Works", "Abuja", "React Developer",
     "Six-month internship with a chance to convert to a full-time role.", False),
    (100, "myjobmag", "Frontend Developer", "Pinnacle Software", "Kano", "Frontend Developer",
     "Join a team of eight building internal tools.", False),
    (130, "jobberman", "JavaScript Developer", "Cobalt Studio", "Remote", "React Developer",
     "Full-stack JavaScript with a React front end.", False),
]


def seed() -> None:
    init_db()
    now = utcnow()
    with SessionLocal() as db:
        existing = set(db.scalars(select(Job.fingerprint).where(Job.fingerprint.like(f"{PREFIX}%"))))
        added = 0
        for i, (hours, source, title, company, location, kw, snippet, saved) in enumerate(DEMO):
            fp = f"{PREFIX}{i}"
            if fp in existing:
                continue
            db.add(Job(
                fingerprint=fp, source=source, title=title, company=company, location=location,
                url=f"https://example.com/demo/{i}", snippet=snippet,
                posted_text=(
                    f"{int(hours // 24)} day{'s' if hours // 24 >= 2 else ''} ago" if hours >= 24 else "Today"
                ),
                matched_keyword=kw, first_seen=now - timedelta(hours=hours), saved=saved,
                notified=True, notified_at=now - timedelta(hours=hours),
            ))
            added += 1
        if db.scalar(select(Keyword.id).limit(1)) is None:
            for term in ("Junior React Developer", "React Developer", "Frontend Developer"):
                db.add(Keyword(term=term))
        db.add(ScrapeRun(trigger="schedule", started_at=now - timedelta(minutes=18), finished_at=now - timedelta(minutes=17),
                         status="ok", found=41, new=2, alerts_sent=2))
        db.add(ScrapeRun(trigger="manual", started_at=now - timedelta(hours=7), finished_at=now - timedelta(hours=7),
                         status="partial", found=19, new=1, alerts_sent=1,
                         errors="myjobmag / 'React Developer': could not fetch: HTTP 503"))
        db.commit()
    print(f"Added {added} demo listings.")


def remove() -> None:
    with SessionLocal() as db:
        res = db.execute(delete(Job).where(Job.fingerprint.like(f"{PREFIX}%")))
        db.commit()
    print(f"Removed {res.rowcount} demo listings. (Scan history rows are left in place.)")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--remove", action="store_true")
    remove() if ap.parse_args().remove else seed()
