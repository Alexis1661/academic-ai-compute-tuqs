"""Story 8.6 — Unit tests for the server-rendered Student Quota Dashboard (/student/quota)."""


def test_student_dashboard_renders_green_for_low_usage(client, seed_quota):
    seed_quota("sam", tokens_used=50_000, token_limit=100_000)
    resp = client.get("/student/quota?user_id=sam")
    assert resp.status_code == 200
    assert "text/html" in resp.headers["content-type"]
    assert 'data-state="green"' in resp.text
    assert "50,000" in resp.text


def test_student_dashboard_renders_amber_at_85_percent(client, seed_quota):
    seed_quota("sam", tokens_used=85_000, token_limit=100_000)
    resp = client.get("/student/quota?user_id=sam")
    assert resp.status_code == 200
    assert 'data-state="amber"' in resp.text
    assert "85,000" in resp.text


def test_student_dashboard_renders_red_at_100_percent(client, seed_quota):
    seed_quota("sam", tokens_used=100_000, token_limit=100_000)
    resp = client.get("/student/quota?user_id=sam")
    assert resp.status_code == 200
    assert 'data-state="red"' in resp.text
    assert "Daily Quota Depleted: Model Access Paused Until Midnight" in resp.text


def test_student_dashboard_rejects_invalid_user_id(client):
    resp = client.get("/student/quota?user_id=bad%20user")
    assert resp.status_code == 422
    assert resp.json()["error_code"] == "ERR_VALIDATION"
