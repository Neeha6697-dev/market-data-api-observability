from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health_endpoints():
    assert client.get("/health/live").json() == {"status": "ok"}
    assert client.get("/health/ready").json() == {"status": "ready"}


def test_quote_is_deterministic_and_normalizes_symbol():
    upper = client.get("/api/v1/quotes/AAPL")
    lower = client.get("/api/v1/quotes/aapl")

    assert upper.status_code == 200
    assert lower.json()["symbol"] == "AAPL"
    assert lower.json()["price"] == upper.json()["price"]
    assert lower.json()["currency"] == "USD"


def test_quote_rejects_invalid_symbol():
    response = client.get("/api/v1/quotes/%24%3B")

    assert response.status_code == 422


def test_metrics_include_request_and_error_series():
    client.get("/health/live")
    response = client.get("/metrics")

    assert response.status_code == 200
    assert "http_requests_total" in response.text
    assert "http_request_duration_seconds" in response.text
    assert "application_errors_total" in response.text
    assert "service_uptime_seconds" in response.text
