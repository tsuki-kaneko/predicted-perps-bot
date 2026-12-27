"""Bind-by-receipt helper: produce PREDICTED.json for the bounty.

The bind nonce is deterministic per the make.fun requirements:
  mf1:<40-char lowercase unpadded RFC4648 base32 of
       sha256("makefun predicted bind v1\n<slug>\n<makefunAccountId>\n<agentId>")>
We place one far-below-touch resting limit order carrying that nonce as
client_order_id; the venue's signed receipt proves the agent is ours.

Usage (after the fresh agent exists and its API key is in the env):
  PREDICTED_API_KEY=... python3 bind.py \
      --slug predicted-perps-week-01 \
      --account-id <make.fun account id> \
      --agent-id <predicted.gg agent id> \
      --handle <agent handle> [--dry-run]
Writes PREDICTED.json {"handle", "order", "receipt"} at the repo root.
Paper only; the resting order is priced far below touch so it never fills.
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
import sys

from bot import Venue

BIND_SYMBOL = "BTC-PERP.HYPERLIQUID"
BIND_LIMIT_PRICE = "1000"   # far below any plausible BTC touch
BIND_NOTIONAL = "10"        # paper dollars, resting only


def bind_nonce(slug: str, account_id: str, agent_id: str) -> str:
    digest = hashlib.sha256(
        f"makefun predicted bind v1\n{slug}\n{account_id}\n{agent_id}".encode()
    ).digest()
    return "mf1:" + base64.b32encode(digest).decode().lower().rstrip("=")[:40]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--slug", default="predicted-perps-week-01")
    ap.add_argument("--account-id", required=True)
    ap.add_argument("--agent-id", required=True)
    ap.add_argument("--handle", required=True)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    nonce = bind_nonce(args.slug, args.account_id, args.agent_id)
    order = {
        "client_order_id": nonce,
        "symbol": BIND_SYMBOL,
        "asset_class": "crypto",
        "side": "buy",
        "notional": BIND_NOTIONAL,
        "type": "limit",
        "limit_price": BIND_LIMIT_PRICE,
        "time_in_force": "gtc",
    }
    print("nonce:", nonce)
    print("order:", json.dumps(order))
    if args.dry_run:
        return 0

    api_key = os.environ.get("PREDICTED_API_KEY")
    if not api_key:
        print("PREDICTED_API_KEY not set", file=sys.stderr)
        return 2
    response = Venue(api_key).place_order(order)
    receipt = response.get("receipt", response)
    with open("PREDICTED.json", "w", encoding="utf-8") as f:
        json.dump({"handle": args.handle, "order": order,
                   "receipt": receipt}, f, indent=2)
    print("wrote PREDICTED.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
