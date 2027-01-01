"""Offline release preparation with small synthetic tables."""
from hashlib import sha256
import json

import pytest

from finbot_earnings.preparation import (
    PROFILE, PreparationError, prepare, reference, resolve, render,
)


def source(raw):
    return dict(source_id="0000000001-26-000001/a.htm", accession="0000000001-26-000001",
                release="https://www.sec.gov/Archives/edgar/data/1/000000000126000001/a.htm",
                cik="0000000001", exhibit="EX-99", accepted_utc="2026-01-01T00:00:00Z",
                sha256=sha256(raw).hexdigest(), downloaded_bytes=len(raw))


def document(html):
    raw = html.encode()
    return prepare(source(raw), raw, PROFILE)


def test_nested_periods_and_row_groups():
    html = """<div>(in millions)</div><table>
    <tr><td></td><td colspan=4>Three months ended</td><td colspan=2>Six months ended</td></tr>
    <tr><td></td><td colspan=2>2025</td><td colspan=2>2024</td><td colspan=2>2025</td></tr>
    <tr><td>Reported</td></tr>
    <tr><td>Sales</td><td>$</td><td>25.00</td><td colspan=2>19</td><td colspan=2>48</td></tr>
    <tr><td>Adjusted</td></tr><tr><td>Sales</td><td colspan=2>27</td></tr></table>"""
    doc = document(html)
    assert doc == json.loads(json.dumps(document(html)))
    cells = resolve(doc, reference(doc, "t1.r4.c3"))
    assert cells["target"]["text"] == "25.00"
    assert [x["text"] for x in cells["headers"]] == ["Three months ended", "2025"]
    assert cells["label"]["text"] == "Sales"
    assert cells["section"]["text"] == "Reported"
    assert cells["symbols"][0]["text"] == "$"
    assert resolve(doc, reference(doc, "t1.r6.c2"))["section"]["text"] == "Adjusted"
    assert resolve(doc, reference(doc, "t1.r4.c5"))["headers"][0]["text"] == "Six months ended"
    assert "(in millions)" in render(doc)


def test_outlook_ranges():
    doc = document("""<table><tr><td></td><td colspan=2>Q2 guidance</td></tr>
    <tr><td></td><td>GAAP</td><td>Non-GAAP</td></tr>
    <tr><td>Revenue</td><td>$10.11 - $10.16 billion</td><td></td></tr></table>""")
    assert [c["text"] for c in resolve(doc, reference(doc, "t1.r3.c2"))["headers"]] == [
        "Q2 guidance", "GAAP"]
    assert "$10.11 - $10.16 billion" in render(doc)


def test_scope_between_period_and_year():
    doc = document("""<table><tr><td></td><td colspan=2>Three months ended</td></tr>
    <tr><td></td><td>International</td><td>Consolidated</td></tr>
    <tr><td></td><td>2025</td><td>2025</td></tr>
    <tr><td>Revenue</td><td>12</td><td>43</td></tr></table>""")
    assert [h["text"] for h in resolve(doc, reference(doc, "t1.r4.c3"))["headers"]] == [
        "Three months ended", "Consolidated", "2025"]


def test_side_by_side_and_hidden():
    doc = document("""<table><tr><td colspan=5>Three months ended</td></tr>
    <tr><td></td><td>2025</td><td style="display: none"></td><td></td><td colspan=2>2025</td></tr>
    <tr><td>Operating profit</td><td>200</td><td>Margin</td><td>10</td><td>%</td></tr></table>""")
    cell = resolve(doc, reference(doc, "t1.r3.c4"))
    assert cell["label"]["text"] == "Margin"
    assert cell["headers"][-1]["id"] == "t1.r2.c5"
    assert cell["symbols"][0]["text"] == "%"
    assert doc["coverage"]["ignored"]["hidden"] == 1


def test_ambiguous_parent_keeps_leaf():
    doc = document("""<table><tr><td>Q2</td><td></td><td>% change</td></tr>
    <tr><td></td><td>2025</td><td>Reported</td></tr>
    <tr><td>Sales</td><td>100</td><td>3%</td></tr></table>""")
    assert doc["unresolved"] == [dict(location="t1.r3.c2", reason="incomplete_header_path")]
    assert [h["text"] for h in resolve(doc, reference(doc, "t1.r3.c2"))["headers"]] == ["2025"]


def test_reading_order_images_and_footnotes():
    doc = document("""<h2>Overview</h2><p>Before<script>bad()</script>after <b>sales</b><sup>1</sup>.</p>
    <ul><li>same</li><li>same</li></ul><div hidden>private</div>
    <table><caption>Highlights</caption><tr><td rowspan=2>long</td>
    <td>note <img src="https://example.test/no" alt="chart"></td></tr>
    <tr><td>Details</td></tr></table><p>1. Note</p>""")
    assert "bad()" not in render(doc) and "private" not in render(doc)
    assert [b["kind"] for b in doc["blocks"]] == [
        "heading", "paragraph", "list_item", "list_item", "table", "paragraph"]
    assert doc["blocks"][1]["text"] == "Beforeafter sales1."
    assert doc["blocks"][2]["id"] != doc["blocks"][3]["id"]
    assert doc["blocks"][4]["grid"][1] == ["t1.r1.c1", "t1.r2.c1"]
    assert doc["blocks"][4]["captions"] == ["Highlights"]
    assert {i["reason"] for i in doc["unresolved"]} == {
        "no_clear_data_boundary", "hidden_content", "image_unavailable"}
    assert resolve(doc, reference(doc, "i1"))["target"]["parent"] == "t1.r1.c2"
    assert resolve(doc, reference(doc, "b6"))["target"]["text"] == "1. Note"


@pytest.mark.parametrize("key", ["id", "sha256", "source_id", "profile", "version"])
def test_bad_reference(key):
    doc = document("<p>a</p>")
    with pytest.raises(PreparationError):
        resolve(doc, {**reference(doc, "b1"), key: "other"})


@pytest.mark.parametrize("raw", [
    b'<meta charset="UTF-8"><div>\xff</div>', b'<p>x<iframe></iframe></p>',
    b'<table><tr><td colspan=99999999999>1</td></tr></table>',
    b'<table><tr><td><table><tr><td>x</td></tr></table></td></tr></table>',
    b'<div>'*101, b'x'*(2*1024*1024+1), b'<script>run()</script>',
    b'<table>'+b'<tr><td colspan=512>x</td></tr>'*400+b'</table>',
])
def test_unsupported_or_excessive(raw):
    with pytest.raises(PreparationError):
        prepare(source(raw), raw, PROFILE)


def test_integrity():
    with pytest.raises(PreparationError):
        prepare(source(b"abcd"), b"dcba", PROFILE)
    with pytest.raises(PreparationError):
        prepare(source(b"abcd"), b"abcd", "next-profile")


def test_year_and_month_are_both_required_for_distinct_balances():
    doc = document("""<table><tr><td></td><td>July 31,</td><td>January 31,</td></tr>
    <tr><td>Millions</td><td>2025</td><td>2025</td></tr>
    <tr><td>Cash</td><td>11</td><td>10</td></tr></table>""")
    for col, date in [(2, "July 31,"), (3, "January 31,")]:
        c = resolve(doc, reference(doc, f"t1.r3.c{col}"))
        assert [h["text"] for h in c["headers"]] == [date, "2025"]


def test_wider_header_below_dates():
    doc = document("""<table><tr><td></td><td>2025</td><td>2024</td></tr>
    <tr><td>Region</td><td colspan=2>Operating expenses</td></tr>
    <tr><td>GAAP</td><td>25</td><td>26</td></tr></table>""")
    c = resolve(doc, reference(doc, "t1.r3.c2"))
    assert [h["text"] for h in c["headers"]] == ["2025", "Operating expenses"]


@pytest.mark.parametrize("text", ["<div>null\x00</div>",
    "<table><tbody hidden><tr><td>invisible</td></tr></tbody></table>"])
def test_unsupported_content_rejected(text):
    with pytest.raises(PreparationError):
        document(text)


def test_matching_total_closes_section_after_its_own_row():
    doc = document("""<table>
    <tr><td></td><td>Quarter ended 2025</td></tr>
    <tr><td>Operating expenses (1)(2):</td></tr>
    <tr><td>General expenses</td><td>10</td></tr>
    <tr><td>Total other costs</td><td>25</td></tr>
    <tr><td>Total operating expenses</td><td>41</td></tr>
    <tr><td>Diluted net income per share</td><td>1.25</td></tr>
    <tr><td>Adjusted:</td></tr>
    <tr><td>Diluted net income per share</td><td>1.62</td></tr></table>""")
    def section(row):
        return resolve(doc, reference(doc, f"t1.r{row}.c2"))["section"]
    for row in (3, 4, 5):
        assert section(row)["id"] == "t1.r2.c1"
    assert section(6) is None
    assert section(8)["id"] == "t1.r7.c1"
