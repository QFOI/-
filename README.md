# Semi-OSINT — 全球半导体全产业链开源情报与供给守恒监控系统

**Semi-OSINT** 是一套面向 **2026–2027 全球半导体供应链** 的自动化开源情报采集（10 维 OSINT）、物理守恒推演引擎、结构性异常预警与交互式分析终端（GitHub Pages 静态部署 + 本地离线开箱即用）。

---

## 核心架构

```mermaid
flowchart LR
    subgraph OSINT["10 维 OSINT 连接器 (live / auto / replay)"]
        D1["D1 卫星 STAC/FIRMS"]
        D2["D2 海运 AIS / D3 空运 ADS-B"]
        D4["D4 海关 / D5 台股 MOPS / D7 SEC XBRL"]
        D6["D6 电力水务 / D8 原料与存储报价 / D9-10 另类"]
    end

    subgraph CORE["本地持久化与物理守恒引擎"]
        DB[("SQLite 点时态库<br/>9 张标准表")]
        PHY["物理守恒引擎<br/>硅片MSI · 晶圆产能 · AI四向封顶 · WSTS/颗数"]
        DIV["存储周期劈叉模型<br/>DRAM/HBM vs 3D NAND 2027 过剩"]
        CN["中国自主产业链模型<br/>5大厂产能 · 设备国产化 · 镓锗倒计时"]
        ALT["6 大结构性预警引擎<br/>latest_brief.md + Webhook"]
    end

    subgraph UI["交互式 4 视图监控终端 (docs/)"]
        T1["01 全产业链全景总账"]
        T2["02 AI 算力链极限沙盘"]
        T3["03 存储周期劈叉与预警"]
        T4["04 中国自主链 & 10维运维"]
    end

    OSINT --> DB --> PHY & DIV & CN --> ALT
    DB --> UI
    PHY & DIV & CN & ALT --> UI
```

---

## 快速开始

### 1. 环境准备（推荐 `uv`）

```bash
uv sync --extra dev
```

可选：复制 `.env.example` 为 `.env`，按需配置免费公开 API Key（无 Key 也能通过 `auto` / `replay` 模式完整运行）：

```bash
cp .env.example .env
```

### 2. 一键运行全链路（采集 → 守恒核验 → 异常预警 → 生成看板快照）

```bash
# 联网优先 + 不可达/无 Key 时自动无损回退至已核验 2026-12-01 快照
uv run semi-osint run --mode auto

# 100% 离线确定性复现（CI / 离线研究）
uv run semi-osint run --mode replay

# 查看数据库各表行数与连接器状态
uv run semi-osint status
```

### 3. 本地打开交互式 4 视图监控终端

```bash
uv run semi-osint serve --port 8080
```

或直接用浏览器打开 `docs/index.html`（已内嵌 `docs/data/snapshot.js`，零 CORS 依赖，零外部 CDN 依赖）。

---

## CLI 命令一览

| 命令 | 说明 |
| :--- | :--- |
| `semi-osint sync --mode auto\|live\|replay [--only twse_mops,sec_edgar]` | 执行全部或指定 OSINT 维度数据入库 |
| `semi-osint reconcile` | 运行硅片/多晶硅、装机产能、AI 四向封顶、WSTS 产值与存储劈叉核算 |
| `semi-osint alerts [--notify]` | 评估 6 大异常预警规则，输出 `data/reports/latest_brief.md` 并可选推送 Webhook |
| `semi-osint build-dashboard` | 生成 `docs/data/snapshot.json`、`docs/data/snapshot.js` 与 `data/history/snapshot_YYYY-MM-DD.json` |
| `semi-osint run --mode auto` | 串行执行 `sync -> reconcile -> alerts -> build-dashboard` 全流程 |
| `semi-osint serve --port 8080` | 启动本地静态服务预览 `docs/` 终端 |
| `semi-osint status` | 打印 SQLite 表统计及各连接器最近运行模式与状态 |

---

## 10 维 OSINT 数据源与合规分级

| 维度 | 连接器 | 合规级别 | 上游公开接口 | 是否需 Key |
| :---: | :--- | :---: | :--- | :---: |
| D1 | `satellite_stac` | Tier S | Copernicus Data Space STAC v1.1.0 + Element84 | 免费免 Key |
| D2 | `maritime_ais` | Tier A | AISstream.io WebSocket (`wss://stream.aisstream.io/v0/stream`) | 免费 Key |
| D3 | `air_cargo_adsb` | Tier A | OpenSky Network REST API (`/api/states/all`) | 可选账号 |
| D4 | `customs_trade` | Tier S | UN Comtrade Public Preview + 韩/台/中海关统计基准 | 免费免 Key |
| D5 | `twse_mops` | Tier S | 台湾证交所 TWSE (`t187ap05_L`) + 柜买 TPEx (`mopsfin_t187ap05_O`) | 免费免 Key |
| D6 | `power_water` | Tier S | 台电 Taipower 即时供电 JSON + 晶圆厂水电基准 | 免费免 Key |
| D7 | `sec_edgar` | Tier S | 美国 SEC EDGAR XBRL CompanyFacts (`data.sec.gov`) | 免费 (需 `User-Agent`) |
| D8a | `commodities_materials` | Tier A | FRED 铜价 + 高纯石英/氦气/镓锗/硅片基准 | 可选 FRED Key |
| D8b | `market_pricing` | Tier B | DRAM/NAND 合约现货价差、代工涨价与 ABF 载板缺口快照 | 核验快照 |
| D9–10 | `telemetry_alt` | Tier B | 云厂 CapEx、800G/1.6T 光模块、ATE 测试时长与拆解遥测 | 核验快照 |

> **合规原则**：仅接入官方开放 API、标准免费 Key 服务与公开财报/行业统计快照，内置域名级限流与指数退避，所有记录均在 SQLite 与前端明示 `source_mode` (`live` vs `replay`)。

---

## 在线看板与 GitHub Pages 自动部署

- **全产业链 4 视图总控台**：<https://qfoi.github.io/-/>
- **LLM 训练与推理芯片专项追踪页**：<https://qfoi.github.io/-/llm-chips.html>（20 款旗舰 SKU 训推拆分、物理前沿图、大模型推理集群换算器与全量台账）
- **具身机器人硬件制造链专页**：<https://qfoi.github.io/-/robotics.html>（大宗商品→材料→零部件→模组→整机五级卡点图谱、BOM 暴露矩阵、压力测试沙盘与监控信号台；数据源 `config/robotics_supply_chain_2026_2027.yaml`）

1. 仓库已启用 GitHub Pages（`main` 分支 `/docs` 目录）。
2. （可选）在 **Settings → Secrets and variables → Actions** 配置 `SEC_USER_AGENT`、`AISSTREAM_API_KEY`、`FRED_API_KEY`、`SEMI_ALERT_WEBHOOK_URL` 等 Secret。
3. `.github/workflows/osint-sync.yml` 将于每日 UTC 06:00 及每月 11 日 UTC 08:00（台湾 MOPS 财报截止次日）自动同步并更新 `docs/data/` 与 `data/reports/latest_brief.md`。

---

## 开发与测试

```bash
uv run ruff check src tests
uv run pytest -v
node --check docs/app.js && node --check docs/llm-chips.js && node --check docs/robotics.js
```
