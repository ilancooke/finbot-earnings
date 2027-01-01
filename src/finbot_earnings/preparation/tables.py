"""Preserve source ordinals separately from visible column intervals."""

import re

from .limits import PreparationError

MAX_COLUMNS = 512
MAX_HEADER_ROWS = 12
YEAR = re.compile(r"(?:19|20)\d{2}$")
NUMBER = re.compile(
    r"^(?:(?:increase|decrease|approximately|up|down|about)\s+)?"
    r"[$£€(+-]*\s*\d[\d,.]*(?:[%)]|[MB]\b|\s|$)", re.I,
)
SYMBOLS = {"$", "£", "€", "%", "(", ")", "($"}
HEADER = re.compile(
    r"\b(?:ended|quarter|guidance|change|unaudited|millions|billions|thousands|"
    r"(?:january|february|march|april|may|june|july|august|september|october|november|december)\s+\d{1,2}|"
    r"as of|fiscal year|(?:19|20)\d{2}|Q[1-4]|[1-4]Q|FY\d+|GAAP|adjusted|reported|operational)\b",
    re.I,
)


def _span(node, name, maximum):
    raw = node.get(name, "1").strip()
    if not raw.isascii() or not raw.isdigit() or len(raw) > 6 or not 1 <= int(raw) <= maximum:
        raise PreparationError("invalid or excessive table span")
    return int(raw)


def grid(table, reader, tid):
    """Store each cell once. The grid points to its origin even across rows."""
    rows = list(table.iter("tr"))
    slots = [{} for _ in rows]
    cells = []
    for r, row in enumerate(rows, 1):
        col = 1
        hidden = reader.hidden(row)
        for ordinal, node in enumerate((n for n in row if n.tag in ("th", "td")), 1):
            cid = f"{tid}.r{r}.c{ordinal}"
            width = _span(node, "colspan", MAX_COLUMNS)
            height = _span(node, "rowspan", len(rows) - r + 1)
            cell = dict(id=cid, row=r, colspan=width, rowspan=height, tag=node.tag)
            cells.append(cell)
            if hidden or reader.hidden(node):
                reader.skip_hidden(node, cid)
                cell.update(hidden=True, text="")
                continue
            while col in slots[r-1]:
                col += 1
            end = col + width - 1
            if end > MAX_COLUMNS:
                raise PreparationError("excessive table width")
            reader.reserve(width * height)
            for y in range(r-1, r-1+height):
                for x in range(col, end+1):
                    if x in slots[y]:
                        raise PreparationError("overlapping table spans")
                    slots[y][x] = cid
            cell.update(start=col, end=end, text=reader.inline(node, cid))
            col = end + 1
    if not any(c.get("start") for c in cells):
        raise PreparationError("table has no visible cells")
    # Ragged rows can leave gaps below a far-right rowspan.
    reader.reserve(sum(max(row, default=0) - len(row) for row in slots))
    matrix = [[row.get(i) for i in range(1, max(row, default=0)+1)] for row in slots]
    return cells, matrix


def _value(text):
    return bool(NUMBER.match(text)) and not YEAR.fullmatch(text)


def _header(row):
    # A year or a percentage-change caption alone does not establish data.
    if all(c["tag"] == "th" for c in row):
        return True
    return any(YEAR.fullmatch(c["text"]) or HEADER.search(c["text"]) for c in row) and not any(
        _value(c["text"]) for c in row[1:])


def _contains(parent, child):
    return parent["start"] <= child["start"] and child["end"] <= parent["end"]


def _stub(text):
    """Only strip trailing footnote numbers, spacing and a heading colon."""
    return re.sub(r"(?:\s*\(\d+\))*\s*:?$", "", text.casefold()).strip()


def link_columns(table, issue):
    """Annotate candidate paths only along contained spans. Keep the grid authoritative."""
    tid = table["id"]
    rows = [[] for _ in table["grid"]]
    for c in table["cells"]:
        if c["text"]:
            rows[c["row"]-1].append(c)
    first = next((i for i, row in enumerate(rows) if len(row) > 1
                  and any(_value(c["text"]) for c in row[1:]) and not _header(row)), None)
    if first is None or first > MAX_HEADER_ROWS:
        issue(tid, "no_clear_data_boundary")
        return
    # A stub-only row immediately above values usually names a row section.
    boundary = first
    while boundary and (not rows[boundary-1] or
                        (len(rows[boundary-1]) == 1 and
                         rows[boundary-1][0]["end"] <= rows[first][0]["end"])):
        boundary -= 1
    bands = [row for row in rows[:boundary] if row and _header(row)]
    # Include intervening dates and scope labels even with no year or keywords.
    if bands:
        start = bands[0][0]["row"] - 1
        bands = [row for row in rows[start:boundary] if row and
                 all(len(c["text"]) <= 160 for c in row) and
                 not any("unaudited" in c["text"].lower() for c in row
                         if not YEAR.search(c["text"]))]
    if not bands:
        issue(tid, "no_clear_header")
        return
    table["header_rows"] = [row[0]["row"] for row in bands]
    section = None
    for row in rows[boundary:]:
        if not row:
            continue
        if len(row) == 1 and not _value(row[0]["text"]):
            section = row[0]
            continue
        if _header(row) and any(YEAR.fullmatch(c["text"]) for c in row):
            issue(row[0]["id"], "possible_header_change")
            return
        label = None
        for index, c in enumerate(row):
            text = c["text"]
            if text in SYMBOLS:
                continue
            # Text such as "Unchanged" occupies the same column as numeric ranges.
            aligned = any(_contains(h, c) for h in bands[-1])
            if not _value(text) and (not index or not aligned):
                if not index or re.search("[A-Za-z]", text):
                    label = c["id"]
                continue
            ancestors = []
            # A broad metric may sit below narrower dates. Require every
            # header to contain the actual cell, regardless of band width.
            for band in reversed(bands):
                parent = next((h for h in band if _contains(h, c)), None)
                if parent is None:
                    issue(c["id"], "incomplete_header_path")
                    break
                ancestors.insert(0, parent["id"])
            if not label:
                issue(c["id"], "uncertain_row_label")
            symbols = []
            if index and row[index-1]["text"] in SYMBOLS - {"%", ")"} and row[index-1]["end"]+1 == c["start"]:
                symbols.append(row[index-1]["id"])
            if index+1 < len(row) and row[index+1]["text"] in {"%", ")"} and c["end"]+1 == row[index+1]["start"]:
                symbols.append(row[index+1]["id"])
            c.update(headers=ancestors, label=label, section=section["id"] if section else None,
                     symbols=symbols)
        # Keep the heading on the subtotal itself, then stop propagating it.
        # An unrelated subtotal is insufficient evidence of a boundary.
        if section and _stub(row[0]["text"]) == "total " + _stub(section["text"]):
            section = None
