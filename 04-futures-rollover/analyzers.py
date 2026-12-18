"""analyzers.py — 把 backtrader 的结果整理成一行：期末、收益、交易笔数、最大回撤"""
import os
import pandas as pd
from strategy import CASH
import data


def summary(cerebro, result):
    trades = result.analyzers.trades.get_analysis()
    final = cerebro.broker.getvalue()
    return {"final": round(final), "return%": round((final / CASH - 1) * 100, 2),
            "trades": trades.total.closed if "total" in trades else 0,
            "max_dd%": round(result.analyzers.drawdown.get_analysis().max.drawdown, 1)}


def equity_curve(result):
    """每天的账户净值：从 TimeReturn 的日收益累乘出来"""
    daily = pd.Series(result.analyzers.daily.get_analysis())
    daily.index = pd.to_datetime(daily.index)
    return (1 + daily).cumprod() * CASH


def save_equity(name, result):
    """净值曲线存进 cache/，画图时直接读"""
    os.makedirs(data.CACHE, exist_ok=True)
    equity_curve(result).to_csv(os.path.join(data.CACHE, f"equity_{name}.csv"), header=["equity"])


def hold_return(prices):
    """一直持有的收益率（%）"""
    return (prices.iloc[-1] / prices.iloc[0] - 1) * 100


def roll_cost(rolls, product="T", lots=1):
    """每次真实换月：旧合约平掉 + 新合约开仓，两笔，各付手续费和滑点（元）"""
    from strategy import SPEC, COMMISSION
    mult, _, slip = SPEC[product]
    return rolls * 2 * lots * (COMMISSION + slip * mult)
