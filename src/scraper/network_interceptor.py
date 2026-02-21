"""Extract ticket data from TM's DOM elements.

TM renders ticket data directly into the page via Next.js SSR.
No network interception needed — we scrape the quick-picks list
elements that contain section, row, price, and fee breakdowns.
"""

import re
import time
from dataclasses import dataclass, field

from seleniumbase import Driver

from src.monitoring.logger import log


@dataclass
class CapturedOffer:
    """A single parsed ticket offer from TM's DOM."""
    section: str
    row: str
    seat_from: str
    seat_to: str
    qty: int
    total_price: float
    list_price: float
    face_value: float
    currency: str
    total_fees: float
    inventory_type: str
    seller_notes: str
    offer_id: str
    listing_id: str


# JS that extracts all ticket data from the DOM quick-picks list
_JS_EXTRACT_TICKETS = """
(function() {
    // Get ALL quick-pick ticket items (both primary and resale)
    var selectors = [
        '[data-bdd="quick-picks-list-item"]',
        '[data-bdd="quick-picks-list-item-resale"]'
    ];
    
    var items = [];
    selectors.forEach(function(sel) {
        document.querySelectorAll(sel).forEach(function(el) {
            items.push(el);
        });
    });
    
    var results = [];
    items.forEach(function(el) {
        var price = el.getAttribute('data-price') || '';
        var index = el.getAttribute('data-index') || '';
        var bdd = el.getAttribute('data-bdd') || '';
        var text = el.textContent || '';
        var offerId = el.getAttribute('data-offer-id') || el.getAttribute('data-offerid') || '';
        var listingId = el.getAttribute('data-listing-id') || el.getAttribute('data-listingid') || '';
        
        // Also try to find offer/listing IDs in child elements or data attributes
        var allAttrs = {};
        for (var i = 0; i < el.attributes.length; i++) {
            var attr = el.attributes[i];
            if (attr.name.startsWith('data-')) {
                allAttrs[attr.name] = attr.value;
            }
        }
        
        // Try to get more detailed info from nested elements
        var sectionEl = el.querySelector('[data-bdd*="section"], .section-name');
        var rowEl = el.querySelector('[data-bdd*="row"], .row-name');
        var seatsEl = el.querySelector('[data-bdd*="seat"], .seat-range');
        var qtyEl = el.querySelector('[data-bdd*="quantity"], .ticket-quantity');
        
        results.push({
            price: price,
            index: index,
            bdd: bdd,
            text: text.substring(0, 500),
            offerId: offerId,
            listingId: listingId,
            dataAttrs: allAttrs,
            sectionText: sectionEl ? sectionEl.textContent.trim() : '',
            rowText: rowEl ? rowEl.textContent.trim() : '',
            seatsText: seatsEl ? seatsEl.textContent.trim() : '',
            qtyText: qtyEl ? qtyEl.textContent.trim() : ''
        });
    });
    
    return results;
})();
"""

# JS to scroll through quick-picks to load more items
_JS_LOAD_MORE = """
(function() {
    // Find the quick-picks scrollable container and scroll it
    var container = document.querySelector('[data-bdd="quick-picks-list"]') 
                 || document.querySelector('.quick-picks-list');
    if (container) {
        container.scrollTop = container.scrollHeight;
        return 'scrolled';
    }
    // Also try scrolling the page itself
    window.scrollTo(0, document.body.scrollHeight);
    return 'page-scrolled';
})();
"""


@dataclass
class NetworkInterceptor:
    """Extracts ticket data directly from TM's DOM elements.

    TM renders tickets server-side via Next.js. The quick-picks list
    contains section, row, price, and fee data in DOM attributes
    and text content.
    """
    driver: Driver
    offers: list[CapturedOffer] = field(default_factory=list)

    def enable(self) -> None:
        """No-op — DOM scraping doesn't need pre-navigation setup."""
        log.debug("DOM-based ticket extractor ready")

    def disable(self) -> None:
        """No-op."""
        pass

    def inject_now(self) -> None:
        """No-op — DOM scraping doesn't need injection."""
        pass

    def poll_and_parse(self, timeout_s: float = 20.0) -> list[CapturedOffer]:
        """Poll the DOM for ticket elements until found or timeout.

        Smart early exit after 8s if:
        - Page is a 404
        - Page loaded but has no quick-pick ticket elements
        - Page has no data-bdd attributes (not an event page)
        """
        start = time.time()
        poll_interval = 1.0
        checked_early_exit = False

        while time.time() - start < timeout_s:
            self._extract_from_dom()

            if self.offers:
                log.info(
                    f"Extracted {len(self.offers)} offers from DOM "
                    f"in {time.time() - start:.1f}s"
                )
                return list(self.offers)

            # After 8s, check if we should bail early
            elapsed = time.time() - start
            if elapsed > 8 and not checked_early_exit:
                checked_early_exit = True
                try:
                    info = self.driver.execute_script("""
                        return {
                            title: document.title || '',
                            bodyLen: document.body ? document.body.innerHTML.length : 0,
                            qp: document.querySelectorAll('[data-bdd="quick-picks-list-item"], [data-bdd="quick-picks-list-item-resale"]').length,
                            bdd: document.querySelectorAll('[data-bdd]').length
                        };
                    """)
                    title = info.get('title', '')
                    body_len = info.get('bodyLen', 0)
                    qp = info.get('qp', 0)
                    bdd = info.get('bdd', 0)

                    # 404 page
                    if '404' in title or 'not found' in title.lower():
                        log.info(f"404 page detected. Skipping.")
                        return []

                    # Page loaded (>100KB) but no ticket elements
                    if body_len > 100000 and qp == 0:
                        log.info(
                            f"Page loaded ({title[:40]}) with {bdd} elements but 0 tickets. "
                            f"Skipping after {elapsed:.1f}s."
                        )
                        return []
                except Exception:
                    pass

            time.sleep(poll_interval)

        log.warning(f"Timeout after {timeout_s}s. No ticket elements found.")
        return []

    def _extract_from_dom(self) -> None:
        """Extract ticket data from the DOM quick-picks elements."""
        try:
            # Debug: check page state
            page_info = self.driver.execute_script("""
                return {
                    title: document.title,
                    url: window.location.href,
                    quickPicks: document.querySelectorAll('[data-bdd="quick-picks-list-item"], [data-bdd="quick-picks-list-item-resale"]').length,
                    dataBdd: document.querySelectorAll('[data-bdd]').length,
                    bodyLen: document.body ? document.body.innerHTML.length : 0
                };
            """)
            log.debug(f"Page state: title='{page_info.get('title', '')[:60]}' qp={page_info.get('quickPicks')} bdd={page_info.get('dataBdd')} bodyLen={page_info.get('bodyLen')}")
            
            items = self.driver.execute_script("""
                var elements = document.querySelectorAll('[data-bdd="quick-picks-list-item"], [data-bdd="quick-picks-list-item-resale"]');
                var results = [];
                for (var i = 0; i < elements.length; i++) {
                    var el = elements[i];
                    results.push({
                        price: el.getAttribute('data-price') || '',
                        index: el.getAttribute('data-index') || '',
                        bdd: el.getAttribute('data-bdd') || '',
                        text: el.textContent.substring(0, 500).trim(),
                        offerId: el.getAttribute('data-offer-id') || el.getAttribute('data-offerid') || '',
                        listingId: el.getAttribute('data-listing-id') || el.getAttribute('data-listingid') || ''
                    });
                }
                return results;
            """)
            
            log.debug(f"JS extraction returned {len(items) if items else 0} items")
            
        except Exception as e:
            log.warning(f"DOM extraction failed: {e}")
            return

        if not items:
            return

        log.debug(f"Found {len(items)} raw ticket elements in DOM")

        for item in items:
            try:
                offer = self._parse_dom_item(item)
                if offer:
                    self.offers.append(offer)
            except Exception as e:
                log.debug(f"Failed to parse DOM item: {e}")

    def _parse_dom_item(self, item: dict) -> CapturedOffer | None:
        """Parse a single DOM ticket element into a CapturedOffer."""
        text = item.get("text", "")
        price_str = item.get("price", "")
        bdd = item.get("bdd", "")

        if not text or not price_str:
            return None

        # Determine type
        is_resale = "resale" in bdd.lower() or "resale" in text.lower()
        inventory_type = "resale" if is_resale else "primary"

        # Parse price: "CA $287.98" or "$287.98"
        currency, total_price = self._parse_price(price_str)

        # Parse section and row from text
        # Pattern: "Sec 107 • Row 23" or "Section 107 • Row 23"
        section, row = self._parse_section_row(text)

        # Parse fee breakdown from text
        # Pattern: "(CA $242.00 + CA $45.98 fees, including taxes)"
        # or "($242.00 + $45.98 fees)"
        list_price, total_fees = self._parse_fees(text, total_price, currency)

        # Try to get seat info
        seats_text = item.get("seatsText", "")
        seat_from, seat_to = self._parse_seats(seats_text or text)

        # Qty (default 1 for quick-picks, each row is typically 1 ticket)
        qty = 1
        qty_text = item.get("qtyText", "")
        if qty_text:
            nums = re.findall(r'\d+', qty_text)
            if nums:
                qty = int(nums[0])

        offer_id = item.get("offerId", "")
        listing_id = item.get("listingId", "")

        return CapturedOffer(
            section=section,
            row=row,
            seat_from=seat_from,
            seat_to=seat_to,
            qty=qty,
            total_price=total_price,
            list_price=list_price,
            face_value=0.0,
            currency=currency,
            total_fees=round(total_fees, 2),
            inventory_type=inventory_type,
            seller_notes="",
            offer_id=offer_id,
            listing_id=listing_id,
        )

    @staticmethod
    def _parse_price(price_str: str) -> tuple[str, float]:
        """Parse 'CA $287.98' or '$287.98' into (currency, amount)."""
        currency = "USD"
        if "CA" in price_str:
            currency = "CAD"
        elif "£" in price_str:
            currency = "GBP"
        elif "€" in price_str:
            currency = "EUR"

        nums = re.findall(r'[\d,]+\.?\d*', price_str.replace(",", ""))
        if nums:
            return currency, float(nums[0])
        return currency, 0.0

    @staticmethod
    def _parse_section_row(text: str) -> tuple[str, str]:
        """Parse section and row from text like 'Sec 107 • Row 23'."""
        section = "N/A"
        row = "N/A"

        # Section patterns
        sec_match = re.search(r'(?:Sec(?:tion)?\.?\s*)(\S+)', text, re.IGNORECASE)
        if sec_match:
            section = sec_match.group(1).strip()

        # Row patterns - capture only digits (e.g., "Row 23" but NOT "23V" from "23Verified")
        row_match = re.search(r'Row\s*(\d+)', text, re.IGNORECASE)
        if row_match:
            row = row_match.group(1).strip()

        # GA pattern
        if "General Admission" in text or "GA" in text.split():
            section = "GA"
            row = "GA"

        return section, row

    @staticmethod
    def _parse_fees(text: str, total_price: float, currency: str) -> tuple[float, float]:
        """Parse fee breakdown from text like '($242.00 + $45.98 fees)'.

        Returns (list_price, total_fees).
        """
        # Look for pattern: (price + fees)
        # e.g., "(CA $242.00 + CA $45.98 fees, including taxes)"
        fee_pattern = re.search(
            r'\(.*?[\$£€]\s*([\d,]+\.?\d*)\s*\+\s*.*?[\$£€]\s*([\d,]+\.?\d*)\s*fees',
            text, re.IGNORECASE
        )
        if fee_pattern:
            list_price = float(fee_pattern.group(1).replace(",", ""))
            fees = float(fee_pattern.group(2).replace(",", ""))
            return list_price, fees

        # If no fee breakdown found, assume total = list
        return total_price, 0.0

    @staticmethod
    def _parse_seats(text: str) -> tuple[str, str]:
        """Parse seat range from text like 'Seats 1-4' or 'Seat 5'."""
        seat_match = re.search(r'Seats?\s*(\d+)\s*[-–]\s*(\d+)', text, re.IGNORECASE)
        if seat_match:
            return seat_match.group(1), seat_match.group(2)

        seat_single = re.search(r'Seats?\s*(\d+)', text, re.IGNORECASE)
        if seat_single:
            return seat_single.group(1), seat_single.group(1)

        return "", ""
