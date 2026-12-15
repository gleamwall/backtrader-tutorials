"""helpers.py — small tools: money and percent formats, result printing, chart window"""
import os
import matplotlib

FIGS = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'figs')


def money(x):
    """Money: 296516.3 → $296,516"""
    return f'${x:,.0f}'


def pct(x):
    """Return: 1.965 → 196.5%"""
    return f'{x * 100:.1f}%'


def report(out, name, c, s):
    """Print one result line and store it in the out dict"""
    from analyzers import summary
    r = summary(c, s)
    print(f"{name:<10} return {pct(r['return'])}  drawdown {pct(r['max_dd'])}  Sharpe {r['sharpe']:.2f}"
          f"  trades {s.count}  fees {money(s.fee)}")
    out[name] = dict(r, rebalances=s.count, fees=s.fee)


def use_backend(show):
    """show=True opens a real window (TkAgg), else draw in memory (Agg). Call first"""
    matplotlib.use('TkAgg' if show else 'Agg', force=True)


def save_fig(fig, name, show):
    """Save the figure to figs/name; with show=True also open a window"""
    os.makedirs(FIGS, exist_ok=True)
    fig.savefig(os.path.join(FIGS, name), dpi=110, bbox_inches='tight')
    if show:
        import matplotlib.pyplot as plt
        plt.show()
