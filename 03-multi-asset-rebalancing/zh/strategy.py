"""strategy.py — 第 3 期用到的全部策略（逻辑与原版 cells 一致）"""
import backtrader as bt


class Rebal(bt.Strategy):
    """每月第一个交易日按固定权重再平衡（先卖后买）"""
    params = dict(weights={}, when=bt.timer.SESSION_START)

    def __init__(self):
        self.add_timer(when=self.p.when, monthdays=[1], monthcarry=True)
        self.count = 0

    def notify_timer(self, timer, when, *args, **kwargs):
        if min(len(d) for d in self.datas) == 0:
            return
        self.count += 1
        plan = []
        for d in self.datas:
            target = self.p.weights.get(d._name, 0) * 0.99
            now = self.broker.getvalue([d]) / self.broker.getvalue()
            plan.append((target - now, d, target))
        for diff, d, target in sorted(plan, key=lambda x: x[0]):
            self.order_target_percent(d, target=target)


class Once(Rebal):
    """只在第一次买入，之后不再调仓"""
    def notify_timer(self, *args, **kwargs):
        if self.count == 0:
            Rebal.notify_timer(self, *args, **kwargs)


class Rebal2(Rebal):
    """可限定调仓月份（allow），并统计手续费"""
    params = dict(allow=None)

    def __init__(self):
        self.add_timer(when=bt.timer.SESSION_START, monthdays=[1], monthcarry=True,
                       allow=self.p.allow)
        self.count = 0
        self.fee = 0

    def notify_order(self, order):
        if order.status == order.Completed:
            self.fee += order.executed.comm


class InvVol(Rebal2):
    """按过去 period 天波动率的倒数分配权重"""
    params = dict(period=60)

    def __init__(self):
        Rebal2.__init__(self)
        self.vol = {d: bt.ind.StdDev(bt.ind.PctChange(d.close, period=1), period=self.p.period)
                    for d in self.datas}
        self.first_weights = None

    def notify_timer(self, *args, **kwargs):
        if len(self) <= self.p.period:
            return
        inv = {d._name: 1 / self.vol[d][0] for d in self.datas}
        total = sum(inv.values())
        self.p.weights = {n: v / total for n, v in inv.items()}
        if self.first_weights is None:
            self.first_weights = dict(self.p.weights)
        Rebal.notify_timer(self, *args, **kwargs)


class Band(Rebal2):
    """偏离目标权重超过 band 才调仓"""
    params = dict(band=0.05)

    def notify_timer(self, *args, **kwargs):
        v = self.broker.getvalue()
        off = max(abs(self.broker.getvalue([d]) / v - self.p.weights.get(d._name, 0))
                  for d in self.datas)
        if off > self.p.band:
            super().notify_timer(*args, **kwargs)


class Mom(bt.Strategy):
    """动量轮动：每月持有过去 lookback 天涨得最多的 top 只"""
    params = dict(lookback=120, top=1)

    def __init__(self):
        self.mom = {d: bt.ind.ROC(d.close, period=self.p.lookback) for d in self.datas}
        self.add_timer(when=bt.timer.SESSION_START, monthdays=[1], monthcarry=True)

    def notify_timer(self, *args, **kwargs):
        if len(self) <= self.p.lookback:
            return
        rank = sorted(self.datas, key=lambda d: self.mom[d][0], reverse=True)
        pick = rank[:self.p.top]
        for d in self.datas:
            if d not in pick:
                self.order_target_percent(d, target=0)
        for d in pick:
            self.order_target_percent(d, target=0.99 / self.p.top)


class EqDay(Rebal):
    """等权，但在每月 day 号调仓"""
    params = dict(day=1)

    def __init__(self):
        self.add_timer(when=bt.timer.SESSION_START, monthdays=[self.p.day], monthcarry=True)
        self.count = 0


class MomDay(Mom):
    """动量，但在每月 day 号调仓"""
    params = dict(day=1)

    def __init__(self):
        self.mom = {d: bt.ind.ROC(d.close, period=self.p.lookback) for d in self.datas}
        self.add_timer(when=bt.timer.SESSION_START, monthdays=[self.p.day], monthcarry=True)


WEIGHTS = {
    '全买SPY': dict(SPY=1.0),
    '股六债四': dict(SPY=0.6, TLT=0.4),
    '四只等权': dict(SPY=0.25, QQQ=0.25, TLT=0.25, GLD=0.25),
}
