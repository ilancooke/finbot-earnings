"""Offline direct reading. A responder accepts and returns UTF-8 JSON strings."""

from hashlib import sha256
import json
from time import perf_counter_ns

from ..preparation import PROFILE, VERSION
from .contract import BUDGET, CONFIG, TASK, InvalidExtraction, check, require
from .reading import encode, identity, request
from .validation import validate

__all__ = ["build_request", "validate_response", "extract", "InvalidExtraction"]


def _unique(pairs):
    obj = dict(pairs)
    require(len(obj) == len(pairs), "duplicate response key")
    return obj


def _invalid_number(_):
    raise InvalidExtraction("invalid response number")


def _scope(document, task, config):
    check(CONFIG, config, "configuration")
    check(TASK, task, "task")
    require(document["version"] == VERSION and document["profile"] == PROFILE,
            "unsupported preparation")
    require(document["source"]["cik"] == task["cik"], "issuer CIK mismatch")


def build_request(document, task, config):
    """Bind the full reading and scope without invoking a responder or claiming usage."""
    _scope(document, task, config)
    raw = encode(request(document, task, config))
    require(len(raw.encode()) <= config["max_input_bytes"], "full reading exceeds input limit")
    return raw


def _validate(document, task, request_id, answer):
    require(isinstance(answer, str), "expected a JSON response string")
    require(len(answer.encode()) <= 2*1024*1024, "oversized response")
    response = json.loads(answer, object_pairs_hook=_unique, parse_constant=_invalid_number,
                          parse_float=_invalid_number)
    return validate(document, task, response, request_id)


def validate_response(document, task, config, raw_request, answer):
    """Rebuild the reading before accepting an externally supplied scoped response."""
    try:
        require(build_request(document, task, config) == raw_request, "reading mismatch")
        return _validate(document, task, json.loads(raw_request)["request_id"], answer)
    except InvalidExtraction:
        raise
    except (KeyError, TypeError, ValueError, RecursionError, ArithmeticError, AttributeError):
        raise InvalidExtraction("malformed input or response") from None


def extract(document, task, config, remaining_budget, *, responder):
    """Never initiate I/O. Return a receipt even if the fixture or validation fails."""
    start = perf_counter_ns()
    times = {}
    receipt = dict(mode="fixture", model_calls=0, cost_usd="0.00", provider_usage=None,
                   fixture_calls=0, supplied=False, elapsed_ns=times, budget="unchecked",
                   request=None, response=None, error=None)
    result = dict(version="1.0", status="failed", evidence=None, receipt=receipt)
    stage = "preflight"
    tick = start
    try:
        receipt["input_id"] = identity([document, task, config, remaining_budget])
        receipt["config_id"] = identity(config)
        check(BUDGET, remaining_budget, "offline budget")
        receipt["budget"] = "offline"
        _scope(document, task, config)
        require(callable(responder), "missing fixture responder")
        times[stage] = perf_counter_ns() - tick
        stage, tick = "render", perf_counter_ns()
        body = request(document, task, config)
        raw = encode(body)
        size = len(raw.encode())
        receipt.update(request=raw, request_id=body["request_id"], input_bytes=size,
                       coverage=document["coverage"])
        if size > config["max_input_bytes"]:
            receipt["budget"] = "input_limit"
            result["status"] = "stopped"
            raise InvalidExtraction("full reading exceeds input limit")
        times[stage] = perf_counter_ns() - tick
        stage, tick = "fixture", perf_counter_ns()
        receipt.update(fixture_calls=1, supplied=True)
        try:
            answer = responder(raw)
        except Exception:
            raise InvalidExtraction("fixture responder failed") from None
        require(isinstance(answer, str), "expected a JSON response string")
        receipt.update(response=answer, response_sha256=sha256(answer.encode()).hexdigest())
        times[stage] = perf_counter_ns() - tick
        stage, tick = "validate", perf_counter_ns()
        result["evidence"] = _validate(document, task, body["request_id"], answer)
        result["status"] = "validated"
    except InvalidExtraction as error:
        receipt["error"] = dict(stage=stage, reason=str(error))
    except (KeyError, TypeError, ValueError, RecursionError, ArithmeticError, AttributeError):
        receipt["error"] = dict(stage=stage, reason="malformed input or response")
    finally:
        times[stage] = perf_counter_ns() - tick
        times["total"] = perf_counter_ns() - start
    return result
