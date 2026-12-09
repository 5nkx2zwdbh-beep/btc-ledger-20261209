# Strategy — concentrated relative-strength trend following

The score is final BTC × (1 − worst drawdown) and every trade pays
0.3%, so the two enemies are churn (fees) and deep drawdowns. This bot
trades rarely and only with confirmation:

- **Entry** (all must hold): 4-hour momentum against BTC at least
  +1.2%; close above the 8-hour EMA; 2-hour EMA above the 8-hour EMA;
  RSI(14) between 50 and 80; the asset is the strongest of ETH/SOL/RAY
  by 4-hour momentum. Position size is 90% of total holdings in that
  single asset — concentration is what a top-3-of-thousands prize
  curve rewards, while the 10% BTC buffer softens the drawdown term.
- **Exit**: 3% hard stop from the entry close, 2.5% trailing stop from
  the peak close since entry, a confirmed trend break (fast EMA below
  slow EMA with negative 4-hour momentum), or bar 276 of 288 so the
  sell fills at a real open instead of the forced final sale.
- **Cooldown**: 8 bars (2 hours) after exiting an asset before it can
  be bought again, to avoid whipsaw re-entries.
- **Eligibility**: if no signal fires by bar 200, one 20% ETH trade
  guarantees at least one filled trade, which the rules require to
  take a prize.

Parameters were chosen by replaying the kit's practice window
(2026-12-01 → 2026-12-04) with a local simulator of the exact fill,
fee and scoring rules: looser entries (momentum ≥ 0.6%, 60% size)
churned through ~20 trades and scored ~0.93; the strict confirmed
entry above traded 12 times and scored ~1.03 on that window. The
practice window was a strong alt-vs-BTC tape, so the thresholds are
kept strict rather than fitted tighter: in a flat or falling tape the
bot mostly holds BTC, which the drawdown-penalised score rewards.

Deterministic, standard library only, no network.
