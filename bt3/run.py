"""run.py — all experiments of episode 3.
Usage: python run.py [section ...]; no section runs all; --show opens the chart window"""
import os, sys, json, time, warnings
warnings.filterwarnings('ignore')

# SHOW=False (default): charts are only saved as figs/*.png, no window.
# Run with --show to use TkAgg and open a real window
SHOW = '--show' in sys.argv
from helpers import money, pct, report, use_backend, save_fig
use_backend(SHOW)
import numpy as np
import pandas as pd
import backtrader as bt
from data import SYMBOLS
from strategy import Rebal, Once, Rebal2, InvVol, Band, Mom, EqDay, MomDay, WEIGHTS
from analyzers import DFS, run, summary, years, scan, yearly, make_cerebro

OUT = {}
EQ = WEIGHTS['Equal 4']


def sec_timer():
    for when, lab in [(bt.timer.SESSION_END, 'at close'), (bt.timer.SESSION_START, 'at open')]:
        c, s = run(Rebal, weights=WEIGHTS['60/40'], when=when)
        print(f'60/40 timer {lab:<8}  rebalances {s.count}  final value {money(c.broker.getvalue())}')
        OUT[f'60/40 {lab}'] = dict(rebalances=s.count, final=c.broker.getvalue())


def sec_cmp():
    rows, yrs = {}, {}
    for k, w in WEIGHTS.items():
        c, s = run(Rebal, weights=w)
        rows[k] = summary(c, s); yrs[k] = years(s)
    t = pd.DataFrame(rows).T
    print(pd.DataFrame({'return': t['return'].map(pct), 'max drawdown': t['max_dd'].map(pct),
                        'Sharpe': t['sharpe'].round(2), 'final value': t['final'].map(money)}))
    print(pd.DataFrame(yrs).map(pct))
    OUT['compare'] = rows; OUT['yearly'] = {k: {str(y): v for y, v in d.items()} for k, d in yrs.items()}
    c, s = run(Once, weights=EQ)
    r = summary(c, s)
    print(f"Equal 4, bought once, never rebalanced  return {pct(r['return'])}  "
          f"drawdown {pct(r['max_dd'])}  Sharpe {r['sharpe']:.2f}")
    OUT['buy_once'] = r


def sec_freq():
    report(OUT, 'Monthly', *run(Rebal2, weights=EQ))
    report(OUT, 'Quarterly', *run(Rebal2, weights=EQ, allow=lambda d: d.month in (1, 4, 7, 10)))
    c, s = run(InvVol)
    print('Inverse vol, first weights', {n: pct(w) for n, w in s.first_weights.items()})
    report(OUT, 'InvVol', c, s)
    for b in [0.03, 0.05, 0.10]:
        report(OUT, f'Band {b:.0%}', *run(Band, weights=EQ, band=b))


def sec_mom():
    c, s = run(Mom)
    r = summary(c, s)
    print(f"Momentum 120 days, top 1  return {pct(r['return'])}  drawdown {pct(r['max_dd'])}")
    OUT['mom_default'] = r
    t0 = time.time(); scan(Mom, maxcpus=1); t1 = time.time()
    full = scan(Mom); t2 = time.time()
    print(f'Scan of 16 sets  one core {t1 - t0:.1f} s  multi-core {t2 - t1:.1f} s')
    print(full.sort_values(ascending=False).head(5).map(pct))
    OUT['scan_time'] = dict(single=t1 - t0, multi=t2 - t1)
    OUT['top5'] = {str(k): v for k, v in full.sort_values(ascending=False).head(5).items()}


def sec_oos():
    train = scan(Mom, end='2021'); test = scan(Mom, start='2022')
    best = train.idxmax()
    rank = int((test > test[best]).sum() + 1)
    print(f'Best in training  lookback={best[0]} top={best[1]}  train {pct(train.max())}')
    print(f'Test return {pct(test[best])}  rank {rank} / {len(test)}')
    OUT['oos'] = dict(best=list(best), train=train.max(), test=test[best],
                      rank=rank, sets=len(test))
    c, s = run(Rebal, start='2022', weights=EQ)
    spy = DFS['SPY']['2022':]['close']
    print(f"Since 2022  equal weight rebalanced {pct(c.broker.getvalue() / 1e5 - 1)}  "
          f"SPY buy and hold {pct(spy.iloc[-1] / spy.iloc[0] - 1)}")
    OUT['since2022'] = dict(equal=c.broker.getvalue() / 1e5 - 1, SPY=spy.iloc[-1] / spy.iloc[0] - 1)


def sec_wfo():
    yr = yearly(Mom)
    rows = []
    for y in range(2020, 2027):
        past = (1 + yr.loc[y - 3:y - 1]).prod() - 1
        best = past.idxmax()
        rows.append((y, f'{best[0]}d/top{best[1]}', past.max(), yr.loc[y, best]))
    wfo = pd.DataFrame(rows, columns=['year', 'picked',
                                      'past_3y', 'this_year']).set_index('year')
    acc = (1 + wfo['this_year']).prod() - 1
    print(wfo.assign(past_3y=wfo['past_3y'].map(pct), this_year=wfo['this_year'].map(pct)))
    print('Walk-forward, total', pct(acc))
    fixed = (1 + yr.loc[2020:2026]).prod() - 1
    c, s = run(Rebal, weights=EQ)
    eq = years(s)
    eqacc = np.prod([1 + eq[y] for y in range(2020, 2027)]) - 1
    spy = DFS['SPY']['close']
    spyacc = spy['2026'].iloc[-1] / spy['2019'].iloc[-1] - 1
    print(f'16 fixed sets  best {pct(fixed.max())}  median {pct(fixed.median())}  '
          f'worst {pct(fixed.min())}')
    print(f'Equal 4 {pct(eqacc)}   SPY buy and hold {pct(spyacc)}')
    OUT['walk'] = dict(total=acc, fixed_best=fixed.max(), fixed_median=fixed.median(),
                       fixed_worst=fixed.min(),
                       equal=eqacc, SPY=spyacc, rows=[[int(a), b, c_, d] for a, b, c_, d in rows])


def sec_days():
    OUT['days'] = {}
    for day in [1, 8, 15, 22]:
        c1, s1 = run(EqDay, weights=EQ, day=day)
        c2, s2 = run(MomDay, day=day)
        e, m = c1.broker.getvalue() / 1e5 - 1, c2.broker.getvalue() / 1e5 - 1
        dd = s2.analyzers.dd.get_analysis().max.drawdown / 100
        print(f'day {day:>2}  equal weight {pct(e)}  momentum {pct(m)}  momentum drawdown {pct(dd)}')
        OUT['days'][day] = dict(equal=e, mom=m, mom_dd=dd)


def sec_plot(show=SHOW):
    c = bt.Cerebro(stdstats=False)
    for n in SYMBOLS:
        d = bt.feeds.PandasData(dataname=DFS[n], name=n)
        d.plotinfo.plot = False
        c.adddata(d, name=n)
    c.addstrategy(Rebal, weights=EQ)
    c.broker.setcash(100000); c.broker.setcommission(commission=0.001)
    c.addobserver(bt.observers.Value)
    c.addobserver(bt.observers.Benchmark, data=c.datas[0], timeframe=bt.TimeFrame.NoTimeFrame)
    c.run()
    # without a window backtrader does not call plt.show(); the chart is only saved
    fig = c.plot(iplot=False, style='line', volume=False)[0][0]
    save_fig(fig, 'rebal.png', show)


SECS = dict(timer=sec_timer, cmp=sec_cmp, freq=sec_freq, mom=sec_mom,
            oos=sec_oos, wfo=sec_wfo, days=sec_days)

if __name__ == '__main__':
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    for k in (args or SECS):
        print(f'\n===== {k} =====')
        SECS[k]()
    if not args:
        sec_plot()
        json.dump(OUT, open('results.json', 'w', encoding='utf-8'),
                  ensure_ascii=False, indent=1, default=float)
