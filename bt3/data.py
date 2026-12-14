"""data.py — daily adjusted prices for four ETFs, as backtrader-ready DataFrames.

USE_API = True  : API data. First run calls the gleamwall API (needs GLEAMWALL_API_KEY),
                  saves cache_api/<symbol>.csv and reuses it, so no extra API calls
USE_API = False : read the local development cache cache/<symbol>.csv (same layout)
"""
import os
import pandas as pd

USE_API = os.environ.get('BT3_USE_API', '1') == '1'
SYMBOLS = ['SPY', 'QQQ', 'TLT', 'GLD']
START, END = '2016-10-24', '2026-11-12'
HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(HERE, 'cache')
CACHE_API = os.path.join(HERE, 'cache_api')


def _from_api(sym):
    import gleamwall as gw
    d = gw.dh(sym, 'adj_open,adj_high,adj_low,adj_close,volume', start=START, end=END)
    if isinstance(d.columns, pd.MultiIndex):
        d.columns = d.columns.get_level_values(-1)
    d.columns = [str(c).lower().replace('adj_', '') for c in d.columns]
    d.index = pd.to_datetime(d.index)
    d.index.name = 'date'
    return d[['open', 'high', 'low', 'close', 'volume']]


def _from_cache(sym):
    d = pd.read_csv(os.path.join(CACHE, f'{sym.lower()}.csv'), index_col='date', parse_dates=True)
    return d[['open', 'high', 'low', 'close', 'volume']]


def _api_cached(sym):
    f = os.path.join(CACHE_API, f'{sym.lower()}.csv')
    if not os.path.exists(f):
        os.makedirs(CACHE_API, exist_ok=True)
        _from_api(sym).to_csv(f, float_format='%.6f')
    return pd.read_csv(f, index_col='date', parse_dates=True)[
        ['open', 'high', 'low', 'close', 'volume']]


def load(sym):
    return _api_cached(sym) if USE_API else _from_cache(sym)


def load_all():
    return {s: load(s) for s in SYMBOLS}


if __name__ == '__main__':
    for s, d in load_all().items():
        print(f'{s}: {len(d)} rows  {d.index[0].date()} ~ {d.index[-1].date()}  '
              f'first open ${d.open.iloc[0]:.2f}')
