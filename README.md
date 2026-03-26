# Binance Futures Testnet Trading Bot

A clean, well-structured Python CLI application for placing orders on the **Binance Futures Testnet (USDT-M)**.

---

## Features

| Feature | Details |
|---|---|
| Order types | `MARKET`, `LIMIT`, `STOP_MARKET` (bonus), `STOP` (bonus) |
| Sides | `BUY` / `SELL` |
| Input validation | Symbol format, side, type, quantity, price, stop price |
| Logging | Structured rotating log file at `logs/trading_bot.log` |
| Error handling | Validation errors, API errors, network failures with retries |
| CLI | `argparse` with `--json` flag for raw response output |
| Auth | Environment variables or interactive prompt |

---

## Project Structure

```
trading_bot/
├── bot/
│   ├── __init__.py
│   ├── client.py          # Binance REST client (signing, retries, logging)
│   ├── orders.py          # Order placement logic + OrderResult dataclass
│   ├── validators.py      # Input validation helpers
│   ├── logging_config.py  # Rotating file + console logging setup
│   └── cli.py             # CLI entry point (argparse)
├── logs/
│   └── trading_bot.log    # Auto-created at runtime
├── README.md
└── requirements.txt
```

---

## Setup

### 1. Prerequisites

- Python 3.10+
- A [Binance Futures Testnet](https://testnet.binancefuture.com) account with API credentials

### 2. Clone / unzip the project

```bash
git clone <repo-url>
cd trading_bot
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Set your API credentials

**Option A — Environment variables (recommended):**

```bash
export BINANCE_API_KEY="your_testnet_api_key"
export BINANCE_API_SECRET="your_testnet_api_secret"
```

**Option B — Interactive prompt:**

If the environment variables are not set, the bot will prompt you at startup.

---

## Usage

All commands follow the pattern:

```bash
python -m bot.cli [--json] [--log-level LEVEL] <command> [options]
```

### Place a MARKET order

```bash
python -m bot.cli place --symbol BTCUSDT --side BUY --type MARKET --quantity 0.01
```

### Place a LIMIT order

```bash
python -m bot.cli place --symbol BTCUSDT --side SELL --type LIMIT --quantity 0.01 --price 90000
```

### Place a STOP_MARKET order (bonus)

```bash
python -m bot.cli place --symbol BTCUSDT --side BUY --type STOP_MARKET --quantity 0.01 --stop-price 80000
```

### Place a STOP (Stop-Limit) order (bonus)

```bash
python -m bot.cli place --symbol BTCUSDT --side SELL --type STOP --quantity 0.01 --price 78000 --stop-price 79000
```

### View account balances

```bash
python -m bot.cli account
```

### Additional flags

| Flag | Description |
|---|---|
| `--json` | Also print the raw JSON response from Binance |
| `--log-level DEBUG` | Show debug-level logs in console (file always gets DEBUG) |

---

## Sample Output

### Market Order

```
┌─────────────── ORDER REQUEST SUMMARY ───────────────┐
│  Symbol      : BTCUSDT                               │
│  Side        : BUY                                   │
│  Type        : MARKET                                │
│  Quantity    : 0.01                                  │
└──────────────────────────────────────────────────────┘

╔══════════════════════════════════════════╗
║         ✅  ORDER PLACED SUCCESSFULLY     ║
╚══════════════════════════════════════════╝
  Order ID       : 4751823901
  Client OID     : web_abc123
  Symbol         : BTCUSDT
  Side           : BUY
  Type           : MARKET
  Status         : FILLED
  Original Qty   : 0.01
  Executed Qty   : 0.01
  Avg Fill Price : 84312.50
```

### Limit Order

```
╔══════════════════════════════════════════╗
║         ✅  ORDER PLACED SUCCESSFULLY     ║
╚══════════════════════════════════════════╝
  Order ID       : 4751824055
  Symbol         : BTCUSDT
  Side           : SELL
  Type           : LIMIT
  Status         : NEW
  Original Qty   : 0.01
  Executed Qty   : 0
  Limit Price    : 90000
```

---

## Logging

Logs are written to `logs/trading_bot.log` automatically. The file rotates at 5 MB (keeps 3 backups).

Each log line includes: timestamp, level, logger name, and message. Both requests and responses are logged at DEBUG level; order placement events at INFO.

---

## Assumptions

1. **Testnet only** — The base URL is hardcoded to `https://testnet.binancefuture.com`. To use mainnet, change `BASE_URL` in `bot/client.py`.
2. **USDT-M perpetuals** — All orders use the `/fapi/v1/order` endpoint (USDT-margined futures).
3. **No position-mode handling** — The bot uses the default One-Way position mode. If your testnet account is in Hedge mode, add `positionSide=BOTH/LONG/SHORT` to the payload.
4. **Quantity precision** — The user is responsible for supplying a quantity that matches the symbol's `stepSize`. Invalid precision will result in a Binance API error with a clear message.
5. **Dependencies** — Only `httpx` is required (no `python-binance`). This keeps the dependency footprint minimal and avoids SDK version conflicts.

---

## Error Handling

| Scenario | Behaviour |
|---|---|
| Invalid CLI input | `ValidationError` printed; exit code 1; logged |
| Binance API error | `BinanceAPIError` printed with code + message; logged |
| Network timeout | Automatic retry up to 3 times with back-off; then `ConnectionError` |
| Missing credentials | Clear prompt or exit with error message |
