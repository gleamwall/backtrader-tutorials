"""helpers.py — 通用小函数：金额和百分比格式、打印一行结果、画图窗口"""
import os
import matplotlib

FIGS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "figs")


def money(x):
    """金额：1015273.4 → 1,015,273 yuan"""
    return f"{x:,.0f} yuan"


def pct(x):
    """百分数：1.53 → +1.53%"""
    return f"{x:+.2f}%"


def report(out, name, cerebro, result):
    """打印一行回测结果，同时记进 out 字典"""
    from analyzers import summary
    r = summary(cerebro, result)
    print(f"{name:<22} final {r['final']:>9,}  return {pct(r['return%']):>8}  trades {r['trades']:>3}  max drawdown {r['max_dd%']:>4}%")
    out[name] = r


def use_backend(show):
    """show=True 弹出真实窗口（TkAgg），否则只在内存里画（Agg）。要在画图之前调用"""
    matplotlib.use("TkAgg" if show else "Agg", force=True)


def save_fig(fig, name, show):
    """图存到 figs/name；show=True 时再弹出窗口"""
    os.makedirs(FIGS, exist_ok=True)
    fig.savefig(os.path.join(FIGS, name), dpi=110, bbox_inches="tight")
    if show:
        import matplotlib.pyplot as plt
        plt.show()
