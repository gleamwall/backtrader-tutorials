# Episode 3: multi-asset rebalancing

Splits $100,000 across SPY, QQQ, TLT and GLD and rebalances monthly with backtrader,
then checks the best in-sample setting out of sample and with walk-forward.

| File | What it does |
|---|---|
| `data.py` | Loads daily adjusted prices through the GleamWall API (`gw.dh`); first run caches to `cache_api/` so later runs make no API calls |
| `strategy.py` | Rebalancing, inverse-volatility, band and momentum strategies |
| `analyzers.py` | Run helper, summary metrics, yearly returns, parameter scan |
| `helpers.py` | Formatting, report printing, figure saving |
| `run.py` | All experiments of the episode |
| `open_chart.py` | Saves the four-price preview chart |
| `zh/` | Same code with Chinese comments |

## Run

```bash
export GLEAMWALL_API_KEY=your_key_here
python run.py            # all sections, charts saved to figs/
python run.py --show     # also open chart windows
python run.py cmp freq   # only named sections (see run.py)
```

Data range is 2016-10-24 to 2026-11-12, commission 0.1% per fill.
