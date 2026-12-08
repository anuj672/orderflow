import os
import httpx

BASE_URL = os.getenv(
    "API_URL", "http://localhost:8000"
)


def test_health():
    response = httpx.get(f"{BASE_URL}/health")
    assert response.status_code == 200
    assert response.json()["status"] == "healthy"


def test_readiness():
    response = httpx.get(f"{BASE_URL}/ready")
    assert response.status_code == 200


def test_get_claims():
    response = httpx.get(f"{BASE_URL}/claims")
    assert response.status_code == 200
    assert isinstance(response.json(), list)


def test_invalid_claim():
    response = httpx.post(
        f"{BASE_URL}/claims",
        json={}
    )
    assert response.status_code == 422