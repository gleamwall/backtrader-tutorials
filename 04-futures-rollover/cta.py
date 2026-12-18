"""cta.py — 展期收益和假跳空是同一件事的两面；价格拼错了，动量这类信号也会跟着错"""
import numpy as np
import pandas as pd


def cumulative_gap(rolls):
    """所有换月台阶连乘起来：拼接价格比真实持有少（多）赚的那一部分，百分比"""
    return ((1 + rolls["gap_pct"] / 100).prod() - 1) * 100


def momentum_signal(prices, window=60):
    """过去 window 天涨就做多，跌就做空：+1 / -1"""
    return np.sign(prices["close"].pct_change(window))


def signal_pnl(signal, true_price):
    """信号今天算出来，明天才能用：按真实（复权后）价格的日收益结算，年化收益率（%）"""
    daily = true_price["close"].pct_change()
    pnl = (signal.shift(1) * daily).dropna()
    return pnl.mean() * 252 * 100


def disagree_days(spliced, adjusted, window=60):
    """两套价格算出来的信号方向不一样的天数占比（%）"""
    a, b = momentum_signal(spliced, window), momentum_signal(adjusted, window)
    both = pd.concat([a, b], axis=1).dropna()
    return (both.iloc[:, 0] != both.iloc[:, 1]).mean() * 100
