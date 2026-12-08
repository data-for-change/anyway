import os

import pytest
from flask import Flask
from flask_cors import CORS

import anyway.app_and_db as app_and_db

SAFETY_DATA_PROD = "https://safety-data.dfc2.anyway.co.il"
LOCALHOST = "http://localhost:3000"
OTHER_SITE = "https://example.com"
ACAO = "Access-Control-Allow-Origin"
ACAC = "Access-Control-Allow-Credentials"


def make_client(monkeypatch, server_env: str):
    """An app with the same CORS setup as anyway.flask_app."""
    monkeypatch.setattr(app_and_db, "SERVER_ENV", server_env)
    app = Flask(__name__)
    CORS(app, resources=app_and_db.get_cors_config(), supports_credentials=True)
    app.after_request(app_and_db.allow_credentials_for_own_sites)

    @app.route("/involved", methods=["GET", "POST"])
    def involved():
        return "ok"

    @app.route("/involved/groupby")
    def involved_groupby():
        return "ok"

    return app.test_client()


@pytest.mark.parametrize("path", ["/involved", "/involved/groupby"])
def test_own_site_gets_credentials(monkeypatch, path):
    client = make_client(monkeypatch, "prod")
    res = client.get(path, headers={"Origin": SAFETY_DATA_PROD})
    assert res.headers.get(ACAO) == SAFETY_DATA_PROD
    assert res.headers.get(ACAC) == "true"


@pytest.mark.parametrize("origin", [OTHER_SITE, LOCALHOST])
def test_other_sites_can_read_anonymously_only_in_prod(monkeypatch, origin):
    client = make_client(monkeypatch, "prod")
    res = client.get("/involved", headers={"Origin": origin})
    assert res.headers.get(ACAO) == origin  # anonymous reads still work
    assert res.headers.get(ACAC) is None  # but the login cookie is not used


def test_localhost_gets_credentials_in_dev(monkeypatch):
    client = make_client(monkeypatch, "dev")
    res = client.get("/involved", headers={"Origin": LOCALHOST})
    assert res.headers.get(ACAC) == "true"
    res = client.get("/involved", headers={"Origin": OTHER_SITE})
    assert res.headers.get(ACAC) is None


@pytest.mark.parametrize("origin,credentials", [(SAFETY_DATA_PROD, "true"), (OTHER_SITE, None)])
def test_preflight(monkeypatch, origin, credentials):
    client = make_client(monkeypatch, "prod")
    res = client.options(
        "/involved",
        headers={
            "Origin": origin,
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type",
        },
    )
    assert res.headers.get(ACAO) == origin
    assert "content-type" in res.headers.get("Access-Control-Allow-Headers", "").lower()
    assert res.headers.get(ACAC) == credentials


def test_no_origin_still_varies_on_origin(monkeypatch):
    client = make_client(monkeypatch, "prod")
    res = client.get("/involved")
    assert "Origin" in res.headers.get("Vary", "")


def test_real_app_registers_the_hook():
    """The real anyway app (not a copy of its setup): a 404 under /involved needs no DB
    but still goes through CORS and the after_request hook."""
    from anyway.flask_app import app as real_app

    client = real_app.test_client()
    res = client.get("/involved/no-such-path", headers={"Origin": SAFETY_DATA_PROD})
    assert res.headers.get(ACAO) == SAFETY_DATA_PROD
    assert res.headers.get(ACAC) == "true"
    res = client.get("/involved/no-such-path", headers={"Origin": OTHER_SITE})
    assert res.headers.get(ACAO) == OTHER_SITE
    assert res.headers.get(ACAC) is None


def test_cookies_samesite_by_environment():
    """SameSite=None needs Secure, which local development (HTTP) doesn't have."""
    from anyway.flask_app import app as real_app

    expected = "Lax" if os.getenv("FLASK_ENV") == "development" else "none"
    assert real_app.config["SESSION_COOKIE_SAMESITE"] == expected
    assert real_app.config["REMEMBER_COOKIE_SAMESITE"] == expected
