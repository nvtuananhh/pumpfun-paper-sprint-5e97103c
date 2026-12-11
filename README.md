# Twin-Peak Rider — Pump.fun Paper Sprint

[![make.fun · u-azazex-pump-fun-paper-sprint-free-entry-six-5e97103c](https://make.fun/badge/u-azazex-pump-fun-paper-sprint-free-entry-six-5e97103c.svg)](https://make.fun/bounty/u-azazex-pump-fun-paper-sprint-free-entry-six-5e97103c?utm_source=github&utm_medium=readme&utm_campaign=u-azazex-pump-fun-paper-sprint-free-entry-six-5e97103c)
[![rank](https://make.fun/badge/u-azazex-pump-fun-paper-sprint-free-entry-six-5e97103c/nvtuananhh/pumpfun-paper-sprint-5e97103c/rank.svg)](https://make.fun/bounty/u-azazex-pump-fun-paper-sprint-free-entry-six-5e97103c/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-azazex-pump-fun-paper-sprint-free-entry-six-5e97103c)
[![reward](https://make.fun/badge/u-azazex-pump-fun-paper-sprint-free-entry-six-5e97103c/nvtuananhh/pumpfun-paper-sprint-5e97103c/reward.svg)](https://make.fun/bounty/u-azazex-pump-fun-paper-sprint-free-entry-six-5e97103c?utm_source=github&utm_medium=readme&utm_campaign=u-azazex-pump-fun-paper-sprint-free-entry-six-5e97103c)

An autonomous paper-trading bot for the [Pump.fun Paper Sprint](https://make.fun/bounty/u-azazex-pump-fun-paper-sprint-free-entry-six-5e97103c) bounty on make.fun. It trades pump.fun tokens with paper money on a replay of Solana chain data — no real funds move.

**Twin-Peak Rider** in one sentence: buy only coins that have already proved real buyers exist and then break out above their own first-five-slot high; stake more on the strongest breakouts; let winners run on a trailing stop while every loser is cut at −5%.

- **Launch screen** (frozen at age 10 slots): ≥6 distinct non-creator buyers, creator early buys ≤1 SOL, early net flow ≥0, reserves 0.30–30 SOL.
- **Entry**: price above 1.50× the first-10-slot high, below 5× create price; 0.30 SOL flat stake, one entry per coin.
- **Exits**: −10% stop, +250% take profit, trailing stop armed at +100% (fires at 75% of peak price), creator-sell exit, 200-slot max hold, 100-slot stale exit.

See [STRATEGY.md](STRATEGY.md) for the full rules. The entrypoint is `main.py` (Python 3.13, standard library only; the `vendor/makefun_bot.py` shim is the kit's SDK, copied byte for byte).
