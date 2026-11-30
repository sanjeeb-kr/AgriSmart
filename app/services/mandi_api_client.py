# ==============================================================================
# MODULE: DHARUN INDIA MANDI HTTP API CLIENT
# ==============================================================================
# Communicates with https://api.dharun.dev/v1/mandi to fetch live APMC market data.
# Handles headers, retries with backoff, parameter encoding, and cleaning.
# ==============================================================================

import time
import logging
import urllib.request
import urllib.parse
import urllib.error
import json
from typing import List, Dict, Optional, Any

from app.config import settings
from app.services.mandi_clean import clean_record_fields

logger = logging.getLogger("agrismart.mandi_api")

BASE_API_URL = "https://api.dharun.dev/v1/mandi"


# ------------------------------------------------------------------------------
# Task 1: Mandi API Client Implementation
# ------------------------------------------------------------------------------
class MandiAPIClient:
    """HTTP client wrapper with retry logic for fetching live APMC market data."""
    def __init__(self, api_key: Optional[str] = None):
        self.api_key = api_key or getattr(settings, "DHARUN_API_KEY", "") or ""

    def _make_request(self, params: Dict[str, Any], retry_count: int = 3) -> Optional[Dict[str, Any]]:
        """Executes HTTP GET with authentication headers, timeout, and exponential backoff."""
        query_str = urllib.parse.urlencode({k: v for k, v in params.items() if v is not None and v != ""})
        url = f"{BASE_API_URL}?{query_str}" if query_str else BASE_API_URL

        headers = {
            "User-Agent": "AgriSmart/1.0 (Farm Advisory Platform)",
            "Accept": "application/json"
        }
        if self.api_key:
            headers["X-API-Key"] = self.api_key
            headers["Authorization"] = f"Bearer {self.api_key}"

        for attempt in range(1, retry_count + 1):
            try:
                req = urllib.request.Request(url, headers=headers)
                with urllib.request.urlopen(req, timeout=12) as response:
                    if response.status == 200:
                        raw = response.read().decode("utf-8")
                        return json.loads(raw)
                    else:
                        logger.warning(f"Dharun API status {response.status} on attempt {attempt}")
            except urllib.error.HTTPError as e:
                logger.warning(f"HTTPError {e.code} fetching {url} (attempt {attempt}): {e.reason}")
            except Exception as e:
                logger.warning(f"Network error fetching {url} (attempt {attempt}): {e}")

            if attempt < retry_count:
                time.sleep(attempt * 1.5)

        logger.error(f"Failed to fetch data from {url} after {retry_count} attempts.")
        return None

    def fetch_prices(
        self,
        commodity: Optional[str] = None,
        state: Optional[str] = None,
        district: Optional[str] = None,
        market: Optional[str] = None,
        fetch_date: Optional[str] = None,
        max_records: int = 500
    ) -> List[Dict[str, Any]]:
        """Fetches up to max_records and applies standardized cleaning rules to each record."""
        params = {
            "commodity": commodity,
            "state": state,
            "district": district,
            "market": market,
            "date": fetch_date,
            "limit": min(max_records, 1000)
        }

        resp = self._make_request(params)
        if not resp or "data" not in resp:
            return []

        raw_records = resp.get("data", [])
        cleaned_records = []

        for r in raw_records:
            cleaned = clean_record_fields(r)
            if cleaned:
                cleaned["source"] = "dharun_api"
                cleaned_records.append(cleaned)

        return cleaned_records


# ------------------------------------------------------------------------------
# Task 2: Global Singleton Client Instance
# ------------------------------------------------------------------------------
api_client = MandiAPIClient()
