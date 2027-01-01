"""Closed JSON shapes used by the offline single-release interface."""

from jsonschema import Draft202012Validator


def record(**fields):
    return dict(type="object", required=list(fields), properties=fields, additionalProperties=False)


def many(item, minimum=0, maximum=128):
    return dict(type="array", items=item, minItems=minimum, maxItems=maximum, uniqueItems=item.get("type") == "string")


def choice(*values):
    return {"enum": list(values)}


TEXT = dict(type="string", pattern=r"\S", maxLength=4096)
ID = dict(type="string", pattern=r"^[a-zA-Z][a-zA-Z0-9_.-]{0,95}(?![\s\S])")
LOCATION = dict(type="string", pattern=r"^(b[1-9]\d*|t[1-9]\d*\.r[1-9]\d*\.c[1-9]\d*)(?![\s\S])")
PERIOD = dict(type="string", pattern=r"^FY[0-9]{4}(-Q[1-4]|-H[12]|-9M)?(?![\s\S])")
NUMBER = dict(type="string", pattern=r"^-?(?:0|[1-9][0-9]{0,29})(?:\.[0-9]{1,20})?(?![\s\S])")
TASK = record(issuer=TEXT, cik=dict(type="string", pattern=r"^[0-9]{10}(?![\s\S])"),
              fiscal_year=dict(type="integer", minimum=1000, maximum=9999),
              quarter=choice("Q1", "Q2", "Q3", "Q4"),
              measures=many(TEXT, 1, 64), periods=many(PERIOD, 1, 32))
TASK["properties"]["ticker"] = dict(type="string", pattern=r"^[A-Z][A-Z0-9.-]{0,9}$")
CONFIG = record(profile=choice("release-facts-v1"),
                max_input_bytes=dict(type="integer", minimum=1, maximum=8*1024*1024))
BUDGET = record(max_model_calls=dict(type="integer", const=0), max_cost_usd=choice("0.00"))
CITATION = record(id=ID, location=LOCATION, quote=TEXT, context=many(LOCATION, 0, 24))
VALUE = record(kind=choice("point", "range", "lower", "upper", "qualitative"),
               amounts=many(NUMBER, 0, 2), approximate=dict(type="boolean"),
               published_midpoint={"anyOf": [NUMBER, {"type": "null"}]})
FACT = record(
    id=ID, metric=TEXT, kind=choice("actual", "guidance", "historical_guidance", "statement"),
    period=PERIOD, duration=choice("quarter", "six_months", "nine_months", "year", "instant"),
    scope=TEXT, basis=TEXT, currency=TEXT, currency_treatment=TEXT,
    unit=choice("money", "per_share", "percent", "basis_points", "shares", "count",
                "ratio", "n/a", "unknown"), scale=NUMBER,
    per_share=TEXT, benchmark=TEXT, exclusions=many(TEXT), assumptions=many(TEXT),
    disclosure=choice("stated", "confirmed", "withdrawn", "introduced", "declined", "commentary"),
    value=VALUE, citations=many(ID, 1, 16),
)
GAP = record(metric=TEXT, period=PERIOD,
             kind=choice("not_found", "unreadable", "ambiguous", "missing_context"),
             reason=TEXT, searched=many(LOCATION, 1, 48))
CONFLICT = record(facts=many(ID, 2, 32), reason=TEXT)
RESPONSE = record(version=choice("1.0"), request_id=TEXT, release=many(LOCATION, 1, 6),
                  citations=many(CITATION, 0, 512), facts=many(FACT, 0, 256),
                  gaps=many(GAP), conflicts=many(CONFLICT))


class InvalidExtraction(ValueError):
    """Diagnostics omit untrusted content."""


def require(ok, message):
    if not ok:
        raise InvalidExtraction(message)


def check(schema, obj, label):
    error = next(Draft202012Validator(schema).iter_errors(obj), None)
    if error is not None:
        raise InvalidExtraction(f"invalid {label} ({error.validator})")
RESPONSE["properties"]["dateline"] = record(date=TEXT, location=LOCATION)
