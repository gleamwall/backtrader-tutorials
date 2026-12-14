"""strategy.py — every strategy used in episode 3"""
import backtrader as bt


class Rebal(bt.Strategy):
    """Rebalance to fixed weights on the first trading day of each month (sell first)"""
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
    """Buy once on the first rebalance day, then never again"""
    def notify_timer(self, *args, **kwargs):
        if self.count == 0:
            Rebal.notify_timer(self, *args, **kwargs)


class Rebal2(Rebal):
    """Choose which months may rebalance (allow) and add up the fees"""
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
    """Weights by inverse volatility over the past period days"""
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
    """Rebalance only when a weight drifts more than band from target"""
    params = dict(band=0.05)

    def notify_timer(self, *args, **kwargs):
        v = self.broker.getvalue()
        off = max(abs(self.broker.getvalue([d]) / v - self.p.weights.get(d._name, 0))
                  for d in self.datas)
        if off > self.p.band:
            super().notify_timer(*args, **kwargs)


class Mom(bt.Strategy):
    """Momentum rotation: hold the top ETFs by return over the past lookback days"""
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
    """Equal weight, rebalanced on day-of-month `day`"""
    params = dict(day=1)

    def __init__(self):
        self.add_timer(when=bt.timer.SESSION_START, monthdays=[self.p.day], monthcarry=True)
        self.count = 0


class MomDay(Mom):
    """Momentum, rebalanced on day-of-month `day`"""
    params = dict(day=1)

    def __init__(self):
        self.mom = {d: bt.ind.ROC(d.close, period=self.p.lookback) for d in self.datas}
        self.add_timer(when=bt.timer.SESSION_START, monthdays=[self.p.day], monthcarry=True)


WEIGHTS = {
    'All SPY': dict(SPY=1.0),
    '60/40': dict(SPY=0.6, TLT=0.4),
    'Equal 4': dict(SPY=0.25, QQQ=0.25, TLT=0.25, GLD=0.25),
}
