"""
client.py — Low-level Binance Futures Testnet REST client.

Handles:
  - HMAC-SHA256 request signing
  - Timestamp + recvWindow injection
  - HTTP execution with retries
  - Structured logging of every request & response
"""

import hashlib
import hmac
import logging
import time
from typing import Any, Dict, Optional
from urllib.parse import urlencode

import httpx

logger = logging.getLogger("trading_bot.client")

BASE_URL = "https://testnet.binancefuture.com"
DEFAULT_RECV_WINDOW = 5000
MAX_RETRIES = 3
RETRY_BACKOFF = 1.5  # seconds


class BinanceAPIError(Exception):
    """Wraps an error response from Binance."""

    def __init__(self, status_code: int, code: int, message: str):
        self.status_code = status_code
        self.code = code
        self.message = message
        super().__init__(f"Binance API error {code}: {message} (HTTP {status_code})")


class BinanceClient:
    def __init__(self, api_key: str, api_secret: str, base_url: str = BASE_URL):
        self.api_key = api_key
        self.api_secret = api_secret
        self.base_url = base_url.rstrip("/")
        self._http = httpx.Client(
            timeout=10.0,
            headers={
                "X-MBX-APIKEY": self.api_key,
                "Content-Type": "application/x-www-form-urlencoded",
            },
        )

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _sign(self, params: Dict[str, Any]) -> str:
        query_string = urlencode(params)
        signature = hmac.new(
            self.api_secret.encode("utf-8"),
            query_string.encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()
        return signature

    def _request(
        self,
        method: str,
        endpoint: str,
        params: Optional[Dict[str, Any]] = None,
        signed: bool = False,
    ) -> Dict[str, Any]:
        params = params or {}

        if signed:
            params["timestamp"] = int(time.time() * 1000)
            params["recvWindow"] = DEFAULT_RECV_WINDOW
            params["signature"] = self._sign(params)

        url = f"{self.base_url}{endpoint}"
        logger.debug("REQUEST  %s %s | params=%s", method.upper(), endpoint, params)

        last_exc: Optional[Exception] = None
        for attempt in range(1, MAX_RETRIES + 1):
            try:
                if method.upper() == "GET":
                    response = self._http.get(url, params=params)
                elif method.upper() == "POST":
                    response = self._http.post(url, data=params)
                elif method.upper() == "DELETE":
                    response = self._http.delete(url, params=params)
                else:
                    raise ValueError(f"Unsupported HTTP method: {method}")

                logger.debug(
                    "RESPONSE %s %s | status=%s body=%s",
                    method.upper(),
                    endpoint,
                    response.status_code,
                    response.text[:500],
                )

                data = response.json()

                if response.status_code != 200:
                    code = data.get("code", response.status_code)
                    msg = data.get("msg", response.text)
                    logger.error("API error | code=%s msg=%s", code, msg)
                    raise BinanceAPIError(response.status_code, code, msg)

                return data

            except (httpx.TimeoutException, httpx.NetworkError) as exc:
                logger.warning(
                    "Network error on attempt %d/%d: %s", attempt, MAX_RETRIES, exc
                )
                last_exc = exc
                if attempt < MAX_RETRIES:
                    time.sleep(RETRY_BACKOFF * attempt)

        raise ConnectionError(
            f"Failed after {MAX_RETRIES} attempts. Last error: {last_exc}"
        )

    # ------------------------------------------------------------------
    # Public API methods
    # ------------------------------------------------------------------

    def get_server_time(self) -> int:
        data = self._request("GET", "/fapi/v1/time")
        return data["serverTime"]

    def get_account(self) -> Dict[str, Any]:
        return self._request("GET", "/fapi/v2/account", signed=True)

    def get_exchange_info(self, symbol: Optional[str] = None) -> Dict[str, Any]:
        params = {}
        if symbol:
            params["symbol"] = symbol
        return self._request("GET", "/fapi/v1/exchangeInfo", params=params)

    def place_order(self, **order_params) -> Dict[str, Any]:
        """
        Place a new order. Pass all Binance order fields as keyword args.
        Required: symbol, side, type, quantity
        Optional: price, stopPrice, timeInForce, reduceOnly, ...
        """
        return self._request("POST", "/fapi/v1/order", params=order_params, signed=True)

    def get_order(self, symbol: str, order_id: int) -> Dict[str, Any]:
        return self._request(
            "GET",
            "/fapi/v1/order",
            params={"symbol": symbol, "orderId": order_id},
            signed=True,
        )

    def cancel_order(self, symbol: str, order_id: int) -> Dict[str, Any]:
        return self._request(
            "DELETE",
            "/fapi/v1/order",
            params={"symbol": symbol, "orderId": order_id},
            signed=True,
        )

    def close(self):
        self._http.close()

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()
