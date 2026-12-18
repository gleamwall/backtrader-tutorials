"""data.py — 国债期货日线：从昭楹接口取数 → 认主力合约 → 拼接 / 复权"""
import os
import time
import pandas as pd
import gleamwall as gw

CACHE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "cache")


def fetch_contracts(product="T"):
    """某个品种全部合约：已到期的 + 还在交易的，合并起来"""
    client = gw.client()
    both = [client.cnfut_contracts(product + ".CFE", active=flag) for flag in (False, True)]
    return pd.concat(both).drop_duplicates("contract").sort_values("contract").reset_index(drop=True)


def fetch_bars(product="T"):
    """从接口取一个品种所有合约的日线（接口限速 60 次/分钟）"""
    client = gw.client()
    frames = []
    for name in fetch_contracts(product)["contract"]:
        time.sleep(1.1)
        try:
            bars = client.cnfut_daily(name).reset_index()
        except gw.GleamWallError:   # 接口隐藏了几个两边数据对不上的合约，取不到就跳过
            print("skip", name)
            continue
        frames.append(bars.assign(contract=name))
    return pd.concat(frames, ignore_index=True)


def load_bars(product="T"):
    """读日线：一行是一个合约的一天。第一次从接口取，之后读 cache/"""
    path = os.path.join(CACHE, f"{product}_bars.csv")
    if not os.path.exists(path):
        os.makedirs(CACHE, exist_ok=True)
        fetch_bars(product).to_csv(path, index=False)
    bars = pd.read_csv(path, parse_dates=["date"])
    return bars[bars["volume"] > 0].sort_values(["date", "contract"]).reset_index(drop=True)


def load_contracts(product="T"):
    path = os.path.join(CACHE, f"{product}_contracts.csv")
    if not os.path.exists(path):
        os.makedirs(CACHE, exist_ok=True)
        fetch_contracts(product).to_csv(path, index=False)
    return pd.read_csv(path)


def pick_main(bars, by="open_interest", forward_only=True):
    """第 t 天交易哪个合约，只看第 t-1 天的持仓量（今天的收盘后才知道）。返回 Series: date → contract"""
    table = bars.pivot(index="date", columns="contract", values=by)
    yesterday = table.shift(1).iloc[1:]   # 第一天没有「昨天」
    yesterday = yesterday.where(table.notna().iloc[1:])   # 今天没有行情的合约不能选
    yesterday = yesterday.dropna(how="all")               # 一个候选都没有的日子（新品种刚上市）跳过
    main = yesterday.idxmax(axis=1)       # 昨天持仓量最大的合约
    if forward_only:
        main = main.cummax()              # 合约代码越晚越大：只允许往后换
    return main.dropna()


def splice(bars, main):
    """每天取主力合约当天的行情，直接首尾相连（有假跳空）"""
    keys = pd.MultiIndex.from_arrays([main.index, main.values], names=["date", "contract"])
    return bars.set_index(["date", "contract"]).loc[keys].reset_index().set_index("date")


def roll_table(bars, main):
    """每次换月：换月日、旧合约、新合约，以及前一天两个合约的收盘价差（假跳空 = 新 - 旧）"""
    close = bars.pivot(index="date", columns="contract", values="close")
    rows, previous = [], None
    for day, contract in main.items():
        if previous is not None and contract != previous:
            before = close.index[close.index.get_loc(day) - 1]
            old, new = close.at[before, previous], close.at[before, contract]
            if pd.notna(old) and pd.notna(new):   # 前一天有一边没有行情（接口隐藏了中间的合约）：算不出台阶，跳过
                rows.append({"roll_date": day, "old": previous, "new": contract, "old_close": old,
                             "new_close": new, "gap": new - old, "gap_pct": (new / old - 1) * 100})
        previous = contract
    return pd.DataFrame(rows)


PRICE_COLUMNS = ["open", "high", "low", "close", "settle"]


def adjust_diff(spliced, rolls):
    """把每次换月的价差，加到换月日之前的所有价格上，换月那天就不再有台阶（最新的价格保持真实）"""
    table = spliced.copy()
    for _, r in rolls.iterrows():
        table.loc[table.index < r["roll_date"], PRICE_COLUMNS] += r["gap"]
    return table


def adjust_ratio(spliced, rolls):
    """和差价复权一样，只是把换月日之前的价格乘以 新/旧 收盘价之比，而不是加价差"""
    table = spliced.copy()
    for _, r in rolls.iterrows():
        table.loc[table.index < r["roll_date"], PRICE_COLUMNS] *= r["new_close"] / r["old_close"]
    return table


def api_continuous(product="T", **options):
    """接口自己算好的主力连续（换月规则和复权都在服务器上），用来核对上面的结果；第一次问接口，之后读缓存"""
    name = "_".join(f"{key}-{value}" for key, value in options.items())
    path = os.path.join(CACHE, f"{product}_api_{name}.csv")
    if not os.path.exists(path):
        gw.client().cnfut_continuous(product + ".CFE", **options).to_csv(path)
    return pd.read_csv(path, parse_dates=["date"]).set_index("date")
