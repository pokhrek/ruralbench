from rb.common.parse import footnote_codes, parse_date, parse_number, row_hash, slugify
from rb.site.charts import fmt


def test_parse_number():
    assert parse_number("12.5") == 12.5
    assert parse_number("$27,416.63") == 27416.63
    assert parse_number("85%") == 85
    assert parse_number("-2.6") == -2.6
    for na in ("Not Available", "Not Applicable", "", None, "--", "Too few"):
        assert parse_number(na) is None  # never zero (WEB-5)


def test_parse_date():
    assert parse_date("01/01/2025") == "2025-01-01"
    assert parse_date("2025-12-31") == "2025-12-31"
    assert parse_date("garbage") is None


def test_footnotes():
    assert footnote_codes("1, 28") == ["1", "28"]
    assert footnote_codes("") == []


def test_slug():
    assert slugify("ST. JOSEPH'S Medical Center  Houston") == "st-joseph-s-medical-center-houston"
    assert slugify("") == "item"


def test_row_hash_ignores_stamps():
    a = {"x": 1, "y": "a"}
    assert row_hash(a) == row_hash({**a, "last_changed_run_id": "r1", "row_hash": "z"})
    assert row_hash(a) != row_hash({**a, "y": "b"})


def test_fmt():
    assert fmt(None) == "Not available"
    assert fmt(72, "percent") == "72%"
    assert fmt(3, "stars") == "3 stars"
    assert fmt(0.987, "ratio") == "0.99"
