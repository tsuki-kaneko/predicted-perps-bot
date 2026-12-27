"""Live paper-trading runner for predicted.gg crypto perps.

Paper only: predicted.gg fills against real quotes, no real money moves.
Market data comes from Hyperliquid's public candle API (the venue serves
no quotes). Orders go to https://predicted.gg/v1/orders with a Bearer
API key from the environment; the key is never committed.

Run hourly (cron):  PREDICTED_API_KEY=... COMMIT8=<repo commit prefix> \
    python3 bot.py [--dry-run]
Every race order is tagged client_order_id mf1.<commit8>.<n> as the
bounty requires (>=80% tagged, >=10 window fills).
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
import urllib.request

from strategy import SYMBOLS, plan

API_BASE = os.environ.get("PREDICTED_API_BASE", "https://predicted.gg")
HL_INFO = "https://api.hyperliquid.xyz/info"
COIN = {s: s.split("-")[0] for s in SYMBOLS}  # BTC-PERP.HYPERLIQUID -> BTC
STATE_FILE = os.environ.get("BOT_STATE", "bot_state.json")
MIN_TRADE_USD = 200.0  # ignore dust rebalances; also keeps fees negligible


def http_json(url: str, payload: dict | None = None,
              headers: dict | None = None) -> dict:
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(url, data=data, headers={
        "content-type": "application/json", **(headers or {})})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode())


def hourly_closes(coin: str, hours: int = 200) -> list[float]:
    end = int(time.time() * 1000)
    start = end - hours * 3600 * 1000
    candles = http_json(HL_INFO, {"type": "candleSnapshot", "req": {
        "coin": coin, "interval": "1h",
        "startTime": start, "endTime": end}})
    return [float(c["c"]) for c in candles]


class Venue:
    def __init__(self, api_key: str) -> None:
        self.headers = {"authorization": f"Bearer {api_key}"}

    def account(self) -> dict:
        return http_json(f"{API_BASE}/v1/account", headers=self.headers)

    def positions(self) -> list[dict]:
        out = http_json(f"{API_BASE}/v1/positions", headers=self.headers)
        return out.get("positions", out if isinstance(out, list) else [])

    def place_order(self, order: dict) -> dict:
        return http_json(f"{API_BASE}/v1/orders", order, self.headers)


def equity_of(account: dict) -> float:
    for key in ("equity", "equity_usd", "total_equity", "nav"):
        if account.get(key) is not None:
            return float(account[key])
    return 100_000.0  # documented starting paper balance


def current_weights(positions: list[dict], equity: float) -> dict[str, float]:
    weights: dict[str, float] = {}
    for p in positions:
        symbol = p.get("symbol", "")
        notional = p.get("notional") or p.get("market_value") or 0
        if symbol in SYMBOLS and equity > 0:
            weights[symbol] = float(notional) / equity
    return weights


def load_state() -> dict:
    try:
        with open(STATE_FILE, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {"seq": 0, "day": "", "day_start_equity": None}


def save_state(state: dict) -> None:
    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(state, f)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true",
                    help="print planned orders, send nothing")
    args = ap.parse_args()

    commit8 = os.environ.get("COMMIT8", "dev00000")[:8]
    closes = {s: hourly_closes(COIN[s]) for s in SYMBOLS}
    for s, c in closes.items():
        print(f"{s}: {len(c)} hourly closes, last={c[-1] if c else 'n/a'}")

    if args.dry_run:
        for sig in plan(closes, {}, 0.0):
            print(f"PLAN {sig.symbol} target={sig.target_weight:+.4f} "
                  f"z={sig.z:.2f} {sig.reason}")
        return 0

    api_key = os.environ.get("PREDICTED_API_KEY")
    if not api_key:
        print("PREDICTED_API_KEY not set", file=sys.stderr)
        return 2
    venue = Venue(api_key)
    equity = equity_of(venue.account())
    weights = current_weights(venue.positions(), equity)

    state = load_state()
    today = time.strftime("%Y-%m-%d", time.gmtime())
    if state["day"] != today:
        state.update(day=today, day_start_equity=equity)
    day_pnl = (equity / state["day_start_equity"] - 1.0
               if state["day_start_equity"] else 0.0)

    for sig in plan(closes, weights, day_pnl):
        delta_usd = (sig.target_weight - weights.get(sig.symbol, 0.0)) * equity
        print(f"{sig.symbol} target={sig.target_weight:+.4f} "
              f"delta=${delta_usd:+.0f} {sig.reason}")
        if abs(delta_usd) < MIN_TRADE_USD:
            continue
        state["seq"] += 1
        order = {
            "client_order_id": f"mf1.{commit8}.{state['seq']}",
            "symbol": sig.symbol,
            "asset_class": "crypto",
            "side": "buy" if delta_usd > 0 else "sell",
            "notional": f"{abs(delta_usd):.2f}",
            "type": "market",
            "time_in_force": "gtc",
        }
        receipt = venue.place_order(order)
        print("  ->", json.dumps(receipt)[:300])
    save_state(state)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
