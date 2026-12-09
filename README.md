# BTC Ledger bot

A deterministic Python 3.13 (standard library only) trading bot for
the make.fun BTC Ledger bounty. It reads 15-minute candle lines for
ETH, SOL and RAY quoted in BTC on stdin and answers each with one
JSON decision (`hold` / `buy` / `sell` with a whole-number `pct`).

Strategy: concentrated relative-strength trend following with hard
and trailing stops — see STRATEGY.md.

Run it by feeding candle lines on stdin:

    python3 main.py < candles.ndjson
