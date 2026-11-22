from pathlib import Path
from fastapi.testclient import TestClient
from app.main import app


def test_security_headers_present():
    """Verify security headers mandated by §17.1 are returned on all API responses."""
    client = TestClient(app)
    res = client.get("/api/v1/health")
    assert res.status_code == 200

    headers = res.headers
    assert headers.get("X-Content-Type-Options") == "nosniff"
    assert headers.get("Referrer-Policy") == "strict-origin-when-cross-origin"
    assert headers.get("X-Frame-Options") == "DENY"
    assert "Strict-Transport-Security" in headers
    assert "max-age=" in headers["Strict-Transport-Security"]
    assert "default-src 'none'" in headers.get("Content-Security-Policy", "")


def test_request_id_middleware_and_propagation():
    """Verify X-Request-ID is generated or propagated across requests."""
    client = TestClient(app)

    # 1. Without client request ID -> auto-generated
    res1 = client.get("/api/v1/health")
    assert res1.status_code == 200
    req_id1 = res1.headers.get("X-Request-ID")
    assert req_id1 is not None
    assert len(req_id1) > 10

    # 2. With client-supplied request ID -> preserved
    custom_id = "test-custom-trace-uuid-12345"
    res2 = client.get("/api/v1/health", headers={"X-Request-ID": custom_id})
    assert res2.status_code == 200
    assert res2.headers.get("X-Request-ID") == custom_id


def test_cloudflare_pages_headers_file():
    """Verify web/public/_headers configuration conforms to §17.1 CSP and framing restrictions."""
    headers_path = Path(__file__).resolve().parent.parent.parent / "web" / "public" / "_headers"
    assert headers_path.exists(), f"_headers file not found at {headers_path}"

    content = headers_path.read_text(encoding="utf-8")
    assert "Content-Security-Policy" in content
    assert "X-Content-Type-Options: nosniff" in content
    assert "X-Frame-Options: DENY" in content
    assert "Referrer-Policy: strict-origin-when-cross-origin" in content
    assert "frame-ancestors 'none'" in content
