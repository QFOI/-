# 半导体全栈 OSINT 自动监控简报（2026-12-01）

## 1. 核心物理守恒快照
- **WSTS 全球半导体产值**：2026E `$1786.5B` (+125.7%) → 2027E `$2574.9B` (+44.1%)
- **SEMI 全球硅片面积**：2026E `14,420 MSI`（131.61M 12寸等效片，耗电子级多晶硅 40,800 MT）→ 2027E `15,418 MSI`
- **全球芯片物理总颗数**：2026E `1,129.26B`（约 1.13 万亿颗，ASP `$1.58`）→ 2027E 产能 `1,225.59B`（ASP `$2.10`）
- **AI 算力四向守恒**：2026E 有效上限 `15.59M` 颗（短板：`CoWoS / EMIB-T 封装上限`）→ 2027E 有效上限 `23.29M` 颗（短板迁移至：`HBM 比特供给上限`）
- **存储周期劈叉指数**：`75.2/100` — EXTREME_SPLIT (DRAM/HBM紧缺 vs NAND 2027过剩反转)
- **中国大陆自主链**：Top3 代工+长鑫+长存 2026E `1397k` → 2027E `1700k` 12寸等效 WPM；镓锗暂停窗口剩余 `57` 天

## 2. 活跃异常预警列表
- **[CRITICAL] `MEM_NAND_2027_REVERSAL` — 3D NAND 2027 供需逆转红色预警（与 DRAM/HBM 剧烈劈叉）**
  - 指标：`Spot -22.0% | 2027 Bit Supply +27.5%` | 规则：`spot_drop <= -15% AND bit_supply_2027 >= 25%`
  - 研判：NAND 现货近期回调 -22.0%，2027 比特供给增速达 +27.5% （YMTC 独揽 2027 全球新增 NAND 晶圆的 64.9%），叠加中国 CSP 砍单，1Q27 合约价预计率先转跌。
- **[CRITICAL] `AI_BOTTLENECK_SHIFT_2027` — 2027 AI 算力硬瓶颈发生结构性迁移**
  - 指标：`2026: CoWoS / EMIB-T 封装上限 -> 2027: HBM 比特供给上限` | 规则：`binding_constraint(2026) != binding_constraint(2027)`
  - 研判：物理守恒核验显示：2026 年核心木桶短板为 [CoWoS / EMIB-T 封装上限]，但 2027 年随着 CoWoS+EMIB-T 扩至 2710k 片，核心瓶颈已切换至 [HBM 比特供给上限]（海外封顶 20.94M 颗，全球合计 23.29M 颗）。
- **[WARNING] `MEM_DRAM_CROWDING_OUT` — 三大原厂通用 DRAM 晶圆供给负增长（HBM 抽血效应）**
  - 指标：`Big3 Conv DRAM WPM YoY -2.4%` | 规则：`big3_conventional_dram_wpm_yoy < 0%`
  - 研判：HBM 占用三大原厂 DRAM 晶圆由 23% 升至 30%，导致非 HBM 通用 DRAM 晶圆净变动 -2.4%，直接引发 2026 手机（-14.0%）与 PC（-13.5%）需求破坏。
- **[WARNING] `GEO_GALLIUM_GERMANIUM_WINDOW` — 中国镓/锗/锑暂停出口管制窗口仅剩 57 天**
  - 指标：`57 days left (ends 2027-01-27)` | 规则：`0 <= days_remaining <= 65`
  - 研判：中国商务部两用物项临时暂停窗口（2026-11-28 至 2027-01-27）正在倒计时。中国掌控 99% 原生镓供给，若 2027-01-27 后未续期，GaAs/GaN 射频功率与光通信激光器供应链将再受冲击。
- **[WARNING] `LOGISTICS_CHOKEPOINT_STRESS` — 核心海空货运枢纽处于临界拥堵（ICN, TPE, bab_el_mandeb）**
  - 指标：`3 CRITICAL hubs (ICN, TPE, bab_el_mandeb)` | 规则：`any(hub.congestion_level == 'CRITICAL')`
  - 研判：检测到 3 个半导体核心运输节点处于 CRITICAL 级负荷（ICN, TPE, bab_el_mandeb）：TPE/ICN 赴美全货机满载推高 Drewry 空运至 $4.47/kg（亚欧 +15%），红海绕行与霍尔木兹液氦溢价仍存。
- **[WATCH] `MOPS_ODM_FOUNDRY_SPREAD` — 台股 MOPS AI 服务器 ODM 营收增速显著领跑代工（机柜放量验证）**
  - 指标：`ODM Avg +97.0% vs TSMC +59.7%` | 规则：`|odm_avg_yoy - tsmc_yoy| >= 25 pct`
  - 研判：台湾五大 AI 服务器 ODM 最新月营收平均同比 +97.0%，高于 TSMC 单月同比 +59.7% （剪刀差 +37.3 pct），印证整机柜（GB300/VR200）高单价交付正加速变现，需持续跟踪存货周转。

## 3. 10 维 OSINT 连接器运行状态
| 维度 | 连接器 | 合规级别 | 模式 | 状态 | 入库条数 | 说明 |
| :---: | :--- | :---: | :---: | :---: | :---: | :--- |
| D1 | `satellite_stac` | S | live | ok | 12 | Live ingestion succeeded (12 records) |
| D2 | `maritime_ais` | A | replay | degraded | 5 | Live unavailable (AISSTREAM_API_KEY not configured); degraded cleanly to verified replay snapshot |
| D3 | `air_cargo_adsb` | A | replay | degraded | 7 | Live unavailable (Request failed for https://opensky-network.org/api/states/all: ); degraded cleanly to verified replay snapshot |
| D4 | `customs_trade` | B | replay | degraded | 8 | Live unavailable (UN Comtrade public preview returned no HS 8542 records); degraded cleanly to verified replay snapshot |
| D5 | `twse_mops` | S | live | ok | 18 | Live ingestion succeeded (18 records) |
| D6 | `power_water` | B | replay | degraded | 4 | Live unavailable (HTTP 403 from https://www.taipower.com.tw/d006/loadGraph/loadGraph/data/loadpara.json); degraded cleanly to verified replay snapshot |
| D7 | `sec_edgar` | S | live | ok | 32 | Live ingestion succeeded (32 records) |
| D8 | `commodities_materials` | A | replay | degraded | 6 | Live unavailable (FRED_API_KEY not configured); degraded cleanly to verified replay snapshot |
| D8 | `market_pricing` | B | replay | degraded | 6 | Live unavailable (Curated benchmark feed (TrendForce/DRAMeXchange/SupplyICs): use replay snapshot or CSV import); degraded cleanly to verified replay snapshot |
| D9 | `telemetry_alt` | B | replay | degraded | 7 | Live unavailable (Curated alternative telemetry feed (Ancapex/TechInsights/IDC/Counterpoint): using verified snapshot); degraded cleanly to verified replay snapshot |
