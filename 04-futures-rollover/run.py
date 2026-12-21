"""run.py — 第 4 期 期货换月。用法：python run.py [roll adjust strat rollover real basis products cta chart]
不带参数跑全部；加 --show 弹出图表窗口"""
import sys
import warnings
warnings.filterwarnings("ignore")

# SHOW=False（默认）：图只存成 figs/*.png，不弹窗；加 --show 才弹出真实窗口
SHOW = "--show" in sys.argv
from helpers import money, pct, report, use_backend, save_fig
use_backend(SHOW)
import pandas as pd
import data
import strategy
import analyzers
import cta

pd.set_option("display.width", 160)
OUT = {}


def one_product(product):
    bars = data.load_bars(product)
    main = data.pick_main(bars)
    rolls = data.roll_table(bars, main)
    spliced = data.splice(bars, main)
    diff, ratio = data.adjust_diff(spliced, rolls), data.adjust_ratio(spliced, rolls)
    row = {"product": product, "contracts": bars["contract"].nunique(), "rolls": len(rolls),
           "avg_gap%": round(rolls["gap_pct"].mean(), 2), "max_gap%": round(rolls["gap_pct"].min(), 2),
           "hold spliced%": round(analyzers.hold_return(spliced["close"]), 1),
           "hold diff%": round(analyzers.hold_return(diff["close"]), 1),
           "hold ratio%": round(analyzers.hold_return(ratio["close"]), 1)}
    return row, bars, main, rolls, spliced, diff, ratio


def first_day_of_delivery_month(contract):
    """合约代码 T2603.CFE → 2026-03-01；个人通过国债托管账户审核后也可以参与交割；本例不交割，要在这一天之前换走"""
    ym = int(contract[-8:-4])
    return pd.Timestamp(2000 + ym // 100, ym % 100, 1)


def sec_roll():
    print("=" * 30, "1. T-bond future T: main contract, rolls, fake gaps", "=" * 30)
    row, bars, main, rolls, spliced, diff, ratio = one_product("T")
    print(f"data {bars['date'].min():%Y-%m-%d} ~ {bars['date'].max():%Y-%m-%d}, {row['contracts']} contracts, "
          f"{row['rolls']} rolls, rolls back to an old contract: 0")
    print(rolls.tail(6).to_string(index=False, float_format=lambda x: f"{x:.3f}"))
    worst = rolls.loc[rolls["gap_pct"].idxmin()]
    print(f"average fake gap {row['avg_gap%']}%, worst {row['max_gap%']}% ({worst['roll_date']:%Y-%m-%d}, "
          f"{worst['old']} -> {worst['new']}, {money(abs(worst['gap']) * 10000)} lost per lot out of thin air)")
    rolls["days_before"] = [(first_day_of_delivery_month(r["old"]) - r["roll_date"]).days for _, r in rolls.iterrows()]
    print(f"roll day to first day of delivery month: average {rolls['days_before'].mean():.0f} days")
    print(f"buy and hold: spliced {row['hold spliced%']}%, ratio-adjusted {row['hold ratio%']}%, "
          f"diff-adjusted {row['hold diff%']}%")
    return bars, main, rolls, spliced, diff, ratio


def sec_adjust(rolls, ratio):
    print("\n" + "=" * 30, "2. Check against the API continuous series", "=" * 30)
    api = data.api_continuous("T", adjust="forward", method="ratio", price="close")
    both = pd.concat([ratio["close"], api["adj_close"]], axis=1, keys=["mine", "api"]).dropna()
    print(f"{len(both)} common days, max difference {abs(both['mine'] - both['api']).max():.4f}; "
          f"rolls: API {int(api['is_roll'].sum())}, mine {len(rolls)}")
    print(f"all the steps multiplied together: {cta.cumulative_gap(rolls):+.1f}%")


def sec_strat(spliced, diff, ratio):
    print("\n" + "=" * 30, "3. Channel breakout 20/10, 1 lot, 1,000,000 yuan", "=" * 30)
    for name, table in (("spliced", spliced), ("diff-adjusted", diff), ("ratio-adjusted", ratio)):
        cerebro, result = strategy.backtest(table)
        report(OUT, name, cerebro, result)
        analyzers.save_equity(name, result)


def sec_rollover(bars):
    print("\n" + "=" * 30, "4. bt.feeds.RollOver", "=" * 30)
    cerebro, result = strategy.backtest_rollover(bars, data.load_contracts("T"))
    report(OUT, "bt.feeds.RollOver", cerebro, result)
    analyzers.save_equity("rollover", result)


def sec_real(bars, main, diff):
    print("\n" + "=" * 30, "5. Trade the real contracts, roll with the position open", "=" * 30)
    next_main = main.shift(-1).dropna().to_dict()
    cerebro, result = strategy.backtest_real_roll(diff, bars, next_main)
    report(OUT, "real contracts", cerebro, result)
    analyzers.save_equity("real", result)
    cost = analyzers.roll_cost(result.roll_count)
    print(f"  {result.roll_count} rolls with the position open, roll cost {money(cost)} ({cost / strategy.CASH * 100:.2f}% of the account)")
    cerebro, result = strategy.backtest_real_roll(diff, bars, next_main, lots=3)
    report(OUT, "real contracts, 3 lots", cerebro, result)


def sec_basis(bars, main, rolls):
    print("\n" + "=" * 30, "6. Open interest vs volume to pick the main contract", "=" * 30)
    by_volume = data.pick_main(bars, "volume", forward_only=False)
    volume_rolls = data.roll_table(bars, by_volume)
    different = int((by_volume != main.reindex(by_volume.index)).sum())
    back = int((by_volume < by_volume.cummax()).sum())
    print(f"by volume: {len(volume_rolls)} rolls (open interest {len(rolls)}); the two rules disagree on "
          f"{different} days; days that go back to an old contract: {back}")


def sec_products():
    print("\n" + "=" * 30, "7. Four products", "=" * 30)
    rows = []
    for p in ("TS", "TF", "T", "TL"):
        row, bars, main, rolls, spliced, diff, ratio = one_product(p)
        for name, table in (("spliced", spliced), ("ratio", ratio)):
            c, r = strategy.backtest(table, p)
            row[f"channel {name}%"] = analyzers.summary(c, r)["return%"]
        rows.append(row)
    table = pd.DataFrame(rows)
    table.to_csv(f"{data.CACHE}/products.csv", index=False)
    print(table.to_string(index=False))


def sec_cta():
    print("\n" + "=" * 30, "8. Why CTA signals care: momentum on spliced vs adjusted prices", "=" * 30)
    rows = []
    for p in ("TS", "TF", "T", "TL"):
        row, bars, main, rolls, spliced, diff, ratio = one_product(p)
        rows.append({"product": p, "sum of steps%": round(cta.cumulative_gap(rolls), 1),
                     "signal differs% of days": round(cta.disagree_days(spliced, ratio), 1),
                     "annual% (spliced signal)": round(cta.signal_pnl(cta.momentum_signal(spliced), ratio), 2),
                     "annual% (adjusted signal)": round(cta.signal_pnl(cta.momentum_signal(ratio), ratio), 2)})
    table = pd.DataFrame(rows)
    table.to_csv(f"{data.CACHE}/cta.csv", index=False)
    print(table.to_string(index=False))


def sec_chart():
    """图都在 charts.py 里；加 --show 会弹出真实窗口"""
    import charts
    charts.draw_all(SHOW)


def main():
    wanted = [a for a in sys.argv[1:] if not a.startswith("--")]
    run = lambda name: not wanted or name in wanted
    bars, main_, rolls, spliced, diff, ratio = sec_roll()
    if run("adjust"):
        sec_adjust(rolls, ratio)
    if run("strat"):
        sec_strat(spliced, diff, ratio)
    if run("rollover"):
        sec_rollover(bars)
    if run("real"):
        sec_real(bars, main_, diff)
    if run("basis"):
        sec_basis(bars, main_, rolls)
    if run("products"):
        sec_products()
    if run("cta"):
        sec_cta()
    if run("chart"):
        sec_chart()


if __name__ == "__main__":
    main()
