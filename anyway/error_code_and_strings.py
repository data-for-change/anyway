from http import HTTPStatus


class Errors:
    BR_BAD_PHONE = 1
    BR_BAD_EMAIL = 2
    BR_NO_EMAIL = 3
    BR_FIRST_NAME_OR_LAST_NAME_MISSING = 4
    BR_BAD_JSON = 5
    BR_USER_NOT_LOGGED_IN = 6
    BR_USER_ALREADY_LOGGED_IN = 7
    BR_NO_USER_ID = 8
    BR_ONLY_SUPPORT_GOOGLE = 9
    BR_UNKNOWN_FIELD = 10
    BR_NAME_MISSING = 11
    BR_NOT_EXIST = 12
    BR_USER_NOT_FOUND = 13
    BR_USER_ALREADY_IN = 14
    BR_MISSING_PERMISSION = 15
    BR_USER_NOT_IN = 16
    BR_USER_NOT_ACTIVE = 17
    BR_BAD_NAME = 18
    BR_EXIST = 19
    BR_BAD_DESCRIPTION = 20
    BR_DESCRIPTION_MISSING = 21
    BR_NO_MODE = 22
    BR_BAD_MODE = 23
    BR_FIELD_MISSING = 24
    BR_BAD_AUTH = 25
    BR_ORG_NOT_FOUND = 26
    BR_USER_NOT_IN_ORG = 27
    BR_USER_ALREADY_IN_ORG = 28
    BR_BAD_FIELD = 29
    BR_NO_ORGANIZATION = 30
    BR_NOT_ORG_MEMBER = 31
    BR_POLYGON_NOT_FOUND = 32
    BR_POLYGON_EXISTS = 33
    BR_BAD_POLYGON = 34


ERROR_TO_STRING_DICT = {
    Errors.BR_BAD_PHONE: "Bad Request (Bad phone number).",
    Errors.BR_BAD_EMAIL: "Bad Request (Bad email address).",
    Errors.BR_NO_EMAIL: "Bad Request (There is no email in our DB and there is no email in the json of this request).",
    Errors.BR_FIRST_NAME_OR_LAST_NAME_MISSING: "Bad Request (first name or last name is missing).",
    Errors.BR_BAD_JSON: "Bad Request (not a JSON or mimetype does not indicate JSON).",
    Errors.BR_USER_ALREADY_LOGGED_IN: "User is already logged in.",
    Errors.BR_USER_NOT_LOGGED_IN: "User not logged in.",
    Errors.BR_NO_USER_ID: "Couldn't get user id from the OAuth provider.",
    Errors.BR_ONLY_SUPPORT_GOOGLE: "Google is the only supported OAuth 2.0 provider.",
    Errors.BR_UNKNOWN_FIELD: "Bad Request (Unknown field {}).",
    Errors.BR_NAME_MISSING: "Bad Request (Name is missing from request json).",
    Errors.BR_NOT_EXIST: "Bad Request ({} doesn't exist in DB for requested app).",
    Errors.BR_USER_NOT_FOUND: "Bad Request (User(email:{}) not found).",
    Errors.BR_USER_ALREADY_IN: "Bad Request (User is already in {}).",
    Errors.BR_MISSING_PERMISSION: "Bad Request (User is missing permission to access this resource).",
    Errors.BR_USER_NOT_IN: "Bad Request (User(email:{}) is not in {}).",
    Errors.BR_USER_NOT_ACTIVE: "Bad Request (User is not active).",
    Errors.BR_BAD_NAME: "Bad Request (Bad name, need to be more then 2 char, less then 127 and only those chars - a-zA-Z0-9_-).",
    Errors.BR_EXIST: "Bad Request (Name already exists).",
    Errors.BR_BAD_DESCRIPTION: "Bad Request (Bad description, need to be less then 255 chars).",
    Errors.BR_DESCRIPTION_MISSING: "Bad Request (Description is missing from request json).",
    Errors.BR_NO_MODE: "Bad Request (Mode is missing from request json).",
    Errors.BR_BAD_MODE: "Bad Request (Bad mode value).",
    Errors.BR_FIELD_MISSING: "Bad Request (Field is missing from json).",
    Errors.BR_BAD_AUTH: "Bad Request (Bad Auth).",
    Errors.BR_ORG_NOT_FOUND: "Bad Request (Organization not found).",
    Errors.BR_USER_NOT_IN_ORG: "Bad Request (User is not in org {}).",
    Errors.BR_USER_ALREADY_IN_ORG: "Bad Request (User is already in org).",
    Errors.BR_BAD_FIELD: "Bad Request (Bad field).",
    Errors.BR_NO_ORGANIZATION: "Forbidden (User does not belong to an organization).",
    Errors.BR_NOT_ORG_MEMBER: "Forbidden (User does not belong to organization {}).",
    Errors.BR_POLYGON_NOT_FOUND: "Not Found (Polygon {} not found).",
    Errors.BR_POLYGON_EXISTS: "Conflict (Polygon name {} already exists in organization {}).",
    Errors.BR_BAD_POLYGON: "Bad Request ({}).",
}

ERROR_TO_HTTP_CODE_DICT = {
    Errors.BR_BAD_PHONE: HTTPStatus.BAD_REQUEST,
    Errors.BR_BAD_EMAIL: HTTPStatus.BAD_REQUEST,
    Errors.BR_NO_EMAIL: HTTPStatus.BAD_REQUEST,
    Errors.BR_FIRST_NAME_OR_LAST_NAME_MISSING: HTTPStatus.BAD_REQUEST,
    Errors.BR_BAD_JSON: HTTPStatus.BAD_REQUEST,
    Errors.BR_USER_ALREADY_LOGGED_IN: HTTPStatus.BAD_REQUEST,
    Errors.BR_USER_NOT_LOGGED_IN: HTTPStatus.UNAUTHORIZED,
    Errors.BR_NO_USER_ID: HTTPStatus.INTERNAL_SERVER_ERROR,
    Errors.BR_ONLY_SUPPORT_GOOGLE: HTTPStatus.BAD_REQUEST,
    Errors.BR_UNKNOWN_FIELD: HTTPStatus.BAD_REQUEST,
    Errors.BR_NAME_MISSING: HTTPStatus.BAD_REQUEST,
    Errors.BR_NOT_EXIST: HTTPStatus.BAD_REQUEST,
    Errors.BR_USER_NOT_FOUND: HTTPStatus.BAD_REQUEST,
    Errors.BR_USER_ALREADY_IN: HTTPStatus.BAD_REQUEST,
    Errors.BR_MISSING_PERMISSION: HTTPStatus.UNAUTHORIZED,
    Errors.BR_USER_NOT_IN: HTTPStatus.BAD_REQUEST,
    Errors.BR_USER_NOT_ACTIVE: HTTPStatus.UNAUTHORIZED,
    Errors.BR_BAD_NAME: HTTPStatus.BAD_REQUEST,
    Errors.BR_EXIST: HTTPStatus.BAD_REQUEST,
    Errors.BR_BAD_DESCRIPTION: HTTPStatus.BAD_REQUEST,
    Errors.BR_DESCRIPTION_MISSING: HTTPStatus.BAD_REQUEST,
    Errors.BR_NO_MODE: HTTPStatus.BAD_REQUEST,
    Errors.BR_BAD_MODE: HTTPStatus.BAD_REQUEST,
    Errors.BR_FIELD_MISSING: HTTPStatus.BAD_REQUEST,
    Errors.BR_BAD_AUTH: HTTPStatus.UNAUTHORIZED,
    Errors.BR_ORG_NOT_FOUND: HTTPStatus.BAD_REQUEST,
    Errors.BR_USER_NOT_IN_ORG: HTTPStatus.BAD_REQUEST,
    Errors.BR_USER_ALREADY_IN_ORG: HTTPStatus.BAD_REQUEST,
    Errors.BR_BAD_FIELD: HTTPStatus.BAD_REQUEST,
    Errors.BR_NO_ORGANIZATION: HTTPStatus.FORBIDDEN,
    Errors.BR_NOT_ORG_MEMBER: HTTPStatus.FORBIDDEN,
    Errors.BR_POLYGON_NOT_FOUND: HTTPStatus.NOT_FOUND,
    Errors.BR_POLYGON_EXISTS: HTTPStatus.CONFLICT,
    Errors.BR_BAD_POLYGON: HTTPStatus.BAD_REQUEST,
}


def build_json_for_user_api_error(error_code: int, argv) -> dict:
    if argv is None:
        error_msg = ERROR_TO_STRING_DICT[error_code]
    elif isinstance(argv, str):
        error_msg = ERROR_TO_STRING_DICT[error_code].format(argv)
    else:  # list or tuple
        error_msg = ERROR_TO_STRING_DICT[error_code].format(*argv)
    return {"error_code": error_code, "error_msg": error_msg}
