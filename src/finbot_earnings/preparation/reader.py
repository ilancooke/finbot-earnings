"""Offline HTML traversal. No browser, resource loader or executable output."""

from collections import Counter
from html.parser import HTMLParser
import re

import html5lib

from .limits import MAX_DEPTH, MAX_NODES, MAX_SLOTS, PreparationError
from .tables import grid, link_columns

BLOCKS = {"address", "article", "aside", "blockquote", "caption", "dd", "div", "dt",
          "figcaption", "figure", "footer", "header", "hr", "li", "main", "ol", "p",
          "pre", "section", "ul", "h1", "h2", "h3", "h4", "h5", "h6"}
SKIP = {"script", "style", "template", "ix:header", "ix:hidden", "title"}
UNSUPPORTED = {"svg", "math", "iframe", "object", "embed", "canvas", "audio", "video",
               "picture", "source", "noscript", "input", "select", "textarea"}
VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta",
        "param", "source", "track", "wbr"}


class _Preflight(HTMLParser):
    """Bound source markup before HTML5 tree construction, then check repaired tree."""

    def __init__(self):
        super().__init__()
        self.stack = []
        self.count = 0

    def handle_starttag(self, tag, attrs):
        self.count += 1
        if tag not in VOID:
            self.stack.append(tag)
        if self.count > MAX_NODES or len(self.stack) > MAX_DEPTH:
            raise PreparationError("HTML structure exceeds preparation limits")

    def handle_endtag(self, tag):
        if tag in self.stack:
            del self.stack[len(self.stack)-1-self.stack[::-1].index(tag):]


def _text(parts):
    return " ".join("".join(parts).split())


def _tag(node):
    return node.tag.rsplit("}", 1)[-1] if isinstance(node.tag, str) else "comment"


def _kind(node):
    if node.tag == "li":
        return "list_item"
    if node.tag in {"h1", "h2", "h3", "h4", "h5", "h6"}:
        return "heading"
    if node.tag == "div":
        styled = [n for n in node.iter() if (n.text or "").strip()]
        if styled and all(re.search(r"font-weight:\s*(bold|[6-9]00)", n.get("style", "")) or
                          n.tag in ("strong", "b") for n in styled):
            return "styled_heading"
    return "paragraph"


class Reader:
    def __init__(self):
        self.slots = 0
        self.blocks = []
        self.images = []
        self.issues = []
        self.ignored = Counter()
        self.tables = 0
        self.pending = []
        self.kind = "paragraph"

    def reserve(self, count):
        self.slots += count
        if self.slots > MAX_SLOTS:
            raise PreparationError("expanded grid exceeds preparation limits")

    def issue(self, location, reason):
        self.issues.append(dict(location=location, reason=reason))

    @staticmethod
    def hidden(node):
        style = re.sub(r"\s", "", node.get("style", "").lower())
        return "hidden" in node.attrib or "display:none" in style or "visibility:hidden" in style

    def skip_hidden(self, node, location):
        self.ignored["hidden"] += 1
        if _text(node.itertext()) or node.find(".//img") is not None:
            self.issue(location, "hidden_content")

    def exclude(self, node, location):
        tag = _tag(node)
        if tag in SKIP or tag == "comment":
            self.ignored[tag] += 1
        elif tag in UNSUPPORTED:
            raise PreparationError("unsupported embedded content")
        elif self.hidden(node):
            self.skip_hidden(node, location)
        else:
            return False
        return True

    def image(self, node, parent):
        iid = f"i{len(self.images)+1}"
        self.images.append(dict(id=iid, parent=parent, src=node.get("src"), alt=node.get("alt"),
                                srcset=node.get("srcset"), available=False))
        self.issue(iid, "image_unavailable")
        return f" [{iid}] "

    def inline(self, node, cid):
        parts = []
        def walk(el):
            if el.tag == "img":
                parts.append(self.image(el, cid))
                return
            if el.tag in BLOCKS or el.tag == "br":
                parts.append("\n")
            parts.append(el.text or "")
            for child in el:
                if not self.exclude(child, cid):
                    walk(child)
                parts.append(child.tail or "")
            if el.tag in BLOCKS:
                parts.append("\n")
        walk(node)
        return "\n".join(" ".join(line.split()) for line in "".join(parts).splitlines() if line.strip())

    def flush(self):
        text = _text(self.pending)
        if text:
            self.blocks.append(dict(id=f"b{len(self.blocks)+1}", kind=self.kind, text=text))
        self.pending.clear()

    def table(self, node):
        for group in node:
            if group.tag in {"thead", "tbody", "tfoot", "col", "colgroup", "caption"} and self.hidden(group):
                raise PreparationError("unsupported hidden table group")
        if node.find(".//table") is not None:
            raise PreparationError("nested table cannot be represented faithfully")
        self.tables += 1
        tid = f"t{self.tables}"
        captions = [self.inline(n, tid) for n in node.findall("caption")]
        cells, matrix = grid(node, self, tid)
        table = dict(id=tid, kind="table", captions=captions, cells=cells, grid=matrix)
        link_columns(table, self.issue)
        table["preceding"] = [b["id"] for b in self.blocks[-4:] if b["kind"] != "table"]
        self.blocks.append(table)

    def walk(self, node):
        if self.exclude(node, f"after-block-{len(self.blocks)}"):
            return
        if node.tag == "table":
            self.flush()
            self.table(node)
            return
        if node.tag == "img":
            self.pending.append(self.image(node, f"b{len(self.blocks)+1}"))
            return
        if node.tag == "br":
            self.flush()
            return
        block = node.tag in BLOCKS
        previous = self.kind
        if block:
            self.flush()
            self.kind = _kind(node)
        self.pending.append(node.text or "")
        for child in node:
            self.walk(child)
            self.pending.append(child.tail or "")
        if block:
            self.flush()
            self.kind = previous

    def read(self, raw):
        try:
            check = _Preflight()
            check.feed(raw.decode("latin1"))
            check.close()
            parser = html5lib.HTMLParser(namespaceHTMLElements=False)
            root = parser.parse(raw, default_encoding="utf-8")
            encoding = parser.tokenizer.stream.charEncoding[0]
            decoded, _ = encoding.codec_info.decode(raw, "strict")
            if "\x00" in decoded:
                raise PreparationError("invalid null character in HTML")
        except PreparationError:
            raise
        except (UnicodeError, LookupError, AssertionError, RecursionError, ValueError):
            raise PreparationError("invalid HTML encoding or structure") from None
        stack = [(root, 1)]
        count = 0
        while stack:
            node, depth = stack.pop()
            count += 1
            if count > MAX_NODES or depth > MAX_DEPTH:
                raise PreparationError("HTML tree exceeds preparation limits")
            stack.extend((child, depth+1) for child in node)
        self.ignored["head"] = 1
        self.walk(root.find("body"))
        self.flush()
        if not self.blocks or self.tables != sum(1 for _ in root.iter("table")):
            raise PreparationError("missing readable body or unsupported hidden table")
        for i, block in enumerate(self.blocks):
            if block["kind"] == "table":
                block["following"] = [b["id"] for b in self.blocks[i+1:i+5] if b["kind"] != "table"]
        return dict(blocks=self.blocks, images=self.images, unresolved=self.issues,
                    coverage=dict(encoding=encoding.name, blocks=len(self.blocks), tables=self.tables,
                                  images=len(self.images), ignored=dict(self.ignored),
                                  html_warnings=dict(Counter(code for _, code, _ in parser.errors))))
