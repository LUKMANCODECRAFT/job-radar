import pytest
from fastapi.testclient import TestClient

from app import service
from app.database import get_db
from app.main import app
from app.models import Job, Keyword


@pytest.fixture
def client(session_factory):
    def override():
        db = session_factory()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override
    # No `with TestClient(...)`: that would run the lifespan (scheduler + startup scrape).
    yield TestClient(app)
    app.dependency_overrides.clear()


def add_jobs(session_factory, n=3):
    with session_factory() as db:
        for i in range(n):
            db.add(
                Job(
                    fingerprint=f"fp{i}", source="jobberman" if i % 2 == 0 else "myjobmag",
                    title=f"React Developer {i}", company=f"Co{i}", url=f"https://x.test/{i}",
                    matched_keyword="react developer",
                )
            )
        db.commit()


def test_health(client):
    assert client.get("/api/health").json() == {"status": "ok"}


def test_keyword_crud_and_duplicate_rejected(client):
    r = client.post("/api/keywords", json={"term": "  Junior   React Developer "})
    assert r.status_code == 201 and r.json()["term"] == "Junior React Developer"
    assert client.post("/api/keywords", json={"term": "junior react developer"}).status_code == 409
    kid = r.json()["id"]
    assert client.patch(f"/api/keywords/{kid}", json={"active": False}).json()["active"] is False
    assert client.delete(f"/api/keywords/{kid}").status_code == 204
    assert client.get("/api/keywords").json() == []


def test_keyword_validation(client):
    assert client.post("/api/keywords", json={"term": "a"}).status_code == 422


def test_jobs_listing_filters_and_pagination(client, session_factory):
    add_jobs(session_factory, 5)
    body = client.get("/api/jobs", params={"page_size": 2}).json()
    assert body["total"] == 5 and len(body["items"]) == 2
    assert client.get("/api/jobs", params={"source": "myjobmag"}).json()["total"] == 2
    assert client.get("/api/jobs", params={"q": "Co3"}).json()["total"] == 1
    assert client.get("/api/jobs", params={"days": 1}).json()["total"] == 5
    assert client.get("/api/jobs", params={"page_size": 500}).status_code == 422


def test_first_seen_is_serialised_as_utc(client, session_factory):
    add_jobs(session_factory, 1)
    stamp = client.get("/api/jobs").json()["items"][0]["first_seen"]
    assert stamp.endswith("Z") or stamp.endswith("+00:00")


def test_save_toggle(client, session_factory):
    add_jobs(session_factory, 1)
    job_id = client.get("/api/jobs").json()["items"][0]["id"]
    assert client.patch(f"/api/jobs/{job_id}", json={"saved": True}).json()["saved"] is True
    assert client.get("/api/jobs", params={"saved": True}).json()["total"] == 1
    assert client.patch("/api/jobs/9999", json={"saved": True}).status_code == 404


def test_stats(client, session_factory):
    add_jobs(session_factory, 3)
    with session_factory() as db:
        db.add(Keyword(term="x"))
        db.commit()
    s = client.get("/api/stats").json()
    assert s["total_jobs"] == 3 and s["new_24h"] == 3 and s["active_keywords"] == 1
    assert s["by_source"] == {"jobberman": 2, "myjobmag": 1}
    assert len(s["per_day"]) == 14 and sum(d["count"] for d in s["per_day"]) == 3
    assert s["last_run"] is None


def test_scrape_endpoint_conflicts_while_running(client):
    assert service._run_lock.acquire(blocking=False)
    try:
        assert client.post("/api/scrape").status_code == 409
    finally:
        service._run_lock.release()


def test_test_notification_requires_a_channel(client):
    assert client.post("/api/notifications/test").status_code == 400
