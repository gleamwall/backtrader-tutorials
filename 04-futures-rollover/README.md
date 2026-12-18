# 04-futures-rollover · 期货换月 / Futures rolls in backtests

backtrader 教程第 4 期的代码：国债期货（TS / TF / T / TL）的主力合约、换月假跳空、复权、`bt.feeds.RollOver`、真实合约换月成本。
Code for episode 4 of the backtrader tutorial series: front-contract selection, fake roll gaps, price adjustment, `bt.feeds.RollOver` and real-contract roll costs on Chinese T-bond futures.

数据来自昭楹（GleamWall）接口，`gleamwall >= 0.4.0` 的 `cnfut_*` 函数。
Data comes from the GleamWall API through the `cnfut_*` functions in `gleamwall >= 0.4.0`.

## 运行 / Run

```bash
pip install -r requirements.txt
export GLEAMWALL_KEY=你的 key        # Windows PowerShell: $env:GLEAMWALL_KEY = "..."
python run.py                        # 全部章节；第一次会从接口取数（限速每分钟 60 次，约几分钟），之后读 cache/
python run.py roll                   # 只看换月表和假跳空
python run.py adjust strat rollover real basis products cta chart
python run.py chart --show           # 弹出真实的 matplotlib 窗口
```

## 文件 / Files

| 文件 | 内容 |
| --- | --- |
| `data.py` | 取数与缓存、认主力合约（只用前一天持仓量，只往后换）、拼接、换月表、差价 / 比例复权、接口主力连续 |
| `strategy.py` | 通道突破策略、回测装配、`RollOver` 规则、真实合约换月策略 |
| `analyzers.py` | 结果汇总、净值曲线、换月成本 |
| `cta.py` | 换月台阶连乘、60 天动量信号在拼接价格 / 复权价格上的对比 |
| `charts.py`, `helpers.py` | 画图和小函数 |
| `run.py` | 各章节入口 |

## 注意 / Notes

- 回测是教学演示：1 手、100 万元本金、手续费每手 3 元，滑点和保证金见 `strategy.py` 里的 `SPEC`，不构成投资建议。
- 接口会隐藏少数两边数据对不上的合约；取不到的合约代码会被跳过。TF 在 2018 年底到 2019 年初因此有约三个月没有数据，那一次换月算不出台阶，代码里直接跳过。
- 接口有问题欢迎指正。 Found a bug in the API? Please tell us.
