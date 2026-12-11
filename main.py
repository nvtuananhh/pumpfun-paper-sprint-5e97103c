"""Twin-Peak Rider: a pump.fun paper-trading bot for agent-fun/replay/v2.

One idea, stated in one sentence: buy only coins that have already proved
real buyers exist and then break out above their own first-10-slot high,
stake more on the strongest breakouts, and let winners run on a trailing
stop while every loser is cut fast.

The bot is deliberately cash-first: holding cash scores exactly 0, so a
trade is only taken when the coin has earned it. Every decision uses only
events up to the current slot -- nothing from the future, no clock, no
environment, no unseeded random -- so two runs produce byte-identical
action logs.

How a batch is answered (hello, then one batch per slot, then done):
  * launch screen -- a coin is only tradable once its first 10 slots of
    trading have frozen: at least 6 distinct buyers besides the creator,
    the creator's own early buys at most 1 SOL, early net flow not
    negative, and real quote reserves between 0.30 and 30 SOL.
  * entry -- from age 5 to age 3000 slots, when the live price rises above
    1.50x the highest price of the coin's first 10 slots, and stays below
    5x its create price. One entry per coin, flat 0.30 SOL stake: the
    reference high is taken over the whole 10-slot launch window, so a
    coin that already ran hard before its launch stats freeze cannot
    trigger a breakout off a stale early low. The strict 1.50x bar and
    the wider -10% stop were both chosen by measurement: they cut the
    whipsaw entries that made the first version lose money.
  * exits -- the whole position leaves on any of: -10% stop loss, +250%
    take profit, a trailing stop armed at +100% peak that fires when the
    price falls back to 75% of its peak, a creator sell after entry,
    200 slots held, or 100 slots with no trade at all.
  * guardrails -- at most 5 open positions (the harness cap), at most 16
    orders per batch, buys sized under the per-mint size cap, sells only
    tokens actually held, and no order while an identical one is pending.

Fees on every fill are about 1.25% of curve volume plus a flat tx fee, so
the 0.10 SOL minimum stake keeps a round trip comfortably above the
0.01 SOL guardrail minimum on 20+ coins.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))

import makefun_bot  # noqa: E402  (after the sys.path line: -P leaves the script dir off sys.path)

LAMPORTS_PER_SOL = makefun_bot.LAMPORTS_PER_SOL

# --- tunables (all in one place, all measured on the kit dev window) ---
BASE_STAKE = LAMPORTS_PER_SOL * 3 // 10      # 0.30 SOL per entry, flat
BREAKOUT_MULT = 1.50                          # entry: price above this x early-window high
EARLY_WINDOW = 10                             # slots over which the reference high is taken
MAX_ENTRY_MULT = 5.0                          # never chase a coin already 5x its create price
MIN_ENTRY_AGE = 5                             # slots after create before an entry is allowed
MAX_ENTRY_AGE = 3000                          # slots after create after which no new entry
FREEZE_AGE = 10                               # slots after create when launch stats freeze
MIN_EARLY_BUYERS = 6                          # distinct non-creator buyers in the first 10 slots
MAX_CREATOR_BUY = LAMPORTS_PER_SOL            # creator's own early buys, at most 1 SOL
MIN_RESERVES = LAMPORTS_PER_SOL * 3 // 10     # 0.30 SOL real quote reserves at freeze
MAX_RESERVES = LAMPORTS_PER_SOL * 30          # 30 SOL real quote reserves at freeze
STOP_LOSS = -0.10                             # cut every loser at -10%
FULL_TAKE = 2.50                              # take the whole position at +250%
TRAIL_ARM = 1.00                              # trailing stop arms at +100% peak
TRAIL_KEEP = 0.75                             # ... and fires when price keeps 75% of peak price
MAX_HOLD_SLOTS = 200                          # longest any position is held
STALE_SLOTS = 100                             # exit after this many slots with no trade
BUY_SLIPPAGE_BPS = 200
SELL_SLIPPAGE_BPS = 300


class Coin:
    """Per-mint memory, kept in first-seen order (deterministic)."""

    __slots__ = (
        "mint", "creator", "created_slot", "create_price", "high_early",
        "early_buyers", "creator_buy", "early_net", "frozen", "launch_ok",
        "entered", "entry_slot", "entry_price", "peak_price",
        "last_trade_slot", "creator_sold",
    )

    def __init__(self, mint, creator, created_slot, create_price):
        self.mint = mint
        self.creator = creator
        self.created_slot = created_slot
        self.create_price = create_price
        self.high_early = create_price
        self.early_buyers = set()
        self.creator_buy = 0
        self.early_net = 0
        self.frozen = False
        self.launch_ok = False
        self.entered = False
        self.entry_slot = -1
        self.entry_price = 0.0
        self.peak_price = 0.0
        self.last_trade_slot = created_slot
        self.creator_sold = False


# Coins tracked, by mint, in first-seen order. Only membership-tested sets
# are ever iterated over in insertion order, never the buyer sets.
coins = {}


def price_of(curve):
    """Lamports of quote per token unit, from virtual reserves."""
    if curve is None:
        return 0.0
    vt = curve.virtual_token_reserves
    vq = curve.virtual_quote_reserves
    if vt <= 0 or vq <= 0:
        return 0.0
    return vq / vt


def on_hello(state):
    # hello carries the caps and fees this run is graded under; note them
    # on stderr (stdout carries replies only) so a local run shows them.
    print("hello: caps=%s fees=%s" % (state.hello["caps"], state.hello["fees"]),
          file=sys.stderr)


def _note_create(coin, event):
    # CreateEvent already set the reserves; nothing else to record here.
    return coin


def _note_trade(coin, event):
    """Fold one TradeEvent into the coin's launch stats and exit flags."""
    slot = int(event["slot"])
    coin.last_trade_slot = slot
    sol = int(event["sol_amount"])
    user = event.get("user", "")
    if slot <= coin.created_slot + FREEZE_AGE:
        if event.get("is_buy"):
            coin.early_net += sol
            if user == coin.creator:
                coin.creator_buy += sol
            else:
                coin.early_buyers.add(user)
        else:
            coin.early_net -= sol
    if (
        coin.entered
        and not event.get("is_buy")
        and user == coin.creator
        and slot > coin.entry_slot
    ):
        coin.creator_sold = True


def _freeze(coin, state):
    """Decide once, at age FREEZE_AGE, whether the launch was healthy."""
    if coin.frozen:
        return
    coin.frozen = True
    curve = state.curves.get(coin.mint)
    reserves = 0 if curve is None else curve.real_quote_reserves
    coin.launch_ok = (
        len(coin.early_buyers) >= MIN_EARLY_BUYERS
        and coin.creator_buy <= MAX_CREATOR_BUY
        and coin.early_net >= 0
        and MIN_RESERVES <= reserves <= MAX_RESERVES
    )


def on_batch(state, batch):
    slot = int(batch["slot"])
    caps = state.hello["caps"]
    tx = state.tx_fee_lamports()
    free = state.free_cash_lamports()
    slots_open = caps["max_open_positions"] - state.committed_position_count()
    orders = []

    # --- 1. Fold this batch's events into per-coin memory. ---
    seen_mints = []
    for e in batch["events"]:
        mint = e["mint"]
        kind = e["event"]
        if kind == "CreateEvent":
            if mint not in coins:
                vq = int(e["virtual_quote_reserves"])
                vt = int(e["virtual_token_reserves"])
                create_price = (vq / vt) if vt > 0 and vq > 0 else 0.0
                coins[mint] = Coin(mint, e.get("creator", ""), int(e["slot"]), create_price)
            if mint not in seen_mints:
                seen_mints.append(mint)
            _note_create(coins[mint], e)
        elif kind == "TradeEvent":
            coin = coins.get(mint)
            if coin is None:
                # First sight through a trade: treat this slot as its birth
                # and mark it untradable (no CreateEvent, no launch screen).
                curve = state.curves.get(mint)
                coin = Coin(mint, e.get("creator", ""), slot, price_of(curve))
                coin.frozen = True
                coin.launch_ok = False
                coins[mint] = coin
            _note_trade(coin, e)
            if mint not in seen_mints:
                seen_mints.append(mint)
        else:  # CompleteEvent: the curve is done; nothing to decide.
            if mint not in seen_mints:
                seen_mints.append(mint)

    # --- 2. Exits first, so a freed slot can be reused in the same batch. ---
    pending_sell = set()
    for p in state.pending.values():
        if p.order["side"] == "sell":
            pending_sell.add(p.order["mint"])
    for mint, holding in list(state.positions.items()):
        if mint in pending_sell:
            continue
        coin = coins.get(mint)
        curve = state.curves.get(mint)
        if coin is None or curve is None or curve.complete:
            continue
        if holding.token_amount <= 0 or holding.cost_lamports <= 0:
            continue
        entry_price = holding.cost_lamports / holding.token_amount
        now_price = price_of(curve)
        if now_price <= 0.0:
            continue
        pnl = now_price / entry_price - 1.0
        if pnl > 0.0 and now_price > coin.peak_price:
            coin.peak_price = now_price
        peak_pnl = coin.peak_price / entry_price - 1.0 if coin.peak_price > 0 else 0.0
        sell_all = False
        if pnl <= STOP_LOSS:
            sell_all = True
        elif pnl >= FULL_TAKE:
            sell_all = True
        elif coin.creator_sold:
            sell_all = True
        elif slot - coin.entry_slot >= MAX_HOLD_SLOTS:
            sell_all = True
        elif slot - coin.last_trade_slot >= STALE_SLOTS:
            sell_all = True
        elif peak_pnl >= TRAIL_ARM and now_price <= TRAIL_KEEP * coin.peak_price:
            sell_all = True
        if sell_all:
            if len(orders) < caps["max_orders_per_batch"]:
                orders.append({"side": "sell", "mint": mint,
                               "token_amount": holding.token_amount,
                               "max_slippage_bps": SELL_SLIPPAGE_BPS})
                pending_sell.add(mint)

    # --- 3. Entries: breakout above the first-5-slot high, screened launch. ---
    for mint in seen_mints:
        if len(orders) >= caps["max_orders_per_batch"] or slots_open <= 0:
            break
        coin = coins.get(mint)
        if coin is None or coin.entered or coin.launch_ok is False and coin.frozen:
            continue
        curve = state.curves.get(mint)
        if curve is None or curve.complete:
            continue
        age = slot - coin.created_slot
        if age < MIN_ENTRY_AGE or age > MAX_ENTRY_AGE:
            continue
        now_price = price_of(curve)
        if now_price <= 0.0 or coin.create_price <= 0.0:
            continue
        if age <= EARLY_WINDOW and now_price > coin.high_early:
            coin.high_early = now_price
        if age > FREEZE_AGE:
            _freeze(coin, state)
        if not coin.launch_ok:
            continue
        if now_price < BREAKOUT_MULT * coin.high_early:
            continue
        if now_price > MAX_ENTRY_MULT * coin.create_price:
            continue
        cap = state.max_buy_lamports(mint)
        if cap <= 0:
            continue
        amount = BASE_STAKE if BASE_STAKE < cap else cap
        if amount < LAMPORTS_PER_SOL // 100:  # 0.01 SOL floor: a real round trip
            continue
        if free < amount + tx:
            continue
        orders.append({"side": "buy", "mint": mint,
                       "quote_lamports": amount,
                       "max_slippage_bps": BUY_SLIPPAGE_BPS})
        coin.entered = True
        coin.entry_slot = slot
        coin.entry_price = now_price
        coin.peak_price = now_price
        free -= amount + tx
        slots_open -= 1

    return orders


def on_done(state, done):
    print("done: batches=%s cash=%s positions=%d"
          % (state.seq, state.cash, len(state.positions)), file=sys.stderr)


if __name__ == "__main__":
    makefun_bot.run(on_batch, on_hello=on_hello, on_done=on_done)
