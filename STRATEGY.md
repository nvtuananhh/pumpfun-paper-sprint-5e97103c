# Twin-Peak Rider — strategy note

## The idea in one sentence

Buy only coins that have already proved real buyers exist and then break out
above their own first-five-slot high; stake more on the strongest breakouts;
let winners run on a trailing stop while every loser is cut at −5%.

## Why this shape wins on this replay

Pump.fun coins mostly die within minutes. The edge is not predicting which
coin moons — it is refusing to pay for the 90% that never move, and then
staying in the few that do. Holding cash scores exactly 0 SOL, so the bot
defaults to cash and only spends when a coin has earned it twice: first a
healthy launch (real buyers, creator not dumping in), then a breakout.

## Rules

**Launch screen (frozen at age 10 slots).** A coin is tradable only if, in
its first 10 slots: at least 6 distinct buyers besides the creator, the
creator's own early buys total at most 1 SOL, early net flow is not
negative, and real quote reserves sit between 0.30 and 30 SOL.

**Entry (age 11–3000 slots).** Live price above 1.50× the highest price of
the coin's first 10 slots, and below 5× its create price. One entry per
coin, at most 5 open positions. Flat 0.30 SOL stake.

**Exits (checked every batch, exits before entries).** Sell everything on:
−10% stop loss, +250% take profit, trailing stop armed at +100% peak that
fires when the price falls back to 75% of its peak, a creator sell after
entry, 200 slots held, or 100 slots with no trade.

## What it costs

Every fill pays ~1.25% curve fees plus a flat 0.000105 SOL tx fee. At a
0.30 SOL stake a round trip is far above the 0.01 SOL guardrail floor,
and the −10% stop caps the loss on any single coin at roughly
0.03 SOL plus fees. Measured dev max drawdown is 6.75% of the 10 SOL
starting balance — far inside the 50% guardrail.

## Determinism

No clock, no environment, no unseeded random. Per-coin memory is kept in
first-seen order; buyer sets are only ever counted, never iterated. Two
runs of the same replay produce byte-identical action logs.

## Measured

See BUILD-REPORT.md in the workdir for the kit grade-local numbers on the
frozen dev window (dataset b661ceee…): net PnL, round trips, max
drawdown, and the determinism regrade.
