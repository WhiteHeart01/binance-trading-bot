"""
orders.py — Order placement logic for Binance Futures Testnet.

Translates validated user inputs into API payloads and returns
structured OrderResult objects.
"""

import logging
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any, Dict, Optional

from .client import BinanceClient

logger = logging.getLogger("trading_bot.orders")


@dataclass
class OrderResult:
    success: bool
    order_id: Optional[int] = None
    client_order_id: Optional[str] = None
    symbol: Optional[str] = None
    side: Optional[str] = None
    order_type: Optional[str] = None
    status: Optional[str] = None
    orig_qty: Optional[str] = None
    executed_qty: Optional[str] = None
    avg_price: Optional[str] = None
    price: Optional[str] = None
    error: Optional[str] = None
    raw: Dict[str, Any] = field(default_factory=dict)

    def display(self) -> str:
        """Return a human-readable summary of the order result."""
        if self.success:
            lines = [
                "",
                "╔══════════════════════════════════════════╗",
                "║         ✅  ORDER PLACED SUCCESSFULLY     ║",
                "╚══════════════════════════════════════════╝",
                f"  Order ID       : {self.order_id}",
                f"  Client OID     : {self.client_order_id}",
                f"  Symbol         : {self.symbol}",
                f"  Side           : {self.side}",
                f"  Type           : {self.order_type}",
                f"  Status         : {self.status}",
                f"  Original Qty   : {self.orig_qty}",
                f"  Executed Qty   : {self.executed_qty}",
            ]
            if self.avg_price and self.avg_price != "0":
                lines.append(f"  Avg Fill Price : {self.avg_price}")
            if self.price and self.price != "0":
                lines.append(f"  Limit Price    : {self.price}")
            lines.append("")
        else:
            lines = [
                "",
                "╔══════════════════════════════════════════╗",
                "║          ❌  ORDER FAILED                 ║",
                "╚══════════════════════════════════════════╝",
                f"  Error: {self.error}",
                "",
            ]
        return "\n".join(lines)


def _build_payload(
    symbol: str,
    side: str,
    order_type: str,
    quantity: Decimal,
    price: Optional[Decimal] = None,
    stop_price: Optional[Decimal] = None,
) -> Dict[str, Any]:
    payload: Dict[str, Any] = {
        "symbol": symbol,
        "side": side,
        "type": order_type,
        "quantity": str(quantity),
    }

    if order_type == "LIMIT":
        payload["price"] = str(price)
        payload["timeInForce"] = "GTC"

    if order_type == "STOP":
        payload["price"] = str(price)          # limit price
        payload["stopPrice"] = str(stop_price) # trigger price
        payload["timeInForce"] = "GTC"

    if order_type == "STOP_MARKET":
        payload["stopPrice"] = str(stop_price)

    return payload


def place_order(
    client: BinanceClient,
    symbol: str,
    side: str,
    order_type: str,
    quantity: Decimal,
    price: Optional[Decimal] = None,
    stop_price: Optional[Decimal] = None,
) -> OrderResult:
    payload = _build_payload(symbol, side, order_type, quantity, price, stop_price)

    logger.info(
        "Placing %s %s order | symbol=%s qty=%s price=%s stop_price=%s",
        side,
        order_type,
        symbol,
        quantity,
        price,
        stop_price,
    )

    try:
        response = client.place_order(**payload)
        logger.info(
            "Order placed | id=%s status=%s execQty=%s avgPrice=%s",
            response.get("orderId"),
            response.get("status"),
            response.get("executedQty"),
            response.get("avgPrice"),
        )
        return OrderResult(
            success=True,
            order_id=response.get("orderId"),
            client_order_id=response.get("clientOrderId"),
            symbol=response.get("symbol"),
            side=response.get("side"),
            order_type=response.get("type"),
            status=response.get("status"),
            orig_qty=response.get("origQty"),
            executed_qty=response.get("executedQty"),
            avg_price=response.get("avgPrice"),
            price=response.get("price"),
            raw=response,
        )
    except Exception as exc:
        logger.error("Order placement failed: %s", exc)
        return OrderResult(success=False, error=str(exc), raw={})
