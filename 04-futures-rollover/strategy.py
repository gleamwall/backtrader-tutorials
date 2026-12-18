"""strategy.py — 通道突破：收盘突破前 20 天最高价做多，跌破前 20 天最低价做空；
多单跌破前 10 天最低价平仓，空单反过来"""
import backtrader as bt
import pandas as pd

CASH, COMMISSION = 1_000_000, 3
COLUMNS = ["open", "high", "low", "close", "volume"]
# 每个品种：合约乘数、每手保证金（元）、滑点（价格点）
SPEC = {"T": (10_000, 20_000, 0.005), "TF": (10_000, 12_000, 0.005),
        "TS": (20_000, 10_000, 0.002), "TL": (10_000, 38_000, 0.01)}


class ChannelBreakout(bt.Strategy):
    params = dict(enter=20, leave=10, lots=1)

    def __init__(self):
        d = self.data
        self.upper = bt.indicators.Highest(d.high, period=self.p.enter, subplot=False)
        self.lower = bt.indicators.Lowest(d.low, period=self.p.enter, subplot=False)
        self.exit_long = bt.indicators.Lowest(d.low, period=self.p.leave, subplot=False)
        self.exit_short = bt.indicators.Highest(d.high, period=self.p.leave, subplot=False)

    def next(self):
        close, size = self.data.close[0], self.position.size
        if size == 0:
            if close > self.upper[-1]:
                self.order_target_size(target=self.p.lots)
            elif close < self.lower[-1]:
                self.order_target_size(target=-self.p.lots)
        elif size > 0 and close < self.exit_long[-1]:
            self.order_target_size(target=0)
        elif size < 0 and close > self.exit_short[-1]:
            self.order_target_size(target=0)


def make_cerebro(product="T"):
    mult, margin, slip = SPEC[product]
    cerebro = bt.Cerebro(stdstats=False)
    cerebro.broker.setcash(CASH)
    cerebro.broker.setcommission(commission=COMMISSION, margin=margin, mult=mult)
    cerebro.broker.set_slippage_fixed(slip)
    cerebro.addanalyzer(bt.analyzers.TradeAnalyzer, _name="trades")
    cerebro.addanalyzer(bt.analyzers.DrawDown, _name="drawdown")
    cerebro.addanalyzer(bt.analyzers.TimeReturn, _name="daily", timeframe=bt.TimeFrame.Days)
    return cerebro


def backtest(table, product="T", **params):
    """table：DataFrame，索引是日期，列 open high low close volume"""
    cerebro = make_cerebro(product)
    cerebro.adddata(bt.feeds.PandasData(dataname=table[COLUMNS]))
    cerebro.addstrategy(ChannelBreakout, **params)
    return cerebro, cerebro.run()[0]


# ---------------------------------------------------------------- 方式一：backtrader 自带的 RollOver
def rollover_rules(contracts, window=40):
    """RollOver 要两个函数：checkdate 管什么时候检查，checkcondition 管满足什么条件就换"""
    last_day = dict(zip(contracts["contract"], pd.to_datetime(contracts["last_trade_date"])))

    def checkdate(dt, d):
        return (last_day[d._name] - pd.Timestamp(dt)).days <= window    # 离最后交易日 40 天以内才检查

    def checkcondition(d0, d1):
        return d1.openinterest[0] > d0.openinterest[0]                   # 下一个合约持仓量更大就换

    return checkdate, checkcondition


def backtest_rollover(bars, contracts, product="T", **params):
    """把每个合约各做成一条数据，按到期先后交给 bt.feeds.RollOver 自动换月"""
    feeds = []
    for name, g in bars.groupby("contract"):
        table = g.set_index("date")[COLUMNS + ["open_interest"]].rename(columns={"open_interest": "openinterest"})
        feeds.append(bt.feeds.PandasData(dataname=table, name=name))
    feeds.sort(key=lambda f: f._name)
    checkdate, checkcondition = rollover_rules(contracts)
    cerebro = make_cerebro(product)
    cerebro.rolloverdata(*feeds, name=product, checkdate=checkdate, checkcondition=checkcondition)
    cerebro.addstrategy(ChannelBreakout, **params)
    return cerebro, cerebro.run()[0]


# ---------------------------------------------------------------- 方式二：自己在真实合约上下单
def channel_signal(close, upper, lower, exit_long, exit_short, size):
    """返回目标仓位 -1/0/1；不反手：平仓后下一根再决定是否开反向"""
    if size == 0:
        return 1 if close > upper else (-1 if close < lower else 0)
    if size > 0 and close < exit_long:
        return 0
    if size < 0 and close > exit_short:
        return 0
    return size


class RealRoll(bt.Strategy):
    """data0 = 复权后的主力连续数据（只用来算信号），data1 以后 = 每个真实合约（只用来成交）"""
    params = dict(enter=20, leave=10, lots=1, next_main=None)

    def __init__(self):
        d = self.datas[0]
        self.upper = bt.indicators.Highest(d.high, period=self.p.enter, subplot=False)
        self.lower = bt.indicators.Lowest(d.low, period=self.p.enter, subplot=False)
        self.exit_long = bt.indicators.Lowest(d.low, period=self.p.leave, subplot=False)
        self.exit_short = bt.indicators.Highest(d.high, period=self.p.leave, subplot=False)
        self.by_name = {x._name: x for x in self.datas[1:]}
        self.current, self.direction, self.roll_count = None, 0, 0

    def prenext(self):          # 真实合约上市时间不同，data0 以外的数据没齐也要往下走
        self.next()

    def next(self):
        today = self.datas[0].datetime.date(0)
        tomorrow_main = self.p.next_main.get(pd.Timestamp(today))
        if tomorrow_main is None or len(self) <= self.p.enter:
            return                                 # 前 20 天通道还没算出来，只记录主力
        target = channel_signal(self.datas[0].close[0], self.upper[-1], self.lower[-1],
                                self.exit_long[-1], self.exit_short[-1], self.direction)
        if self.current is not None and tomorrow_main != self.current and self.direction != 0 and target == self.direction:
            self.close(data=self.by_name[self.current])                    # 明天要换主力：旧合约平掉，
            (self.buy if target > 0 else self.sell)(data=self.by_name[tomorrow_main], size=self.p.lots)   # 新合约上开同样方向
            self.roll_count += 1
            self.current = tomorrow_main
        elif target != self.direction:
            if self.direction != 0:
                self.close(data=self.by_name[self.current])
            if target != 0:
                (self.buy if target > 0 else self.sell)(data=self.by_name[tomorrow_main], size=self.p.lots)
                self.current = tomorrow_main
            else:
                self.current = None
            self.direction = target


def backtest_real_roll(adjusted, bars, next_main, product="T", **params):
    cerebro = make_cerebro(product)
    cerebro.adddata(bt.feeds.PandasData(dataname=adjusted[COLUMNS]), name="adjusted_main")
    for contract, g in bars.groupby("contract"):
        cerebro.adddata(bt.feeds.PandasData(dataname=g.set_index("date")[COLUMNS]), name=contract)
    cerebro.addstrategy(RealRoll, next_main=next_main, **params)
    return cerebro, cerebro.run()[0]
