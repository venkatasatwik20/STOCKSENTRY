"""R1 backend, second pass: every token failure mode, account management, each role's limits,
the stock ledger's rules (date order, no future dates, no negative stock, one writer per shelf),
and the remaining read endpoints. Runs on the real R1 serving bundle."""
import dataclasses
import threading
from datetime import date, datetime, timedelta, timezone

import jwt
import pytest
from fastapi.testclient import TestClient

from app import auth
from app.config import settings
from app.database import Base, SessionLocal, engine
from app.main import app
from app.security import rate_limiter
from app.services import r1_checks
from tests.conftest import make_user_token

pytestmark = pytest.mark.skipif(not (settings.r1_bundle / "manifest.json").exists(), reason="R1 bundle not built")
PW = "correct horse battery"


@pytest.fixture(scope="module")
def api():
    from app.services.r1_bundle import load_bundle
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    assert load_bundle()["loaded"]
    with TestClient(app) as c:
        yield c


@pytest.fixture(autouse=True)
def _fresh_limits():
    rate_limiter.reset()


@pytest.fixture(scope="module")
def tok(api):
    return {"admin": make_user_token("admin", email="root@acl.test"),
            "area": make_user_token("area_manager", email="area@acl.test"),
            "mgr": make_user_token("store_manager", "STR-BFPW", email="mgr@acl.test")}


def H(token):
    return {"Authorization": f"Bearer {token}"}


def _login(api, email, password=PW):
    r = api.post("/api/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200, r.text
    return r.json()["access_token"]


def _forge(**override):
    now = datetime.now(timezone.utc)
    claims = {"sub": "1", "iss": auth.ISSUER, "aud": auth.AUDIENCE, "iat": int(now.timestamp()),
              "exp": now + timedelta(minutes=5)}
    claims.update(override)
    claims = {k: v for k, v in claims.items() if v is not None}
    return jwt.encode(claims, settings.jwt_secret, algorithm="HS256")


# ------------------------------------------------------------------------ tokens
@pytest.mark.parametrize("name,token", [
    ("expired", lambda: _forge(exp=datetime.now(timezone.utc) - timedelta(seconds=1))),
    ("wrong key", lambda: jwt.encode({"sub": "1", "iss": auth.ISSUER, "aud": auth.AUDIENCE, "iat": 0,
                                      "exp": datetime.now(timezone.utc) + timedelta(minutes=5)},
                                     "x" * 48, algorithm="HS256")),
    ("wrong audience", lambda: _forge(aud="someone-else")),
    ("wrong issuer", lambda: _forge(iss="someone-else")),
    ("no expiry", lambda: _forge(exp=None)),
    ("no issued-at", lambda: _forge(iat=None)),
    ("alg none", lambda: jwt.encode({"sub": "1", "iss": auth.ISSUER, "aud": auth.AUDIENCE, "iat": 0,
                                     "exp": datetime.now(timezone.utc) + timedelta(minutes=5)}, None, algorithm="none")),
    ("unknown user", lambda: _forge(sub="999999")),
    ("not a number", lambda: _forge(sub="abc")),
    ("garbage", lambda: "a.b.c"),
])
def test_bad_tokens_are_refused(api, tok, name, token):
    r = api.get("/api/auth/me", headers=H(token()))
    assert r.status_code == 401, name
    assert r.headers["www-authenticate"] == "Bearer"


def test_malformed_authorization_headers(api, tok):
    assert api.get("/api/auth/me", headers={"Authorization": "Basic abc"}).status_code == 401
    assert api.get("/api/auth/me", headers={"Authorization": "Bearer " + "a" * 5000}).status_code == 401


def test_password_change_ends_old_tokens(api, tok):
    admin = H(tok["admin"])
    api.post("/api/auth/users", headers=admin, json={"email": "pw@acl.test", "password": PW, "role": "area_manager"})
    old = _login(api, "pw@acl.test")
    assert api.post("/api/auth/password", headers=H(old),
                    json={"current_password": "wrong one!!", "new_password": "another long password"}).status_code == 401
    assert api.post("/api/auth/password", headers=H(old),
                    json={"current_password": PW, "new_password": "short"}).status_code == 422
    assert api.post("/api/auth/password", headers=H(old),
                    json={"current_password": PW, "new_password": PW}).status_code == 422
    _wait_next_second()
    r = api.post("/api/auth/password", headers=H(old), json={"current_password": PW, "new_password": "another long password"})
    assert r.status_code == 200
    assert api.get("/api/auth/me", headers=H(old)).status_code == 401
    assert api.get("/api/auth/me", headers=H(r.json()["access_token"])).status_code == 200
    assert api.post("/api/auth/login", json={"email": "pw@acl.test", "password": PW}).status_code == 401
    _login(api, "pw@acl.test", "another long password")


def test_sign_out_everywhere(api, tok):
    api.post("/api/auth/users", headers=H(tok["admin"]), json={"email": "out@acl.test", "password": PW, "role": "area_manager"})
    t = _login(api, "out@acl.test")
    _wait_next_second()
    assert api.post("/api/auth/logout-all", headers=H(t)).status_code == 204
    assert api.get("/api/auth/me", headers=H(t)).status_code == 401
    _wait_next_second()
    assert api.get("/api/auth/me", headers=H(_login(api, "out@acl.test"))).status_code == 200


def test_password_attempts_are_rate_limited(api, tok):
    api.post("/api/auth/users", headers=H(tok["admin"]), json={"email": "rl@acl.test", "password": PW, "role": "area_manager"})
    t = _login(api, "rl@acl.test")
    rate_limiter.reset()
    codes = [api.post("/api/auth/password", headers=H(t), json={"current_password": "guess number x",
                                                                "new_password": "another long password"}).status_code
             for _ in range(11)]
    assert codes[:10] == [401] * 10 and codes[10] == 429


# ------------------------------------------------------------------ account admin
def test_admin_manages_accounts(api, tok):
    admin = H(tok["admin"])
    u = api.post("/api/auth/users", headers=admin, json={"email": "Mixed@ACL.test", "password": PW,
                                                         "role": "store_manager", "store_id": "STR-BFPW"}).json()
    assert u["email"] == "mixed@acl.test"
    t = _login(api, "MIXED@acl.test")
    assert api.get("/api/r1/stores/STR-0XRP/lists/2026-09-10", headers=H(t)).status_code == 403
    # promote to area manager: the old token stops working, a new sign-in sees every store
    _wait_next_second()
    r = api.patch(f"/api/auth/users/{u['id']}", headers=admin, json={"role": "area_manager"})
    assert r.status_code == 200 and r.json()["store_id"] is None
    assert api.get("/api/auth/me", headers=H(t)).status_code == 401
    _wait_next_second()
    t2 = _login(api, "mixed@acl.test")
    assert api.get("/api/r1/stores/STR-0XRP/lists/2026-09-10", headers=H(t2)).status_code == 200
    # switch the account off
    assert api.patch(f"/api/auth/users/{u['id']}", headers=admin, json={"is_active": False}).status_code == 200
    assert api.get("/api/auth/me", headers=H(t2)).status_code == 401
    assert api.post("/api/auth/login", json={"email": "mixed@acl.test", "password": PW}).status_code == 401
    # a name change alone keeps the user signed in
    other = api.post("/api/auth/users", headers=admin, json={"email": "name@acl.test", "password": PW,
                                                             "role": "area_manager"}).json()
    t3 = _login(api, "name@acl.test")
    _wait_next_second()
    assert api.patch(f"/api/auth/users/{other['id']}", headers=admin, json={"full_name": "Asha"}).json()["full_name"] == "Asha"
    assert api.get("/api/auth/me", headers=H(t3)).status_code == 200


def test_account_rules(api, tok):
    admin = H(tok["admin"])
    me = api.get("/api/auth/me", headers=admin).json()
    assert api.patch(f"/api/auth/users/{me['id']}", headers=admin, json={"is_active": False}).status_code == 422
    assert api.patch(f"/api/auth/users/{me['id']}", headers=admin, json={"role": "area_manager"}).status_code == 422
    assert api.patch("/api/auth/users/999999", headers=admin, json={"full_name": "x"}).status_code == 404
    area = api.get("/api/auth/me", headers=H(tok["area"])).json()
    assert api.patch(f"/api/auth/users/{area['id']}", headers=admin, json={"role": "store_manager"}).status_code == 422
    assert api.patch(f"/api/auth/users/{area['id']}", headers=admin,
                     json={"role": "store_manager", "store_id": "STR-ZZZZ"}).status_code == 422
    assert api.patch(f"/api/auth/users/{area['id']}", headers=H(tok["area"]), json={"full_name": "x"}).status_code == 403
    assert api.get("/api/auth/users", headers=H(tok["mgr"])).status_code == 403
    users = api.get("/api/auth/users", headers=admin).json()
    assert users and all("password_hash" not in u for u in users)
    bad = {"email": "weak@acl.test", "password": "short", "role": "area_manager"}
    assert api.post("/api/auth/users", headers=admin, json=bad).status_code == 422
    assert api.post("/api/auth/users", headers=admin, json={**bad, "password": PW, "role": "owner"}).status_code == 422
    assert api.post("/api/auth/users", headers=admin, json={**bad, "password": PW, "role": "store_manager"}).status_code == 422


def test_one_admin_can_switch_off_another_but_not_themselves(api, tok):
    admin = H(tok["admin"])
    api.post("/api/auth/users", headers=admin, json={"email": "admin2@acl.test", "password": PW, "role": "admin"})
    me = api.get("/api/auth/me", headers=admin).json()
    t2 = _login(api, "admin2@acl.test")
    second = api.get("/api/auth/me", headers=H(t2)).json()
    assert api.patch(f"/api/auth/users/{second['id']}", headers=H(t2), json={"is_active": False}).status_code == 422
    assert api.patch(f"/api/auth/users/{me['id']}", headers=H(t2), json={"is_active": False}).status_code == 200
    assert api.get("/api/auth/me", headers=admin).status_code == 401
    assert api.patch(f"/api/auth/users/{me['id']}", headers=H(t2), json={"is_active": True}).status_code == 200
    with SessionLocal() as db:       # the module's admin token was revoked: clear that for the other tests
        from app.models_r1 import User
        db.get(User, me["id"]).tokens_valid_after = None
        db.commit()


def test_password_hashes_are_salted_scrypt():
    a, b = auth.hash_password(PW), auth.hash_password(PW)
    assert a != b and a.startswith("scrypt$") and auth.verify_password(PW, a) and auth.verify_password(PW, b)
    assert not auth.verify_password("wrong", a)
    assert not auth.verify_password(PW, "md5$abc$def") and not auth.verify_password(PW, "garbage")


# ------------------------------------------------------------------ role matrix
def test_area_manager_limits(api, tok):
    h = H(tok["area"])
    assert len(api.get("/api/r1/stores", headers=h).json()) == 25
    assert api.get("/api/r1/chain/2026-09-10", headers=h).status_code == 200
    assert api.post("/api/r1/admin/reload", headers=h).status_code == 403
    assert api.post("/api/demo/clear", headers=h).status_code == 403
    assert api.put("/api/settings", headers=h, json={}).status_code in (403, 422)


def test_store_manager_only_sees_own_history(api, tok):
    admin, mgr = H(tok["admin"]), H(tok["mgr"])
    api.post("/api/r1/stock-entries", headers=admin, json={"store_id": "STR-0XRP", "sku_id": "SKU-1A1XRZ",
                                                          "business_date": "2026-09-21", "entry_type": "delivery",
                                                          "quantity": 4})
    rows = api.get("/api/r1/stock-entries", params={"store_id": "STR-0XRP"}, headers=mgr).json()
    assert all(r["store_id"] == "STR-BFPW" for r in rows)
    checks = api.get("/api/r1/shelf-checks", params={"store_id": "STR-0XRP"}, headers=mgr).json()
    assert all(c["store_id"] == "STR-BFPW" for c in checks)
    assert api.get("/api/r1/stores/STR-0XRP/skus/SKU-1A1XRZ/series", params={"end": "2026-09-09"},
                   headers=mgr).status_code == 403
    assert api.get("/api/r1/stores/STR-0XRP/skus/SKU-1A1XRZ/on-hand", params={"day": "2026-09-09"},
                   headers=mgr).status_code == 403
    assert api.get("/api/r1/stores/STR-0XRP/lists", headers=mgr).status_code == 403
    assert api.post("/api/r1/stock-entries", headers=mgr, json={"store_id": "STR-0XRP", "sku_id": "SKU-1A1XRZ",
                                                               "business_date": "2026-09-22", "entry_type": "delivery",
                                                               "quantity": 4}).status_code == 403


def test_writes_stay_closed_when_reads_are_public(api, monkeypatch):
    monkeypatch.setattr(auth, "settings", dataclasses.replace(settings, public_read=True))
    assert api.get("/api/r1/stores").status_code == 200
    assert api.get("/api/r1/stock-entries").status_code == 401
    assert api.get("/api/r1/shelf-checks").status_code == 401
    assert api.get("/api/auth/users").status_code == 401
    assert api.post("/api/r1/admin/reload").status_code == 401


# ------------------------------------------------------------------ the ledger
SHELF = {"store_id": "STR-0XRP", "sku_id": "SKU-02PUN3"}


def _entry(api, h, d, kind, qty, shelf=SHELF):
    return api.post("/api/r1/stock-entries", headers=h,
                    json={**shelf, "business_date": d, "entry_type": kind, "quantity": qty})


def test_ledger_chain_is_consistent(api, tok):
    h = H(tok["admin"])
    sku = api.get("/api/r1/stores/STR-0XRP/lists/2026-09-25").json()["items"][5]["sku_id"]
    shelf = {"store_id": "STR-0XRP", "sku_id": sku}
    feed = api.get(f"/api/r1/stores/STR-0XRP/skus/{shelf['sku_id']}/on-hand", params={"day": "2026-09-25"}).json()
    start = feed["system_on_hand"]
    a = _entry(api, h, "2026-09-25", "delivery", 12, shelf).json()
    assert a["on_hand_before"] == start and a["on_hand_after"] == start + 12
    b = _entry(api, h, "2026-09-25", "write_off", -2, shelf).json()
    assert b["on_hand_before"] == a["on_hand_after"] and b["on_hand_after"] == start + 10
    c = _entry(api, h, "2026-09-26", "count", 7, shelf).json()
    assert c["quantity"] == 7 - (start + 10) and c["on_hand_after"] == 7
    d = _entry(api, h, "2026-09-26", "relocation", 99, shelf).json()
    assert d["quantity"] == 0 and d["on_hand_after"] == 7
    oh = api.get(f"/api/r1/stores/STR-0XRP/skus/{shelf['sku_id']}/on-hand", params={"day": "2026-09-27"}).json()
    assert oh["system_on_hand"] == 7
    # history is append-only in date order
    r = _entry(api, h, "2026-09-24", "delivery", 1, shelf)
    assert r.status_code == 422 and "date order" in r.json()["detail"]


def test_ledger_input_rules(api, tok):
    h = H(tok["admin"])
    future = (date.today() + timedelta(days=5)).isoformat()
    assert _entry(api, h, future, "delivery", 1).status_code == 422
    assert _entry(api, h, "2026-09-28", "count", -1).status_code == 422
    assert _entry(api, h, "2026-09-28", "delivery", 100_001).status_code == 422
    assert _entry(api, h, "2026-09-28", "theft", 1).status_code == 422
    assert _entry(api, h, "2026-02-30", "delivery", 1).status_code == 422
    assert _entry(api, h, "2026-09-28", "delivery", 1, {"store_id": "STR-NOPE", "sku_id": "SKU-02PUN3"}).status_code == 404
    r = api.post("/api/r1/stock-entries", headers=h, json={**SHELF, "business_date": "2026-09-28",
                                                           "entry_type": "delivery", "quantity": 1, "note": "bad\x00"})
    assert r.status_code == 422
    r = api.post("/api/r1/stock-entries", headers=h, json={**SHELF, "business_date": "2026-09-28",
                                                           "entry_type": "delivery", "quantity": 1, "extra": "x"})
    assert r.status_code in (201, 422)   # unknown fields are ignored or refused, never stored


def test_check_cannot_predate_its_flag(api, tok):
    item = api.get("/api/r1/stores/STR-ENID/lists/2026-08-20").json()["items"][0]
    r = api.post("/api/r1/shelf-checks", headers=H(tok["admin"]), json={
        "store_id": "STR-ENID", "sku_id": item["sku_id"], "business_date": "2026-08-19", "outcome": "on_shelf",
        "flag_id": item["flag_id"]})
    assert r.status_code == 422 and "flagged on 2026-08-20" in r.json()["detail"]


def test_concurrent_writes_on_one_shelf_do_not_lose_updates(api):
    sku = api.get("/api/r1/stores/STR-ENID/lists/2026-09-29").json()["items"][7]["sku_id"]
    shelf = {"store_id": "STR-ENID", "sku_id": sku}
    with SessionLocal() as s:
        start = r1_checks.current_on_hand(s, shelf["store_id"], shelf["sku_id"], date(2026, 9, 29))
    assert start is not None
    errors = []

    def deliver():
        try:
            with SessionLocal() as s:
                r1_checks.post_entry(s, **shelf, business_date=date(2026, 9, 29), entry_type="delivery", quantity=1,
                                     reason_code=None, note=None, user_id=None)
        except Exception as e:  # pragma: no cover - reported below
            errors.append(e)

    threads = [threading.Thread(target=deliver) for _ in range(16)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert not errors
    with SessionLocal() as s:
        assert r1_checks.current_on_hand(s, shelf["store_id"], shelf["sku_id"], date(2026, 9, 29)) == start + 16


# --------------------------------------------------------------- remaining reads
def test_reference_and_chart_endpoints(api):
    skus = api.get("/api/r1/skus", params={"q": "a", "limit": 5}).json()
    assert 0 < len(skus) <= 5 and {"sku_id", "case_pack", "unit_margin_inr"} <= set(skus[0])
    assert api.get("/api/r1/skus", params={"limit": 0}).status_code == 422
    dates = api.get("/api/r1/stores/STR-0XRP/lists").json()
    assert dates[0] == "2026-06-04" and dates[-1] == "2026-09-30" and len(dates) == 119
    sku = api.get("/api/r1/stores/STR-0XRP/lists/2026-09-10").json()["items"][0]["sku_id"]
    s = api.get(f"/api/r1/stores/STR-0XRP/skus/{sku}/series", params={"end": "2026-09-09", "days": 30}).json()
    assert len(s["points"]) == 30 and s["points"][-1]["date"] == "2026-09-09"
    for days in (6, 211):
        assert api.get(f"/api/r1/stores/STR-0XRP/skus/{sku}/series", params={"end": "2026-09-09", "days": days}).status_code == 422
    assert api.get("/api/r1/stores/STR-0XRP/skus/SKU-ZZZZZZ/series", params={"end": "2026-09-09"}).status_code == 404
    assert api.get("/api/r1/chain/2026-01-01").status_code == 404
    chain = api.get("/api/r1/chain/2026-09-10").json()
    assert len(chain) == 25 and all(c["n_flags"] == 20 for c in chain)
    for name in ("dev-score", "impact", "asof-audit", "feature-importance", "ml-validation"):
        assert api.get(f"/api/r1/reports/{name}").status_code == 200
    v = api.get("/api/r1/reports/ml-validation").json()
    assert v["folds"]["disjoint"] and v["time_and_store_forward"]["forward"]["primary_score"] > 0.45


def test_errors_are_clean_json(api):
    r = api.get("/api/r1/stores/STR-0XRP/lists/not-a-date")
    assert r.status_code == 422 and r.headers["content-type"].startswith("application/json")
    assert "Traceback" not in r.text
    r = api.post("/api/auth/login", content=b"{not json", headers={"Content-Type": "application/json"})
    assert r.status_code == 422 and "Traceback" not in r.text


def _wait_next_second():
    """Tokens carry whole-second issue times; step past the second a revocation happened in."""
    import time
    time.sleep(1.05 - (time.time() % 1))
