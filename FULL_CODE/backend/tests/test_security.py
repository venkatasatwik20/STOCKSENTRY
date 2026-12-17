"""Security tests. Each section maps to one item of the security audit (docs/SECURITY_REPORT.md).

All payloads are harmless test strings run against a throwaway local database.
"""
import csv
import io
import os
import re
import stat
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import inspect

from app import security
from app.config import ConfigError, load_settings
from app.database import DATABASE_URL, SessionLocal, engine, init_db
from app.main import STATIC_DIR, app
from app.models import AnalysisRun
from app.security import LIMITS, RateLimiter, is_blocked_static_path, rate_limiter
from app.services import demo
from tests.conftest import HEADER, csv_bytes, upload

ROOT = Path(__file__).resolve().parents[2]
NORMAL = "P-1,Normal item,Test,50,20,10,14,0,0,0,16,10,6,7"
PHANTOM = "P-2,Phantom item,Test,60,60,100,84,0,0,0,76,0,0,7"
REQUIRED_HEADERS = [
    "content-security-policy", "x-content-type-options", "referrer-policy",
    "permissions-policy", "x-frame-options",
]


def row(pid="P-9", name="Item", category="Test"):
    return f"{pid},{name},{category},10,20,10,14,0,0,0,16,10,6,7"


# ---------------------------------------------------------------------------
# 1-2. API keys, secrets and environment variables
# ---------------------------------------------------------------------------
SECRET_PATTERNS = re.compile(
    r"(AKIA[0-9A-Z]{16}|sk-[A-Za-z0-9]{20,}|ghp_[A-Za-z0-9]{30,}|AIza[0-9A-Za-z_-]{35}|"
    r"-----BEGIN [A-Z ]*PRIVATE KEY-----|(api[_-]?key|secret|password|token)\s*[:=]\s*['\"][^'\"]{8,})",
    re.IGNORECASE,
)


def _source_files():
    for folder in ("backend/app", "backend/scripts", "frontend/src", "frontend/dist"):
        base = ROOT / folder
        if base.exists():
            yield from (p for p in base.rglob("*") if p.is_file() and p.suffix in (".py", ".ts", ".tsx", ".js", ".html", ".css"))


def test_no_hardcoded_secrets_in_source_or_build():
    hits = [str(p.relative_to(ROOT)) for p in _source_files() if SECRET_PATTERNS.search(p.read_text(errors="ignore"))]
    assert hits == []


def test_env_example_holds_placeholders_only_and_env_is_ignored():
    example = (ROOT / ".env.example").read_text()
    assert not SECRET_PATTERNS.search(example)
    ignored = (ROOT.parent / ".gitignore").read_text().splitlines()
    for pattern in (".env", "*.db", "*.log"):
        assert pattern in ignored


def test_environment_values_never_appear_in_responses(client, monkeypatch):
    marker = "MARKER-not-a-real-secret-7781"
    monkeypatch.setenv("STOCKSENTRY_FAKE_SECRET", marker)
    upload(client, csv_bytes(NORMAL, PHANTOM))
    for path in ("/api/health", "/api/summary", "/api/items", "/api/runs", "/api/settings",
                 "/api/reports/discrepancies.csv", "/api/does-not-exist", "/.env"):
        res = client.get(path)
        assert marker not in res.text
        assert DATABASE_URL not in res.text


def test_settings_endpoint_exposes_only_detection_settings(client):
    assert set(client.get("/api/settings").json()) == {"tolerance_units", "high_threshold", "medium_threshold", "currency"}


def test_frontend_reads_only_vite_prefixed_variables():
    uses = set()
    for p in (ROOT / "frontend/src").rglob("*.ts*"):
        uses |= set(re.findall(r"import\.meta\.env\.([A-Z_]+)", p.read_text()))
    assert uses and all(name.startswith("VITE_") for name in uses)


# ---------------------------------------------------------------------------
# 3. Configuration validation and debug mode
# ---------------------------------------------------------------------------
def test_production_defaults_are_safe():
    s = load_settings({"STOCKSENTRY_ENV": "production", "STOCKSENTRY_JWT_SECRET": "x" * 40})
    assert s.is_production and not s.api_docs and s.cors_origins == ()
    assert app.debug is False


@pytest.mark.parametrize("environ, message", [
    ({"STOCKSENTRY_ENV": "staging"}, "STOCKSENTRY_ENV"),
    ({"STOCKSENTRY_CORS_ORIGINS": "*"}, "cannot be '*'"),
    ({"STOCKSENTRY_CORS_ORIGINS": "javascript:alert(1)"}, "invalid origin"),
    ({"STOCKSENTRY_ENV": "production", "STOCKSENTRY_JWT_SECRET": "x" * 40, "STOCKSENTRY_CORS_ORIGINS": "http://example.com"}, "https"),
    ({"STOCKSENTRY_ENV": "production"}, "STOCKSENTRY_JWT_SECRET"),
    ({"STOCKSENTRY_ENV": "production", "STOCKSENTRY_JWT_SECRET": "short"}, "STOCKSENTRY_JWT_SECRET"),
    ({"STOCKSENTRY_ADMIN_EMAIL": "a@b.co", "STOCKSENTRY_ADMIN_PASSWORD": "short"}, "at least 12"),
    ({"STOCKSENTRY_SEED_DEMO": "maybe"}, "true or false"),
    ({"STOCKSENTRY_DB_URL": "mysql://user@host/db"}, "SQLite"),
])
def test_unsafe_configuration_stops_startup(environ, message):
    with pytest.raises(ConfigError, match=re.escape(message)):
        load_settings(environ)


def test_server_errors_hide_internals(client, monkeypatch):
    def boom(_db):
        raise RuntimeError(f"secret detail in {DATABASE_URL} at /home/app/internal.py")

    monkeypatch.setattr("app.routes.dashboard.summary", boom)
    res = client.get("/api/summary")
    assert res.status_code == 500
    assert res.json() == {"detail": "Something went wrong on the server. Try again."}
    assert "Traceback" not in res.text and "internal.py" not in res.text
    assert "content-security-policy" in res.headers  # headers even on errors


# ---------------------------------------------------------------------------
# 4. SQL injection
# ---------------------------------------------------------------------------
def test_sql_injection_text_is_stored_as_plain_data(client):
    payload = "X'; DROP TABLE inventory_items;--"
    res = upload(client, csv_bytes(row(pid="SQLI-1", name=payload), NORMAL))
    assert res.status_code == 200
    names = {i["product_name"] for i in client.get("/api/items").json()}
    assert payload in names
    assert "inventory_items" in inspect(engine).get_table_names()


@pytest.mark.parametrize("path", ["/api/items/1%20OR%201=1", "/api/items/-1", "/api/items/99999999999999999999"])
def test_injection_in_path_parameters_is_rejected(client, path):
    assert client.get(path).status_code == 422


def test_injection_in_report_filters_is_rejected(client):
    upload(client, csv_bytes(NORMAL, PHANTOM))
    res = client.get("/api/reports/discrepancies.csv", params={"priority": "High' OR '1'='1"})
    assert res.status_code == 422


def test_no_raw_sql_built_from_strings():
    for p in (ROOT / "backend/app").rglob("*.py"):
        text = p.read_text()
        assert not re.search(r"text\(\s*f[\"']", text), p
        assert not re.search(r"execute\(\s*f[\"']", text), p


# ---------------------------------------------------------------------------
# 5. XSS (stored and reflected). React escapes text; the API must never echo
#    payloads as HTML, and CSP forbids inline scripts as a second layer.
# ---------------------------------------------------------------------------
XSS = '<img src=x onerror=alert(1)><script>alert("x")</script>'


def test_stored_xss_payload_is_returned_only_as_json_text(client):
    upload(client, csv_bytes(row(pid="XSS-1", name=XSS.replace(",", " ")), NORMAL))
    res = client.get("/api/items")
    assert res.headers["content-type"].startswith("application/json")
    assert res.headers["x-content-type-options"] == "nosniff"
    assert "script-src 'self'" in res.headers["content-security-policy"]
    assert "unsafe-inline" not in res.headers["content-security-policy"].split("script-src")[1].split(";")[0]


def test_alert_note_xss_is_stored_as_text_and_control_chars_rejected(client):
    upload(client, csv_bytes(PHANTOM))
    alert_id = client.get("/api/items").json()[0]["alert"]["id"]
    ok = client.patch(f"/api/alerts/{alert_id}", json={"status": "investigating", "note": XSS})
    assert ok.status_code == 200 and ok.json()["alert"]["note"] == XSS
    bad = client.patch(f"/api/alerts/{alert_id}", json={"status": "investigating", "note": "a\x00b"})
    assert bad.status_code == 422


def test_reflected_input_is_not_echoed_in_errors(client):
    res = client.patch("/api/alerts/1", json={"status": "<script>alert(1)</script>"})
    assert res.status_code == 422 and "<script>" not in res.text


def test_currency_rejects_markup(client):
    res = client.put("/api/settings", json={"tolerance_units": 2, "high_threshold": 70, "medium_threshold": 40, "currency": "<b>"})
    assert res.status_code == 422


def test_frontend_never_injects_raw_html():
    for p in (ROOT / "frontend/src").rglob("*.tsx"):
        text = p.read_text()
        assert "dangerouslySetInnerHTML" not in text and ".innerHTML" not in text, p


# ---------------------------------------------------------------------------
# 6-8. CSV upload: type, content, size, filenames
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("name, content, status", [
    ("data.exe", csv_bytes(NORMAL), 422),
    ("data.csv", b"MZ\x90\x00\x03\x00\x00\x00binary", 422),  # a program renamed to .csv
    ("data.csv", b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR", 422),
    ("data.csv", b"just some text\nwithout the columns\n", 422),
    ("data.csv", b"", 422),
])
def test_invalid_files_are_rejected(client, name, content, status):
    assert upload(client, content, name=name).status_code == status
    assert client.get("/api/runs").json() == []


def test_overlong_and_control_character_text_is_rejected(client):
    res = upload(client, csv_bytes(row(pid="A" * 65), row(pid="P-3", name="bad\x07name"), NORMAL))
    assert res.status_code == 200
    body = res.json()
    assert body["rows_imported"] == 1 and body["rows_rejected"] == 2
    messages = " ".join(e["message"] for e in body["errors"])
    assert "longer than 64" in messages and "control characters" in messages


def test_oversized_upload_with_declared_size_is_rejected(client):
    res = upload(client, HEADER.encode() + b"x" * (3 * 1024 * 1024))
    assert res.status_code == 413 and "2 MB" in res.json()["detail"]
    assert "content-security-policy" in res.headers


def test_oversized_upload_without_declared_size_is_cut_off(client):
    """A chunked body has no Content-Length; the streaming limit must still stop it."""
    boundary = "xBOUNDARYx"

    def body():
        yield (f"--{boundary}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"a.csv\"\r\n"
               "Content-Type: text/csv\r\n\r\n").encode() + HEADER.encode()
        for _ in range(40):
            yield b"y" * (100 * 1024)  # 4 MB in total
        yield f"\r\n--{boundary}--\r\n".encode()

    res = client.post("/api/upload", content=body(), headers={"Content-Type": f"multipart/form-data; boundary={boundary}"})
    assert res.status_code == 413
    assert client.get("/api/runs").json() == []


def test_real_server_stops_reading_an_oversized_chunked_upload(client, monkeypatch):
    """The test client buffers whole bodies, so check the streaming cut-off on a real server."""
    import http.client
    import socket
    import threading
    import time

    import uvicorn

    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
    sock.close()
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning", lifespan="off"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    while not server.started:
        time.sleep(0.05)
    sent = {"bytes": 0}
    stored = {"bytes": 0}
    boundary = "xBOUNDARYx"

    from starlette.datastructures import UploadFile
    real_write = UploadFile.write

    async def counting_write(self, data):  # bytes the server actually buffered for the upload
        stored["bytes"] += len(data)
        return await real_write(self, data)

    monkeypatch.setattr(UploadFile, "write", counting_write)

    def body():
        head = (f"--{boundary}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"a.csv\"\r\n"
                "Content-Type: text/csv\r\n\r\n").encode() + HEADER.encode()
        sent["bytes"] += len(head)
        yield head
        for _ in range(200):  # up to 20 MB
            sent["bytes"] += 100 * 1024
            yield b"y" * (100 * 1024)
            time.sleep(0.002)

    status = None
    try:
        conn = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
        conn.request("POST", "/api/upload", body=body(), encode_chunked=True,
                      headers={"Content-Type": f"multipart/form-data; boundary={boundary}"})
        status = conn.getresponse().status
    except (BrokenPipeError, ConnectionResetError, http.client.HTTPException, OSError):
        pass  # the server hung up mid-stream: also a refusal
    finally:
        server.should_exit = True
        thread.join(timeout=5)
    assert status in (413, None)
    assert sent["bytes"] > 10 * 1024 * 1024  # the client really offered far more than the limit
    assert stored["bytes"] < 3 * 1024 * 1024  # but the server stopped buffering near 2.25 MB


def test_large_json_body_is_rejected(client):
    res = client.post("/api/analyse", content=b'{"x":"' + b"a" * 100_000 + b'"}', headers={"Content-Type": "application/json"})
    assert res.status_code == 413


def test_upload_just_under_the_limit_still_works(client):
    content = csv_bytes(NORMAL) + b"\n" * (1_900_000)
    assert upload(client, content).status_code == 200


@pytest.mark.parametrize("filename, stored", [
    ("../../etc/passwd.csv", "passwd.csv"),
    ("..\\..\\windows\\win.ini.csv", "win.ini.csv"),
    ("C:\\Users\\me\\stock.csv", "stock.csv"),
])
def test_upload_filenames_are_reduced_to_a_safe_base_name(client, filename, stored):
    res = upload(client, csv_bytes(NORMAL), name=filename)
    assert res.status_code == 200
    assert res.json()["run"]["source_filename"] == stored


def test_filename_control_characters_are_removed():
    from app.routes.inventory import safe_filename
    assert safe_filename("bad\nname\r\x00.csv") == "badname.csv"
    assert safe_filename(None) == "upload.csv"
    assert len(safe_filename("a" * 500 + ".csv")) == 120


def test_uploads_are_not_written_to_disk(client, tmp_path):
    before = set(Path(ROOT / "backend").rglob("*.csv"))
    upload(client, csv_bytes(NORMAL), name="private_upload.csv")
    assert set(Path(ROOT / "backend").rglob("*.csv")) == before


# ---------------------------------------------------------------------------
# 9. Rate limiting
# ---------------------------------------------------------------------------
def test_upload_flood_gets_429_with_retry_after(client):
    codes = [upload(client, csv_bytes(NORMAL)).status_code for _ in range(LIMITS["upload"].requests + 1)]
    assert codes[:-1] == [200] * LIMITS["upload"].requests
    assert codes[-1] == 429
    res = upload(client, csv_bytes(NORMAL))
    assert int(res.headers["retry-after"]) >= 1
    assert "Too many requests" in res.json()["detail"]
    assert "content-security-policy" in res.headers
    # Reading the dashboard is a separate allowance and keeps working.
    assert client.get("/api/summary").status_code == 200


def test_rate_limit_window_slides_and_is_per_client():
    limiter = RateLimiter()
    limit = LIMITS["upload"]
    for i in range(limit.requests):
        assert limiter.check("a", limit, now=100 + i) == 0
    assert limiter.check("a", limit, now=110) > 0
    assert limiter.check("b", limit, now=110) == 0  # another visitor is unaffected
    assert limiter.check("a", limit, now=100 + limit.window_seconds + 1) == 0  # oldest hit expired


def test_health_check_is_never_limited(client):
    assert all(client.get("/api/health").status_code == 200 for _ in range(50))
    assert security.limit_for("GET", "/api/health") is None


# ---------------------------------------------------------------------------
# 10. CORS
# ---------------------------------------------------------------------------
def test_unknown_origin_gets_no_cors_permission(client):
    res = client.options("/api/summary", headers={"Origin": "https://evil.example", "Access-Control-Request-Method": "GET"})
    assert "access-control-allow-origin" not in res.headers
    res = client.get("/api/summary", headers={"Origin": "https://evil.example"})
    assert "access-control-allow-origin" not in res.headers


def test_configured_dev_origin_is_allowed_without_credentials(client):
    res = client.options("/api/summary", headers={"Origin": "http://localhost:5173", "Access-Control-Request-Method": "GET"})
    assert res.headers["access-control-allow-origin"] == "http://localhost:5173"
    assert "access-control-allow-credentials" not in res.headers
    assert "DELETE" not in res.headers["access-control-allow-methods"]


# ---------------------------------------------------------------------------
# 11. Security headers
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("path", ["/api/health", "/api/summary", "/api/nope", "/"])
def test_security_headers_on_every_response(client, path):
    res = client.get(path)
    for name in REQUIRED_HEADERS:
        assert name in res.headers, name
    csp = res.headers["content-security-policy"]
    assert "frame-ancestors 'none'" in csp and "object-src 'none'" in csp
    if path.startswith("/api/"):
        assert res.headers["cache-control"] == "no-store"


def test_hsts_only_in_production():
    assert "Strict-Transport-Security" in security.security_headers("/", production=True)
    assert "Strict-Transport-Security" not in security.security_headers("/", production=False)


# ---------------------------------------------------------------------------
# 12-13. Exposed files
# ---------------------------------------------------------------------------
@pytest.mark.skipif(not (STATIC_DIR / "index.html").exists(), reason="frontend not built")
@pytest.mark.parametrize("path", [
    "/.env", "/.git/config", "/stocksentry.db", "/../backend/stocksentry.db", "/..%2f..%2fbackend%2fstocksentry.db",
    "/%2e%2e/%2e%2e/backend/app/main.py", "/assets/../../backend/requirements.txt", "/x.db", "/a.map",
])
def test_static_server_never_returns_private_files(client, path):
    res = client.get(path)
    assert b"SQLite format" not in res.content
    assert b"fastapi==" not in res.content and b"from fastapi" not in res.content
    assert b"[core]" not in res.content


def test_blocked_static_patterns():
    for bad in (".env", "a/.git/config", "stocksentry.db", "x.sqlite3", "main.py", "app.js.map", "debug.log", "../x"):
        assert is_blocked_static_path(bad), bad
    for good in ("assets/index-abc.js", "favicon.svg", "overview", "assets/font.woff2"):
        assert not is_blocked_static_path(good), good


@pytest.mark.skipif(os.name != "posix", reason="POSIX permissions only")
@pytest.mark.skipif(not DATABASE_URL.startswith("sqlite"), reason="a file permission check (SQLite only)")
def test_database_file_is_private_to_the_server_user():
    init_db()
    path = Path(DATABASE_URL.removeprefix("sqlite:///"))
    mode = stat.S_IMODE(path.stat().st_mode)
    assert mode & (stat.S_IRWXG | stat.S_IRWXO) == 0


def test_api_docs_are_reachable_only_when_enabled():
    prod = load_settings({"STOCKSENTRY_ENV": "production", "STOCKSENTRY_JWT_SECRET": "x" * 40})
    assert prod.api_docs is False


# ---------------------------------------------------------------------------
# 15. Spreadsheet formula injection in exports
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("payload", ["=HYPERLINK(\"http://x\",\"y\")", "+1+cmd", "-2+3", "@SUM(A1)", "\t=1", "-inf"])
def test_export_neutralises_formula_text(client, payload):
    upload(client, csv_bytes(row(pid="F-1", name=payload.replace(",", " ")), PHANTOM))
    text = client.get("/api/reports/discrepancies.csv", params={"include_all": "true"}).text
    rows = list(csv.reader(io.StringIO(text)))
    names = [r[1] for r in rows[1:]]
    cleaned = payload.replace(",", " ")
    assert "'" + cleaned in names or ("'" + cleaned.strip()) in names


def test_export_keeps_real_numbers(client):
    from app.routes.reports import _safe_cell
    assert _safe_cell("-12") == "-12" and _safe_cell("-3.50") == "-3.50" and _safe_cell(-5) == -5
    assert _safe_cell("=1+1") == "'=1+1"


# ---------------------------------------------------------------------------
# 16. Malformed requests
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("method, path, kwargs", [
    ("post", "/api/analyse", {"content": b"{not json", "headers": {"Content-Type": "application/json"}}),
    ("post", "/api/analyse", {"json": {"opening_stock": "ten"}}),
    ("post", "/api/analyse", {"json": {"opening_stock": 1, "stock_received": 1, "units_sold": 1, "recorded_stock": 1,
                                       "shelf_count": 1, "backroom_count": 1, "is_admin": True}}),
    ("post", "/api/analyse", {"json": {"opening_stock": 10**30, "stock_received": 1, "units_sold": 1,
                                       "recorded_stock": 1, "shelf_count": 1, "backroom_count": 1}}),
    ("put", "/api/settings", {"json": {"tolerance_units": -1, "high_threshold": 70, "medium_threshold": 40, "currency": "Rs"}}),
    ("put", "/api/settings", {"json": {"tolerance_units": 1, "high_threshold": 70, "medium_threshold": 40, "currency": "Rs", "debug": True}}),
    ("patch", "/api/alerts/1", {"json": {"status": "deleted"}}),
    ("patch", "/api/alerts/1", {"json": {"status": "open", "note": "x" * 1001}}),
])
def test_malformed_requests_get_a_readable_422(client, method, path, kwargs):
    upload(client, csv_bytes(PHANTOM))
    res = getattr(client, method)(path, **kwargs)
    assert res.status_code == 422
    assert isinstance(res.json()["detail"], str)


def test_wrong_http_method_is_refused(client):
    assert client.delete("/api/items").status_code == 405


# ---------------------------------------------------------------------------
# 17. Transactions: a failure never leaves half-written data
# ---------------------------------------------------------------------------
def test_failed_demo_reload_keeps_previous_data(client, monkeypatch):
    upload(client, csv_bytes(NORMAL, PHANTOM))
    real = demo.create_run
    calls = {"n": 0}

    def flaky(*args, **kwargs):
        calls["n"] += 1
        if calls["n"] == 3:
            raise RuntimeError("disk full")
        return real(*args, **kwargs)

    monkeypatch.setattr(demo, "create_run", flaky)
    assert client.post("/api/demo/reset").status_code == 500
    runs = client.get("/api/runs").json()
    assert len(runs) == 1 and runs[0]["total_products"] == 2


def test_failed_upload_keeps_previous_snapshot(client, monkeypatch):
    upload(client, csv_bytes(NORMAL, PHANTOM))

    def broken(*_a, **_k):
        raise RuntimeError("write failed")

    monkeypatch.setattr("app.services.analysis._apply_analysis", broken)
    res = upload(client, csv_bytes(row(pid="NEW-1")))
    assert res.status_code == 500 and "write failed" not in res.text
    with SessionLocal() as db:
        assert db.query(AnalysisRun).count() == 1

