import os
import tempfile
from fastapi.testclient import TestClient
import app as service

def setup_function():
    handle, path = tempfile.mkstemp(suffix=".db")
    os.close(handle)
    service.DATABASE_PATH = path
    service.init_db()

def teardown_function():
    try:
        os.remove(service.DATABASE_PATH)
    except FileNotFoundError:
        pass

def test_create_redirect_and_analytics():
    with TestClient(service.app) as client:
        created = client.post("/shorten", json={"url": "https://example.com/page", "custom_alias": "sample"})
        assert created.status_code == 201
        assert created.json()["code"] == "sample"

        redirected = client.get("/sample", follow_redirects=False)
        assert redirected.status_code == 307
        assert redirected.headers["location"] == "https://example.com/page"

        analytics = client.get("/analytics/sample")
        assert analytics.status_code == 200
        assert analytics.json()["total_clicks"] == 1

def test_invalid_scheme_rejected():
    with TestClient(service.app) as client:
        response = client.post("/shorten", json={"url": "javascript:alert(1)"})
        assert response.status_code == 422

def test_unknown_code_returns_404():
    with TestClient(service.app) as client:
        response = client.get("/not-a-real-code")
        assert response.status_code == 404

def test_alias_collision_returns_conflict():
    with TestClient(service.app) as client:
        client.post("/shorten", json={"url": "https://one.example", "custom_alias": "shared"})
        response = client.post("/shorten", json={"url": "https://two.example", "custom_alias": "shared"})
        assert response.status_code == 409
