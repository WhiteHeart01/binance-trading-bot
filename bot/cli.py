"""
cli.py — Command-line interface for the Binance Futures Testnet trading bot.

Usage examples:
  python -m bot.cli place --symbol BTCUSDT --side BUY --type MARKET --quantity 0.01
  python -m bot.cli place --symbol BTCUSDT --side SELL --type LIMIT --quantity 0.01 --price 95000
  python -m bot.cli place --symbol BTCUSDT --side BUY --type STOP_MARKET --quantity 0.01 --stop-price 90000
  python -m bot.cli account
"""

import argparse
import json
import os
import sys
from decimal import Decimal

from .client import BinanceClient, BinanceAPIError
from .logging_config import setup_logging
from .orders import place_order
from .validators import (
    ValidationError,
    validate_order_type,
    validate_price,
    validate_quantity,
    validate_side,
    validate_stop_price,
    validate_symbol,
)


def _get_credentials() -> tuple[str, str]:
    """Read API key / secret from env vars or prompt the user."""
    api_key = os.environ.get("BINANCE_API_KEY", "").strip()
    api_secret = os.environ.get("BINANCE_API_SECRET", "").strip()

    if not api_key:
        api_key = input("Enter your Binance Testnet API Key: ").strip()
    if not api_secret:
        api_secret = input("Enter your Binance Testnet API Secret: ").strip()

    if not api_key or not api_secret:
        print("ERROR: API key and secret are required.", file=sys.stderr)
        sys.exit(1)

    return api_key, api_secret


# ──────────────────────────────────────────────────────────────────────────────
# Sub-command: place
# ──────────────────────────────────────────────────────────────────────────────

def cmd_place(args: argparse.Namespace, client: BinanceClient) -> int:
    """Validate inputs, summarise the request, then place the order."""
    logger = __import__("logging").getLogger("trading_bot.cli")

    try:
        symbol = validate_symbol(args.symbol)
        side = validate_side(args.side)
        order_type = validate_order_type(args.type)
        quantity = validate_quantity(args.quantity)
        price = validate_price(args.price, order_type)
        stop_price = validate_stop_price(args.stop_price, order_type)
    except ValidationError as exc:
        print(f"\n❌  Validation error: {exc}\n", file=sys.stderr)
        logger.error("Validation error: %s", exc)
        return 1

    # Print request summary
    print("\n┌─────────────── ORDER REQUEST SUMMARY ───────────────┐")
    print(f"│  Symbol      : {symbol:<36}│")
    print(f"│  Side        : {side:<36}│")
    print(f"│  Type        : {order_type:<36}│")
    print(f"│  Quantity    : {str(quantity):<36}│")
    if price:
        print(f"│  Price       : {str(price):<36}│")
    if stop_price:
        print(f"│  Stop Price  : {str(stop_price):<36}│")
    print("└──────────────────────────────────────────────────────┘\n")

    logger.info(
        "Order request | symbol=%s side=%s type=%s qty=%s price=%s stop=%s",
        symbol, side, order_type, quantity, price, stop_price,
    )

    result = place_order(
        client=client,
        symbol=symbol,
        side=side,
        order_type=order_type,
        quantity=quantity,
        price=price,
        stop_price=stop_price,
    )

    print(result.display())

    if args.json:
        print("Raw JSON response:")
        print(json.dumps(result.raw, indent=2))

    return 0 if result.success else 1


# ──────────────────────────────────────────────────────────────────────────────
# Sub-command: account
# ──────────────────────────────────────────────────────────────────────────────

def cmd_account(args: argparse.Namespace, client: BinanceClient) -> int:
    logger = __import__("logging").getLogger("trading_bot.cli")
    logger.info("Fetching account info")
    try:
        info = client.get_account()
        assets = [a for a in info.get("assets", []) if float(a.get("walletBalance", 0)) > 0]
        print("\n┌─────────────── ACCOUNT SUMMARY ──────────────────────┐")
        print(f"│  Total Wallet Balance (USD): {info.get('totalWalletBalance', 'N/A'):<23}│")
        print(f"│  Available Balance:          {info.get('availableBalance', 'N/A'):<23}│")
        print("├──────────────────────────────────────────────────────┤")
        print("│  Assets with balance:                                 │")
        for a in assets:
            line = f"  {a['asset']}: {a['walletBalance']}"
            print(f"│  {line:<52}│")
        print("└──────────────────────────────────────────────────────┘\n")
        if args.json:
            print(json.dumps(info, indent=2))
        return 0
    except BinanceAPIError as exc:
        print(f"\n❌  API error: {exc}\n", file=sys.stderr)
        logger.error("API error fetching account: %s", exc)
        return 1


# ──────────────────────────────────────────────────────────────────────────────
# Argument parser
# ──────────────────────────────────────────────────────────────────────────────

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="trading_bot",
        description="Binance Futures Testnet Trading Bot",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Market buy
  python -m bot.cli place --symbol BTCUSDT --side BUY --type MARKET --quantity 0.01

  # Limit sell
  python -m bot.cli place --symbol BTCUSDT --side SELL --type LIMIT --quantity 0.01 --price 95000

  # Stop-Market buy (bonus order type)
  python -m bot.cli place --symbol BTCUSDT --side BUY --type STOP_MARKET --quantity 0.01 --stop-price 80000

  # View account balances
  python -m bot.cli account
""",
    )
    parser.add_argument("--log-level", default="INFO", choices=["DEBUG", "INFO", "WARNING", "ERROR"])
    parser.add_argument("--json", action="store_true", help="Also print raw JSON response")

    sub = parser.add_subparsers(dest="command", required=True)

    # --- place sub-command ---
    place_p = sub.add_parser("place", help="Place a new futures order")
    place_p.add_argument("--symbol",     required=True, help="Trading pair, e.g. BTCUSDT")
    place_p.add_argument("--side",       required=True, choices=["BUY", "SELL"], help="BUY or SELL")
    place_p.add_argument("--type",       required=True,
                         choices=["MARKET", "LIMIT", "STOP_MARKET", "STOP"],
                         help="Order type")
    place_p.add_argument("--quantity",   required=True, help="Order quantity")
    place_p.add_argument("--price",      default=None,  help="Limit price (required for LIMIT/STOP)")
    place_p.add_argument("--stop-price", dest="stop_price", default=None,
                         help="Stop trigger price (required for STOP / STOP_MARKET)")

    # --- account sub-command ---
    sub.add_parser("account", help="Display account balances")

    return parser


# ──────────────────────────────────────────────────────────────────────────────
# Entry point
# ──────────────────────────────────────────────────────────────────────────────

def main() -> None:
    parser = build_parser()
    args = parser.parse_args()

    logger = setup_logging(args.log_level)
    logger.info("Trading bot started | command=%s", args.command)

    api_key, api_secret = _get_credentials()

    with BinanceClient(api_key=api_key, api_secret=api_secret) as client:
        # Connectivity check
        try:
            server_ts = client.get_server_time()
            logger.debug("Connected to Binance Testnet | server_time=%s", server_ts)
        except Exception as exc:
            print(f"\n❌  Cannot connect to Binance Testnet: {exc}\n", file=sys.stderr)
            logger.critical("Connectivity check failed: %s", exc)
            sys.exit(1)

        if args.command == "place":
            sys.exit(cmd_place(args, client))
        elif args.command == "account":
            sys.exit(cmd_account(args, client))


if __name__ == "__main__":
    main()
