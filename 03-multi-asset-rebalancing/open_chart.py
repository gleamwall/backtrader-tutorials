"""Opening chart: SPY / QQQ / TLT / GLD rebased to 100

python open_chart.py          save the preview figs/four_prices.png only
python open_chart.py --show   open a real matplotlib window
"""
import os
import sys
import matplotlib

SHOW = '--show' in sys.argv
matplotlib.use('TkAgg' if SHOW else 'Agg', force=True)
import matplotlib.pyplot as plt
from data import load_all

HERE = os.path.dirname(os.path.abspath(__file__))
plt.rcParams['font.sans-serif'] = ['Microsoft YaHei']
plt.rcParams['axes.unicode_minus'] = False

fig, ax = plt.subplots(figsize=(12, 7), dpi=100)
for name, color in zip(['SPY', 'QQQ', 'TLT', 'GLD'], ['#1f77b4', '#d62728', '#2ca02c', '#e0a100']):
    close = load_all()[name]['close']
    ax.plot(close.index, close / close.iloc[0] * 100, label=name, color=color, linewidth=1.8)
ax.set_title('SPY / QQQ / TLT / GLD adjusted close (start = 100)', fontsize=16)
ax.set_ylabel('Relative to start (start = 100)', fontsize=13)
ax.tick_params(labelsize=12)
ax.grid(alpha=0.3)
ax.legend(fontsize=13, loc='upper left')
fig.tight_layout()

if SHOW:
    plt.show()
else:
    os.makedirs(os.path.join(HERE, 'figs'), exist_ok=True)
    fig.savefig(os.path.join(HERE, 'figs', 'four_prices.png'), dpi=100)
