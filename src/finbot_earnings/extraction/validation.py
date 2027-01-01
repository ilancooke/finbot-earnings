"""Mechanical evidence checks. Financial support still needs independent review."""

from collections import defaultdict
from datetime import date
from decimal import Decimal, localcontext
import re

from ..preparation import reference
from .contract import RESPONSE, check, require
from .reading import Index

_QUARTERS = ("first", "second", "third", "fourth")
_NUMBER = re.compile(r"(?<![\d.])(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?(?!\d|\.\d)")


def _quarter(text):
    match = re.search(r"\b(?:Q([1-4])|([1-4])Q|(first|second|third|fourth)[ -]quarter)\b", text, re.I)
    if match:
        return match[1] or match[2] or str(_QUARTERS.index(match[3].lower())+1)


def _year(text):
    match = re.search(r"\b(?:FY|fiscal(?: year)?)\s*['’]?(\d{4}|\d{2})\b", text, re.I)
    if match:
        return match[1]
    match = re.search(r"\b(20\d\d)\b", text)
    return match[1] if match else None


def _identity(task, release, index):
    lines = [index.get(k)["text"] for k in release]
    title = lines[0]
    year = str(task["fiscal_year"])
    named = re.search(r"(?<!\w)" + re.escape(task["issuer"]) + r"(?!\w)", title, re.I)
    ticker = re.escape(task.get("ticker", ""))
    listed = (ticker and re.search(r"\b"+ticker+r"\b", title)
              and re.search(r"\b(?:NYSE|NASDAQ)\s*:\s*"+ticker+r"\b", " ".join(lines), re.I))
    require(named or listed, "issuer missing from release title")
    require(_quarter(title) == task["quarter"][1], "quarter mismatch in release title")
    observed = _year(title)
    if not observed:
        observed = next((_year(line) for line in lines[1:]
                         if _quarter(line) == task["quarter"][1] and _year(line)), None)
    require(observed in (year, year[-2:]), "fiscal year mismatch in release")


def _dateline(doc, index, response):
    if "dateline" not in response:
        return dict(date=None, location=None, reason="release date not supplied")
    item = response["dateline"]
    key = item["location"]
    day = date.fromisoformat(item["date"])
    months = ("January February March April May June July August September October "
              "November December").split()
    source = index.get(key)["text"]
    written = f"{months[day.month-1]} {day.day}, {day.year}"
    require(day.isoformat() == item["date"] and (written in source or day.isoformat() in source),
            "unsupported release date")
    require(day.isoformat() <= doc["source"]["accepted_utc"][:10], "release date after acceptance")
    return dict(date=item["date"], location=reference(doc, key), reason=None)


def _citation(doc, index, item):
    key, quote = item["location"], item["quote"]
    target = index.get(key)
    require(quote in target["text"], "quote does not match supplied text")
    context = item["context"]
    require(key not in context, "self-referencing context")
    for k in context:
        index.get(k)
    # Preserve the original structural suggestions separately from explicit support.
    candidates = [target.get("section"), target.get("label"),
                  *target.get("headers", []), *target.get("symbols", [])]
    return dict(id=item["id"], target=reference(doc, key), quote=quote,
                context=[reference(doc, k) for k in context],
                candidates=[reference(doc, k) for k in candidates if k])


def _numbers(text):
    """Retain precision and distinguish accounting parentheses from a range separator."""
    for token in _NUMBER.finditer(text):
        prefix = text[max(0, token.start()-24):token.start()].rstrip().rstrip("$€£").rstrip()
        after = text[token.end():token.end()+16].lstrip()
        negative = prefix.endswith("(") and after.startswith((")", "%)"))
        if prefix.endswith(("-", "−")) and not re.search(r"\d[% ]*[-−]$", prefix):
            negative = True
        literal = ("-" if negative else "") + token[0].replace(",", "")
        approximate = re.search(r"(?:\b(?:approx(?:imately)?|about|roughly)\.?|~)\s*$",
                                prefix, re.I)
        yield token, literal, bool(approximate)


def _literal_values(citation, index):
    target = index.get(citation["target"]["id"])
    quote = citation["quote"]
    full_text = target["text"]
    # Adjacent signs may occupy separate cells in SEC HTML.
    symbols = [index.get(k)["text"] for k in target.get("symbols", [])]
    if any(s in ("(", "($") for s in symbols) and ")" in symbols:
        full_text, quote = "("+full_text+")", "("+quote+")"
    start = full_text.find(quote)
    require(start >= 0, "incomplete sign context")
    end = start + len(quote)
    return [(n, approx) for token, n, approx in _numbers(full_text)
            if start <= token.start() and token.end() <= end]


def _value(fact, citations, index):
    value = fact["value"]
    kind, amounts, mid = value["kind"], value["amounts"], value["published_midpoint"]
    count = {"range": 2, "qualitative": 0}.get(kind, 1)
    require(len(amounts) == count and (kind == "range" or mid is None), "invalid value shape")
    require(Decimal(fact["scale"]) > 0, "invalid scale")
    require(kind == "qualitative" or fact["disclosure"] not in ("declined", "withdrawn"),
            "unsupported numeric disclosure")
    if kind == "range":
        lo, hi = map(Decimal, amounts)
        require(lo <= hi and (mid is None or lo <= Decimal(mid) <= hi), "invalid range")
    if not amounts:
        return
    cited = [_literal_values(c, index) for c in citations]
    require(any(n == amounts[0] for n, _ in cited[0]), "first citation lacks value")
    numbers = iter(pair for group in cited for pair in group)
    for literal in amounts:
        marker = next((approx for n, approx in numbers if n == literal), None)
        require(marker is not None, "unsupported numeric literal")
        require(not marker or value["approximate"], "lost approximation")
    if mid is not None:
        require(any(n == mid for group in cited for n, _ in group), "unsupported published midpoint")


def _limitation(fact, citation, index):
    period = fact["period"]
    duration = {"H1": "six_months", "H2": "six_months", "9M": "nine_months",
                "": "year"}.get(period.partition("-")[2], "quarter")
    if fact["duration"] not in (duration, "instant"):
        return "period and duration disagree"
    if fact["value"]["kind"] == "qualitative":
        return None
    for field in ("unit", "basis", "scope", "currency_treatment"):
        if fact[field].casefold() in ("unknown", "unclear", "missing", "n/a"):
            return f"unresolved {field}"
    if fact["unit"] in ("percent", "basis_points", "per_share") and Decimal(fact["scale"]) != 1:
        return "unexpected unit scale"
    if "growth" in fact["metric"].casefold() and fact["benchmark"] in ("unknown", "n/a"):
        return "unresolved growth benchmark"
    if fact["unit"] in ("money", "per_share") and fact["currency"] in ("unknown", "n/a"):
        return "unresolved currency"
    if fact["unit"] == "per_share" and fact["per_share"] in ("unknown", "n/a"):
        return "unresolved share basis"
    key = citation["target"]["id"]
    cell = index.get(key)
    context = [index.get(r["id"]) for r in citation["context"]]
    material = " ".join(item["text"] for item in [cell, *context])
    if fact["unit"] in ("money", "shares", "count"):
        scales = {
            1000: r"\bthousands?\b|\d\s*K\b",
            1000000: r"\bmillions?\b|\d\s*M(?:M)?\b",
            1000000000: r"\bbillions?\b|\d\s*B(?:N)?\b",
            1000000000000: r"\btrillions?\b|\d\s*T\b",
        }
        scale = Decimal(fact["scale"])
        if scale != 1 and (scale not in scales or not re.search(scales[scale], material, re.I)):
            return "scale missing from cited evidence"
    if fact["unit"] == "percent" and not re.search(r"%|\bpercent", material, re.I):
        return "percentage context missing"
    if "row" not in cell:
        return None
    explicit = {r["id"] for r in citation["context"]}
    headers = cell.get("headers", [])
    label = cell.get("label")
    if label and label not in explicit:
        return "uncited row label"
    if not set(headers + cell.get("symbols", [])) <= explicit:
        return "missing column or symbol context"
    if cell.get("section") and cell["section"] not in explicit:
        return "missing section context"
    if key in index.uncertain or not headers or not label:
        # Require independent corroboration outside the candidate path.
        additional = explicit.difference(headers, cell.get("symbols", []), [label, cell.get("section")])
        # A single arbitrary extra ID cannot repair a missing heading.
        row = [index.get(k) for k in sorted(explicit) if k.split(".")[0] == key.split(".")[0]]
        if not label and not any(c["row"] == cell["row"] and c["end"] < cell["start"] for c in row):
            return "unresolved table row"
        if not any(re.search(r"\b(?:Q[1-4]|[1-4]Q|20\d\d|FY\d+|quarter|months|year)\b",
                             index.get(k)["text"], re.I) for k in additional):
            return "unresolved table relationship"
        headers = [*headers, *(c["id"] for c in row if c["row"] < cell["row"]
                               and c["start"] <= cell["start"] <= cell["end"])]
    section = cell.get("section")
    if (section and "adjusted" in index.get(section)["text"].casefold()
            and fact["basis"].casefold() == "gaap"):
        return "section basis mismatch"
    for heading in headers:
        text = index.get(heading)["text"]
        # A long narrative header may name a comparison base as well as the target.
        if len(text) > 80:
            continue
        if _quarter(text) and not period.endswith("-Q"+_quarter(text)):
            return "column quarter mismatch"
        if re.search(r"\bsix months\b", text, re.I) and duration != "six_months":
            return "six-month column mismatch"
        if re.search(r"\bthree months\b", text, re.I) and duration != "quarter":
            return "quarterly column mismatch"
        if re.search(r"\bfull year\b", text, re.I) and duration != "year":
            return "annual column mismatch"
        if re.search(r"\bFY\s*\d", text, re.I) and not period[2:6].endswith(_year(text) or ""):
            return "column fiscal year mismatch"
        if re.search(r"non[- ]?GAAP|adjusted", text, re.I) and fact["basis"].lower() == "gaap":
            return "column basis mismatch"
    return None


def _signature(fact):
    value = fact["value"]
    with localcontext() as ctx:
        ctx.prec = 110
        amounts = tuple(Decimal(n)*Decimal(fact["scale"]) for n in value["amounts"])
    return value["kind"], amounts


def validate(doc, task, response, request_id):
    check(RESPONSE, response, "response")
    require(response["request_id"] == request_id, "response scope mismatch")
    index = Index(doc)
    _identity(task, response["release"], index)
    dateline = _dateline(doc, index, response)
    references = {item["id"]: _citation(doc, index, item) for item in response["citations"]}
    require(len(references) == len(response["citations"]), "duplicate citation ID")
    gaps = []
    facts = {}
    groups = defaultdict(list)
    used = set()
    for item in response["facts"] + response["gaps"]:
        require(item["metric"] in task["measures"] and item["period"] in task["periods"],
                "outside requested scope")
    for gap in response["gaps"]:
        for k in gap["searched"]:
            index.get(k)
        gaps.append(dict(gap, searched=[reference(doc, k) for k in gap["searched"]]))
    for fact in response["facts"]:
        fid = fact["id"]
        require(fid not in facts and fid not in references, "duplicate fact ID")
        require(set(fact["citations"]) <= references.keys(), "broken citation")
        used.update(fact["citations"])
        citations = [references[k] for k in fact["citations"]]
        _value(fact, citations, index)
        reasons = [_limitation(fact, c, index) for c in citations]
        reasons = list(dict.fromkeys(r for r in reasons if r))
        facts[fid] = dict(fact, issuer=task["issuer"], cik=task["cik"],
                          source_id=doc["source"]["source_id"], accepted_utc=doc["source"]["accepted_utc"],
                          disclosure_date=dateline["date"], limitations=reasons)
        if fact["value"]["kind"] != "qualitative":
            key = tuple(fact[k] for k in ("metric", "kind", "period", "duration", "scope",
                                          "basis", "currency", "currency_treatment", "unit",
                                          "per_share", "benchmark"))
            groups[key].append(fid)
    require(used == references.keys(), "unused citation")
    covered = {f["metric"] for f in list(facts.values())+gaps}
    require(covered == set(task["measures"]), "unaccounted measure")
    conflicts = list(response["conflicts"])
    for ids in groups.values():
        if len(ids) > 1:
            signatures = {_signature(facts[i]) for i in ids}
            if len(signatures) > 1 and not any(set(ids) <= set(c["facts"]) for c in conflicts):
                conflicts.append(dict(facts=ids, reason="different values for matching dimensions"))
    for conflict in conflicts:
        for fid in conflict["facts"]:
            require(fid in facts, "unknown conflict operand")
            facts[fid]["limitations"].append("conflicting evidence")
    for fact in facts.values():
        if any(g["metric"] == fact["metric"] and g["period"] == fact["period"]
               and g["kind"] in ("ambiguous", "unreadable", "missing_context") for g in gaps):
            fact["limitations"].append("unresolved evidence gap for metric and period")
        fact["operand_candidate"] = (not fact["limitations"]
                                     and fact["kind"] in ("actual", "guidance")
                                     and fact["value"]["kind"] != "qualitative")
    return dict(dateline=dateline, release=[reference(doc, k) for k in response["release"]],
                citations=list(references.values()), facts=list(facts.values()), gaps=gaps,
                conflicts=conflicts, limitations=doc["unresolved"])
