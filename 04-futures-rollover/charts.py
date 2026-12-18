"""charts.py — 第 4 期的图：用 matplotlib 画；run.py chart 调用，加 --show 会弹出真实窗口"""
import os
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import data
from helpers import save_fig

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei"]
plt.rcParams["axes.unicode_minus"] = False
BLUE, ORANGE, GREEN, RED = "#1f77b4", "#e0a100", "#2ca02c", "#d62728"


def prepare(product="T"):
    bars = data.load_bars(product)
    main = data.pick_main(bars)
    rolls = data.roll_table(bars, main)
    spliced = data.splice(bars, main)
    return bars, main, rolls, spliced, data.adjust_ratio(spliced, rolls)


def chart_two_answers(spliced, adjusted):
    """同一份数据，两个答案：从起点算起的累计收益（%）"""
    fig, ax = plt.subplots(figsize=(12.8, 6.4), dpi=100)
    ax.plot(spliced.index, (spliced["close"] / spliced["close"].iloc[0] - 1) * 100, label="直接拼接", color=BLUE, lw=2)
    ax.plot(adjusted.index, (adjusted["close"] / adjusted["close"].iloc[0] - 1) * 100, label="比例复权", color=ORANGE, lw=2)
    ax.set_title("国债期货 T 一直持有：同一份数据，两个答案", fontsize=16)
    ax.set_ylabel("累计收益（%）", fontsize=13)
    ax.grid(alpha=0.3)
    ax.legend(fontsize=13, loc="upper left")
    fig.tight_layout()
    return fig


def chart_open_interest(bars, main):
    """四个合约的持仓量，主力合约用粗线"""
    oi = bars.pivot(index="date", columns="contract", values="open_interest")["2024-12-02":"2025-12-31"]
    fig, ax = plt.subplots(figsize=(12.8, 6.4), dpi=100)
    for name, color in zip(["T2503.CFE", "T2506.CFE", "T2509.CFE", "T2512.CFE"], [BLUE, ORANGE, GREEN, RED]):
        ax.plot(oi.index, oi[name] / 1000, label=name[:5], color=color, lw=1.6)
        picked = main["2024-12-02":"2025-12-31"] == name
        ax.plot(oi.index[picked.reindex(oi.index).fillna(False).values], oi[name][picked.reindex(oi.index).fillna(False).values] / 1000, color=color, lw=5)
    ax.set_title("同一时间有好几个合约：持仓量最大的是主力（粗线）", fontsize=16)
    ax.set_ylabel("持仓量（千手）", fontsize=13)
    ax.grid(alpha=0.3)
    ax.legend(fontsize=13, loc="upper left")
    fig.tight_layout()
    return fig


def chart_gap(bars):
    """2016 年 5 月换月：6 月合约和 9 月合约的收盘价"""
    close = bars.pivot(index="date", columns="contract", values="close")["2016-04-18":"2016-05-20"]
    fig, ax = plt.subplots(figsize=(12.8, 6.4), dpi=100)
    ax.plot(close.index, close["T1606.CFE"], label="T1606", color=BLUE, lw=2.5, marker="o", ms=4)
    ax.plot(close.index, close["T1609.CFE"], label="T1609", color=ORANGE, lw=2.5, marker="o", ms=4)
    ax.axvline(close.index[close.index >= "2016-05-05"][0], color=RED, ls="--")
    ax.annotate("5 月 5 日换月：直接拼接从 99.8 掉到 98.4", (close.index[close.index >= "2016-05-05"][0], 99.1),
                (close.index[3], 97.15), fontsize=14, color=RED, arrowprops=dict(arrowstyle="->", color=RED))
    ax.set_ylim(97.0, 100.8)
    ax.set_title("2016 年 5 月：国债期货 T 换月，两个合约同一天价差将近 1.5", fontsize=16)
    ax.grid(alpha=0.3)
    ax.legend(fontsize=13)
    fig.tight_layout()
    return fig


def chart_splice_vs_adjusted(spliced, adjusted):
    """直接拼接 vs 比例复权的价格（起点 = 100）"""
    fig, ax = plt.subplots(figsize=(12.8, 6.4), dpi=100)
    ax.plot(spliced.index, spliced["close"], label="直接拼接", color=BLUE, lw=2)
    ax.plot(adjusted.index, adjusted["close"], label="比例复权", color=ORANGE, lw=2)
    ax.set_title("45 次换月，45 个台阶：复权把台阶抹平", fontsize=16)
    ax.grid(alpha=0.3)
    ax.legend(fontsize=13, loc="upper left")
    fig.tight_layout()
    return fig


def chart_equity():
    """同一个策略、五种数据：账户净值（起点 100）。要先跑过 run.py strat rollover real"""
    fig, ax = plt.subplots(figsize=(12.8, 6.4), dpi=100)
    names = [("spliced", "直接拼接", BLUE), ("rollover", "bt.feeds.RollOver", GREEN), ("diff-adjusted", "差价复权", "#9467bd"),
             ("ratio-adjusted", "比例复权", ORANGE), ("real", "真实合约换月", "#555555")]
    for key, label, color in names:
        path = os.path.join(data.CACHE, f"equity_{key}.csv")
        s = pd.read_csv(path, index_col=0, parse_dates=True)["equity"] / 10000
        ax.plot(s.index, s, label=f"{label} {s.iloc[-1] - 100:+.2f}%", color=color, lw=1.8)
    ax.set_title("同一个通道突破策略，五种价格：账户净值（起点 100）", fontsize=16)
    ax.grid(alpha=0.3)
    ax.legend(fontsize=12, loc="upper left")
    fig.tight_layout()
    return fig


def chart_volume(bars, main):
    """按成交量选主力会来回跳：找到第一次「换回旧合约」的那一天，看前后两个合约的成交量和持仓量"""
    by_volume = data.pick_main(bars, "volume", forward_only=False)
    back = by_volume[by_volume < by_volume.cummax()]
    day = back.index[0]
    pair = [by_volume.cummax().loc[day], back.iloc[0]]
    pair = sorted(set(by_volume[day - pd.Timedelta(days=30):day + pd.Timedelta(days=30)]))[:2]
    window = slice(day - pd.Timedelta(days=30), day + pd.Timedelta(days=30))
    fig, axes = plt.subplots(1, 2, figsize=(12.8, 6.4), dpi=100)
    for ax, col, title in ((axes[0], "volume", "成交量（手）"), (axes[1], "open_interest", "持仓量（手）")):
        table = bars.pivot(index="date", columns="contract", values=col)[window]
        for name, color in zip(pair, (BLUE, ORANGE)):
            ax.plot(table.index, table[name], label=name[:5], color=color, lw=2)
        ax.axvline(day, color=RED, ls="--")
        ax.set_title(title, fontsize=14)
        ax.grid(alpha=0.3)
        ax.legend(fontsize=12)
        ax.tick_params(axis="x", rotation=30)
    fig.suptitle(f"成交量选主力会来回切换（红线：{day:%Y-%m-%d} 换回旧合约）；持仓量只往后走", fontsize=15)
    fig.tight_layout()
    return fig


def chart_products():
    """四个品种：一直持有、通道突破，直接拼接 vs 比例复权。要先跑过 run.py products"""
    table = pd.read_csv(os.path.join(data.CACHE, "products.csv"))
    fig, axes = plt.subplots(1, 2, figsize=(12.8, 6.4), dpi=100)
    x = np.arange(len(table))
    for ax, a, b, title in ((axes[0], "hold spliced%", "hold ratio%", "一直持有：累计收益（%）"),
                            (axes[1], "channel spliced%", "channel ratio%", "通道突破：累计收益（%）")):
        ax.bar(x - 0.2, table[a], 0.4, label="直接拼接", color=BLUE)
        ax.bar(x + 0.2, table[b], 0.4, label="比例复权", color=ORANGE)
        ax.set_xticks(x, table["product"])
        ax.axhline(0, color="#333333", lw=0.8)
        ax.set_title(title, fontsize=14)
        ax.grid(alpha=0.3, axis="y")
        ax.legend(fontsize=12)
    fig.suptitle("TS、TF、T、TL 四个品种：拼法一变，结果就变", fontsize=16)
    fig.tight_layout()
    return fig


def chart_cta():
    """换月台阶连乘 和 动量信号：直接拼接 vs 比例复权。要先跑过 run.py cta"""
    table = pd.read_csv(os.path.join(data.CACHE, "cta.csv"))
    fig, axes = plt.subplots(1, 2, figsize=(12.8, 6.4), dpi=100)
    x = np.arange(len(table))
    axes[0].bar(x, table["sum of steps%"], color=RED)
    axes[0].set_xticks(x, table["product"])
    axes[0].set_title("所有换月台阶连乘（%）：拼接比真实持有少赚的", fontsize=13)
    axes[0].grid(alpha=0.3, axis="y")
    axes[1].bar(x - 0.2, table["annual% (spliced signal)"], 0.4, label="用拼接价算信号", color=BLUE)
    axes[1].bar(x + 0.2, table["annual% (adjusted signal)"], 0.4, label="用复权价算信号", color=ORANGE)
    axes[1].set_xticks(x, table["product"])
    axes[1].set_title("60 天动量信号的年化收益（%）", fontsize=13)
    axes[1].grid(alpha=0.3, axis="y")
    axes[1].legend(fontsize=12)
    fig.tight_layout()
    return fig


def draw_all(show):
    bars, main, rolls, spliced, adjusted = prepare()
    figs = [("two_answers", chart_two_answers(spliced, adjusted)), ("open_interest", chart_open_interest(bars, main)),
            ("gap", chart_gap(bars)), ("splice_vs_adjusted", chart_splice_vs_adjusted(spliced, adjusted)),
            ("volume", chart_volume(bars, main))]
    for name, maker in (("equity", chart_equity), ("products", chart_products), ("cta", chart_cta)):
        try:
            figs.append((name, maker()))
        except FileNotFoundError:
            print(f"skip {name}: run run.py strat rollover real products cta first")
    for name, fig in figs:
        save_fig(fig, f"{name}.png", show)
