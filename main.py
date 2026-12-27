"""Low-Tide Navigator: a trend-gated paper bot for solana-bars-1h.

Idea, written for this competition: in a 72-hour window the expensive
mistake is staying fully invested through a falling tape, and the
second most expensive is sitting in cash through a rising one. So the
bot only deploys real size when a symbol proves an uptrend three ways
at once (price above its 24-bar EMA, positive 12-bar return, positive
volatility-adjusted 24-bar return). When nothing proves itself it
holds one small defensive position in the least-bad symbol instead of
nothing, which keeps it trading without betting the account on a
downtrend. Winners are cut loose quickly when the proof disappears:
a close under the 12-bar EMA, a 5% trailing stop from the peak seen
since entry, or a sharp 6-bar drop all exit between rebalances.

Deterministic, standard library only, paper money only.
"""

import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))
import makefun_bars

REBALANCE_EVERY = 6
MAX_HOLDINGS = 2
DEFENSIVE_FRACTION = 0.08
TRAILING_STOP = 0.965
SHARP_DROP = -0.028
SLIPPAGE_BPS = 120

history = {}
peaks = {}
traded = 0
orders_sent = 0


def ema(series, span):
    if not series:
        return None
    k = 2.0 / (span + 1)
    value = series[0]
    for price in series[1:]:
        value = price * k + value * (1.0 - k)
    return value


def pct_change(series, bars):
    if len(series) <= bars or series[-1 - bars] <= 0:
        return None
    return series[-1] / series[-1 - bars] - 1.0


def realised_vol(series, bars=24):
    window = series[-(bars + 1):]
    steps = [
        math.log(window[i] / window[i - 1])
        for i in range(1, len(window))
        if window[i] > 0 and window[i - 1] > 0
    ]
    if len(steps) < 8:
        return 0.02
    mean = sum(steps) / len(steps)
    var = sum((s - mean) ** 2 for s in steps) / len(steps)
    return max(math.sqrt(var), 0.0015)


def assess(symbol):
    """Return (score, proven_uptrend) for one symbol."""
    series = history.get(symbol, [])
    if len(series) < 30:
        return None, False
    price = series[-1]
    slow = ema(series, 24)
    fast = ema(series, 8)
    ret12 = pct_change(series, 12)
    ret24 = pct_change(series, 24)
    if slow is None or fast is None or ret12 is None or ret24 is None:
        return None, False
    vol = realised_vol(series)
    # Volatility-adjusted trend strength, with a small bonus for the
    # fast EMA sitting above the slow one.
    score = ret24 / (1.0 + 22.0 * vol) + 0.35 * ret12
    if fast > slow:
        score += 0.004
    # Proof must be clear, not marginal: a bounce inside a downtrend
    # passes a bare "above the EMA" test and then rolls over, which
    # is exactly what a 72-hour window punishes.
    proven = price > slow * 1.004 and ret12 > 0.01 and ret24 > 0.02
    return score, proven


def sell_order(symbol, qty):
    return {"side": "sell", "symbol": symbol, "qty": qty,
            "max_slippage_bps": SLIPPAGE_BPS}


def on_batch(state, batch):
    global traded, orders_sent
    for bar in batch["bars"]:
        price = float(bar["c"])
        if price > 0:
            history.setdefault(bar["symbol"], []).append(price)
            if bar["symbol"] in state.positions:
                peaks[bar["symbol"]] = max(peaks.get(bar["symbol"], price), price)
    if state.warming_up:
        return []
    traded += 1

    orders = []
    held = dict(state.positions)
    leaving = set()

    # Fast exits between rebalances: proof gone, trailing stop hit,
    # or a sharp drop. A defensive position is exempt from the EMA
    # rule (it was never proven) but not from the stop.
    for symbol, pos in held.items():
        series = history.get(symbol, [])
        if not series:
            continue
        price = series[-1]
        peak = peaks.get(symbol, price)
        drop6 = pct_change(series, 6)
        _, proven = assess(symbol)
        stop_hit = price < peak * TRAILING_STOP
        sharp = drop6 is not None and drop6 < SHARP_DROP
        ema_break = proven is False and price < (ema(series, 12) or price)
        value = state.value(symbol, pos.qty)
        big_position = value > state.equity * 0.18
        if stop_hit or sharp or (ema_break and big_position):
            orders.append(sell_order(symbol, pos.qty))
            leaving.add(symbol)
            peaks.pop(symbol, None)

    if traded != 1 and traded % REBALANCE_EVERY != 0:
        orders_sent += len(orders)
        return orders

    ranked = []
    for entry in state.hello["symbols"]:
        symbol = entry["symbol"]
        score, proven = assess(symbol)
        if score is not None:
            ranked.append((score, symbol, proven))
    ranked.sort(reverse=True)
    if not ranked:
        orders_sent += len(orders)
        return orders

    proven_targets = [s for _, s, ok in ranked if ok][:MAX_HOLDINGS]
    if proven_targets:
        targets = proven_targets
        # Half size for a merely proven trend; scale toward full
        # deployment only when the leader's trend is strong, so a
        # genuine bull window is not watched from the sidelines.
        strength = ranked[0][0]
        deploy = 0.50 + min(0.40, max(0.0, strength - 0.03) * 4.0)
    else:
        targets = [ranked[0][1]]
        deploy = DEFENSIVE_FRACTION

    for symbol, pos in held.items():
        if symbol not in targets and symbol not in leaving:
            orders.append(sell_order(symbol, pos.qty))
            leaving.add(symbol)
            peaks.pop(symbol, None)

    caps = state.hello["caps"]
    min_notional = int(state.hello["fees"]["min_notional_quote_units"])
    budget_each = int(state.equity * deploy) // max(len(targets), 1)
    cash = state.cash
    for symbol in targets:
        if symbol in held and symbol not in leaving:
            continue
        amount = min(budget_each, cash, state.weight_room(symbol))
        if amount < min_notional:
            continue
        orders.append({"side": "buy", "symbol": symbol,
                       "notional_quote_units": amount,
                       "max_slippage_bps": SLIPPAGE_BPS})
        cash -= amount
        series = history.get(symbol, [])
        if series:
            peaks[symbol] = series[-1]

    orders = orders[: int(caps["max_orders_per_bar"])]
    orders_sent += len(orders)
    return orders


if __name__ == "__main__":
    makefun_bars.run(on_batch)
