"""helpers.py — 通用小函数：金额和百分比格式、打印回测结果、画图窗口"""
import os
import matplotlib

FIGS = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'figs')


def money(x):
    """金额：296516.3 → $296,516"""
    return f'${x:,.0f}'


def pct(x):
    """收益率：1.965 → 196.5%"""
    return f'{x * 100:.1f}%'


def report(out, name, c, s):
    """打印一行回测结果，同时记进 out 字典"""
    from analyzers import summary
    r = summary(c, s)
    print(f"{name:<8} 总收益 {pct(r['总收益'])}  回撤 {pct(r['最大回撤'])}  夏普 {r['夏普']:.2f}"
          f"  调仓 {s.count} 次  手续费 {money(s.fee)}")
    out[name] = dict(r, 调仓=s.count, 手续费=s.fee)


def use_backend(show):
    """show=True 弹出真实窗口（TkAgg），否则只在内存里画（Agg）。要在画图之前调用"""
    matplotlib.use('TkAgg' if show else 'Agg', force=True)


def save_fig(fig, name, show):
    """图存到 figs/name；show=True 时再弹出窗口"""
    os.makedirs(FIGS, exist_ok=True)
    fig.savefig(os.path.join(FIGS, name), dpi=110, bbox_inches='tight')
    if show:
        import matplotlib.pyplot as plt
        plt.show()
