"""
src/api_client.py

REST API client for fetching exchange-rate data.

Why this file exists / what it demonstrates:
  - Consuming a REST API (requests, JSON)
  - Handling authentication (API key / Bearer token support, even though the
    public demo API used here doesn't require one)
  - Handling errors: timeouts, non-200 responses, malformed JSON
  - Retry logic with exponential backoff for transient connectivity issues

This is written the way you'd write a client for any third-party business
system API (CRM, ERP, payment gateway) -- the demo data source is an exchange
rate API, but the pattern is the same one used for the LLM API client in the
healthcare project.
"""

import time
import logging
import requests

import config

logger = logging.getLogger("financial_pipeline.api_client")


class APIClientError(Exception):
    """Raised when the API client fails after exhausting retries."""
    pass


class ExchangeRateAPIClient:
    """
    Thin client around the exchange-rate REST API.

    Supports optional API-key authentication (sent as a header) for APIs that
    require it -- the public Frankfurter API used by default does not, but
    swapping in an authenticated API (e.g. a paid forex/payments API) only
    requires setting EXCHANGE_RATE_API_KEY as an environment variable.
    """

    def __init__(self, base_url: str = None, api_key: str = None):
        self.base_url = base_url or config.EXCHANGE_RATE_API_BASE_URL
        self.api_key = api_key or config.API_KEY
        self.session = requests.Session()
        if self.api_key:
            self.session.headers.update({"Authorization": f"Bearer {self.api_key}"})

    def _request_with_retry(self, url: str, params: dict = None) -> dict:
        """
        Makes a GET request with exponential-backoff retry logic.
        Raises APIClientError if all retries are exhausted.
        """
        last_exception = None

        for attempt in range(1, config.API_MAX_RETRIES + 1):
            try:
                logger.debug(f"Requesting {url} (attempt {attempt}/{config.API_MAX_RETRIES})")
                response = self.session.get(url, params=params, timeout=config.API_TIMEOUT_SECONDS)
                response.raise_for_status()
                return response.json()

            except requests.exceptions.Timeout as exc:
                last_exception = exc
                logger.warning(f"Timeout on attempt {attempt} for {url}")

            except requests.exceptions.HTTPError as exc:
                last_exception = exc
                logger.warning(f"HTTP error on attempt {attempt} for {url}: {exc}")
                # Don't retry on client errors (4xx) other than 429 (rate limit)
                if response is not None and response.status_code < 500 and response.status_code != 429:
                    raise APIClientError(f"Non-retryable client error: {exc}") from exc

            except requests.exceptions.ConnectionError as exc:
                last_exception = exc
                logger.warning(f"Connection error on attempt {attempt} for {url}")

            except ValueError as exc:
                # response.json() failed to parse -- malformed payload
                last_exception = exc
                logger.error(f"Malformed JSON response from {url}: {exc}")
                raise APIClientError(f"Malformed JSON response: {exc}") from exc

            if attempt < config.API_MAX_RETRIES:
                backoff = config.API_RETRY_BACKOFF_SECONDS ** attempt
                logger.info(f"Retrying in {backoff}s...")
                time.sleep(backoff)

        raise APIClientError(
            f"Failed to fetch {url} after {config.API_MAX_RETRIES} attempts: {last_exception}"
        )

    def get_latest_rates(self, base_currency: str = "EUR") -> dict:
        """
        Fetches the latest exchange rates for the given base currency.
        Returns a dict like {"USD": 1.08, "GBP": 0.86, ...}
        """
        url = f"{self.base_url}/latest"
        try:
            data = self._request_with_retry(url, params={"from": base_currency})
            return data.get("rates", {})
        except APIClientError as exc:
            logger.error(f"Could not retrieve exchange rates: {exc}")
            # Fail soft: return empty dict so the pipeline can continue and
            # flag affected transactions rather than crashing entirely.
            return {}
