# IPO财务审查助手（ipo-financial-review）

面向中国 A 股拟上市企业的申报前财务审查 Skill：站在保荐机构
项目组的角度，系统排查财务信息中的异常信号与问询风险。

## 功能概览

它不是炒股工具，也不是估值定价工具，而是给拟上市企业财务做
“体检”和“排雷”的工具：检查收入、利润、现金流、应收账款、
存货、关联交易等信息是否真实、自洽，提前发现交易所审核时
可能追问的问题。它主要回答四个问题：

1. 利润有没有现金流支持？
2. 收入、利润、应收账款和存货的增长是否相互匹配？
3. 利润是否过度依赖政府补助、关联交易或少数大客户？
4. 哪些异常最可能被交易所问询？项目组还缺哪些证据？

审查分六步：资料盘点 → 上市门槛初筛 → 三表勾稽 → 红旗扫描 →
同业对比 → 问询模拟。

## 使用方法

### 方式一：在支持 Skill 的 AI 工具中调用

将整个 `ipo-financial-review` 文件夹放入 AI 工具的 skills 目录后，
直接提出与 IPO 财务审查相关的问题，AI 会根据 `SKILL.md` 的
description 自动调用，例如：

- “帮我审查这家拟上市公司的财务数据，看看有没有 IPO 红旗。”
- “这家公司利润增长很快，但现金流不好，交易所可能会问什么？”
- “根据这份三年财务表，生成一份 IPO 财务审查备忘录和补充资料清单。”

### 方式二：直接运行脚本做指标初筛

```bash
python3 scripts/analyze_financials.py assets/sample-fictional.csv \
  --company "示例智能制造股份有限公司（虚构）" \
  --board "创业板（示例）" \
  --output examples/fictional-case-report.md
```

脚本只依赖 Python 标准库，读取三年财务 CSV，输出关键指标表、
累计现金含量和红旗登记表。输入模板见
`assets/financials-template.csv`，字段说明：

| 字段 | 含义 |
|---|---|
| `year` | 年度 |
| `revenue` / `gross_profit` | 营业收入 / 毛利 |
| `net_profit` / `deducted_net_profit` | 净利润 / 扣非净利润 |
| `operating_cash_flow` | 经营活动现金流量净额 |
| `accounts_receivable` / `inventory` | 应收账款 / 存货（期末余额） |
| `total_assets` / `total_liabilities` | 总资产 / 总负债 |
| `rd_investment` / `rd_capitalized` | 研发投入 / 其中资本化金额 |
| `top5_customer_revenue_share_pct` | 前五大客户收入占比（百分数，如 57.3） |
| `related_party_revenue_share_pct` | 关联收入占比（百分数，如 22.7） |
| `government_subsidy` | 政府补助金额 |

金额字段请使用同一单位（如万元）。虚构案例
`assets/sample-fictional.csv` 中，企业 2023—2025 年表面收入和
利润都在增长，但脚本触发 10 项红旗：2025 年收入增长 10.0%，
应收账款却增长 50.0%、存货增长 45.2%；应收天数由 55.0 天
升至 103.0 天；经营现金流/净利润由 0.81 降至 0.39；前五大
客户占比 57.3%、关联收入占比 22.7%、政府补助占净利润 24.7%、
研发资本化比例 40.0%。运行结果见
`examples/fictional-case-report.md`。

## 设计思路

1. **聚焦单一场景**：不做泛金融工具，只做“IPO 财务审查”，
   围绕发行条件、保荐职责、招股说明书、信息披露和审核问询
   展开。
2. **拆解工作流**：把投行项目组的审查动作拆成资料盘点、门槛
   初筛、三表勾稽、红旗扫描、同业对比、问询模拟六步。
3. **把判断标准写进 SKILL.md**：要求 AI 区分证据、管理层解释
   和待核实事项，资料不足时不得下“没有问题”的结论。
4. **把可计算部分交给 Python**：比率和阈值判断由脚本完成，
   保证结果可复算，减少大模型算错数字、编造结论的风险——
   AI 负责判断和解释，程序负责计算。
5. **用示例案例验证**：示例数据中埋入回款变慢、存货积压、
   客户集中等异常，用于验证脚本的识别能力；示例企业为虚构，
   避免在证据不足时对真实企业作不当判断。
6. **文档与定位**：`COMPARISON.md` 记录了与同类 Skill 的
   对比、当前差距和后续改进方向。

## 与同类 Skill 的区别

详见 `COMPARISON.md`。一句话：行业领先者像“华尔街全科工具箱”，
本 Skill 像“IPO 财务审查专科检查单加自动初筛仪”。优点是
窄而深、可复算、贴合中国注册制与问询语境、每个红旗落到
证据闭环、且无需付费金融数据账号，离线即可运行复现。

## 目录结构

```text
ipo-financial-review/
├── SKILL.md                        # Skill 主文件：何时调用、审查流程、边界
├── README.md                       # 本说明
├── COMPARISON.md                   # 与行业其他 Skill 的对比
├── scripts/
│   └── analyze_financials.py       # 财务比率计算与红旗初筛脚本
├── assets/
│   ├── financials-template.csv     # 三年财务数据输入模板
│   ├── sample-fictional.csv        # 示例数据（虚构）
│   └── report-template.md          # IPO 财务审查备忘录模板
├── references/
│   ├── financial-checklist.md      # 财务审查清单
│   └── inquiry-questions.md        # 模拟交易所问询问题模板
└── examples/
    └── fictional-case-report.md    # 脚本生成的案例审查报告
```

## 使用边界

- 脚本阈值是经验性初筛触发线，不是监管红线；触发红旗只代表
  需要进一步核查，不等于认定财务造假。
- 示例企业为虚构，仅用于功能演示。
- 上市门槛随规则调整，正式使用时必须按申报时证监会和
  交易所最新规则复核。
- 本 Skill 只做初步审查和问题提示，不替代审计、法律意见
  和保荐机构正式结论。
