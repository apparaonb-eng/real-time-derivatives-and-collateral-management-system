# Real-Time Derivatives and Collateral Management System (DCMS)

A compact, runnable base implementation of a system that continuously prices a
book of derivatives, nets the exposure to each counterparty under a CSA-style
agreement, applies collateral haircuts, and generates margin calls in real
time.

The core engine uses **only the Python standard library**. An optional web
dashboard adds a live risk-desk view (Flask + Server-Sent Events).

---

## What the system does

```
  Market feed  ──►  Pricing engine  ──►  Collateral engine  ──►  Margin calls
  (GBM ticks)       (MTM per trade)      (netting + haircuts)     (CALL/RETURN)
```

1. **Market data** (`dcms/market_data.py`) – simulates a live feed. Each tick
   evolves every underlying with geometric Brownian motion and nudges the
   risk-free rate, returning an immutable `MarketSnapshot`.
2. **Pricing** (`dcms/pricing.py`) – marks every trade to market:
   - **Forwards/futures**: discounted `(spot − strike)` payoff.
   - **European options**: closed-form Black-Scholes (no SciPy needed).
   - **Interest-rate swaps**: par-rate vs fixed-rate over an annuity
     (simplified single-curve approximation).
3. **Collateral** (`dcms/collateral.py`) – per counterparty:
   - nets all trade MTMs into one **net exposure** (close-out netting),
   - values posted collateral **after haircuts** (cash 0%, govt 2%, corp 8%,
     equity/gold 15%),
   - computes the **required collateral** = `max(0, exposure − threshold) +
     independent amount`,
   - issues a **CALL** or **RETURN**, respecting the minimum transfer amount
     and rounding.
4. **Engine** (`dcms/engine.py`) – holds the portfolio and runs the loop:
   reprice → re-evaluate → (optionally) settle calls → emit a snapshot.

## Project layout

```
derivatives_collateral_system/
├── dcms/
│   ├── models.py        # counterparties, trades, collateral, margin calls
│   ├── market_data.py   # real-time price-feed simulator (GBM)
│   ├── pricing.py       # mark-to-market: forwards, options, swaps
│   ├── collateral.py    # netting, haircuts, exposure, margin-call logic
│   └── engine.py        # real-time engine tying it together
├── sample_portfolio.py  # 3 counterparties, 6 trades, posted collateral
├── run_console.py       # live console dashboard (zero dependencies)
├── run_dashboard.py     # Flask + SSE web dashboard
├── templates/
│   └── dashboard.html   # the risk-desk terminal UI
├── requirements.txt
└── README.md
```

## Running it

### Console (no dependencies)
```bash
python run_console.py            # 40 ticks
python run_console.py 100 0.2    # 100 ticks, 0.2s apart
```

### Web dashboard
```bash
pip install -r requirements.txt
python run_dashboard.py
# open http://127.0.0.1:5000
```
The dashboard streams live valuations: a market ticker, a per-counterparty
**coverage gauge** (posted vs required collateral), and a margin-call feed that
ticks as the market moves.

## Extending the base model

This is intentionally a starting point. Natural next steps:

- replace the GBM feed with a real market-data adapter,
- add a proper discount/forward curve for swap valuation,
- model variation margin vs initial margin separately,
- add collateral eligibility schedules and currency/FX haircuts,
- persist trades and margin-call history to a database,
- add potential future exposure (PFE) and SIMM-style initial margin.

> The valuations here are simplified for clarity and are **not** intended for
> production trading or regulatory reporting.
