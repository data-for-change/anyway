import pytest
from flask import Flask
from flask_cors import CORS

import anyway.app_and_db as app_and_db

SAFETY_DATA_PROD = "https://safety-data.dfc2.anyway.co.il"
LOCALHOST = "http://localhost:3000"
OTHER_SITE = "https://example.com"


def make_client(monkeypatch, server_env: str):
    monkeypatch.setattr(app_and_db, "SERVER_ENV", server_env)
    app = Flask(__name__)
    CORS(app, resources=app_and_db.get_cors_config(), supports_credentials=True)

    @app.route("/involved")
    def involved():
        return "ok"

    @app.route("/involved/groupby")
    def involved_groupby():
        return "ok"

    return app.test_client()


@pytest.mark.parametrize("path", ["/involved", "/involved/groupby"])
def test_involved_allows_credentials_from_own_sites(monkeypatch, path):
    client = make_client(monkeypatch, "prod")
    res = client.get(path, headers={"Origin": SAFETY_DATA_PROD})
    assert res.headers.get("Access-Control-Allow-Origin") == SAFETY_DATA_PROD
    assert res.headers.get("Access-Control-Allow-Credentials") == "true"


@pytest.mark.parametrize("origin", [OTHER_SITE, LOCALHOST])
def test_involved_rejects_other_origins_in_prod(monkeypatch, origin):
    client = make_client(monkeypatch, "prod")
    res = client.get("/involved", headers={"Origin": origin})
    assert res.headers.get("Access-Control-Allow-Origin") is None


def test_involved_allows_localhost_in_dev(monkeypatch):
    client = make_client(monkeypatch, "dev")
    res = client.get("/involved", headers={"Origin": LOCALHOST})
    assert res.headers.get("Access-Control-Allow-Origin") == LOCALHOST
    assert res.headers.get("Access-Control-Allow-Credentials") == "true"
    res = client.get("/involved", headers={"Origin": OTHER_SITE})
    assert res.headers.get("Access-Control-Allow-Origin") is None
