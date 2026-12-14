"""run.py — 第 3 期全部实验。
用法：python run.py [节名 ...]，不带参数跑全部；加 --show 弹出图表窗口"""
import os, sys, json, time, warnings
warnings.filterwarnings('ignore')

# SHOW=False（默认）：图只存成 figs/*.png，不弹窗。
# 加 --show 运行时才用 TkAgg 弹出真实窗口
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
EQ = WEIGHTS['四只等权']


def sec_timer():
    for when, lab in [(bt.timer.SESSION_END, '收盘时'), (bt.timer.SESSION_START, '开盘时')]:
        c, s = run(Rebal, weights=WEIGHTS['股六债四'], when=when)
        print(f'股六债四 定时器{lab}  调仓 {s.count} 次  期末资产 {money(c.broker.getvalue())}')
        OUT[f'股六债四_{lab}'] = dict(调仓=s.count, 期末资产=c.broker.getvalue())


def sec_cmp():
    rows, yrs = {}, {}
    for k, w in WEIGHTS.items():
        c, s = run(Rebal, weights=w)
        rows[k] = summary(c, s); yrs[k] = years(s)
    t = pd.DataFrame(rows).T
    print(pd.DataFrame({'总收益': t['总收益'].map(pct), '最大回撤': t['最大回撤'].map(pct),
                        '夏普': t['夏普'].round(2), '期末资产': t['期末资产'].map(money)}))
    print(pd.DataFrame(yrs).map(pct))
    OUT['对比'] = rows; OUT['逐年'] = {k: {str(y): v for y, v in d.items()} for k, d in yrs.items()}
    c, s = run(Once, weights=EQ)
    r = summary(c, s)
    print(f"四只等权 只买一次不调仓  总收益 {pct(r['总收益'])}  "
          f"回撤 {pct(r['最大回撤'])}  夏普 {r['夏普']:.2f}")
    OUT['只买一次'] = r


def sec_freq():
    report(OUT, '每月', *run(Rebal2, weights=EQ))
    report(OUT, '每季', *run(Rebal2, weights=EQ, allow=lambda d: d.month in (1, 4, 7, 10)))
    c, s = run(InvVol)
    print('波动率倒数 第一次的权重', {n: pct(w) for n, w in s.first_weights.items()})
    report(OUT, '波动率倒数', c, s)
    for b in [0.03, 0.05, 0.10]:
        report(OUT, f'偏离{b:.0%}', *run(Band, weights=EQ, band=b))


def sec_mom():
    c, s = run(Mom)
    r = summary(c, s)
    print(f"动量 120 天 选 1 只  总收益 {pct(r['总收益'])}  回撤 {pct(r['最大回撤'])}")
    OUT['动量默认'] = r
    t0 = time.time(); scan(Mom, maxcpus=1); t1 = time.time()
    full = scan(Mom); t2 = time.time()
    print(f'参数扫描 16 组  单核 {t1 - t0:.1f} 秒  多核 {t2 - t1:.1f} 秒')
    print(full.sort_values(ascending=False).head(5).map(pct))
    OUT['扫描耗时'] = dict(单核=t1 - t0, 多核=t2 - t1)
    OUT['全样本前五'] = {str(k): v for k, v in full.sort_values(ascending=False).head(5).items()}


def sec_oos():
    train = scan(Mom, end='2021'); test = scan(Mom, start='2022')
    best = train.idxmax()
    rank = int((test > test[best]).sum() + 1)
    print(f'训练集最好 lookback={best[0]} top={best[1]}  训练集 {pct(train.max())}')
    print(f'测试集收益 {pct(test[best])}  排名 {rank} / {len(test)}')
    OUT['样本外'] = dict(最优参数=list(best), 训练集=train.max(), 测试集=test[best],
                       排名=rank, 组数=len(test))
    c, s = run(Rebal, start='2022', weights=EQ)
    spy = DFS['SPY']['2022':]['close']
    print(f"2022 年以后  等权再平衡 {pct(c.broker.getvalue() / 1e5 - 1)}  "
          f"SPY 一直持有 {pct(spy.iloc[-1] / spy.iloc[0] - 1)}")
    OUT['2022后'] = dict(等权=c.broker.getvalue() / 1e5 - 1, SPY=spy.iloc[-1] / spy.iloc[0] - 1)


def sec_wfo():
    yr = yearly(Mom)
    rows = []
    for y in range(2020, 2027):
        past = (1 + yr.loc[y - 3:y - 1]).prod() - 1
        best = past.idxmax()
        rows.append((y, f'{best[0]}天/{best[1]}只', past.max(), yr.loc[y, best]))
    wfo = pd.DataFrame(rows, columns=['测试年', '选中参数',
                                      '前三年收益', '当年收益']).set_index('测试年')
    acc = (1 + wfo['当年收益']).prod() - 1
    print(wfo.assign(前三年收益=wfo['前三年收益'].map(pct), 当年收益=wfo['当年收益'].map(pct)))
    print('滚动选参 累计', pct(acc))
    fixed = (1 + yr.loc[2020:2026]).prod() - 1
    c, s = run(Rebal, weights=EQ)
    eq = years(s)
    eqacc = np.prod([1 + eq[y] for y in range(2020, 2027)]) - 1
    spy = DFS['SPY']['close']
    spyacc = spy['2026'].iloc[-1] / spy['2019'].iloc[-1] - 1
    print(f'16 组固定参数 最好 {pct(fixed.max())}  中位数 {pct(fixed.median())}  '
          f'最差 {pct(fixed.min())}')
    print(f'四只等权 {pct(eqacc)}   SPY 一直持有 {pct(spyacc)}')
    OUT['滚动'] = dict(累计=acc, 固定最好=fixed.max(), 固定中位=fixed.median(),
                      固定最差=fixed.min(),
                     等权=eqacc, SPY=spyacc, 明细=[[int(a), b, c_, d] for a, b, c_, d in rows])


def sec_days():
    OUT['调仓日'] = {}
    for day in [1, 8, 15, 22]:
        c1, s1 = run(EqDay, weights=EQ, day=day)
        c2, s2 = run(MomDay, day=day)
        e, m = c1.broker.getvalue() / 1e5 - 1, c2.broker.getvalue() / 1e5 - 1
        dd = s2.analyzers.dd.get_analysis().max.drawdown / 100
        print(f'每月 {day:>2} 号调仓  等权 {pct(e)}  动量 {pct(m)}  动量回撤 {pct(dd)}')
        OUT['调仓日'][day] = dict(等权=e, 动量=m, 动量回撤=dd)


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
    # 不弹窗时 backtrader 不调用 plt.show()，图只存文件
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
