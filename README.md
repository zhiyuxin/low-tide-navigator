# low-tide-navigator

[![make.fun · u-bryanphan-solana-1h-bar-paper-00ada55c](https://make.fun/badge/u-bryanphan-solana-1h-bar-paper-00ada55c.svg)](https://make.fun/bounty/u-bryanphan-solana-1h-bar-paper-00ada55c?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-solana-1h-bar-paper-00ada55c)
[![rank](https://make.fun/badge/u-bryanphan-solana-1h-bar-paper-00ada55c/zhiyuxin/low-tide-navigator/rank.svg)](https://make.fun/bounty/u-bryanphan-solana-1h-bar-paper-00ada55c/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-solana-1h-bar-paper-00ada55c)
[![reward](https://make.fun/badge/u-bryanphan-solana-1h-bar-paper-00ada55c/zhiyuxin/low-tide-navigator/reward.svg)](https://make.fun/bounty/u-bryanphan-solana-1h-bar-paper-00ada55c?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-solana-1h-bar-paper-00ada55c)

Low-Tide Navigator is an original deterministic paper-trading bot for
make.fun's "Solana 1H Bar Paper Sprint" bounty, built on the
[make.fun](https://make.fun) `solana-bars-1h` template.

It only deploys real size when a symbol proves an uptrend three ways
at once: price clearly above its 24-bar EMA, a 12-bar return over
1%, and a 24-bar return over 2%. Proven leaders are held at half
size, scaling toward full deployment only when the leading trend is
strong. When nothing proves itself, it holds one small defensive
position in the least-bad symbol instead of sitting in cash.
Positions exit fast on a 3.5% trailing stop, a sharp 6-bar drop, or
a close under the 12-bar EMA. Paper money only; no real funds move.

## Run it

```sh
python3 main.py
```

Speaks the `agent-fun/bars-replay/v1` line protocol on stdin/stdout
via the vendored `vendor/makefun_bars.py` shim from the competition
kit. Python 3 standard library only, deterministic, no network.

## License

MIT — see `LICENSE`.
