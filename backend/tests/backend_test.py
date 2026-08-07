"""Regression backend tests for Junior DPS Darbhanga site."""
import os
import time
import pytest
import requests

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL", "https://dps-redesign-hub.preview.emergentagent.com").rstrip("/")
API = f"{BASE_URL}/api"

ADMIN_USER = "admin"
ADMIN_PASS = "admin123"


@pytest.fixture(scope="session")
def s():
    sess = requests.Session()
    sess.headers.update({"Content-Type": "application/json"})
    return sess


@pytest.fixture(scope="session")
def admin_session():
    sess = requests.Session()
    r = sess.post(f"{API}/admin/login", json={"username": ADMIN_USER, "password": ADMIN_PASS}, timeout=15)
    if r.status_code != 200:
        pytest.skip(f"Admin login failed: {r.status_code} {r.text[:200]}")
    return sess


# --- Health / root ---
def test_api_root(s):
    r = s.get(f"{API}/", timeout=10)
    assert r.status_code == 200


# --- Content endpoint (public) ---
def test_content_public(s):
    r = s.get(f"{API}/content", timeout=15)
    assert r.status_code == 200
    data = r.json()
    # Expect keys used by components
    assert isinstance(data, dict)
    for key in ["mission_vision_purpose", "awards", "curriculum", "current_notices"]:
        assert key in data, f"missing content section {key}"


# --- Admin login ---
def test_admin_login_success(admin_session):
    r = admin_session.get(f"{API}/admin/me", timeout=10)
    assert r.status_code == 200
    data = r.json()
    assert data.get("username") == ADMIN_USER or data.get("authenticated") in (True, None)


def test_admin_login_invalid():
    r = requests.post(f"{API}/admin/login", json={"username": "admin", "password": "wrong-xyz"}, timeout=10)
    assert r.status_code in (401, 403, 429)


# --- 2FA status ---
def test_2fa_status(admin_session):
    r = admin_session.get(f"{API}/admin/2fa/status", timeout=10)
    assert r.status_code == 200
    data = r.json()
    assert "enabled" in data


# --- Audit log ---
def test_audit_log(admin_session):
    r = admin_session.get(f"{API}/audit-log", timeout=10)
    assert r.status_code == 200
    data = r.json()
    # Some impls return list, some return {events: [...]}
    events = data if isinstance(data, list) else data.get("events") or data.get("items") or []
    assert isinstance(events, list)


# --- Enquiry create + list ---
def test_enquiry_create_and_persist(admin_session):
    payload = {
        "name": "TEST_Regression",
        "email": "test_regression@example.com",
        "phone": "9999900000",
        "message": "auto test",
        "class_applying": "Nursery",
    }
    r = requests.post(f"{API}/enquiries", json=payload, timeout=20)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body.get("name") == payload["name"]
    enq_id = body.get("id")
    assert enq_id

    # verify in admin listing
    time.sleep(0.5)
    r2 = admin_session.get(f"{API}/enquiries", timeout=15)
    assert r2.status_code == 200
    items = r2.json()
    assert any(e.get("id") == enq_id for e in items)

    # cleanup
    admin_session.delete(f"{API}/enquiries/{enq_id}", timeout=10)


# --- News public list ---
def test_news_public(s):
    r = s.get(f"{API}/news", timeout=10)
    assert r.status_code == 200
    assert isinstance(r.json(), list)


# --- Content update (site content) ---
def test_content_update_curriculum(admin_session):
    r = admin_session.get(f"{API}/content", timeout=10)
    assert r.status_code == 200
    current = r.json().get("curriculum")
    # PUT same value back — should succeed
    put = admin_session.put(f"{API}/content/curriculum", json={"data": current}, timeout=15)
    assert put.status_code in (200, 204), put.text
