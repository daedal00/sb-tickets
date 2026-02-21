"""Tests for TM consumer API response parsing."""

from src.data.tm_parser import parse_tm_listing, parse_tm_listings


class TestParseTmListing:
    def test_standard_offer_shape(self):
        """Test parsing the standard TM offer API response shape."""
        raw = {
            "area": {"name": "Section 103"},
            "row": "5",
            "priceLevels": [{"totalPrice": 150.00}],
            "listingId": "4165015174",
            "type": "resale",
            "deliveryType": "electronic",
            "seats": {"start": "1", "end": "2"},
            "quantity": 2,
        }
        result = parse_tm_listing(raw)
        assert result is not None
        assert result["section"] == "Section 103"
        assert result["row"] == "5"
        assert result["price"] == 150.00
        assert result["listing_id"] == 4165015174
        assert result["note"] == "XFER"
        assert result["delivery_type"] == "electronic"
        assert result["seat_start"] == 1
        assert result["seat_end"] == 2
        assert result["quantity"] == 2

    def test_direct_price_field(self):
        raw = {
            "section": "GA",
            "row": "",
            "totalPrice": 75.50,
            "offerId": "999",
            "type": "standard",
            "deliveryType": "mobile",
            "quantity": 1,
        }
        result = parse_tm_listing(raw)
        assert result["price"] == 75.50
        assert result["listing_id"] == 999
        assert result["note"] == ""

    def test_price_field_fallback(self):
        raw = {
            "section": "Floor",
            "row": "1",
            "price": 200.00,
            "id": "123",
            "type": "standard",
        }
        result = parse_tm_listing(raw)
        assert result["price"] == 200.00
        assert result["listing_id"] == 123

    def test_seats_available_array(self):
        raw = {
            "section": "100",
            "row": "A",
            "price": 50.0,
            "id": "1",
            "seatsAvailable": [5, 6, 7, 8],
        }
        result = parse_tm_listing(raw)
        assert result["seat_start"] == 5
        assert result["seat_end"] == 8

    def test_seat_from_to_fields(self):
        raw = {
            "section": "200",
            "row": "B",
            "price": 60.0,
            "id": "2",
            "seatFrom": "10",
            "seatTo": "12",
        }
        result = parse_tm_listing(raw)
        assert result["seat_start"] == 10
        assert result["seat_end"] == 12

    def test_resale_transfer_note(self):
        raw = {
            "section": "300",
            "row": "C",
            "price": 100.0,
            "id": "3",
            "type": "resale",
        }
        result = parse_tm_listing(raw)
        assert result["note"] == "XFER"

    def test_transfer_delivery_note(self):
        raw = {
            "section": "300",
            "row": "C",
            "price": 100.0,
            "id": "3",
            "type": "standard",
            "deliveryType": "transfer",
        }
        result = parse_tm_listing(raw)
        assert result["note"] == "XFER"

    def test_in_hand_date_parsing(self):
        raw = {
            "section": "100",
            "row": "A",
            "price": 50.0,
            "id": "1",
            "inHandDate": "2026-03-15T00:00:00Z",
        }
        result = parse_tm_listing(raw)
        assert result["in_hand_date"] == "2026-03-15"

    def test_missing_fields_defaults(self):
        raw = {}
        result = parse_tm_listing(raw)
        assert result is not None
        assert result["section"] == ""
        assert result["row"] == ""
        assert result["price"] == 0.0
        assert result["listing_id"] == 0
        assert result["seat_start"] == 0
        assert result["seat_end"] == 0

    def test_section_name_from_area(self):
        raw = {"area": {"name": "Floor Left"}, "price": 10.0, "id": "1"}
        result = parse_tm_listing(raw)
        assert result["section"] == "Floor Left"

    def test_section_name_field(self):
        raw = {"sectionName": "Section 405", "price": 10.0, "id": "1"}
        result = parse_tm_listing(raw)
        assert result["section"] == "Section 405"

    def test_pricing_nested_object(self):
        raw = {
            "section": "100",
            "row": "A",
            "pricing": {"total": 99.99},
            "id": "1",
        }
        result = parse_tm_listing(raw)
        assert result["price"] == 99.99


class TestParseTmListings:
    def test_parses_multiple(self):
        raw_listings = [
            {"section": "100", "row": "A", "price": 50.0, "id": "1"},
            {"section": "200", "row": "B", "price": 60.0, "id": "2"},
        ]
        result = parse_tm_listings(raw_listings)
        assert len(result) == 2

    def test_empty_list(self):
        assert parse_tm_listings([]) == []
