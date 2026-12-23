# -*- coding: utf-8 -*-
# pylint: disable=no-member
import csv
import os
import time
from http import client as http_client
from io import StringIO

import jinja2
import pandas as pd
from flask import make_response, render_template, abort, request, Response
from flask import session
from flask_assets import Environment, assets as assets_cli
from flask_babel import Babel, gettext
from flask_compress import Compress
from flask_cors import CORS
from flask_restx import Resource, fields, reqparse, Model
from sqlalchemy import and_, not_, or_
from sqlalchemy import func
from webassets import Environment as AssetsEnvironment, Bundle as AssetsBundle
from webassets.ext.jinja2 import AssetsExtension
from werkzeug.exceptions import BadRequestKeyError
import json

from anyway import utilities, secrets
from anyway.app_and_db import api, get_cors_config, allow_credentials_for_own_sites
from anyway.clusters_calculator import retrieve_clusters
from anyway.config import ENTRIES_PER_PAGE
from anyway.constants import CONST
from anyway.marker_bounding_box_query import marker_bounding_box_query
from anyway.infographics_utils import (
    get_infographics_mock_data,
    get_infographics_data_for_location,
)


from anyway.models import (
    AccidentMarker,
    DiscussionMarker,
    HighlightPoint,
    Involved,
    InvolvedView,
    LocationSubscribers,
    RoadSegments,
    Vehicle,
    ReportProblem,
    EngineVolume,
    PopulationType,
    Region,
    District,
    NaturalArea,
    MunicipalStatus,
    YishuvShape,
    TotalWeight,
    DrivingDirections,
    AgeGroup,
    AccidentMarkerView,
    EmbeddedReports,
    City,
    Streets,
    Comment,
    TelegramForwardedMessages,
    NewsFlash,
    Sex,
    RoadLight,
    RoadType,
    AgeGroup,
)
from anyway.request_params import get_request_params_from_request_values
from anyway.views.news_flash.api import (
    single_news_flash,
    news_flash,
    update_news_flash_qualifying,
    get_downloaded_data,
    DEFAULT_LIMIT_REQ_PARAMETER,
    DEFAULT_OFFSET_REQ_PARAMETER,
    DEFAULT_NUMBER_OF_YEARS_AGO,
    search_newsflashes_by_resolution
)
from anyway.views.schools.api import (
    schools_description_api,
    schools_names_api,
    schools_yishuvs_api,
    schools_api,
    injured_around_schools_sex_graphs_data_api,
    injured_around_schools_months_graphs_data_api,
    injured_around_schools_api,
)
from anyway.views.user_system.api import *
from anyway.views.user_system.api import (
    get_current_user_safety_data_grants,
    MissingPermissionError,
)
from anyway.error_code_and_strings import (
    Errors as Es,
    ERROR_TO_HTTP_CODE_DICT,
    build_json_for_user_api_error,
)

from anyway.views.comments.api import get_comments, create_comment
from anyway.telegram_accident_notifications import send_infographics_to_telegram

from anyway.views.safety_data import involved_query_gb
from anyway.views.safety_data import involved_query
from anyway.views.safety_data import city_query
from anyway.views.safety_data import polygons as sd_polygons
from anyway.views.safety_data import sd_utils as sdu
from anyway.request_params import get_latest_accident_date

DEFAULT_MAPS_API_KEY = "AIzaSyANaM04RFXP3JjhIE-VlJVpLpJTU_SkE0c"


app.config.from_object(__name__)
app.config["SWAGGER_UI_DOC_EXPANSION"] = "list"
# Only use Secure cookies in production (HTTPS). For local development (HTTP), set to False
is_production = os.getenv("FLASK_ENV") != "development"
app.config["SESSION_COOKIE_SECURE"] = is_production
app.config["REMEMBER_COOKIE_SECURE"] = is_production
# Production: SameSite=None so our sites on other domains can use the login cookie.
# Local development (HTTP): browsers reject SameSite=None without Secure, so use Lax;
# the client on 127.0.0.1:3000 and the API on 127.0.0.1:8080 are the same site.
cookie_samesite = "none" if is_production else "Lax"
app.config["SESSION_COOKIE_SAMESITE"] = cookie_samesite
app.config["REMEMBER_COOKIE_SAMESITE"] = cookie_samesite
app.config["BABEL_DEFAULT_LOCALE"] = "he"
app.config["OAUTH_CREDENTIALS"] = {
    "facebook": {"id": secrets.get("FACEBOOK_KEY"), "secret": secrets.get("FACEBOOK_SECRET")},
    "google": {
        "id": secrets.get("GOOGLE_LOGIN_CLIENT_ID"),
        "secret": secrets.get("GOOGLE_LOGIN_CLIENT_SECRET"),
    },
}
app.config["SESSION_COOKIE_NAME"] = "anyway_session_v2"
app.config["REMEMBER_COOKIE_NAME"] = "anyway_remember_v2"
app.secret_key = secrets.get("APP_SECRET_KEY")
assets = Environment()
assets.init_app(app)
# Register the `flask assets` CLI explicitly: Flask 2.0 discovers extension commands via
# pkg_resources, which is missing in recent setuptools versions.
app.cli.add_command(assets_cli, "assets")
assets_env = AssetsEnvironment(os.path.join(utilities._PROJECT_ROOT, "static"), "/static")
assets.register(
    "css_all",
    AssetsBundle(
        "css/jquery.smartbanner.css",
        "css/bootstrap.rtl.css",
        "css/style.css",
        "css/daterangepicker.css",
        "css/accordion.css",
        "css/bootstrap-tour.min.css",
        "css/jquery-ui.min.css",
        "css/jquery.jspanel.min.css",
        "css/markers.css",
        filters="rcssmin",
        output="css/app.min.css",
    ),
)
assets.register(
    "js_all",
    AssetsBundle(
        "js/libs/jquery-1.11.3.min.js",
        "js/libs/spin.js",
        "js/libs/oms.min.js",
        "js/libs/markerclusterer.js",
        "js/markerClustererAugment.js",
        "js/libs/underscore.js",
        "js/libs/backbone.js",
        "js/libs/backbone.paginator.min.js",
        "js/libs/bootstrap.js",
        "js/libs/notify-combined.min.js",
        "js/libs/moment-with-langs.min.js",
        "js/libs/date.js",
        "js/libs/daterangepicker.js",
        "js/libs/js-itm.js",
        "js/constants.js",
        "js/marker.js",
        "js/clusterView.js",
        "js/featuredialog.js",
        "js/subscriptiondialog.js",
        "js/preferencesdialog.js",
        "js/logindialog.js",
        "js/sidebar.js",
        "js/contextmenu.js",
        "js/map_style.js",
        "js/clipboard.js",
        "js/libs/bootstrap-tour.min.js",
        "js/app.js",
        "js/localization.js",
        "js/inv_dict.js",
        "js/veh_dict.js",
        "js/retina.js",
        "js/statPanel.js",
        "js/reports.js",
        filters="rjsmin",
        output="js/app.min.js",
    ),
)
assets.register(
    "email_all",
    AssetsBundle(
        "js/libs/jquery-1.11.3.min.js",
        "js/libs/notify-combined.min.js",
        filters="rjsmin",
        output="js/app_send_email.min.js",
    ),
)

CORS(app, resources=get_cors_config(), supports_credentials=True)
app.after_request(allow_credentials_for_own_sites)

jinja_environment = jinja2.Environment(
    autoescape=True,
    loader=jinja2.FileSystemLoader(os.path.join(os.path.dirname(__file__), "../templates")),
    extensions=[AssetsExtension],
)
jinja_environment.assets_environment = assets_env

babel = Babel(app)

SESSION_HIGHLIGHTPOINT_KEY = "gps_highlightpoint_created"
DICTIONARY = "Dictionary"
DICTCOLUMN1 = "MS_TAVLA"
DICTCOLUMN2 = "KOD"
DICTCOLUMN3 = "TEUR"
cbs_dict_files = {DICTIONARY: "Dictionary.csv"}
content_encoding = "cp1255"

Compress(app)


@app.teardown_appcontext
def shutdown_session(exception=None):
    db.session.remove()


def generate_json(accidents, rsa_markers, discussions, is_thin, total_records=None):
    markers = accidents.all()
    total_accidents = len(markers)

    rsa = rsa_markers.all()
    total_rsa = len(rsa)
    markers += rsa

    if not is_thin:
        markers += discussions.all()

    if total_records is None:
        total_records = len(markers)

    entries = [marker.serialize(is_thin) for marker in markers]
    return jsonify(
        {
            "markers": entries,
            "pagination": {
                "totalRecords": total_records,
                "totalAccidents": total_accidents,
                "totalRSA": total_rsa,
            },
        }
    )


def generate_csv(results):
    output_file = StringIO()
    yield output_file.getvalue()
    output_file.truncate(0)
    output = None
    for marker in results.all():
        serialized = marker.serialize()
        if not output:
            output = csv.DictWriter(output_file, serialized.keys())
            output.writeheader()

        row = {k: v.encode("utf8") if type(v) is str else v for k, v in serialized.items()}
        output.writerow(row)
        yield output_file.getvalue()
        output_file.truncate(0)


ARG_TYPES = {
    "ne_lat": (float, 32.072427482938345),
    "ne_lng": (float, 34.79928962966915),
    "sw_lat": (float, 34.79928962966915),
    "sw_lng": (float, 34.78877537033077),
    "zoom": (int, 17),
    "show_fatal": (bool, True),
    "show_severe": (bool, True),
    "show_light": (bool, True),
    "approx": (bool, True),
    "accurate": (bool, True),
    "show_markers": (bool, True),
    "show_accidents": (bool, True),
    "show_rsa": (bool, True),
    "show_discussions": (bool, True),
    "show_urban": (int, 3),
    "show_intersection": (int, 3),
    "show_lane": (int, 3),
    "show_day": (int, 0),
    "show_holiday": (int, 0),
    "show_time": (int, 24),
    "start_time": (int, 25),
    "end_time": (int, 25),
    "weather": (int, 0),
    "road": (int, 0),
    "separation": (int, 0),
    "surface": (int, 0),
    "acctype": (int, 0),
    "controlmeasure": (int, 0),
    "district": (int, 0),
    "case_type": (int, 0),
    "fetch_markers": (bool, True),
    "fetch_vehicles": (bool, True),
    "fetch_involved": (bool, True),
    "age_groups": (str, str(CONST.ALL_AGE_GROUPS_LIST).strip("[]").replace(" ", "")),
    "page": (int, 0),
    "per_page": (int, 0),
}


def get_kwargs():
    kwargs = {
        arg: arg_type(request.values.get(arg, default_value))
        for (arg, (arg_type, default_value)) in ARG_TYPES.items()
    }

    age_groups_arr = request.values.get("age_groups[]")
    age_groups = request.values.get("age_groups")
    if age_groups_arr == "1234" or age_groups == "1234":
        kwargs["age_groups"] = "1,2,3,4"
    if age_groups_arr == "234" or age_groups == "234":
        kwargs["age_groups"] = "2,3,4"
        kwargs["light_transportation"] = True
    try:
        kwargs.update(
            {
                arg: datetime.date.fromtimestamp(int(request.values[arg]))
                for arg in ("start_date", "end_date")
            }
        )
    except (ValueError, BadRequestKeyError):
        abort(http_client.BAD_REQUEST)
    return kwargs


@babel.localeselector
def get_locale():
    lang = request.values.get("lang")
    if lang is None:
        return request.accept_languages.best_match(app.config["LANGUAGES"].keys())
    else:
        return lang


@app.route("/schools", methods=["GET"])
def schools():
    if request.method == "GET":
        return render_template("schools_redirect.html")
    else:
        return Response("Method Not Allowed", 405)


@app.route("/markers", methods=["GET"])
def markers():
    logging.debug("getting markers")
    kwargs = get_kwargs()
    logging.debug("querying markers in bounding box: %s" % kwargs)
    is_thin = kwargs["zoom"] < CONST.MINIMAL_ZOOM
    result = marker_bounding_box_query(
        is_thin, yield_per=50, involved_and_vehicles=False, **kwargs
    )
    accident_markers = result.accident_markers
    rsa_markers = result.rsa_markers

    discussion_args = ("ne_lat", "ne_lng", "sw_lat", "sw_lng", "show_discussions")
    discussions = DiscussionMarker.bounding_box_query(
        **{arg: kwargs[arg] for arg in discussion_args}
    )

    if request.values.get("format") == "csv":
        date_format = "%Y-%m-%d"
        return Response(
            generate_csv(accident_markers),
            headers={
                "Content-Type": "text/csv",
                "Content-Disposition": "attachment; "
                'filename="Anyway-accidents-from-{0}-to-{1}.csv"'.format(
                    kwargs["start_date"].strftime(date_format),
                    kwargs["end_date"].strftime(date_format),
                ),
            },
        )

    else:  # defaults to json
        return generate_json(
            accident_markers, rsa_markers, discussions, is_thin, total_records=result.total_records
        )


@app.route("/markers_by_yishuv_symbol", methods=["GET"])
def markers_by_yishuv_symbol():
    logging.debug("getting markers by yishuv symbol")
    yishuv_symbol = request.values.get("yishuv_symbol")
    markers = (
        db.session.query(AccidentMarker).filter(AccidentMarker.yishuv_symbol == yishuv_symbol).all()
    )
    entries = [marker.serialize(True) for marker in markers]
    return jsonify({"markers": entries})


@app.route("/markers_hebrew_by_yishuv_symbol", methods=["GET"])
def markers_hebrew_by_yishuv_symbol():
    logging.debug("getting hebrew markers by yishuv symbol")
    yishuv_symbol = request.values.get("yishuv_symbol")
    markers = (
        db.session.query(AccidentMarkerView)
        .filter(AccidentMarkerView.yishuv_symbol == yishuv_symbol)
        .all()
    )
    entries = [marker.serialize() for marker in markers]
    return Response(json.dumps(entries, default=str), mimetype="application/json")


@app.route("/yishuv_symbol_to_yishuv_name", methods=["GET"])
def yishuv_symbol_to_name():
    """
    output example:
    [
        {
            "yishuv_symbol": 667,
            "yishuv_name": "ברעם"
        },
        {
            "yishuv_symbol": 424,
            "yishuv_name": "גבים"
        },
        {
            "yishuv_symbol": 1080,
            "yishuv_name": "מבועים"
        }
    ]
    """
    logging.debug("getting yishuv symbol and yishuv name pairs")
    markers = (
        db.session.query(AccidentMarkerView.yishuv_name, AccidentMarkerView.yishuv_symbol)
        .filter(not_(AccidentMarkerView.yishuv_name == None))
        .group_by(AccidentMarkerView.yishuv_name, AccidentMarkerView.yishuv_symbol)
        .all()
    )
    entries = [{"yishuv_name": x.yishuv_name, "yishuv_symbol": x.yishuv_symbol} for x in markers]
    return Response(json.dumps(entries, default=str), mimetype="application/json")


@app.route("/charts-data", methods=["GET"])
def charts_data():
    logging.debug("getting charts data")
    kwargs = get_kwargs()
    accidents, vehicles, involved = marker_bounding_box_query(
        is_thin=False, yield_per=50, involved_and_vehicles=True, **kwargs
    )
    accidents_list = [acc.serialize() for acc in accidents]
    vehicles_list = [vehicles_data_refinement(veh.serialize()) for veh in vehicles]
    involved_list = [involved_data_refinement(inv.serialize()) for inv in involved]
    return Response(
        json.dumps(
            {"accidents": accidents_list, "vehicles": vehicles_list, "involved": involved_list}
        ),
        mimetype="application/json",
    )


def vehicles_data_refinement(vehicle):
    provider_code = vehicle["provider_code"]
    accident_year = vehicle["accident_year"]
    new_vehicle = get_vehicle_dict(provider_code, accident_year)

    vehicle["engine_volume"] = new_vehicle["engine_volume"]
    vehicle["total_weight"] = new_vehicle["total_weight"]
    vehicle["driving_directions"] = new_vehicle["driving_directions"]

    return vehicle


def involved_data_refinement(involved):
    provider_code = involved["provider_code"]
    accident_year = involved["accident_year"]
    new_involved = get_involved_dict(provider_code, accident_year)

    involved["age_group"] = new_involved["age_group"]
    involved["population_type"] = new_involved["population_type"]
    involved["home_region"] = new_involved["home_region"]
    involved["home_district"] = new_involved["home_district"]
    involved["home_natural_area"] = new_involved["home_natural_area"]
    involved["home_municipal_status"] = new_involved["home_municipal_status"]
    involved["home_yishuv_shape"] = new_involved["home_yishuv_shape"]

    return involved


def get_involved_dict(provider_code, accident_year):
    involved = {}
    age_group = (
        db.session.query(AgeGroup)
        .filter(and_(AgeGroup.provider_code == provider_code, AgeGroup.year == accident_year))
        .all()
    )
    involved["age_group"] = {g.id: g.age_group_hebrew for g in age_group} if age_group else None

    population_type = (
        db.session.query(PopulationType)
        .filter(
            and_(
                PopulationType.provider_code == provider_code, PopulationType.year == accident_year
            )
        )
        .all()
    )

    involved["population_type"] = (
        {g.id: g.population_type_hebrew for g in population_type} if population_type else None
    )

    home_region = (
        db.session.query(Region)
        .filter(and_(Region.provider_code == provider_code, Region.year == accident_year))
        .all()
    )

    involved["home_region"] = {g.id: g.region_hebrew for g in home_region} if home_region else None

    home_district = (
        db.session.query(District)
        .filter(and_(District.provider_code == provider_code, District.year == accident_year))
        .all()
    )

    involved["home_district"] = (
        {g.id: g.district_hebrew for g in home_district} if home_district else None
    )

    home_natural_area = (
        db.session.query(NaturalArea)
        .filter(and_(NaturalArea.provider_code == provider_code, NaturalArea.year == accident_year))
        .all()
    )

    involved["home_natural_area"] = (
        {g.id: g.natural_area_hebrew for g in home_natural_area} if home_natural_area else None
    )

    home_municipal_status = (
        db.session.query(MunicipalStatus)
        .filter(
            and_(
                MunicipalStatus.provider_code == provider_code,
                MunicipalStatus.year == accident_year,
            )
        )
        .all()
    )
    involved["home_municipal_status"] = (
        {g.id: g.municipal_status_hebrew for g in home_municipal_status}
        if home_municipal_status
        else None
    )

    home_yishuv_shape = (
        db.session.query(YishuvShape)
        .filter(and_(YishuvShape.provider_code == provider_code, YishuvShape.year == accident_year))
        .all()
    )

    involved["home_yishuv_shape"] = (
        {g.id: g.yishuv_shape_hebrew for g in home_yishuv_shape} if home_yishuv_shape else None
    )

    return involved


def get_vehicle_dict(provider_code, accident_year):
    vehicle = {}
    engine_volume = (
        db.session.query(EngineVolume)
        .filter(
            and_(EngineVolume.provider_code == provider_code, EngineVolume.year == accident_year)
        )
        .all()
    )

    vehicle["engine_volume"] = (
        {g.id: g.engine_volume_hebrew for g in engine_volume} if engine_volume else None
    )

    total_weight = (
        db.session.query(TotalWeight)
        .filter(and_(TotalWeight.provider_code == provider_code, TotalWeight.year == accident_year))
        .all()
    )
    vehicle["total_weight"] = (
        {g.id: g.total_weight_hebrew for g in total_weight} if total_weight else None
    )

    driving_directions = (
        db.session.query(DrivingDirections)
        .filter(
            and_(
                DrivingDirections.provider_code == provider_code,
                DrivingDirections.year == accident_year,
            )
        )
        .all()
    )
    vehicle["driving_directions"] = (
        {g.id: g.driving_directions_hebrew for g in driving_directions}
        if driving_directions
        else None
    )

    return vehicle


@app.route("/markers/all", methods=["GET"])
def marker_all():
    marker_id = request.args.get("marker_id", None)
    provider_code = request.args.get("provider_code", None)
    accident_year = request.args.get("accident_year", None)

    involved = db.session.query(Involved).filter(
        and_(
            Involved.accident_id == marker_id,
            Involved.provider_code == provider_code,
            Involved.accident_year == accident_year,
        )
    )

    vehicles = db.session.query(Vehicle).filter(
        and_(
            Vehicle.accident_id == marker_id,
            Vehicle.provider_code == provider_code,
            Vehicle.accident_year == accident_year,
        )
    )

    list_to_return = list()
    for inv in involved:
        obj = inv.serialize()
        new_inv = get_involved_dict(provider_code, accident_year)
        obj["age_group"] = (
            new_inv["age_group"].get(obj["age_group"]) if new_inv["age_group"] else None
        )
        obj["population_type"] = (
            new_inv["population_type"].get(obj["population_type"])
            if new_inv["population_type"]
            else None
        )
        obj["home_region"] = (
            new_inv["home_region"].get(obj["home_region"]) if new_inv["home_region"] else None
        )
        obj["home_district"] = (
            new_inv["home_district"].get(obj["home_district"]) if new_inv["home_district"] else None
        )
        obj["home_natural_area"] = (
            new_inv["home_natural_area"].get(obj["home_natural_area"])
            if new_inv["home_natural_area"]
            else None
        )
        obj["home_municipal_status"] = (
            new_inv["home_municipal_status"].get(obj["home_municipal_status"])
            if new_inv["home_municipal_status"]
            else None
        )
        obj["home_yishuv_shape"] = (
            new_inv["home_yishuv_shape"].get(obj["home_yishuv_shape"])
            if new_inv["home_yishuv_shape"]
            else None
        )

        list_to_return.append(obj)

    for veh in vehicles:
        obj = veh.serialize()
        new_veh = get_vehicle_dict(provider_code, accident_year)
        obj["engine_volume"] = (
            new_veh["engine_volume"].get(obj["engine_volume"]) if new_veh["engine_volume"] else None
        )
        obj["total_weight"] = (
            new_veh["total_weight"].get(obj["total_weight"]) if new_veh["total_weight"] else None
        )
        obj["driving_directions"] = (
            new_veh["driving_directions"].get(obj["driving_directions"])
            if new_veh["driving_directions"]
            else None
        )

        list_to_return.append(obj)
    return make_response(json.dumps(list_to_return, ensure_ascii=False))


@app.route("/discussion", methods=["GET", "POST"])
def discussion():
    if request.method == "GET":
        identifier = request.values["identifier"]
        context = {
            "identifier": identifier,
            "title": identifier,
            "url": request.base_url,
            "index_url": request.url_root,
        }
        lat, lon = request.values.get("lat"), request.values.get("lon")
        if lat is not None and lon is not None:  # create new discussion
            context.update({"new": True, "latitude": lat, "longitude": lon})
        else:  # show existing discussion
            try:
                marker = (
                    db.session.query(DiscussionMarker)
                    .filter(DiscussionMarker.identifier == identifier)
                    .first()
                )
                context["title"] = marker.title
            except AttributeError:
                return index(
                    message=gettext("Discussion not found:") + request.values["identifier"]
                )
            except KeyError:
                return index(message=gettext("Illegal Discussion"))
        return render_template("disqus.html", **context)
    else:
        marker = parse_data(DiscussionMarker, get_json_object(request))
        if marker is None:
            log_bad_request(request)
            return make_response("")
        logging.debug("Created new discussion with id=%d" % marker.id)
        return make_response(post_handler(marker))


@app.route("/clusters", methods=["GET"])
def clusters():
    # start_time = time.time()
    kwargs = get_kwargs()
    results = retrieve_clusters(**kwargs)

    # logging.debug('calculating clusters took %f seconds' % (time.time() - start_time))
    return Response(json.dumps({"clusters": results}), mimetype="application/json")


@app.route("/highlightpoints", methods=["POST"])
def highlightpoint():
    highlight = parse_data(HighlightPoint, get_json_object(request))
    if highlight is None:
        log_bad_request(request)
        return make_response("")

    # if it's a user gps type (user location), only handle a single post request per session
    if int(highlight.type) == CONST.HIGHLIGHT_TYPE_USER_GPS:
        if SESSION_HIGHLIGHTPOINT_KEY not in session:
            session[SESSION_HIGHLIGHTPOINT_KEY] = "saved"
        else:
            return make_response("")

    return make_response(post_handler(highlight))


# Post handler for a generic REST API
def post_handler(obj):
    try:
        db.session.add(obj)
        db.session.commit()
        return jsonify(obj.serialize())
    except Exception as e:
        logging.debug("could not handle a post for object:{0}, error:{1}".format(obj, e))
        return ""


# Safely parsing an object
# cls: the ORM Model class that implement a parse method
def parse_data(cls, data):
    try:
        return cls.parse(data) if data is not None else None
    except Exception as e:
        logging.debug(
            "Could not parse the requested data, for class:{0}, data:{1}. Error:{2}".format(
                cls, data, e
            )
        )
        return


def get_json_object(request):
    try:
        return request.get_json(force=True)
    except Exception as e:
        logging.debug(
            "Could not get json from a request. request:{0}. Error:{1}".format(request, e)
        )
        return


def log_bad_request(request):
    try:
        logging.debug(
            "Bad {0} Request over {1}. Values: {2} {3}".format(
                request.method, request.url, request.form, request.args
            )
        )
    except AttributeError:
        logging.debug("Bad request:{0}".format(str(request)))


def index(marker=None, message=None):
    context = {"url": request.base_url, "index_url": request.url_root, "CONST": CONST.to_dict()}
    if "marker" in request.values:
        markers = AccidentMarker.get_marker(request.values["marker"])
        if markers.count() == 1:
            marker = markers[0]
            context["coordinates"] = (marker.latitude, marker.longitude)
            context["marker"] = marker.id
        else:
            message = "תאונה לא נמצאה: " + request.values["marker"]
    elif "discussion" in request.values:
        discussions = DiscussionMarker.get_by_identifier(request.values["discussion"])
        if discussions.count() == 1:
            marker = discussions[0]
            context["coordinates"] = (marker.latitude, marker.longitude)
            context["discussion"] = marker.identifier
        else:
            message = gettext("Discussion not found:") + request.values["discussion"]
    if "start_date" in request.values:
        context["start_date"] = string2timestamp(request.values["start_date"])
    elif marker:
        context["start_date"] = year2timestamp(marker.created.year)
    if "end_date" in request.values:
        context["end_date"] = string2timestamp(request.values["end_date"])
    elif marker:
        context["end_date"] = year2timestamp(marker.created.year + 1)
    for attr in "show_inaccurate", "zoom":
        if attr in request.values:
            context[attr] = request.values[attr]
    if "map_only" in request.values:
        if request.values["map_only"] in ("1", "true"):
            context["map_only"] = 1
    if "lat" in request.values and "lon" in request.values:
        context["coordinates"] = (request.values["lat"], request.values["lon"])
    for attr in (
        "approx",
        "accurate",
        "show_markers",
        "show_accidents",
        "show_rsa",
        "show_discussions",
        "show_urban",
        "show_intersection",
        "show_lane",
        "show_day",
        "show_holiday",
        "show_time",
        "start_time",
        "end_time",
        "weather",
        "road",
        "separation",
        "surface",
        "acctype",
        "controlmeasure",
        "district",
        "case_type",
        "show_fatal",
        "show_severe",
        "show_light",
        "age_groups",
    ):
        value = request.values.get(attr)
        if value is not None:
            context[attr] = value or "-1"
    if message:
        context["message"] = message
    pref_accident_severity = []
    pref_light = PreferenceObject("prefLight", "2", "קלה")
    pref_severe = PreferenceObject("prefSevere", "1", "חמורה")
    pref_fatal = PreferenceObject("prefFatal", "0", "קטלנית")
    pref_accident_severity.extend([pref_light, pref_severe, pref_fatal])
    context["pref_accident_severity"] = pref_accident_severity
    pref_accident_report_severity = []
    pref_report_light = PreferenceObject("prefReportLight", "2", "קלה")
    pref_report_severe = PreferenceObject("prefReportSevere", "1", "חמורה")
    pref_report_fatal = PreferenceObject("prefReportFatal", "0", "קטלנית")
    pref_accident_report_severity.extend([pref_report_light, pref_report_severe, pref_report_fatal])
    context["pref_accident_report_severity"] = pref_accident_report_severity
    pref_historical_report_periods = []
    month_strings = [
        "אחד",
        "שניים",
        "שלושה",
        "ארבעה",
        "חמישה",
        "שישה",
        "שבעה",
        "שמונה",
        "תשעה",
        "עשרה",
        "אחד עשר",
        "שניים עשר",
    ]
    for x in range(0, 12):
        pref_historical_report_periods.append(
            PreferenceObject(
                "prefHistoricalReport" + str(x + 1) + "Month", str(x + 1), month_strings[x]
            )
        )
    context["pref_historical_report_periods"] = pref_historical_report_periods
    pref_radius = []
    for x in range(1, 5):
        pref_radius.append(PreferenceObject("prefRadius" + str(x * 500), x * 500, x * 500))
    context["pref_radius"] = pref_radius
    latest_created_date = AccidentMarker.get_latest_marker_created_date()

    if latest_created_date is None:
        end_date = datetime.date.today()
    else:
        end_date = latest_created_date

    context["default_end_date_format"] = request.values.get(
        "end_date", end_date.strftime("%Y-%m-%d")
    )
    context["default_start_date_format"] = request.values.get(
        "start_date", (end_date - datetime.timedelta(days=365)).strftime("%Y-%m-%d")
    )
    context["entries_per_page"] = ENTRIES_PER_PAGE
    context["iteritems"] = dict.items
    context["hide_search"] = True if request.values.get("hide_search") == "true" else False
    context["embedded_reports"] = get_embedded_reports()
    context["maps_api_key"] = DEFAULT_MAPS_API_KEY
    return render_template("index.html", **context)


api.set_render_root_function(index)


def string2timestamp(s):
    return time.mktime(datetime.datetime.strptime(s, "%Y-%m-%d").timetuple())


def year2timestamp(y):
    return time.mktime(datetime.date(y, 1, 1).timetuple())


@app.route("/location-subscription", methods=["POST", "OPTIONS"])
def updatebyemail():
    json_data = request.get_json(force=True)
    logging.debug(json_data)
    emailaddress = str(json_data["address"])
    fname = (json_data["fname"]).encode("utf8")
    lname = (json_data["lname"]).encode("utf8")
    if len(fname) > 40:
        response = Response(
            json.dumps({"respo": "First name too long"}, default=str), mimetype="application/json"
        )
        response.headers.add("Access-Control-Allow-Methods", ["POST", "OPTIONS"])
        response.headers.add("Access-Control-Allow-Origin", "*")
        response.headers.add("Access-Control-Allow-Headers", ["Content-Type", "Authorization"])
        return response
    if len(lname) > 40:
        response = Response(
            json.dumps({"respo": "Last name too long"}, default=str), mimetype="application/json"
        )
        response.headers.add("Access-Control-Allow-Methods", ["POST", "OPTIONS"])
        response.headers.add("Access-Control-Allow-Origin", "*")
        response.headers.add("Access-Control-Allow-Headers", ["Content-Type", "Authorization"])
        return response
    if len(emailaddress) > 60:
        response = Response(
            json.dumps({"respo": "Email too long"}, default=str), mimetype="application/json"
        )
        response.headers.add("Access-Control-Allow-Methods", ["POST", "OPTIONS"])
        response.headers.add("Access-Control-Allow-Origin", "*")
        response.headers.add("Access-Control-Allow-Headers", ["Content-Type", "Authorization"])
        return response

    curr_max_id = db.session.query(func.max(LocationSubscribers.id)).scalar()
    if curr_max_id is None:
        curr_max_id = 0
    user_id = curr_max_id + 1
    if "school_id" in json_data.keys():
        school_id = int(json_data["school_id"])
        user_subscription = LocationSubscribers(
            id=user_id,
            email=emailaddress,
            first_name=fname.decode("utf8"),
            last_name=lname.decode("utf8"),
            ne_lng=None,
            ne_lat=None,
            sw_lng=None,
            sw_lat=None,
            school_id=school_id,
        )
    else:
        user_subscription = LocationSubscribers(
            id=user_id,
            email=emailaddress,
            first_name=fname.decode("utf8"),
            last_name=lname.decode("utf8"),
            ne_lng=json_data["ne_lng"],
            ne_lat=json_data["ne_lat"],
            sw_lng=json_data["sw_lng"],
            sw_lat=json_data["sw_lat"],
            school_id=None,
        )
    db.session.add(user_subscription)
    db.session.commit()
    response = Response(
        json.dumps({"respo": "Subscription saved"}, default=str), mimetype="application/json"
    )
    response.headers.add("Access-Control-Allow-Methods", ["POST", "OPTIONS"])
    response.headers.add("Access-Control-Allow-Origin", "*")
    response.headers.add("Access-Control-Allow-Headers", ["Content-Type", "Authorization"])
    return response


@app.route("/report-problem", methods=["POST"])
def report_problem():
    json_data = request.get_json(force=True)
    logging.debug(json_data)
    first_name = (json_data["first_name"]).encode("utf8")
    last_name = (json_data["last_name"]).encode("utf8")
    report_problem = ReportProblem(
        latitude=json_data["latitude"],
        longitude=json_data["longitude"],
        problem_description=json_data["problem_description"],
        signs_on_the_road_not_clear=json_data["signs_on_the_road_not_clear"],
        signs_problem=json_data["signs_problem"],
        pothole=json_data["pothole"],
        no_light=json_data["no_light"],
        no_sign=json_data["no_sign"],
        crossing_missing=json_data["crossing_missing"],
        sidewalk_is_blocked=json_data["sidewalk_is_blocked"],
        street_light_issue=json_data["street_light_issue"],
        road_hazard=json_data["road_hazard"],
        first_name=first_name.decode("utf8"),
        last_name=last_name.decode("utf8"),
        phone_number=json_data["phone_number"],
        email=str(json_data["email"]),
        send_to_municipality=json_data["send_to_municipality"],
        personal_id=json_data["personal_id"],
        image_data=json_data["image_data"],
    )
    db.session.add(report_problem)
    db.session.commit()
    response = Response(
        json.dumps({"respo": "Subscription saved"}, default=str), mimetype="application/json"
    )
    response.headers.add("Access-Control-Allow-Methods", ["POST", "OPTIONS"])
    response.headers.add("Access-Control-Allow-Origin", "*")
    response.headers.add("Access-Control-Allow-Headers", ["Content-Type", "Authorization"])
    return response


class PreferenceObject:
    def __init__(self, id, value, string):
        self.id = id
        self.value = value
        self.string = string


class HistoricalReportPeriods:
    def __init__(self, period_id, period_value, severity_string):
        self.period_id = period_id
        self.period_value = period_value
        self.severity_string = severity_string


@app.route("/markers/polygon/", methods=["GET"])
def acc_in_area_query():
    # polygon will be received in the following format: 'POLYGON(({lon} {lat},{lon} {lat},........,{lonN},
    # {latN}))' please note that start point and end point must be equal: i.e. lon=lonN, lat=latN
    # Request format: http://{server url}/markers/polygon?polygon=POLYGON(({lon} {lat},{lon} {lat},........,{lonN},
    # {latN}))"

    # Disable all the no-member violations in this function
    # pylint: disable=no-member
    pol_str = request.values.get("polygon")
    if pol_str is None:
        msg = (
            "polygon parameter is mandatory and must be sent as part of the request - http://{host:port}/markers/polygon?polygon=POLYGON(({lon} {"
            "lat},{lon} {lat},........,{lonN},{latN}))"
        )
        raise abort(Response(msg))  # pylint: disable=all

    query_obj = (
        db.session.query(AccidentMarker)
        .filter(AccidentMarker.geom.intersects(pol_str))
        .filter(
            or_(
                (AccidentMarker.provider_code == BE_CONST.CBS_ACCIDENT_TYPE_1_CODE),
                (AccidentMarker.provider_code == BE_CONST.CBS_ACCIDENT_TYPE_3_CODE),
            )
        )
    )

    df = pd.read_sql_query(query_obj.with_labels().statement, query_obj.session.bind)
    markers_in_area_list = df.to_dict(orient="records")
    response = Response(json.dumps(markers_in_area_list, default=str), mimetype="application/json")
    return response


app.add_url_rule("/api/schools", endpoint=None, view_func=schools_api, methods=["GET"])
app.add_url_rule(
    "/api/schools-description", endpoint=None, view_func=schools_description_api, methods=["GET"]
)
app.add_url_rule(
    "/api/schools-yishuvs", endpoint=None, view_func=schools_yishuvs_api, methods=["GET"]
)
app.add_url_rule("/api/schools-names", endpoint=None, view_func=schools_names_api, methods=["GET"])
app.add_url_rule(
    "/api/injured-around-schools-sex-graphs-data",
    endpoint=None,
    view_func=injured_around_schools_sex_graphs_data_api,
    methods=["GET"],
)
app.add_url_rule(
    "/api/injured-around-schools-months-graphs-data",
    endpoint=None,
    view_func=injured_around_schools_months_graphs_data_api,
    methods=["GET"],
)
app.add_url_rule(
    "/api/injured-around-schools",
    endpoint=None,
    view_func=injured_around_schools_api,
    methods=["GET"],
)
app.add_url_rule("/api/news-flash", endpoint=None, view_func=news_flash, methods=["GET", "PATCH", "OPTIONS"])
app.add_url_rule("/api/comments", endpoint=None, view_func=get_comments, methods=["GET"])
app.add_url_rule("/api/comments", endpoint=None, view_func=create_comment, methods=["POST"])

nf_parser = reqparse.RequestParser()
nf_parser.add_argument("id", type=int, help="News flash id")
nf_parser.add_argument("source", type=str, help="news flash source")
nf_parser.add_argument(
    "start_date",
    type=int,
    help="limit news flashes to a time period starting at the given timestamp",
)
nf_parser.add_argument(
    "end_date", type=int, help="limit news flashes to a time period ending at the given timestamp"
)
nf_parser.add_argument("interurban_only", type=str, help="limit news flashes to inter-urban")
nf_parser.add_argument("road_number", type=int, help="limit news flashes to given road")
nf_parser.add_argument(
    "road_segment_only",
    type=bool,
    help="limit news flashes to items where a road_segment is specified",
)
nf_parser.add_argument(
    "offset",
    type=int,
    default=DEFAULT_OFFSET_REQ_PARAMETER,
    help="skip items from start to given offset",
)
nf_parser.add_argument(
    "limit",
    type=int,
    default=DEFAULT_LIMIT_REQ_PARAMETER,
    help="limit number of retrieved items to given limit",
)

newsflash_fields = tuple(column.name for column in NewsFlash.__table__.columns)
nfbr_parser = reqparse.RequestParser()
nfbr_parser.add_argument("resolutions", type=str, action="append", required=True,
                         help="List of resolutions to filter by")
nfbr_parser.add_argument("include", type=str, required=True, choices=["True", "False"],
                         help="Flag to include or exclude the specified resolutions (True\False)")
nfbr_parser.add_argument("limit", type=int, help="Maximum number of records to return")
nfbr_parser.add_argument("fields", type=str, choices=(*newsflash_fields, ""), action="append",
                          help=f"List of fields to include in the response (Empty array to fetch all).\n"
                               f"Available values: {', '.join(newsflash_fields)}")


def datetime_to_str(val: datetime.datetime) -> str:
    return val.strftime("%Y-%m-%d %H:%M:%S") if isinstance(val, datetime.datetime) else "None"


news_flash_fields_model = api.model(
    "news_flash",
    {
        "id": fields.Integer(),
        "accident": fields.Boolean(description="This news-flash reports an accident"),
        "author": fields.String(),
        "date": fields.String(description='format: "%Y-%m-%d %H:%M:%S"'),
        "description": fields.String(),
        "lat": fields.Float(),
        "link": fields.String(),
        "lon": fields.Float(),
        "road1": fields.Float(),
        "road2": fields.Float(),
        "resolution": fields.String(description="Type of location of this news-flash"),
        "title": fields.String(),
        "source": fields.String(),
        "organization": fields.String(),
        "location": fields.String(),
        "tweet_id": fields.Integer(),
        "region_hebrew": fields.String(),
        "district_hebrew": fields.String(),
        "yishuv_name": fields.String(),
        "street1_hebrew": fields.String(),
        "street2_hebrew": fields.String(),
        "non_urban_intersection_hebrew": fields.String(),
        "road_segment_name": fields.String(),
        "road_segment_id": fields.Integer(),
        "newsflash_location_qualification": fields.Integer(),
        "location_qualifying_user": fields.Integer(),
        "curr_cbs_location_text": fields.String(),
        "critical": fields.Boolean(),
    },
)


@api.route("/api/news-flash/<int:news_flash_id>", methods=["GET", "PATCH", "OPTIONS"])
class ManageSingleNewsFlash(Resource):
    @api.doc("get single news flash")
    @api.response(404, "News flash not found")
    @api.response(200, "Retrieve single news-flash item", news_flash_fields_model)
    def get(self, news_flash_id):
        return single_news_flash(news_flash_id)
    @api.doc("update single news flash")
    @api.response(400, "News flash new location is bad")
    @api.response(404, "News flash not found")
    @api.response(200, "Retrieve single news-flash item", news_flash_fields_model)
    def patch(self, news_flash_id):
        return update_news_flash_qualifying(news_flash_id)
    def options(self, news_flash_id):
        return single_news_flash(news_flash_id)


"""
    Returns infographics-data API
"""
parser = reqparse.RequestParser()
parser.add_argument("news_flash_id", type=int, help="News flash id")
parser.add_argument(
    "years_ago",
    type=int,
    default=DEFAULT_NUMBER_OF_YEARS_AGO,
    help=f"Number of years back to consider accidents. Default is {DEFAULT_NUMBER_OF_YEARS_AGO} years",
)
parser.add_argument("lang", type=str, default="he", help="Language")


@api.route("/api/infographics-data", methods=["GET"])
class InfographicsData(Resource):
    @api.doc("get infographics data")
    @api.expect(parser)
    def get(self):
        return infographics_data_by_location()


"""
    Returns GPS to CBS location
"""
gps_parser = reqparse.RequestParser()
gps_parser.add_argument("longitude", type=float, help="longitude")
gps_parser.add_argument("latitude", type=float, help="latitude")


@api.route("/api/gps-to-location", methods=["GET"])
class GPSToLocation(Resource):
    @api.doc("from gps to location")
    @api.expect(gps_parser)
    def get(self):
        return gps_to_cbs_location()


def gps_to_cbs_location():
    longitude = request.values.get("longitude")
    latitude = request.values.get("latitude")
    if not longitude or not latitude:
        log_bad_request(request)
        return abort(http_client.BAD_REQUEST)
    from anyway.parsers.news_flash_db_adapter import init_db
    from anyway.parsers.location_extraction import (
        get_db_matching_location_interurban,
        get_road_segment_by_name,
    )

    location = get_db_matching_location_interurban(float(latitude), float(longitude))
    if not location:
        logging.info("location not exist")
    location["resolution"] = "interurban_road_segment"
    location["road_segment_id"] = get_road_segment_by_name(
        road_segment_name=location["road_segment_name"]
    ).segment_id
    json_data = json.dumps(location, default=str)
    return Response(json_data, mimetype="application/json")


"""
    Returns infographics-data-by-location API
"""
idbl_parser = reqparse.RequestParser()
idbl_parser.add_argument("road_segment_id", type=int, help="Road Segment id")
idbl_parser.add_argument(
    "years_ago",
    type=int,
    default=DEFAULT_NUMBER_OF_YEARS_AGO,
    help=f"Number of years back to consider accidents. Default is {DEFAULT_NUMBER_OF_YEARS_AGO} years",
)
idbl_parser.add_argument("lang", type=str, default="he", help="Language")


@api.route("/api/infographics-data-by-location", methods=["GET"])
class InfographicsDataByLocation(Resource):
    @api.doc("get infographics data")
    @api.expect(idbl_parser)
    def get(self):
        return infographics_data_by_location()


def infographics_data_by_location():
    mock_data = request.values.get("mock", "false")
    personalized_data = request.values.get("personalized", "false")
    if mock_data == "true":
        output = get_infographics_mock_data()
    elif mock_data == "false":
        request_params = get_request_params_from_request_values(request.values)
        if request_params is None:
            log_bad_request(request)
            return abort(http_client.NOT_FOUND)
        output = get_infographics_data_for_location(request_params)
    else:
        log_bad_request(request)
        return abort(http_client.BAD_REQUEST)

    if personalized_data == "true":
        output = widgets_personalisation_for_user(output)
    json_data = json.dumps(output, default=str)
    return Response(json_data, mimetype="application/json")


def widgets_personalisation_for_user(raw_info: typing.Dict) -> typing.Dict:
    if current_user.is_anonymous:
        return raw_info

    roles_names = [role.name for role in current_user.roles]

    if BE_CONST.Roles2Names.Or_yarok.value in roles_names:
        widgets_list = raw_info.get("widgets")
        if not widgets_list:
            return raw_info

        new_list = []
        for wig in widgets_list:
            wig_name = wig.get("name")
            if wig_name is None:
                new_list.append(wig)
                continue

            if wig_name in BE_CONST.OR_YAROK_WIDGETS:
                new_list.append(wig)
        raw_info["widgets"] = new_list
    return raw_info


def get_embedded_reports():
    logging.debug("getting embedded reports")
    embedded_reports = db.session.query(EmbeddedReports).all()
    embedded_reports_list = [
        {
            "id": x.id,
            "report_name_english": x.report_name_english,
            "report_name_hebrew": x.report_name_hebrew,
            "url": x.url,
        }
        for x in embedded_reports
    ]
    return embedded_reports_list


@app.route("/api/embedded-reports", methods=["GET"])
def embedded_reports_api():
    embedded_reports_list = get_embedded_reports()
    response = Response(json.dumps(embedded_reports_list, default=str), mimetype="application/json")
    response.headers.add("Access-Control-Allow-Origin", "*")
    return response


@app.route("/api/telegram/webhook", methods=["POST"])
def telegram_webhook():
    from anyway.telegram_accident_notifications import handle_webhook

    try:
        update = request.json  # Telegram sends updates in JSON format
        logging.debug(f"Received Telegram update: {update}")
        handle_webhook(update)
        return jsonify(success=True)
    except Exception as e:
        logging.exception("Failed to process Telegram webhook: %s", e)
        return jsonify(success=True) #marked as success to prevent re-sends

# User system API
app.add_url_rule("/user/add_role", view_func=an_add_role, methods=["POST"])
app.add_url_rule(
    "/user/change_user_active_mode", view_func=an_change_user_active_mode, methods=["POST"]
)
app.add_url_rule("/user/update", view_func=an_user_update, methods=["POST"])
app.add_url_rule("/user/update_user", view_func=an_admin_update_user, methods=["POST"])
app.add_url_rule("/user/add_to_role", view_func=an_add_to_role, methods=["POST"])
app.add_url_rule("/user/remove_from_role", view_func=an_remove_from_role, methods=["POST"])
app.add_url_rule("/user/info", view_func=an_get_user_info, methods=["GET"])
app.add_url_rule("/user/is_user_logged_in", view_func=an_is_user_logged_in, methods=["GET"])
app.add_url_rule("/user/get_all_users_info", view_func=an_get_all_users_info, methods=["GET"])
app.add_url_rule(
    "/user/get_user_info_by_email", view_func=an_get_user_info_by_email, methods=["GET"]
)
app.add_url_rule("/user/get_roles_list", view_func=an_get_roles_list, methods=["GET"])
app.add_url_rule("/callback/<provider>", view_func=an_oauth_callback, methods=["GET"])
app.add_url_rule("/authorize/<provider>", view_func=an_oauth_authorize, methods=["GET"])

# Safety Data user system API
app.add_url_rule("/sd-user/add", view_func=sd_add_user, methods=["POST"])
app.add_url_rule("/sd-user/remove", view_func=sd_remove_user, methods=["POST"])
app.add_url_rule("/sd-user/add_role", view_func=sd_add_role, methods=["POST"])
app.add_url_rule(
    "/sd-user/change_user_active_mode", view_func=sd_change_user_active_mode, methods=["POST"]
)
app.add_url_rule("/sd-user/update", view_func=sd_user_update, methods=["POST"])
app.add_url_rule("/sd-user/update_user", view_func=sd_admin_update_user, methods=["POST"])
app.add_url_rule("/sd-user/add_to_role", view_func=sd_add_to_role, methods=["POST"])
app.add_url_rule("/sd-user/remove_from_role", view_func=sd_remove_from_role, methods=["POST"])
app.add_url_rule("/sd-user/info", view_func=sd_get_user_info, methods=["GET"])
app.add_url_rule("/sd-user/is_user_logged_in", view_func=sd_is_user_logged_in, methods=["GET"])
app.add_url_rule("/sd-user/get_all_users_info", view_func=sd_get_all_users_info, methods=["GET"])
app.add_url_rule(
    "/sd-user/get_user_info_by_email", view_func=sd_get_user_info_by_email, methods=["GET"]
)
app.add_url_rule("/sd-user/get_roles_list", view_func=sd_get_roles_list, methods=["GET"])
app.add_url_rule("/sd-user/add_grant", view_func=sd_add_grant, methods=["POST"])
app.add_url_rule("/sd-user/add_to_grant", view_func=sd_add_to_grant, methods=["POST"])
app.add_url_rule("/sd-user/remove_from_grant", view_func=sd_remove_from_grant, methods=["POST"])
app.add_url_rule("/sd-user/delete_grant", view_func=sd_delete_grant, methods=["POST"])
app.add_url_rule("/sd-user/set_grants", view_func=sd_set_user_grants, methods=["POST"])
app.add_url_rule("/sd-user/get_grants_list", view_func=sd_get_grants_list, methods=["GET"])
app.add_url_rule("/sd-user/test_grant_and_admin", view_func=sd_test_grant_and_admin_endpoint, methods=["GET"])
app.add_url_rule("/sd-callback/<provider>", view_func=sd_oauth_callback, methods=["GET"])
app.add_url_rule("/sd-authorize/<provider>", view_func=sd_oauth_authorize, methods=["GET"])

# A hack for Jinja template that is looking for /logout
app.add_url_rule("/logout", view_func=logout, methods=["GET"])


@api.route("/logout")
class UserLogout(Resource):
    @api.doc("Logout the user")
    @api.response(200, "")
    def get(self):
        return logout()


@api.route("/user/get_organization_list")
class GetOrganizationList(Resource):
    @api.doc("Get a list of organizations from the DB")
    @api.response(200, "", fields.List(fields.String(example="Anyway")))
    @api.response(401, "Unauthorized")
    def get(self):
        return an_get_organization_list()


@api.route("/sd-user/get_organization_list")
class SDGetOrganizationList(Resource):
    @api.doc("Get a list of organizations from the DB")
    @api.response(200, "", fields.List(fields.String(example="Anyway")))
    @api.response(401, "Unauthorized")
    def get(self):
        return sd_get_organization_list()


add_org_parser = api.parser()
add_org_parser.add_argument("name", type=str, required=True)


@api.route("/user/add_organization")
@api.expect(add_org_parser)
class AddOrganization(Resource):
    @api.doc("Add an organization to the DB")
    @api.response(200, "")
    @api.response(400, "Name is missing from the request")
    @api.response(401, "Unauthorized")
    def post(self):
        args = add_org_parser.parse_args()
        org_name = args["name"]
        return an_add_organization(org_name)


@api.route("/sd-user/add_organization")
@api.expect(add_org_parser)
class SDAddOrganization(Resource):
    @api.doc("Add an organization to the DB")
    @api.response(200, "")
    @api.response(400, "Name is missing from the request")
    @api.response(401, "Unauthorized")
    def post(self):
        args = add_org_parser.parse_args()
        org_name = args["name"]
        return sd_add_organization(org_name)


update_user_org_parser = api.parser()
update_user_org_parser.add_argument("email", type=str, required=True)
update_user_org_parser.add_argument(
    "org",
    type=str,
    required=False,
    help="If 'org' argument is missing then the user will not be a member of any organization.",
)


@api.route("/user/update_user_org")
@api.expect(update_user_org_parser)
class UpdateUserOrg(Resource):
    @api.doc(
        "Add user as a member in organization, if 'org' argument is missing then the user will not be a "
        "member of any organization"
    )
    @api.response(200, "")
    @api.response(400, "Organization or User is not in the DB")
    def post(self):
        args = update_user_org_parser.parse_args()
        user_email = args["email"]
        org_name = args["org"]
        return an_update_user_org(user_email, org_name)


@api.route("/sd-user/update_user_org")
@api.expect(update_user_org_parser)
class SDUpdateUserOrg(Resource):
    @api.doc(
        "Add user as a member in organization, if 'org' argument is missing then the user will not be a "
        "member of any organization"
    )
    @api.response(200, "")
    @api.response(400, "Organization or User is not in the DB")
    def post(self):
        args = update_user_org_parser.parse_args()
        user_email = args["email"]
        org_name = args["org"]
        return sd_update_user_org(user_email, org_name)


delete_user_parser = api.parser()
delete_user_parser.add_argument("email", type=str, required=True)


@api.route("/user/delete_user")
@api.expect(delete_user_parser)
class DeleteUser(Resource):
    @api.doc("Delete a user and all of its connections (roles, Orgs . . .)")
    @api.response(200, "")
    @api.response(400, "User is not in the DB")
    def post(self):
        args = delete_user_parser.parse_args()
        user_email = args["email"]
        return an_delete_user(email=user_email)


@api.route("/sd-user/delete_user")
@api.expect(delete_user_parser)
class SDDeleteUser(Resource):
    @api.doc("Delete a user and all of its connections (roles, Orgs . . .)")
    @api.response(200, "")
    @api.response(400, "User is not in the DB")
    def post(self):
        args = delete_user_parser.parse_args()
        user_email = args["email"]
        return sd_delete_user(email=user_email)


get_streets_parser = api.parser()
get_streets_parser.add_argument(
    "yishuv_symbol", type=int, required=True, help="Symbol of yishuv to get streets of."
)

get_streets_by_yishuv_name_parser = api.parser()
get_streets_by_yishuv_name_parser.add_argument(
    "yishuv_name", type=str, required=True, help="Name of yishuv to get streets of."
)


get_segments_by_segments_parsers = api.parser()
get_segments_by_segments_parsers.add_argument(
    "road_segment_id", type=int, required=True, help="road segment id"
)


@api.route("/api/streets")
@api.expect(get_streets_parser)
class GetAllStreetsOfYishuv(Resource):
    @api.doc("Get all streets of yishuv")
    def get(self):
        args = get_streets_parser.parse_args()
        yishuv_symbol = args["yishuv_symbol"]
        return Streets.get_streets_by_yishuv(yishuv_symbol)


@api.route("/api/streets-by-yishuv")
@api.expect(get_streets_by_yishuv_name_parser)
class GetAllStreetsOfYishuvByYishuvName(Resource):
    @api.doc("Get all streets of yishuv by yishuv name")
    def get(self):
        args = get_streets_by_yishuv_name_parser.parse_args()
        yishuv_name = args["yishuv_name"]
        return Streets.get_streets_by_yishuv_name(yishuv_name)


@api.route("/api/segments-by-segment")
@api.expect(get_segments_by_segments_parsers)
class GetAllSegementsBySegment(Resource):
    @api.doc("Get all segments in road of current segment")
    def get(self):
        args = get_segments_by_segments_parsers.parse_args()
        road_segment_id = args["road_segment_id"]
        return RoadSegments.get_segments_by_segment(road_segment_id)


@api.route("/api/city", methods=["GET"])
class Cities(Resource):
    """Deprateced. Use /city instead"""
    @api.doc("get get all cities")
    def get(self):
        return City.get_all_cities()


download_data_parser = reqparse.RequestParser()
download_data_parser.add_argument(
    "format", type=str, default="csv", help="Format for downloaded data (.csv/.xlsx)"
)
download_data_parser.add_argument(
    "years_ago",
    type=int,
    default=DEFAULT_NUMBER_OF_YEARS_AGO,
    help=f"Number of years back to consider accidents. Default is {DEFAULT_NUMBER_OF_YEARS_AGO} years",
)
"""
    Download accidents data with regards to news flash/location
"""


@api.route("/api/download-data", methods=["GET"])
class DownloadData(Resource):
    @api.doc("download data")
    @api.expect(parser)
    def get(self):
        args = download_data_parser.parse_args()
        return get_downloaded_data(
            args.get("format", "csv"), args.get("years_ago", DEFAULT_NUMBER_OF_YEARS_AGO)
        )


def test_roles():
    return test_roles_func()


@roles_accepted(
    BE_CONST.Roles2Names.Authenticated.value,
    BE_CONST.Roles2Names.Location_verification.value,
    need_all_permission=True,
)
def test_roles_func():
    return jsonify({"message": "Roles test successful!"}), 200


app.add_url_rule("/api/test_roles", endpoint=None, view_func=test_roles, methods=["GET"])


def missing_grant_error_response(grant_name: str) -> Response:
    body = build_json_for_user_api_error(Es.BR_MISSING_PERMISSION, None)
    body["grant"] = grant_name
    return Response(
        response=json.dumps(body),
        status=ERROR_TO_HTTP_CODE_DICT[Es.BR_MISSING_PERMISSION],
        mimetype="application/json",
    )


@app.route("/involved", methods=["GET", "POST"])
def safety_involved():
    chunk_size = 4096
    iq = involved_query.InvolvedQuery()
    try:
        res = iq.get_data(get_current_user_safety_data_grants())
        j = json.dumps(res, default=str)
        def generate():
            chunked = [j[i : i + chunk_size] for i in range(0, len(j), chunk_size)]
            for c in chunked:
                yield c

        return Response(generate(), mimetype='application/json')
    except MissingPermissionError as e:
        return missing_grant_error_response(e.grant_name)
    except ValueError as e:
        logging.exception(e)
        return Response(e.args[0], http_client.BAD_REQUEST)
    except Exception as e:
        logging.exception(e)
        return Response(e.args[0], http_client.INTERNAL_SERVER_ERROR)


@app.route("/involved/groupby", methods=["GET", "POST"])
def safety_involved_groupby():
    iq = involved_query_gb.InvolvedQuery_GB()
    try:
        res = iq.get_data(get_current_user_safety_data_grants())
        return Response(json.dumps(res, default=str), mimetype="application/json")
    except MissingPermissionError as e:
        return missing_grant_error_response(e.grant_name)
    except ValueError as e:
        logging.exception(e)
        return Response(e.args[0], http_client.BAD_REQUEST)
    except Exception as e:
        logging.exception(e)
        return Response(e.args[0], http_client.INTERNAL_SERVER_ERROR)


polygon_coordinates_field = fields.List(
    fields.List(fields.Float),
    description="Closed ring of [lon, lat] points, at least 4, first point equals last point",
    example=[[34.78, 32.07], [34.79, 32.07], [34.79, 32.08], [34.78, 32.07]],
)
polygon_create_model = api.model(
    "PolygonCreate",
    {
        "name": fields.String(required=True, example="Tel Aviv center"),
        "organization": fields.String(required=True, example="Anyway"),
        "coordinates": polygon_coordinates_field,
    },
)
polygon_update_model = api.model(
    "PolygonUpdate",
    {
        "name": fields.String(example="Tel Aviv center"),
        "coordinates": polygon_coordinates_field,
    },
)
polygon_model = api.model(
    "Polygon",
    {
        "id": fields.Integer(example=1),
        "name": fields.String(example="Tel Aviv center"),
        "organization": fields.String(example="Anyway"),
        "coordinates": polygon_coordinates_field,
    },
)
polygon_list_model = api.model(
    "PolygonList", {"polygons": fields.List(fields.Nested(polygon_model))}
)


@api.route("/sd-polygon")
class SDPolygonList(Resource):
    @api.doc("List the saved polygons of the user's organizations")
    @api.response(200, "", polygon_list_model)
    @api.response(401, "Unauthorized")
    @api.response(403, "User does not belong to an organization")
    def get(self):
        return sd_polygons.list_polygons()

    @api.doc("Save a new polygon for one of the user's organizations")
    @api.expect(polygon_create_model)
    @api.response(200, "", polygon_model)
    @api.response(400, "Invalid polygon")
    @api.response(401, "Unauthorized")
    @api.response(403, "User does not belong to the organization")
    @api.response(409, "Polygon name already exists in the organization")
    def post(self):
        return sd_polygons.create_polygon()


@api.route("/sd-polygon/<int:polygon_id>")
class SDPolygonItem(Resource):
    @api.doc("Get a saved polygon")
    @api.response(200, "", polygon_model)
    @api.response(401, "Unauthorized")
    @api.response(403, "User does not belong to an organization")
    @api.response(404, "Polygon not found")
    def get(self, polygon_id):
        return sd_polygons.get_polygon(polygon_id)

    @api.doc("Change the name or coordinates of a saved polygon")
    @api.expect(polygon_update_model)
    @api.response(200, "", polygon_model)
    @api.response(400, "Invalid polygon, or the request tries to change the organization")
    @api.response(401, "Unauthorized")
    @api.response(403, "User does not belong to an organization")
    @api.response(404, "Polygon not found")
    @api.response(409, "Polygon name already exists in the organization")
    def put(self, polygon_id):
        return sd_polygons.update_polygon(polygon_id)

    @api.doc("Delete a saved polygon")
    @api.response(200, "")
    @api.response(401, "Unauthorized")
    @api.response(403, "User does not belong to an organization")
    @api.response(404, "Polygon not found")
    def delete(self, polygon_id):
        return sd_polygons.delete_polygon(polygon_id)


@app.route("/city", methods=["GET"])
def safety_city():
    cq = city_query.CityQuery()
    try:
        res = cq.get_data()
        return Response(json.dumps(res, default=str), mimetype="application/json")
    except ValueError as e:
        logging.exception(e)
        status = (
            e.args[1]
            if (len(e.args) > 1 and isinstance(e.args[1], int))
            else http_client.BAD_REQUEST
        )
        return Response(e.args[0], status)
    except Exception as e:
        logging.exception(e)
        return Response(e.args[0], http_client.INTERNAL_SERVER_ERROR)

@app.route("/api/latest-cbs-update-date", methods=["GET"])
def latest_cbs_update_date():
    last_accident_date = get_latest_accident_date(table_obj=AccidentMarkerView, filters=None)
    seconds_since_epoch = int(last_accident_date.timestamp())
    return jsonify({"last_update": seconds_since_epoch})
