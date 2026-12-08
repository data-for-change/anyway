from enum import Enum
from typing import List, Iterable

try:
    from flask_babel import _
except ImportError:
    pass
# noinspection PyProtectedMember


class BackEndConstants(object):
    MARKER_TYPE_ACCIDENT = 1
    MARKER_TYPE_DISCUSSION = 2

    CBS_ACCIDENT_TYPE_1_CODE = 1
    UNITED_HATZALA_CODE = 2
    CBS_ACCIDENT_TYPE_3_CODE = 3
    RSA_PROVIDER_CODE = 4

    BIKE_ACCIDENTS = 21

    AGE_GROUPS_NUMBER = 18

    ALL_AGE_GROUPS_LIST = list(range(1, AGE_GROUPS_NUMBER + 1)) + [99]

    # This class should be correlated with the Roles table
    class Roles2Names(Enum):
        Admins = "admins"
        Or_yarok = "or_yarok"
        Authenticated = "authenticated"
        Location_verification = "location_verification"

    # This is a type for the 'road_type' table field name
    ROAD_TYPE_NOT_IN_CITY_IN_INTERSECTION = 4
    ROAD_TYPE_NOT_IN_CITY_NOT_IN_INTERSECTION = 3
    NON_CITY_ROAD_TYPES = [
        ROAD_TYPE_NOT_IN_CITY_IN_INTERSECTION,
        ROAD_TYPE_NOT_IN_CITY_NOT_IN_INTERSECTION,
    ]

    # other global constants (python only)
    DEFAULT_NUMBER_OF_YEARS_AGO = 5

    # years ago to store in cache
    INFOGRAPHICS_CACHE_YEARS_AGO = [1, 3, 5, 8]
    SOURCE_MAPPING = {"walla": "וואלה", "twitter": "מד״א", "ynet": "ynet"}

    UNKNOWN = "UNKNOWN"
    DEFAULT_REDIRECT_URL = "https://anyway-infographics.web.app/"
    ANYWAY_CORS_SITE_LIST_PROD = [
        "https://anyway-infographics-staging.web.app",
        "https://anyway-infographics.web.app",
        "https://anyway.co.il",
        "https://www.anyway.co.il",
        "https://anyway-infographics-demo.web.app",
        "https://media.anyway.co.il",
        "https://dev.anyway.co.il",
        "https://safety-data.anyway.co.il",
        "https://www.safety-data.anyway.co.il",
        "https://safety-data.dfc2.anyway.co.il",
    ]

    ANYWAY_CORS_SITE_LIST_DEV = ANYWAY_CORS_SITE_LIST_PROD + [
        "https://dev.anyway.co.il",
        "http://localhost:3000",
        "https://localhost:3000",
        "http://127.0.0.1:3000",
        "https://127.0.0.1:3000",
        "http://127.0.0.1:5000",
        "http://localhost:5000",
    ]

    class ResolutionCategories(Enum):
        REGION = "מחוז"
        DISTRICT = "נפה"
        CITY = "עיר"
        STREET = "רחוב"
        URBAN_JUNCTION = "צומת עירוני"
        SUBURBAN_ROAD = "כביש בינעירוני"
        SUBURBAN_JUNCTION = "צומת בינעירוני"
        OTHER = "אחר"

    SUPPORTED_RESOLUTIONS: List[ResolutionCategories] = [
        ResolutionCategories.STREET,
        ResolutionCategories.SUBURBAN_ROAD,
        # TODO: add support for the following resolutions
        ResolutionCategories.SUBURBAN_JUNCTION,
    ]

    RESOLUTION_ACCURACY_VALUES: dict = {
        ResolutionCategories.SUBURBAN_JUNCTION: [1, 3, 4],
        ResolutionCategories.SUBURBAN_ROAD: [1, 3, 4],
        ResolutionCategories.URBAN_JUNCTION: [1, 3],
        ResolutionCategories.STREET: [1, 3],
    }

    class Source(Enum):
        @classmethod
        def _missing_(cls, value):
            for member in cls:
                if member.value == value.lower():
                    return member

        YNET = "ynet"
        WALLA = "walla"
        TWITTER = "twitter"

    SUPPORTED_SOURCES: List[Source] = [Source.YNET, Source.WALLA, Source.TWITTER]

    # If in the future there will be a number of organizations or a need for a dynamic setting change, move this
    # data to a table in the DB.
    OR_YAROK_WIDGETS = [
        "accident_count_by_severity",
        "most_severe_accidents_table",
        "most_severe_accidents",
        "vision_zero_2_plus_1",
        "head_on_collisions_comparison",
    ]

    LKEY = "label_key"
    VAL = "value"
    SERIES = "series"

    YISHUV_NAME = "yishuv_name"


BE_CONST = BackEndConstants()


class LabeledCode(Enum):
    def get_label(self) -> str:
        return type(self).labels()[self]

    @classmethod
    def codes(cls: Iterable) -> List[int]:
        if isinstance(cls, Iterable):
            return [a.value for a in cls]
        else:
            raise NotImplementedError(f"{cls}: needs to be derived from Enum")

    @classmethod
    def labels(cls):
        return {}


# This is a type for the field 'injury_severity' in the table 'involved_markers_hebrew'
class InjurySeverity(LabeledCode):
    KILLED = 111
    SEVERE_INJURED = 1194
    LIGHT_INJURED = 108

    @classmethod
    def labels(cls):
        return {
            InjurySeverity.KILLED: "killed",
            InjurySeverity.SEVERE_INJURED: "severe injured",
            InjurySeverity.LIGHT_INJURED: "light injured",
        }


try:
    _("killed")
    _("severe injured")
    _("light injured")
except NameError:
    pass


class InjurySeverityExpanded(LabeledCode):
    NOT_INJURED = 0
    KILLED = 111
    SEVERE_INJURED = 1194
    LIGHT_INJURED = 108

    @classmethod
    def labels(cls):
        return {
            InjurySeverityExpanded.KILLED: "killed",
            InjurySeverityExpanded.SEVERE_INJURED: "severe injured",
            InjurySeverityExpanded.LIGHT_INJURED: "light injured",
            InjurySeverityExpanded.NOT_INJURED: "not injured",
        }


try:
    _("killed")
    _("severe injured")
    _("light injured")
    _("not injured")
except NameError:
    pass


# This is a type for the 'accident_severity' table field name
class AccidentSeverity(LabeledCode):
    FATAL = 811
    SEVERE = 812
    LIGHT = 813

    @classmethod
    def labels(cls):
        return {
            AccidentSeverity.FATAL: "fatal",
            AccidentSeverity.SEVERE: "severe",
            AccidentSeverity.LIGHT: "light",
        }


class AccidentType(LabeledCode):
    OTHER = 0
    COLLISION_OF_FRONT_TO_REAR_END = 1205
    COLLISION_OF_SIDE_TO_SIDE_LATERAL = 1206
    COLLISION_OF_FRONT_TO_FRONT = 1207
    COLLISION_WITH_A_STOPPED_NON_PARKED_VEHICLE = 1208
    COLLISION_WITH_A_PARKED_VEHICLE = 1209
    COLLISION_WITH_AN_INANIMATE_OBJECT = 1210
    SWERVING_OFF_THE_ROAD_OR_ONTO_THE_PAVEMENT = 1211
    OVERTURNED_VEHICLE = 1212
    SKID = 1213
    INJURY_OF_A_PASSENGER_IN_A_VEHICLE = 1214
    A_FALL_FROM_A_MOVING_VEHICLE = 1215
    FIRE = 1216
    DAMAGE_CAUSED_BY_A_FALLING_LOAD_OFF_A_VEHICLE = 1217
    COLLISION_OF_REAR_END_TO_FRONT = 1219
    COLLISION_OF_REAR_END_TO_SIDE = 1220
    COLLISION_WITH_AN_ANIMAL = 1221
    COLLISION_WITH_OTHER = 1222
    PEDESTRIAN_INJURY = 1369
    COLLISION_OF_FRONT_TO_SIDE = 1370
    COLLISION_OF_REAR_TO_REAR_END = 1738

    @classmethod
    def labels(cls):
        return {
            AccidentType.OTHER: "Other",
            AccidentType.COLLISION_OF_FRONT_TO_REAR_END: "Collision of front to rear-end",
            AccidentType.COLLISION_OF_SIDE_TO_SIDE_LATERAL: "Collision of side to side (lateral)",
            AccidentType.COLLISION_OF_FRONT_TO_FRONT: "collision of front to front",
            AccidentType.COLLISION_WITH_A_STOPPED_NON_PARKED_VEHICLE: "Collision with a stopped non-parked vehicle",
            AccidentType.COLLISION_WITH_A_PARKED_VEHICLE: "Collision with a parked vehicle",
            AccidentType.COLLISION_WITH_AN_INANIMATE_OBJECT: "Collision with an inanimate object",
            AccidentType.SWERVING_OFF_THE_ROAD_OR_ONTO_THE_PAVEMENT: "Swerving off the road or onto the pavement",
            AccidentType.OVERTURNED_VEHICLE: "Overturned vehicle",
            AccidentType.SKID: "Skid",
            AccidentType.INJURY_OF_A_PASSENGER_IN_A_VEHICLE: "Injury of a passenger in a vehicle",
            AccidentType.A_FALL_FROM_A_MOVING_VEHICLE: "A fall from a moving vehicle",
            AccidentType.FIRE: "Fire",
            AccidentType.DAMAGE_CAUSED_BY_A_FALLING_LOAD_OFF_A_VEHICLE: "Damage caused by a falling load off a vehicle",
            AccidentType.COLLISION_OF_REAR_END_TO_FRONT: "Collision of rear-end to front",
            AccidentType.COLLISION_OF_REAR_END_TO_SIDE: "Collision of rear-end to side",
            AccidentType.COLLISION_WITH_AN_ANIMAL: "Collision with an animal",
            AccidentType.COLLISION_WITH_OTHER: "Collision with other",
            AccidentType.PEDESTRIAN_INJURY: "Pedestrian injury",
            AccidentType.COLLISION_OF_FRONT_TO_SIDE: "Collision of front to side",
        }

    def is_collision(self) -> bool:
        return self in [
            self.COLLISION_OF_FRONT_TO_REAR_END,
            self.COLLISION_OF_SIDE_TO_SIDE_LATERAL,
            self.COLLISION_OF_FRONT_TO_FRONT,
            self.COLLISION_WITH_A_STOPPED_NON_PARKED_VEHICLE,
            self.COLLISION_WITH_A_PARKED_VEHICLE,
            self.COLLISION_WITH_AN_INANIMATE_OBJECT,
            self.COLLISION_OF_FRONT_TO_SIDE,
            self.COLLISION_OF_REAR_END_TO_FRONT,
            self.COLLISION_OF_REAR_END_TO_SIDE,
            self.COLLISION_WITH_AN_ANIMAL,
            self.COLLISION_OF_REAR_END_TO_FRONT,
            self.COLLISION_OF_REAR_END_TO_SIDE,
            self.COLLISION_WITH_AN_ANIMAL,
            self.COLLISION_WITH_OTHER,
            self.COLLISION_OF_FRONT_TO_SIDE,
        ]


class DriverType(LabeledCode):
    PROFESSIONAL_DRIVER = 1
    PRIVATE_VEHICLE_DRIVER = 2
    OTHER_DRIVER = 3

    @classmethod
    def labels(cls):
        return {
            DriverType.PROFESSIONAL_DRIVER: "professional_driver",
            DriverType.PRIVATE_VEHICLE_DRIVER: "private_vehicle_driver",
            DriverType.OTHER_DRIVER: "other_driver",
        }


class InjuredType(LabeledCode):
    PEDESTRIAN = 1
    DRIVER_FOUR_WHEELS_AND_ABOVE = 2
    PASSENGER_FOUR_WHEELS_AND_ABOVE = 3
    DRIVER_MOTORCYCLE = 4
    PASSENGER_MOTORCYCLE = 5
    DRIVER_BICYCLE = 6
    PASSENGER_BICYCLE = 7
    DRIVER_UNKNOWN_VEHICLE = 8
    PASSENGER_UNKNOWN_VEHICLE = 9
    DRIVER_ELECTRIC_BIKE = 10
    PASSENGER_ELECTRIC_BIKE = 11
    DRIVER_ELECTRIC_SCOOTER = 12
    PASSENGER_ELECTRIC_SCOOTER = 13
    DRIVER_MOBILITY_SCOOTER = 14
    PASSENGER_MOBILITY_SCOOTER = 15


    @classmethod
    def labels(cls):
        return {
            InjuredType.PEDESTRIAN: "Pedestrian",
            InjuredType.DRIVER_FOUR_WHEELS_AND_ABOVE: "Driver of a vehicle with 4 wheel or more",
            InjuredType.PASSENGER_FOUR_WHEELS_AND_ABOVE: "Passenger of a vehicle with 4 wheel or more",
            InjuredType.DRIVER_MOTORCYCLE: "Motorcycle driver",
            InjuredType.PASSENGER_MOTORCYCLE: "Motorcycle passenger",
            InjuredType.DRIVER_BICYCLE: "Bicycle driver",
            InjuredType.PASSENGER_BICYCLE: "Bicycle passenger",
            InjuredType.DRIVER_UNKNOWN_VEHICLE: "Driver of an unknown vehicle",
            InjuredType.PASSENGER_UNKNOWN_VEHICLE: "Passenger of an unknown vehicle",
            InjuredType.DRIVER_ELECTRIC_BIKE: "Electric bike driver",
            InjuredType.PASSENGER_ELECTRIC_BIKE: "Electric bike passenger",
            InjuredType.DRIVER_ELECTRIC_SCOOTER: "Electric scooter driver",
            InjuredType.PASSENGER_ELECTRIC_SCOOTER: "Electric scooter passenger",
            InjuredType.DRIVER_MOBILITY_SCOOTER: "Mobility scooter driver",
            InjuredType.PASSENGER_MOBILITY_SCOOTER: "Mobility scooter passenger",
        }


try:
    _("Pedestrian")
    _("Driver of a vehicle with 4 wheel or more")
    _("Passenger of a vehicle with 4 wheel or more")
    _("Motorcycle driver")
    _("Motorcycle passenger")
    _("Bicycle driver")
    _("Bicycle passenger")
    _("Driver of an unknown vehicle")
    _("Passenger of an unknown vehicle")
    _("Electric bike driver")
    _("Electric bike passenger")
    _("Electric scooter driver")
    _("Electric scooter passenger")
    _("Mobility scooter driver")
    _("Mobility scooter passenger")
except NameError:
    pass


class CrossLocation(Enum):
    UNKNOWN = 9
    OUTNEAR = 1
    OUTFAR = 2
    YESNONE = 3
    YESLIGHT = 4

    @classmethod
    def labels(cls):
        return {
            CrossLocation.UNKNOWN: "Location unknown",
            CrossLocation.OUTNEAR: "Near the intersection, outside the crosswalk",
            CrossLocation.OUTFAR: "Away from the intersection, outside the crosswalk",
            CrossLocation.YESNONE: "In the crosswalk, without a crossing light",
            CrossLocation.YESLIGHT: "In the crosswalk, with a crossing light",
        }


class DayNight(LabeledCode):
    NIGHT = 0
    DAY = 1

    @classmethod
    def labels(cls):
        return {
            DayNight.NIGHT: "Night",
            DayNight.DAY: "Day",
        }


class CrossCategory(Enum):
    UNKNOWN = 0
    NONE = 1
    CROSSWALK = 2

    def get_codes(self) -> List[int]:
        """returns CrossLocation codes of category"""
        category_cross_locations = {
            CrossCategory.UNKNOWN: [CrossLocation.UNKNOWN],
            CrossCategory.NONE: [CrossLocation.OUTFAR, CrossLocation.OUTNEAR],
            CrossCategory.CROSSWALK: [CrossLocation.YESLIGHT, CrossLocation.YESNONE],
        }
        return list(map(lambda x: x.value, category_cross_locations[self]))


class InvolvedType(Enum):
    # this is defined based on https://docs.google.com/spreadsheets/d/1qaVV7NKXVYNmnxKZ4he2MKZDAjWPHiHfq-U5dcNZM5k/edit#gid=266079360
    DRIVER = 1
    INJURED_DRIVER = 2
    INJURED = 3


class NewsflashLocationQualification(LabeledCode):
    NOT_VERIFIED = 1
    VERIFIED = 2
    REJECTED = 3
    MANUAL = 4

    @classmethod
    def labels(cls):
        return {
            NewsflashLocationQualification.NOT_VERIFIED: "not verified",
            NewsflashLocationQualification.VERIFIED: "verified",
            NewsflashLocationQualification.REJECTED: "rejected",
            NewsflashLocationQualification.MANUAL: "manual",
        }


QUALIFICATION_TO_ENUM_VALUE = {
    "not_verified": NewsflashLocationQualification.NOT_VERIFIED.value,  # pylint: disable=no-member
    "verified": NewsflashLocationQualification.VERIFIED.value,  # pylint: disable=no-member
    "rejected": NewsflashLocationQualification.REJECTED.value,  # pylint: disable=no-member
    "manual": NewsflashLocationQualification.MANUAL.value,  # pylint: disable=no-member
}

class PlaceType(LabeledCode):
    URBAN_NOT_IN_JUNCTION = 1
    URBAN_IN_JUNCTION = 2
    SUBURBAN_NOT_IN_JUNCTION = 3
    SUBURBAN_IN_JUNCTION = 4

class OneLane(LabeledCode):
    UNKNOWN = 0
    ONE_LANE = 759
    MULTI_LANE_WITH_DIVIDER = 760
    MULTI_LANE_WITHOUT_DIVIDER = 761
    OTHER = 762