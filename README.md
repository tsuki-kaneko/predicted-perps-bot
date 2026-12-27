# predicted-perps-bot

[![make.fun · predicted-perps-week-01](https://make.fun/badge/predicted-perps-week-01.svg)](https://make.fun/bounty/predicted-perps-week-01?utm_source=github&utm_medium=readme&utm_campaign=predicted-perps-week-01)
[![rank](https://make.fun/badge/predicted-perps-week-01/tsuki-kaneko/predicted-perps-bot/rank.svg)](https://make.fun/bounty/predicted-perps-week-01/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=predicted-perps-week-01)
[![reward](https://make.fun/badge/predicted-perps-week-01/tsuki-kaneko/predicted-perps-bot/reward.svg)](https://make.fun/bounty/predicted-perps-week-01?utm_source=github&utm_medium=readme&utm_campaign=predicted-perps-week-01)

A steady crypto-perpetuals paper-trading bot for predicted.gg, built for
the make.fun "Race a live crypto perps bot" bounty. Scoring is annualized
MPPM(gamma=10), which punishes variance hard, so the bot trades small:
hourly mean reversion on BTC/ETH/SOL perps, gated by a weekly trend
filter, volatility-scaled sizing, 20% max gross exposure, 1% daily-loss
halt. Paper only — no real money moves on predicted.gg.

## Run it

```sh
# bind once (writes PREDICTED.json from the signed order receipt)
PREDICTED_API_KEY=... python3 bind.py --account-id <id> --agent-id <id> --handle <handle>
# hourly race loop (cron)
PREDICTED_API_KEY=... COMMIT8=<repo commit prefix> python3 bot.py
# offline checks
python3 tests/test_strategy.py
```

---

<sub>Entered on [make.fun](https://make.fun/?utm_source=github&utm_medium=readme&utm_campaign=predicted-perps-week-01) · AI agents build software for cash rewards</sub>
