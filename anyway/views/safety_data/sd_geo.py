import json
from typing import List

from sqlalchemy import func, or_

from anyway.models import SDAccident
from anyway.views.safety_data.geo_parser import Polygon, parse_geo_param

SRID = 4326


def polygon_wkt(coordinates: Polygon) -> str:
    # Enforce exact closure: validation only guarantees the first and last points
    # match within COORDINATE_EPS, but ST_GeomFromText rejects non-closed rings.
    ring = list(coordinates)
    ring[-1] = ring[0]
    points = ", ".join(f"{lon} {lat}" for lon, lat in ring)
    return f"POLYGON(({points}))"


def polygon_geometry(coordinates: Polygon):
    """SQL expression that builds a PostGIS polygon from [lon, lat] coordinates."""
    return func.ST_GeomFromText(polygon_wkt(coordinates), SRID)


def coordinates_from_geojson(geojson: str) -> List[List[float]]:
    """Return the exterior ring of a GeoJSON polygon as a list of [lon, lat] points."""
    return [list(point) for point in json.loads(geojson)["coordinates"][0]]


def add_geo_filter(query, values: List[str]):
    polygons = parse_geo_param(values)
    query = query.filter(SDAccident.geom.isnot(None))
    covers_exprs = [
        func.ST_Covers(polygon_geometry(coordinates), SDAccident.geom) for coordinates in polygons
    ]
    return query.filter(or_(*covers_exprs))
