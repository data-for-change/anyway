"""Manage named polygons that an organization saves for geospatial queries.

A user may only see and change polygons of the safety-data organizations the user
belongs to. Polygons use the same [lon, lat] coordinates format as the ``geo``
filter of the /involved queries.
"""
import datetime
import json
import logging
from http import HTTPStatus
from typing import Dict, Optional, Tuple, Union

from flask import Response, request
from flask_login import current_user
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError

from anyway.app_and_db import db
from anyway.backend_constants import BE_CONST
from anyway.error_code_and_strings import Errors as Es
from anyway.models import SDPolygon
from anyway.views.safety_data.geo_parser import parse_polygon_create, parse_polygon_update
from anyway.views.safety_data.sd_geo import coordinates_from_geojson, polygon_geometry
from anyway.views.user_system.api import (
    SAFETY_DATA_APP_ID,
    return_json_error,
    roles_and_grants_accepted,
)

logger = logging.getLogger(__name__)

# Digits after the decimal point kept when PostGIS returns coordinates as GeoJSON.
GEOJSON_MAX_DECIMAL_DIGITS = 15

authenticated_sd_user = roles_and_grants_accepted(
    roles=[BE_CONST.Roles2Names.Authenticated.value], app_id=SAFETY_DATA_APP_ID
)


def _json_response(data, status: int = HTTPStatus.OK) -> Response:
    return Response(response=json.dumps(data), status=status, mimetype="application/json")


def _user_orgs() -> Dict[int, str]:
    """Safety-data organizations of the current user, as {id: name}."""
    return {org.id: org.name for org in current_user.organizations if org.app == SAFETY_DATA_APP_ID}


def _resolve_org(orgs: Dict[int, str], org_name: str) -> Optional[int]:
    """Return the id of the user's organization with this name, or None if not a member."""
    for org_id, name in orgs.items():
        if name == org_name:
            return org_id
    return None


def _read_json_body() -> Union[dict, Response]:
    data = request.get_json(silent=True)
    if data is None:
        return return_json_error(Es.BR_BAD_JSON)
    return data


def _serialize(polygon: SDPolygon, geojson: str, orgs: Dict[int, str]) -> dict:
    return {
        "id": polygon.id,
        "name": polygon.name,
        "organization": orgs[polygon.organization_id],
        "coordinates": coordinates_from_geojson(geojson),
    }


def _query_owned(orgs: Dict[int, str]):
    return db.session.query(
        SDPolygon, func.ST_AsGeoJSON(SDPolygon.geom, GEOJSON_MAX_DECIMAL_DIGITS)
    ).filter(SDPolygon.organization_id.in_(list(orgs.keys())))


def _get_owned(polygon_id: int, orgs: Dict[int, str]) -> Optional[Tuple[SDPolygon, str]]:
    return _query_owned(orgs).filter(SDPolygon.id == polygon_id).one_or_none()


def _name_taken(name: str, org_id: int, exclude_id: Optional[int] = None) -> bool:
    query = db.session.query(SDPolygon.id).filter(
        SDPolygon.name == name, SDPolygon.organization_id == org_id
    )
    if exclude_id is not None:
        query = query.filter(SDPolygon.id != exclude_id)
    return db.session.query(query.exists()).scalar()


def _commit_or_conflict(name: str, org_name: str) -> Optional[Response]:
    """Commit the session. Return an error response if the name is already used."""
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        logger.info(f"polygon name {name} already exists in organization {org_name}")
        return return_json_error(Es.BR_POLYGON_EXISTS, name, org_name)
    return None


def _org_member_or_error() -> Union[Dict[int, str], Response]:
    orgs = _user_orgs()
    if not orgs:
        return return_json_error(Es.BR_NO_ORGANIZATION)
    return orgs


@authenticated_sd_user
def list_polygons() -> Response:
    orgs = _org_member_or_error()
    if isinstance(orgs, Response):
        return orgs
    rows = _query_owned(orgs).order_by(SDPolygon.id).all()
    return _json_response({"polygons": [_serialize(p, g, orgs) for p, g in rows]})


@authenticated_sd_user
def get_polygon(polygon_id: int) -> Response:
    orgs = _org_member_or_error()
    if isinstance(orgs, Response):
        return orgs
    row = _get_owned(polygon_id, orgs)
    if row is None:
        return return_json_error(Es.BR_POLYGON_NOT_FOUND, polygon_id)
    return _json_response(_serialize(*row, orgs))


@authenticated_sd_user
def create_polygon() -> Response:
    orgs = _org_member_or_error()
    if isinstance(orgs, Response):
        return orgs
    data = _read_json_body()
    if isinstance(data, Response):
        return data
    try:
        polygon_input = parse_polygon_create(data)
    except ValueError as exc:
        logger.info(f"invalid polygon create request: {exc}; input: {json.dumps(data)}")
        return return_json_error(Es.BR_BAD_POLYGON, str(exc))

    org_id = _resolve_org(orgs, polygon_input.organization)
    if org_id is None:
        return return_json_error(Es.BR_NOT_ORG_MEMBER, polygon_input.organization)
    if _name_taken(polygon_input.name, org_id):
        return return_json_error(Es.BR_POLYGON_EXISTS, polygon_input.name, orgs[org_id])

    polygon = SDPolygon(
        name=polygon_input.name,
        organization_id=org_id,
        geom=polygon_geometry(polygon_input.coordinates),
        created_by=current_user.id,
    )
    db.session.add(polygon)
    error = _commit_or_conflict(polygon_input.name, orgs[org_id])
    if error is not None:
        return error
    return _json_response(_serialize(*_get_owned(polygon.id, orgs), orgs))


@authenticated_sd_user
def update_polygon(polygon_id: int) -> Response:
    orgs = _org_member_or_error()
    if isinstance(orgs, Response):
        return orgs
    data = _read_json_body()
    if isinstance(data, Response):
        return data
    try:
        polygon_input = parse_polygon_update(data)
    except ValueError as exc:
        logger.info(f"invalid polygon update request: {exc}; input: {json.dumps(data)}")
        return return_json_error(Es.BR_BAD_POLYGON, str(exc))

    row = _get_owned(polygon_id, orgs)
    if row is None:
        return return_json_error(Es.BR_POLYGON_NOT_FOUND, polygon_id)
    polygon = row[0]
    org_name = orgs[polygon.organization_id]

    if polygon_input.name is not None:
        if _name_taken(polygon_input.name, polygon.organization_id, exclude_id=polygon.id):
            return return_json_error(Es.BR_POLYGON_EXISTS, polygon_input.name, org_name)
        polygon.name = polygon_input.name
    if polygon_input.coordinates is not None:
        polygon.geom = polygon_geometry(polygon_input.coordinates)
    polygon.update_date = datetime.datetime.now()

    error = _commit_or_conflict(polygon.name, org_name)
    if error is not None:
        return error
    return _json_response(_serialize(*_get_owned(polygon_id, orgs), orgs))


@authenticated_sd_user
def delete_polygon(polygon_id: int) -> Response:
    orgs = _org_member_or_error()
    if isinstance(orgs, Response):
        return orgs
    deleted = (
        db.session.query(SDPolygon)
        .filter(SDPolygon.id == polygon_id, SDPolygon.organization_id.in_(list(orgs.keys())))
        .delete(synchronize_session=False)
    )
    if not deleted:
        db.session.rollback()
        return return_json_error(Es.BR_POLYGON_NOT_FOUND, polygon_id)
    db.session.commit()
    return Response(status=HTTPStatus.OK)
