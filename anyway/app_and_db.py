from anyway import utilities
from flask_sqlalchemy import SQLAlchemy
import flask_restx
from http import HTTPStatus
from flask import request, Response

from anyway.backend_constants import BE_CONST
from anyway.config import SERVER_ENV


class FlexRootApi(flask_restx.Api):
    def __init__(self, inner_app, **kwargs):
        self.render_root_method = None
        super().__init__(inner_app, **kwargs)

    def render_root(self):
        if self.render_root_method is not None:
            return self.render_root_method()
        else:
            self.abort(HTTPStatus.NOT_FOUND)

    def set_render_root_function(self, func):
        self.render_root_method = func


app = utilities.init_flask()
db = SQLAlchemy(app)
api = FlexRootApi(app, doc="/swagger")


def get_cors_site_list() -> list:
    """Our own sites, plus localhost when SERVER_ENV=dev."""
    if SERVER_ENV == "dev":
        return BE_CONST.ANYWAY_CORS_SITE_LIST_DEV
    return BE_CONST.ANYWAY_CORS_SITE_LIST_PROD


# paths that anyone may read anonymously, but only our own sites with credentials
CREDENTIALS_FOR_OWN_SITES_PATHS = ("/involved",)


def allow_credentials_for_own_sites(response: Response) -> Response:
    """after_request hook: allow credentials (the login cookie) on
    CREDENTIALS_FOR_OWN_SITES_PATHS only for requests from our own sites.
    flask-cors adds Access-Control-Allow-Origin for every origin on these paths;
    without Access-Control-Allow-Credentials the browser won't send the cookie
    from other sites."""
    if not request.path.startswith(CREDENTIALS_FOR_OWN_SITES_PATHS):
        return response
    # the CORS headers depend on the Origin (also when there is none), so caches must too
    response.vary.add("Origin")
    origin = request.headers.get("Origin")
    if origin and origin in get_cors_site_list():
        response.headers["Access-Control-Allow-Credentials"] = "true"
    return response


def get_cors_config() -> dict:
    cors_site_list = get_cors_site_list()

    return {
        r"/location-subscription": {"origins": "*"},
        r"/report-problem": {"origins": "*"},
        r"/api/infographics-data": {"origins": "*"},
        r"/api/infographics-data-by-location": {"origins": "*"},
        r"/api/gps-to-location": {"origins": "*"},
        r"/api/news-flash/*": {"origins": "*", "methods": ["GET", "PATCH", "OPTIONS"], "supports_credentials": True},
        r"/api/news-flash-v2": {"origins": "*"},
        r"/api/embedded-reports": {"origins": "*"},
        r"/api/streets": {"origins": "*"},
        r"/api/streets-by-yishuv": {"origins": "*"},
        r"/api/segments-by-segment": {"origins": "*"},
        r"/api/city": {"origins": "*"},
        r"/city": {"origins": "*"},
        # safety-data: any site may read anonymously, but user grants (e.g. polygon
        # filtering) come from the login cookie, so credentials are allowed only for our
        # own sites - see allow_credentials_for_own_sites
        r"/involved/*": {"origins": "*", "supports_credentials": False},
        r"/api/comments": {"origins": "*"},
        r"/api/latest-cbs-update-date": {"origins": "*"},
        r"/authorize/*": {"origins": cors_site_list, "supports_credentials": True},
        r"/callback/*": {"origins": cors_site_list, "supports_credentials": True},
        r"/user/*": {"origins": cors_site_list, "supports_credentials": True},
        r"/sd-user/*": {"origins": cors_site_list, "supports_credentials": True},
        r"/sd-polygon*": {"origins": cors_site_list, "supports_credentials": True},
        r"/logout": {"origins": cors_site_list, "supports_credentials": True},
    }
