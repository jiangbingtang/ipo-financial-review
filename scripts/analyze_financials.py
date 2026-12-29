#!/usr/bin/env python3
"""IPO 财务红旗初筛：读取三年财务 CSV，计算指标并标记财务核查红旗。

纯标准库实现。阈值是经验性初筛触发线，不是监管红线；触发红旗只代表
需要进一步核查，不等于认定财务造假，也不替代审计、法律意见和
保荐机构正式结论。
"""

import argparse
import csv
import sys
from pathlib import Path

FIELDS = [
    "year", "revenue", "gross_profit", "net_profit", "deducted_net_profit",
    "operating_cash_flow", "accounts_receivable", "inventory",
    "total_assets", "total_liabilities", "rd_investment", "rd_capitalized",
    "top5_customer_revenue_share_pct", "related_party_revenue_share_pct",
    "government_subsidy",
]


def num(row, field):
    raw = (row.get(field) or "").strip()
    if raw == "":
        return None
    try:
        return float(raw.replace(",", ""))
    except ValueError:
        raise SystemExit(f"字段 {field} 的值无法解析为数字：{raw!r}")


def div(a, b):
    if a is None or b in (None, 0):
        return None
    return a / b


def growth(cur, prev):
    if cur is None or prev in (None, 0):
        return None
    return cur / prev - 1


def pct(v, digits=1):
    return "—" if v is None else f"{v * 100:.{digits}f}%"


def ratio(v, digits=2):
    return "—" if v is None else f"{v:.{digits}f}"


def days(v):
    return "—" if v is None else f"{v:.1f}"


def load_rows(path):
    with open(path, newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        missing = [c for c in FIELDS if c not in (reader.fieldnames or [])]
        if missing:
            raise SystemExit(f"CSV 缺少字段：{', '.join(missing)}")
        rows = []
        for raw in reader:
            if not any((v or "").strip() for v in raw.values()):
                continue
            row = {c: num(raw, c) for c in FIELDS}
            if row["year"] is None:
                continue
            row["year"] = int(row["year"])
            rows.append(row)
    rows.sort(key=lambda r: r["year"])
    if len(rows) < 2:
        raise SystemExit("至少需要两年数据才能计算增速和趋势。")
    return rows


def metrics(rows):
    out = []
    for i, r in enumerate(rows):
        prev = rows[i - 1] if i else None
        cogs = None
        if r["revenue"] is not None and r["gross_profit"] is not None:
            cogs = r["revenue"] - r["gross_profit"]
        m = dict(r)
        m["revenue_growth"] = growth(r["revenue"], prev["revenue"]) if prev else None
        m["net_profit_growth"] = growth(r["net_profit"], prev["net_profit"]) if prev else None
        m["ar_growth"] = growth(r["accounts_receivable"], prev["accounts_receivable"]) if prev else None
        m["inventory_growth"] = growth(r["inventory"], prev["inventory"]) if prev else None
        m["gross_margin"] = div(r["gross_profit"], r["revenue"])
        m["deducted_net_margin"] = div(r["deducted_net_profit"], r["revenue"])
        m["cash_content"] = div(r["operating_cash_flow"], r["net_profit"])
        ar_ratio = div(r["accounts_receivable"], r["revenue"])
        m["ar_days"] = ar_ratio * 365 if ar_ratio is not None else None
        inv_ratio = div(r["inventory"], cogs)
        m["inventory_days"] = inv_ratio * 365 if inv_ratio is not None else None
        m["debt_ratio"] = div(r["total_liabilities"], r["total_assets"])
        m["subsidy_to_net"] = div(r["government_subsidy"], r["net_profit"])
        m["rd_cap_ratio"] = div(r["rd_capitalized"], r["rd_investment"])
        out.append(m)
    return out


def red_flags(ms):
    """返回红旗列表：(名称, 量化事实, 风险解释, 下一步核查证据)。"""
    flags = []
    first, last = ms[0], ms[-1]
    y = last["year"]

    if (last["ar_growth"] is not None and last["revenue_growth"] is not None
            and last["ar_growth"] - last["revenue_growth"] > 0.20):
        flags.append((
            "应收账款增速显著高于收入增速",
            f"{y} 年应收账款增长 {pct(last['ar_growth'])}，收入仅增长 {pct(last['revenue_growth'])}",
            "可能放宽信用政策、提前确认收入，或客户回款能力变差",
            "销售合同、验收单、发票、应收账龄、期后回款和银行流水",
        ))
    if (last["inventory_growth"] is not None and last["revenue_growth"] is not None
            and last["inventory_growth"] - last["revenue_growth"] > 0.20):
        flags.append((
            "存货增速显著高于收入增速",
            f"{y} 年存货增长 {pct(last['inventory_growth'])}，收入仅增长 {pct(last['revenue_growth'])}",
            "可能产品滞销、备货过度，或成本结转和跌价准备不充分",
            "存货库龄、盘点记录、跌价测试、期后销售和订单覆盖情况",
        ))
    if last["ar_days"] is not None and last["ar_days"] > 90:
        flags.append((
            "应收账款周转天数过长",
            f"应收天数由 {first['year']} 年 {days(first['ar_days'])} 天升至 {y} 年 {days(last['ar_days'])} 天",
            "回款周期拉长，收入质量和现金回收能力需要核查",
            "主要客户信用期、账龄结构、逾期情况和期后回款比例",
        ))
    if last["inventory_days"] is not None and last["inventory_days"] > 110:
        flags.append((
            "存货周转天数过长",
            f"存货天数由 {first['year']} 年 {days(first['inventory_days'])} 天升至 {y} 年 {days(last['inventory_days'])} 天",
            "存货占用资金加重，可能存在积压或减值风险",
            "库龄分析、周转率同业对比、跌价准备计提依据",
        ))
    if last["cash_content"] is not None and last["cash_content"] < 0.5:
        flags.append((
            "经营现金流对净利润支持不足",
            f"经营现金流/净利润由 {first['year']} 年 {ratio(first['cash_content'])} 降至 {y} 年 {ratio(last['cash_content'])}",
            "利润没有同等转化为现金，盈利质量存疑",
            "现金流量表勾稽、应收和存货变动、主要客户回款记录",
        ))
    total_ocf = sum(m["operating_cash_flow"] or 0 for m in ms)
    total_net = sum(m["net_profit"] or 0 for m in ms)
    cum = div(total_ocf, total_net)
    if cum is not None and cum < 0.7:
        flags.append((
            "累计现金含量偏低",
            f"报告期累计经营现金流/累计净利润为 {ratio(cum)}",
            "跨年度看利润现金支持仍弱，不是单年波动可以解释",
            "逐年现金流与利润差异调节、营运资金占用变化",
        ))
    if (last["top5_customer_revenue_share_pct"] is not None
            and last["top5_customer_revenue_share_pct"] > 50):
        flags.append((
            "前五大客户收入占比过高",
            f"{y} 年前五大客户收入占比 {last['top5_customer_revenue_share_pct']:.1f}%",
            "收入依赖少数客户，客户流失或议价变化影响较大",
            "主要客户合同期限、合作历史、定价公允性和新增客户情况",
        ))
    if (last["related_party_revenue_share_pct"] is not None
            and last["related_party_revenue_share_pct"] > 20):
        flags.append((
            "关联收入占比过高",
            f"{y} 年关联收入占比 {last['related_party_revenue_share_pct']:.1f}%",
            "收入独立性和关联交易定价公允性需要重点核查",
            "关联方清单、交易定价依据、可比第三方价格和审批程序",
        ))
    if last["subsidy_to_net"] is not None and last["subsidy_to_net"] > 0.20:
        flags.append((
            "政府补助占净利润比例过高",
            f"{y} 年政府补助占净利润 {pct(last['subsidy_to_net'])}",
            "利润对非经常性支持依赖较强，可持续性需要说明",
            "补助文件、到账凭证、与收益/资产相关划分和持续性说明",
        ))
    if last["rd_cap_ratio"] is not None and last["rd_cap_ratio"] >= 0.40:
        flags.append((
            "研发资本化比例偏高",
            f"{y} 年研发资本化比例 {pct(last['rd_cap_ratio'])}",
            "可能通过资本化推迟费用确认，美化当期利润",
            "研发项目立项、资本化时点依据、费用化/资本化划分和同业对比",
        ))
    # 以下为通用补充触发线（虚构案例未触发，不影响其 10 项计数）
    if (last["net_profit_growth"] is not None and last["revenue_growth"] is not None
            and last["net_profit_growth"] - last["revenue_growth"] > 0.15):
        flags.append((
            "净利润增速显著高于收入增速",
            f"{y} 年净利润增长 {pct(last['net_profit_growth'])}，收入增长 {pct(last['revenue_growth'])}",
            "利润来源可能来自非经常性损益或费用资本化",
            "扣非净利润、非经常性损益明细和毛利率变动解释",
        ))
    if last["debt_ratio"] is not None and last["debt_ratio"] > 0.65:
        flags.append((
            "资产负债率偏高",
            f"{y} 年资产负债率 {pct(last['debt_ratio'])}",
            "偿债压力和融资依赖需要核查",
            "有息负债明细、到期结构、授信和现金流覆盖情况",
        ))
    return flags, cum


def render(company, board, ms, flags, cum):
    lines = [
        f"# IPO 财务审查初筛报告：{company}",
        "",
        f"- 拟申报板块：{board}",
        f"- 报告期：{ms[0]['year']}—{ms[-1]['year']} 年",
        "- 说明：本报告为申报前初步审查。红旗只是核查触发信号，"
        "不等于认定财务造假，不替代审计、法律意见和保荐机构正式结论。",
        "",
        "## 关键指标表",
        "",
        "| 指标 | " + " | ".join(str(m["year"]) for m in ms) + " |",
        "|---|" + "---|" * len(ms),
    ]
    table = [
        ("收入增速", lambda m: pct(m["revenue_growth"])),
        ("净利润增速", lambda m: pct(m["net_profit_growth"])),
        ("应收账款增速", lambda m: pct(m["ar_growth"])),
        ("存货增速", lambda m: pct(m["inventory_growth"])),
        ("毛利率", lambda m: pct(m["gross_margin"])),
        ("扣非净利率", lambda m: pct(m["deducted_net_margin"])),
        ("经营现金流/净利润", lambda m: ratio(m["cash_content"])),
        ("应收账款天数（天）", lambda m: days(m["ar_days"])),
        ("存货天数（天）", lambda m: days(m["inventory_days"])),
        ("资产负债率", lambda m: pct(m["debt_ratio"])),
        ("前五大客户收入占比", lambda m: "—" if m["top5_customer_revenue_share_pct"] is None
         else f"{m['top5_customer_revenue_share_pct']:.1f}%"),
        ("关联收入占比", lambda m: "—" if m["related_party_revenue_share_pct"] is None
         else f"{m['related_party_revenue_share_pct']:.1f}%"),
        ("政府补助/净利润", lambda m: pct(m["subsidy_to_net"])),
        ("研发资本化比例", lambda m: pct(m["rd_cap_ratio"])),
    ]
    for label, fn in table:
        lines.append(f"| {label} | " + " | ".join(fn(m) for m in ms) + " |")
    lines += [
        "",
        f"报告期累计现金含量（累计经营现金流/累计净利润）：**{ratio(cum)}**",
        "",
        f"## 红旗登记表（共 {len(flags)} 项）",
        "",
    ]
    if flags:
        lines += [
            "| # | 红旗 | 量化事实 | 风险解释 | 下一步核查证据 |",
            "|---|---|---|---|---|",
        ]
        for i, (name, fact, risk, evidence) in enumerate(flags, 1):
            lines.append(f"| {i} | {name} | {fact} | {risk} | {evidence} |")
    else:
        lines.append("本次初筛未触发预设红旗。注意：未触发不等于不存在问题，"
                     "资料不足时不得下“没有问题”的结论。")
    lines += [
        "",
        "## 使用边界",
        "",
        "- 脚本阈值是经验性初筛触发线，不是监管红线。",
        "- 上市门槛随规则调整，正式使用时须按申报时证监会和交易所最新规则复核。",
        "- 本报告只做初步审查和问题提示，不替代审计、法律意见和保荐机构正式结论。",
        "",
    ]
    return "\n".join(lines)


def main(argv=None):
    p = argparse.ArgumentParser(description="IPO 财务红旗初筛")
    p.add_argument("csv", help="三年财务数据 CSV 路径")
    p.add_argument("--company", default="未命名企业", help="企业名称")
    p.add_argument("--board", default="未指定板块", help="拟申报板块")
    p.add_argument("--output", help="输出 Markdown 报告路径（缺省打印到终端）")
    args = p.parse_args(argv)

    ms = metrics(load_rows(args.csv))
    flags, cum = red_flags(ms)
    report = render(args.company, args.board, ms, flags, cum)
    if args.output:
        out = Path(args.output)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(report, encoding="utf-8")
        print(f"报告已写入 {out}，共触发 {len(flags)} 项红旗。")
    else:
        print(report)
    return 0


if __name__ == "__main__":
    sys.exit(main())
