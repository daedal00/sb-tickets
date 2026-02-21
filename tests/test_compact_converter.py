"""Tests for compact format conversion."""

from src.data.compact_converter import to_compact, to_compact_list, _strip_section_prefix


class TestStripSectionPrefix:
    def test_strip_section(self):
        assert _strip_section_prefix("Section 103") == "103"

    def test_strip_sec(self):
        assert _strip_section_prefix("Sec 103") == "103"

    def test_strip_sec_dot(self):
        assert _strip_section_prefix("Sec. 103") == "103"

    def test_no_prefix(self):
        assert _strip_section_prefix("GA") == "GA"

    def test_empty(self):
        assert _strip_section_prefix("") == ""

    def test_case_insensitive(self):
        assert _strip_section_prefix("SECTION 200") == "200"

    def test_section_with_letters(self):
        assert _strip_section_prefix("Section 103A") == "103A"


class TestToCompact:
    def test_basic_conversion(self):
        parsed = {
            "section": "Section 103",
            "row": "A",
            "price": 150.50,
            "listing_id": 12345,
            "note": "XFER",
            "delivery_type": "electronic",
            "in_hand_date": "2026-03-15",
            "seat_start": 1,
            "seat_end": 4,
        }
        compact = to_compact(parsed)
        assert compact == {
            "s": "103",
            "r": "A",
            "p": 150.50,
            "id": 12345,
            "n": "XFER",
            "nb": "",
            "sm": 1,
            "ihd": "2026-03-15",
            "ss": 1,
            "se": 4,
        }

    def test_mobile_delivery(self):
        parsed = {
            "section": "GA",
            "row": "",
            "price": 50.0,
            "listing_id": 99,
            "note": "",
            "delivery_type": "mobile",
            "in_hand_date": "",
            "seat_start": 0,
            "seat_end": 0,
        }
        compact = to_compact(parsed)
        assert compact["sm"] == 1

    def test_willcall_delivery(self):
        parsed = {
            "section": "Floor",
            "row": "1",
            "price": 200.0,
            "listing_id": 55,
            "note": "",
            "delivery_type": "willcall",
            "in_hand_date": "",
            "seat_start": 5,
            "seat_end": 6,
        }
        compact = to_compact(parsed)
        assert compact["sm"] == 4

    def test_unknown_delivery(self):
        parsed = {
            "section": "100",
            "row": "B",
            "price": 75.0,
            "listing_id": 1,
            "note": "",
            "delivery_type": "unknown_type",
            "in_hand_date": "",
            "seat_start": 0,
            "seat_end": 0,
        }
        compact = to_compact(parsed)
        assert compact["sm"] == 0

    def test_nb_always_empty(self):
        parsed = {
            "section": "200",
            "row": "C",
            "price": 100.0,
            "listing_id": 7,
            "note": "",
            "delivery_type": "",
            "in_hand_date": "",
            "seat_start": 0,
            "seat_end": 0,
        }
        compact = to_compact(parsed)
        assert compact["nb"] == ""


class TestToCompactList:
    def test_converts_multiple(self):
        listings = [
            {
                "section": "Section 1",
                "row": "A",
                "price": 100.0,
                "listing_id": 1,
                "note": "",
                "delivery_type": "electronic",
                "in_hand_date": "",
                "seat_start": 1,
                "seat_end": 2,
            },
            {
                "section": "Section 2",
                "row": "B",
                "price": 200.0,
                "listing_id": 2,
                "note": "XFER",
                "delivery_type": "mobile",
                "in_hand_date": "",
                "seat_start": 3,
                "seat_end": 4,
            },
        ]
        result = to_compact_list(listings)
        assert len(result) == 2
        assert result[0]["s"] == "1"
        assert result[1]["s"] == "2"

    def test_empty_list(self):
        assert to_compact_list([]) == []
