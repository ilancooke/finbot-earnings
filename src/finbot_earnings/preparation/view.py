"""Resolve source-scoped citations and inspect the same ordered evidence offline."""

from .limits import PreparationError


def reference(doc, local_id):
    return dict(source_id=doc["source"]["source_id"], sha256=doc["source"]["sha256"],
                profile=doc["profile"], version=doc["version"], id=local_id)


def resolve(doc, ref):
    """Return the exact original block or cell and structural context."""
    key = ref.get("id")
    if not isinstance(key, str) or ref != reference(doc, key):
        raise PreparationError("citation scope mismatch")
    for block in doc["blocks"]:
        if key == block["id"]:
            return dict(target=block)
        if block["kind"] == "table" and key.startswith(block["id"]+"."):
            cells = {c["id"]: c for c in block["cells"]}
            if key in cells:
                c = cells[key]
                return dict(target=c, table=block["id"], captions=block["captions"],
                            preceding=block["preceding"], following=block["following"],
                            headers=[cells[h] for h in c.get("headers", [])],
                            label=cells.get(c.get("label")), section=cells.get(c.get("section")),
                            symbols=[cells[s] for s in c.get("symbols", [])])
    for image in doc["images"]:
        if key == image["id"]:
            return dict(target=image)
    raise PreparationError("unknown citation")


def render(doc):
    lines = [doc["source"]["source_id"], doc["source"]["sha256"]]
    for b in doc["blocks"]:
        if b["kind"] != "table":
            lines.append(f'[{b["id"]}] {b["text"]}')
            continue
        lines.append(f'\n[{b["id"]}] Table ' + " ".join(b["captions"]))
        cells = {c["id"]: c for c in b["cells"]}
        for r, row in enumerate(b["grid"], 1):
            parts = []
            for key in dict.fromkeys(row):
                if not key or not cells[key]["text"]:
                    continue
                c = cells[key]
                if c["row"] != r:
                    parts.append(f"[{key}] (continued)")
                    continue
                path = " > ".join(cells[h]["text"] for h in c.get("headers", []))
                prefix = f"{path} → " if path else ""
                parts.append(f'[{key}] {prefix}{c["text"]}')
            if parts:
                lines.append(" | ".join(parts))
        lines.append("")
    for image in doc["images"]:
        lines.append(f'[{image["id"]}] Image unavailable. Alt text {image["alt"] or "(none)"}')
    for issue in doc["unresolved"]:
        lines.append(f'Limitation [{issue["location"]}] {issue["reason"]}')
    # Keep untrusted control sequences out of the terminal.
    return "".join(c if c.isprintable() or c == "\n" else ascii(c)[1:-1]
                   for c in "\n".join(lines))
