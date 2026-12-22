import json
import math
from typing import List, Optional, Tuple

from pydantic import (
    BaseModel,
    Extra,
    Field,
    ValidationError,
    constr,
    root_validator,
    validator,
)

Coordinate = Tuple[float, float]
Coordinates = List[Coordinate]
Polygon = List[Coordinate]
MINIMUM_POINTS_FOR_POLYGON = 4  # triangle: 3 vertices + first point repeated to close
COORDINATE_EPS = 1e-9
POLYGON_NAME_MAX_LENGTH = 255


def _coordinates_equal(first: Coordinate, second: Coordinate) -> bool:
    return (
        abs(first[0] - second[0]) <= COORDINATE_EPS
        and abs(first[1] - second[1]) <= COORDINATE_EPS
    )


def _is_closed_polygon(coordinates: Coordinates) -> bool:
    return _coordinates_equal(coordinates[0], coordinates[-1])


def _validate_polygon_coordinates(coordinates: Coordinates) -> Coordinates:
    for point_index, point in enumerate(coordinates):
        lon, lat = point
        if not math.isfinite(lon) or not math.isfinite(lat):
            raise ValueError(f"coordinates[{point_index}] must contain finite numbers")
        if not -180 <= lon <= 180:
            raise ValueError(f"coordinates[{point_index}][0] must be a valid longitude")
        if not -90 <= lat <= 90:
            raise ValueError(f"coordinates[{point_index}][1] must be a valid latitude")
    if not _is_closed_polygon(coordinates):
        raise ValueError("polygon must be closed")
    return coordinates


class GeoObject(BaseModel):
    coordinates: List[Coordinate] = Field(..., min_items=MINIMUM_POINTS_FOR_POLYGON)

    class Config:
        extra = Extra.ignore

    def as_polygon(self) -> Polygon:
        return list(self.coordinates)

    @validator("coordinates")
    def validate_polygon(cls, coordinates: Coordinates) -> Coordinates:
        return _validate_polygon_coordinates(coordinates)


class GeoFilter(BaseModel):
    polygons: List[GeoObject] = Field(..., min_items=1)


PolygonName = constr(strip_whitespace=True, min_length=1, max_length=POLYGON_NAME_MAX_LENGTH)


class PolygonCreate(GeoObject):
    """Body of a request that saves a new polygon for an organization."""

    name: PolygonName
    organization: constr(strip_whitespace=True, min_length=1)


class PolygonUpdate(BaseModel):
    """Body of a request that changes a saved polygon. The organization cannot change."""

    name: Optional[PolygonName]
    coordinates: Optional[List[Coordinate]] = Field(None, min_items=MINIMUM_POINTS_FOR_POLYGON)

    class Config:
        extra = Extra.forbid

    @validator("coordinates")
    def validate_polygon(cls, coordinates: Coordinates) -> Coordinates:
        return _validate_polygon_coordinates(coordinates)

    @root_validator(skip_on_failure=True)
    def validate_not_empty(cls, values):
        if values.get("name") is None and values.get("coordinates") is None:
            raise ValueError("name or coordinates must be provided")
        return values


def _validation_error_message(exc: ValidationError) -> str:
    return exc.errors()[0]["msg"]


def _polygon_validation_error_message(exc: ValidationError) -> str:
    error = exc.errors()[0]
    if error["type"] == "value_error.extra":
        field = error["loc"][0]
        if field == "organization":
            return "organization cannot be changed"
        return f"unknown field {field}"
    location = ".".join(str(part) for part in error["loc"] if part != "__root__")
    return f"{location}: {error['msg']}" if location else error["msg"]


def _parse_model(model, data):
    if not isinstance(data, dict):
        raise ValueError("request body must be a JSON object")
    try:
        return model.parse_obj(data)
    except ValidationError as exc:
        raise ValueError(_polygon_validation_error_message(exc)) from exc


def parse_polygon_create(data) -> PolygonCreate:
    return _parse_model(PolygonCreate, data)


def parse_polygon_update(data) -> PolygonUpdate:
    return _parse_model(PolygonUpdate, data)


def parse_geo_param(values: List[str]) -> List[Polygon]:
    if len(values) != 1:
        raise ValueError("geo must be a single JSON object")
    try:
        data = json.loads(values[0])
    except json.JSONDecodeError as exc:
        raise ValueError("geo must be valid JSON") from exc
    try:
        geo_filter = GeoFilter.parse_obj(data)
    except ValidationError as exc:
        raise ValueError(_validation_error_message(exc)) from exc
    return [geo_object.as_polygon() for geo_object in geo_filter.polygons]
