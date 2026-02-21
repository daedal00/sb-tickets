"""Tests for data validation before S3 upload."""

from src.data.validators import validate_compact_listings, _is_parking


class TestIsParking:
    def test_parking_section(self):
        assert _is_parking({"s": "Parking Lot A", "r": "", "n": ""})

    def test_parking_row(self):
        assert _is_parking({"s": "100", "r": "PARK1", "n": ""})

    def test_parking_note(self):
        assert _is_parking({"s": "100", "r": "A", "n": "Parking Pass"})

    def test_not_parking(self):
        assert not _is_parking({"s": "100", "r": "A", "n": ""})

    def test_case_insensitive(self):
        assert _is_parking({"s": "PARKING", "r": "", "n": ""})


class TestValidateCompactListings:
    def _valid_listing(self, **overrides):
        base = {
            "s": "103",
            "r": "A",
            "p": 100.0,
            "id": 1,
            "n": "",
            "nb": "",
            "sm": 1,
            "ihd": "",
            "ss": 1,
            "se": 4,
        }
        base.update(overrides)
        return base

    def test_valid_passes(self):
        listings = [self._valid_listing()]
        result = validate_compact_listings(listings, "E001")
        assert len(result) == 1

    def test_zero_price_filtered(self):
        listings = [self._valid_listing(p=0)]
        result = validate_compact_listings(listings, "E001")
        assert len(result) == 0

    def test_negative_price_filtered(self):
        listings = [self._valid_listing(p=-5)]
        result = validate_compact_listings(listings, "E001")
        assert len(result) == 0

    def test_excessive_price_filtered(self):
        listings = [self._valid_listing(p=150_000)]
        result = validate_compact_listings(listings, "E001")
        assert len(result) == 0

    def test_empty_section_filtered(self):
        listings = [self._valid_listing(s="")]
        result = validate_compact_listings(listings, "E001")
        assert len(result) == 0

    def test_start_greater_than_end_filtered(self):
        listings = [self._valid_listing(ss=10, se=5)]
        result = validate_compact_listings(listings, "E001")
        assert len(result) == 0

    def test_zero_seats_allowed(self):
        """Zero seats (unknown) should pass validation."""
        listings = [self._valid_listing(ss=0, se=0)]
        result = validate_compact_listings(listings, "E001")
        assert len(result) == 1

    def test_parking_filtered(self):
        listings = [self._valid_listing(s="Parking Lot A")]
        result = validate_compact_listings(listings, "E001")
        assert len(result) == 0

    def test_mixed_valid_invalid(self):
        listings = [
            self._valid_listing(p=100.0, s="103"),
            self._valid_listing(p=0, s="104"),
            self._valid_listing(p=50.0, s=""),
            self._valid_listing(p=75.0, s="105"),
        ]
        result = validate_compact_listings(listings, "E001")
        assert len(result) == 2
        assert result[0]["s"] == "103"
        assert result[1]["s"] == "105"

    def test_empty_listings(self):
        result = validate_compact_listings([], "E001")
        assert result == []

    def test_boundary_price_valid(self):
        listings = [self._valid_listing(p=0.01)]
        result = validate_compact_listings(listings, "E001")
        assert len(result) == 1

    def test_boundary_price_max(self):
        listings = [self._valid_listing(p=100_000)]
        result = validate_compact_listings(listings, "E001")
        assert len(result) == 1

    def test_just_over_max_price(self):
        listings = [self._valid_listing(p=100_001)]
        result = validate_compact_listings(listings, "E001")
        assert len(result) == 0
