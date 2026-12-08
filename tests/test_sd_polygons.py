import datetime
import json
import uuid
from http import HTTPStatus
from unittest import mock
from unittest.mock import patch

import pytest

from anyway.app_and_db import app as flask_app, db
from anyway.backend_constants import BE_CONST
from anyway.error_code_and_strings import Errors
from anyway.models import Organization, SDPolygon, Users
from anyway.views.safety_data.geo_parser import (
    parse_geo_param,
    parse_polygon_create,
    parse_polygon_update,
)
from anyway.views.safety_data.polygons import _resolve_org
from anyway.views.safety_data.sd_geo import coordinates_from_geojson, polygon_wkt
from anyway.views.user_system.api import SAFETY_DATA_APP_ID

SQUARE = [[34.78, 32.07], [34.79, 32.07], [34.79, 32.08], [34.78, 32.08], [34.78, 32.07]]
TRIANGLE = [[34.70, 32.00], [34.71, 32.00], [34.70, 32.01], [34.70, 32.00]]
BASE_URL = "/sd-polygon"


@pytest.fixture
def client():
    flask_app.secret_key = "test_key_dont_use_in_prod"
    return flask_app.test_client()


def make_org(org_id, name, app=SAFETY_DATA_APP_ID):
    org = mock.MagicMock()
    org.id = org_id
    org.name = name
    org.app = app
    return org


def set_sd_user(get_user: mock.MagicMock, orgs, user_id=1) -> None:
    user = mock.MagicMock()
    user.is_anonymous = False
    user.id = user_id
    user.app = SAFETY_DATA_APP_ID
    user.email = "polygon_test@example.com"
    user.grants = []
    authenticated = mock.MagicMock()
    authenticated.name = BE_CONST.Roles2Names.Authenticated.value
    authenticated.app = SAFETY_DATA_APP_ID
    user.roles = [authenticated]
    user.organizations = orgs
    get_user.return_value = user


def error_code(response) -> int:
    return json.loads(response.data)["error_code"]


# ---------- Validation ----------


def test_parse_polygon_create_valid():
    polygon = parse_polygon_create(
        {"name": "  center ", "organization": "org", "coordinates": SQUARE}
    )
    assert polygon.name == "center"
    assert polygon.organization == "org"
    assert [list(point) for point in polygon.coordinates] == SQUARE


@pytest.mark.parametrize(
    "body, message",
    [
        ({"organization": "org", "coordinates": SQUARE}, "name"),
        ({"name": " ", "organization": "org", "coordinates": SQUARE}, "name"),
        ({"name": "n", "coordinates": SQUARE}, "organization"),
        ({"name": "n", "organization": "org"}, "coordinates"),
        ({"name": "n", "organization": "org", "coordinates": SQUARE[:3]}, "coordinates"),
        ({"name": "n", "organization": "org", "coordinates": SQUARE[:4]}, "closed"),
        (
            {"name": "n", "organization": "org", "coordinates": [[200, 32]] + SQUARE[1:4] + [[200, 32]]},
            "longitude",
        ),
        (
            {"name": "n", "organization": "org", "coordinates": [[34, 95]] + SQUARE[1:4] + [[34, 95]]},
            "latitude",
        ),
        ([1, 2], "JSON object"),
    ],
)
def test_parse_polygon_create_invalid(body, message):
    with pytest.raises(ValueError, match=message):
        parse_polygon_create(body)


def test_parse_polygon_update():
    assert parse_polygon_update({"name": "new"}).coordinates is None
    assert parse_polygon_update({"coordinates": TRIANGLE}).name is None
    with pytest.raises(ValueError, match="name or coordinates"):
        parse_polygon_update({})
    with pytest.raises(ValueError, match="organization cannot be changed"):
        parse_polygon_update({"name": "new", "organization": "other"})
    with pytest.raises(ValueError, match="unknown field"):
        parse_polygon_update({"name": "new", "color": "red"})
    with pytest.raises(ValueError, match="closed"):
        parse_polygon_update({"coordinates": SQUARE[:4]})


def test_polygon_wkt_and_geojson_round_trip():
    assert polygon_wkt(TRIANGLE) == (
        "POLYGON((34.7 32.0, 34.71 32.0, 34.7 32.01, 34.7 32.0))"
    )
    geojson = json.dumps({"type": "Polygon", "coordinates": [TRIANGLE]})
    assert coordinates_from_geojson(geojson) == TRIANGLE


def test_polygon_list_is_valid_geo_filter():
    listed = {"polygons": [{"id": 1, "name": "n", "organization": "o", "coordinates": SQUARE}]}
    assert parse_geo_param([json.dumps(listed)]) == [[tuple(p) for p in SQUARE]]


def test_resolve_org():
    orgs = {1: "first", 2: "second"}
    assert _resolve_org(orgs, "second") == 2
    assert _resolve_org(orgs, "other") is None


# ---------- Endpoint access (no DB) ----------


@pytest.mark.parametrize(
    "method, url",
    [("get", BASE_URL), ("post", BASE_URL), ("get", f"{BASE_URL}/1"), ("put", f"{BASE_URL}/1"), ("delete", f"{BASE_URL}/1")],
)
def test_anonymous_is_rejected(client, method, url):
    response = getattr(client, method)(url, json={})
    assert response.status_code == HTTPStatus.UNAUTHORIZED
    assert error_code(response) == Errors.BR_BAD_AUTH


def test_anyway_app_user_is_rejected(client):
    with patch("flask_login.utils._get_user") as get_user:
        set_sd_user(get_user, [make_org(1, "org")])
        get_user.return_value.app = 0
        response = client.get(BASE_URL)
    assert response.status_code == HTTPStatus.UNAUTHORIZED


@pytest.mark.parametrize(
    "method, url",
    [("get", BASE_URL), ("post", BASE_URL), ("get", f"{BASE_URL}/1"), ("put", f"{BASE_URL}/1"), ("delete", f"{BASE_URL}/1")],
)
def test_user_without_organization_is_forbidden(client, method, url):
    with patch("flask_login.utils._get_user") as get_user:
        # An organization of the other app does not count.
        set_sd_user(get_user, [make_org(1, "org", app=0)])
        response = getattr(client, method)(url, json={"name": "n"})
    assert response.status_code == HTTPStatus.FORBIDDEN
    assert error_code(response) == Errors.BR_NO_ORGANIZATION


def test_create_without_organization_is_bad_request(client):
    with patch("flask_login.utils._get_user") as get_user:
        set_sd_user(get_user, [make_org(1, "org")])
        response = client.post(BASE_URL, json={"name": "n", "coordinates": SQUARE})
    assert response.status_code == HTTPStatus.BAD_REQUEST
    assert error_code(response) == Errors.BR_BAD_POLYGON


def test_create_in_other_organization_is_forbidden(client):
    with patch("flask_login.utils._get_user") as get_user:
        set_sd_user(get_user, [make_org(1, "org")])
        response = client.post(
            BASE_URL, json={"name": "n", "organization": "other", "coordinates": SQUARE}
        )
    assert response.status_code == HTTPStatus.FORBIDDEN
    assert error_code(response) == Errors.BR_NOT_ORG_MEMBER


def test_create_with_bad_json_is_bad_request(client):
    with patch("flask_login.utils._get_user") as get_user:
        set_sd_user(get_user, [make_org(1, "org")])
        response = client.post(BASE_URL, data="not json", content_type="application/json")
    assert response.status_code == HTTPStatus.BAD_REQUEST
    assert error_code(response) == Errors.BR_BAD_JSON


def test_update_organization_is_bad_request(client):
    with patch("flask_login.utils._get_user") as get_user:
        set_sd_user(get_user, [make_org(1, "org")])
        response = client.put(f"{BASE_URL}/1", json={"name": "n", "organization": "org"})
    assert response.status_code == HTTPStatus.BAD_REQUEST
    assert "organization cannot be changed" in json.loads(response.data)["error_msg"]


# ---------- CRUD against the database ----------


@pytest.fixture
def db_orgs():
    """Two safety-data organizations and a user, removed after the test."""
    suffix = uuid.uuid4().hex[:8]
    now = datetime.datetime.now()
    org_a = Organization(name=f"polygon-test-a-{suffix}", app=SAFETY_DATA_APP_ID, create_date=now)
    org_b = Organization(name=f"polygon-test-b-{suffix}", app=SAFETY_DATA_APP_ID, create_date=now)
    user = Users(
        email=f"polygon-test-{suffix}@example.com",
        user_register_date=now,
        user_last_login_date=now,
        oauth_provider="google",
        oauth_provider_user_id=f"polygon-test-{suffix}",
        app=SAFETY_DATA_APP_ID,
    )
    db.session.add_all([org_a, org_b, user])
    db.session.commit()
    # Keep plain values: the app request teardown removes the session and detaches the rows.
    orgs = [make_org(org.id, org.name) for org in (org_a, org_b)]
    org_ids = [org.id for org in orgs]
    user_id = user.id
    yield orgs[0], orgs[1], user_id
    db.session.rollback()
    db.session.query(SDPolygon).filter(SDPolygon.organization_id.in_(org_ids)).delete(
        synchronize_session=False
    )
    db.session.query(Organization).filter(Organization.id.in_(org_ids)).delete(
        synchronize_session=False
    )
    db.session.query(Users).filter(Users.id == user_id).delete(synchronize_session=False)
    db.session.commit()


@pytest.mark.server
def test_polygon_crud(client, db_orgs):
    org_a, org_b, user_id = db_orgs
    mock_a, mock_b = org_a, org_b
    with patch("flask_login.utils._get_user") as get_user:
        set_sd_user(get_user, [mock_a], user_id=user_id)

        response = client.post(
            BASE_URL, json={"name": "center", "organization": org_a.name, "coordinates": SQUARE}
        )
        assert response.status_code == HTTPStatus.OK, response.data
        created = json.loads(response.data)
        assert created["name"] == "center"
        assert created["organization"] == org_a.name
        assert created["coordinates"] == SQUARE
        polygon_id = created["id"]

        response = client.post(
            BASE_URL, json={"name": "center", "organization": org_a.name, "coordinates": TRIANGLE}
        )
        assert response.status_code == HTTPStatus.CONFLICT

        response = client.get(BASE_URL)
        assert response.status_code == HTTPStatus.OK
        listed = json.loads(response.data)
        assert listed == {"polygons": [created]}
        assert parse_geo_param([json.dumps(listed)])  # usable as /involved geo filter

        response = client.get(f"{BASE_URL}/{polygon_id}")
        assert json.loads(response.data) == created

        response = client.put(
            f"{BASE_URL}/{polygon_id}", json={"name": "renamed", "coordinates": TRIANGLE}
        )
        assert response.status_code == HTTPStatus.OK, response.data
        updated = json.loads(response.data)
        assert updated == {
            "id": polygon_id,
            "name": "renamed",
            "organization": org_a.name,
            "coordinates": TRIANGLE,
        }

        # Another user of org B sees nothing of org A, and cannot change or delete it.
        set_sd_user(get_user, [mock_b], user_id=user_id)
        assert json.loads(client.get(BASE_URL).data) == {"polygons": []}
        assert client.get(f"{BASE_URL}/{polygon_id}").status_code == HTTPStatus.NOT_FOUND
        response = client.put(f"{BASE_URL}/{polygon_id}", json={"name": "stolen"})
        assert response.status_code == HTTPStatus.NOT_FOUND
        assert client.delete(f"{BASE_URL}/{polygon_id}").status_code == HTTPStatus.NOT_FOUND

        # The same name is allowed in a different organization.
        response = client.post(
            BASE_URL, json={"name": "renamed", "organization": org_b.name, "coordinates": SQUARE}
        )
        assert response.status_code == HTTPStatus.OK, response.data

        # A user of both organizations sees both polygons, and renaming into a taken name fails.
        set_sd_user(get_user, [mock_a, mock_b], user_id=user_id)
        listed = json.loads(client.get(BASE_URL).data)["polygons"]
        assert {(p["name"], p["organization"]) for p in listed} == {
            ("renamed", org_a.name),
            ("renamed", org_b.name),
        }
        client.post(
            BASE_URL, json={"name": "other", "organization": org_a.name, "coordinates": SQUARE}
        )
        response = client.put(f"{BASE_URL}/{polygon_id}", json={"name": "other"})
        assert response.status_code == HTTPStatus.CONFLICT

        response = client.delete(f"{BASE_URL}/{polygon_id}")
        assert response.status_code == HTTPStatus.OK
        assert client.get(f"{BASE_URL}/{polygon_id}").status_code == HTTPStatus.NOT_FOUND
