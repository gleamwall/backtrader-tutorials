"""analyzers.py — 回测引擎配置、分析器和结果格式化"""
import numpy as np
import pandas as pd
import backtrader as bt
from data import load_all, SYMBOLS

CASH = 100000
FEE = 0.001
DFS = load_all()
GRID = dict(lookback=[20, 40, 60, 90, 120, 150, 180, 250], top=[1, 2])


def make_cerebro(start=None, end=None, **kw):
    c = bt.Cerebro(**kw)
    for n in SYMBOLS:
        c.adddata(bt.feeds.PandasData(dataname=DFS[n][start:end]), name=n)
    c.broker.setcash(CASH)
    c.broker.setcommission(commission=FEE)
    return c


def run(strat, start=None, end=None, **kw):
    c = make_cerebro(start, end)
    c.addstrategy(strat, **kw)
    c.addanalyzer(bt.analyzers.DrawDown, _name='dd')
    c.addanalyzer(bt.analyzers.SharpeRatio, _name='sr', timeframe=bt.TimeFrame.Days,
                  annualize=True, riskfreerate=0.0)
    c.addanalyzer(bt.analyzers.TimeReturn, _name='yr', timeframe=bt.TimeFrame.Years)
    s = c.run()[0]
    return c, s


def summary(c, s):
    return {'总收益': c.broker.getvalue() / CASH - 1,
            '最大回撤': -s.analyzers.dd.get_analysis().max.drawdown / 100,
            '夏普': s.analyzers.sr.get_analysis()['sharperatio'],
            '期末资产': c.broker.getvalue()}


def years(s):
    return {d.year: v for d, v in s.analyzers.yr.get_analysis().items()}


def _one(job):
    """跑一组参数，返回 (参数, 总收益, 逐年收益)。每组都用一个全新的 Cerebro。"""
    strat, start, end, lookback, top = job
    c, s = run(strat, start, end, lookback=lookback, top=top)
    return (lookback, top), c.broker.getvalue() / CASH - 1, years(s)


def _jobs(strat, start=None, end=None):
    return [(strat, start, end, lb, tp) for lb in GRID['lookback'] for tp in GRID['top']]


def _map(jobs, maxcpus):
    # 注意：不用 cerebro.optstrategy。策略里用了 add_timer，optstrategy 连续跑多组参数时
    # 前面几组的定时器不会清掉，还会接着在同一个 broker 上下单，结果会串（backtrader 1.9.78）。
    if maxcpus == 1:
        return [_one(j) for j in jobs]
    from multiprocessing import Pool
    with Pool(maxcpus) as pool:
        return pool.map(_one, jobs)


def scan(strat, start=None, end=None, maxcpus=None):
    """参数扫描：返回 {(lookback, top): 总收益}"""
    return pd.Series({k: r for k, r, _ in _map(_jobs(strat, start, end), maxcpus)})


def yearly(strat, maxcpus=None):
    """参数扫描：返回每组参数每年的收益"""
    return pd.DataFrame({k: y for k, _, y in _map(_jobs(strat), maxcpus)})
