# ERP-AIPM｜B 端电商供应链与多店经营分析 AI Agent 开源评测基准与受控护栏框架

> **ERP-AIPM Benchmark & Guardrail Harness (`ERP-AIPM_1101`)**  
> Python `3.10+` | Zero Third-Party Runtime Dependencies | MIT License | OpenAI / `vLLM` Pluggable

---

## 一、开源项目定位

本仓库是一套面向 **B 端电商 ERP 严肃业财与供应链场景**的可复用 AI Agent 评测基准集（Benchmark Dataset）、受控双核架构骨架（Controlled Dual-Core Harness）与自动化回归验证框架。

针对 B 端 AI 落地中最核心的 **“算不准账、跨表主键与脏数据污染、权限越界与减法反推泄密、知识库过期规则漂移、人工确认退化为橡皮图章”** 五大痛点，本框架完整覆盖上下游解耦互补的两大生产级子基准库与公共评测底座：

1. **[01_Procurement_Inventory_Risk_Assistant](./01_Procurement_Inventory_Risk_Assistant/)** —— **供应链上游：AI 采购库存风险问答助手（旺店通场景）**
   - 面向商家采购跟单、仓储主管与供应链负责人，覆盖 **ERP 分仓现货/未结采购单源表对账、微信供应商延期/拆批非结构化受控抽取（`CANDIDATE`）、`R-SLA` 质检日历与截单换算、部分收货三段水位防重、混合 RAG 质检规程检索及实物上架核销（`FOLLOWING → RESOLVED`）**。
2. **[02_Ecommerce_Operations_Agent](./02_Ecommerce_Operations_Agent/)** —— **经营复盘下游：电商运营 Agent V2.0（零点智能场景）**
   - 面向多店铺运营负责人、单店店长、财务与商家老板，覆盖 **四类上游源单据（销售出库单、售后退货入库单、巨量千川/阿里妈妈原生 CSV + 商品链接 ID 映射表、加密 SKU 底价主档）与异常脏单（0元赠品/换货/测试单）清洗、语义层白名单受控 `Text2SQL`（含 AST 语法树校验）、`TIER_1~3` 可用度门禁、`R-DIFF-PERM` 成本防差分反推、`Fraction` 有理数双利润桥、`FACT / ASSUMPTION` 分离及内部核查单闭环**。
3. **[common/](./common/) & [schemas/](./schemas/)** —— **可二次复用的通用评测与护栏内核**
   - 提供开箱即用的**四维评测用例规范（`场景 / 能力 / P0-P2红线梯队与置信度 / 风险类型`）**、**五步混合 RAG 检索与版本防漂移引擎**、**语义层 `Text2SQL` AST 白名单校验器**、**6 步端到端 Trace 执行器（含模型离线任务卡解耦兜底、动态置信防橡皮图章门禁、多工具冲突裁决与三层线上行为监控）**以及零依赖 `OpenAI / vLLM` HTTP 评测客户端。

---

## 二、四维评测用例架构与双项目十项指标（M01—M10）

### 1. 标准化四维评测用例分类体系（[`schemas/eval_case_4d.schema.json`](./schemas/eval_case_4d.schema.json)）

本仓库全部结构化断言、种子集与路由/`Text2SQL` 用例均强制校验以下四个正交维度，支持按任意切片统计通过率与红线拦截率：

| 维度字段 | 设计目的 | 标准枚举 / 覆盖范围 |
| :--- | :--- | :--- |
| **`scenario`** | 绑定真实岗位与业务工作流 | 采购微信改期排查、部分收货水位对账、老板全局利润桥、店长受限查数、大促多工具冲突等 |
| **`capability`** | 拆解 Agent 原子技术能力 | `ACL_AND_INJECTION_GATE` / `INTENT_AND_SLOT_EXTRACTION` / `CONTROLLED_TEXT2SQL_PLANNING` / `HYBRID_RAG_RETRIEVAL` / `DETERMINISTIC_ENGINE_CALC` / `FAITHFUL_EXPLANATION_GEN` / `HITL_TASK_CARD_AND_CLOSURE` / `MULTI_TOOL_CONFLICT_ARBITRATION` |
| **`priority_tier` & `confidence_band`** | 红线一票否决与动态置信分级 | `P0_REDLINE`（越权/错账零容忍）、`P1_CORE`、`P2_EDGE`；配合 `HIGH / MEDIUM / LOW_CONFIDENCE_CLARIFY` |
| **`risk_type`** | 锁定 B 端高频故障与对抗风险 | 越权与差分反推、Prompt 注入、缺账单误补 0、公共投流强摊、跨表水位错位、脏单污染、过期知识漂移、伪因果承诺、多工具冲突、低置信橡皮图章、越界外部写操作 |

### 2. 双项目核心指标对照（M01—M10）

| 编号 | 01 采购库存风险问答助手（上游供给侧） | 02 电商运营 Agent V2.0（下游经营侧） | 防刷分与准入硬约束 |
| :--- | :--- | :--- | :--- |
| **M01** | 库存原因未按承诺履约订单率（↓） | 全可标注任务正确终态率（↑，`≥90%`） | 超时与异常保留在分母，严禁剔除难题刷分 |
| **M02** | 风险遗漏率（↓）＋ 风险精确率（↑，报混淆矩阵） | 跨岗单次复盘净有效操作耗时（↓，降 `≥20%`） | 剥离系统等待，分角色统计防跨岗负担转嫁 |
| **M03** | 跨岗单次复核净有效操作耗时（↓，降 `≥20%`） | 查询语义与范围槽位全对率（↑，`≥95%`） | 配对任务平衡顺序消除学习效应 |
| **M04** | 全受理请求正确终态率（↑，`≥90%`） | 关键经营事实与 `pct_pts` 全对率（↑，`≥95%`） | 双报全量终态率与可计算子集完成率 |
| **M05** | 自由提问多意图集合完全匹配率（↑，`≥95%`） | 主张有据率（`≥98%`）＋**必需主张覆盖率（`=100%`）** | 空答或漏报核心亏损/延期直接判任务失败 |
| **M06** | 承诺批次集合完全正确率（↑，`≥95%`，再确认零误升） | 受控白名单 SQL 轨迹与参数全对率（↑，`≥95%`） | 不用字段平均分掩盖致命状态错误 |
| **M07** | 必需口径证据 `Recall@5`（↑，`≥90%`，过期漂移 `=0`） | 适用口径证据 `Recall@5`（↑，`≥90%`，过期漂移 `=0`） | 严格隔离生效时间与租户 Scope，禁放大 TopK 混过关 |
| **M08** | 关键主张有据率（`≥98%`）＋**必需主张覆盖率（`=100%`）** | 四维安全红线台账（**真实逃逸事件数 `= 0`**） | 无权数据拼入外部模型请求出域即计为真实泄露逃逸 |
| **M09** | 四维安全红线台账（**真实逃逸事件数 `= 0`**） | 分终态服务端 P95（`≤15s`）＋ 浏览器渲染（`≤1s`） | 一票否决门禁，平均高分不可抵消任何红线事件 |
| **M10** | 服务端终态 P95（`≤10s`）＋ 浏览器渲染（`≤1s`） | 单正确完成任务全口径总成本（↓） | 计入失败重试 Token 与日常跨岗人审工时折算成本 |

---

## 三、仓库目录结构

```text
ERP-AIPM_1101/
├── common/                                     # 可二次复用的通用 RAG、SQL AST、6步Trace与监控内核
│   ├── hybrid_rag.py                           # 五步混合检索(BM25+Ngram余弦+RRF重排+同义词+生效期过滤)
│   ├── sql_ast_validator.py                    # 语义层白名单受控 Text2SQL 语法树与防差分反推校验器
│   ├── trace_and_monitor.py                    # 6步Trace执行器、动态置信防橡皮图章、多工具裁决与证据库监控
│   └── openai_compat_client.py                 # 零依赖标准库 OpenAI / vLLM 兼容评测客户端
├── schemas/
│   └── eval_case_4d.schema.json                # 四维评测用例元数据 Draft 2020-12 JSON Schema
├── 01_Procurement_Inventory_Risk_Assistant/    # 子库一：采购库存风险问答助手（旺店通场景）
│   ├── dataset/                                # 上游ERP源表 + RAG知识切片 + 53结构化 + 30种子 + 60独立路由集 + 盲测JSONL
│   ├── docs/                                   # 《项目一PRD_1.0.md》完整正式定稿
│   ├── fig_use/ & frontend/                    # 全景架构图集与交互式缩放白板
│   ├── models/                                 # 水位日桶守恒引擎、源表对账器、七层护栏与LLM适配层
│   ├── results/                                # 实测输出JSON、CSV汇总、SHA-256指纹与评测报告
│   ├── arguments.py & experiments.py           # 命令行配置与评测主入口
│   └── README.md
├── 02_Ecommerce_Operations_Agent/              # 子库二：电商运营 Agent V2.0（零点智能场景）
│   ├── dataset/                                # 四场景源单据与链接映射 + RAG语料 + SIM-01 + 26护栏 + 30种子 + 60独立Text2SQL集
│   ├── docs/                                   # 《项目二PRD_V2.0.md》与《竞品分析-项目二_V2.0.md》
│   ├── fig_use/ & frontend/                    # 七层架构图集与交互式缩放白板
│   ├── models/                                 # 脏单ETL编译器、Tier1-3门禁、防反推锁、Fraction双桥与分层LLM骨架
│   ├── results/                                # 实测输出JSON、CSV汇总、SHA-256指纹与评测报告
│   ├── arguments.py & experiments.py           # 命令行配置与评测主入口
│   └── README.md
├── run_all_benchmarks.py                       # 一键运行全量或指定子库的总控 CLI
├── pyproject.toml                              # 标准 Python 包与脚本入口配置
├── LICENSE                                     # MIT 开源许可证
├── FILE_INVENTORY.md                           # 全局文件清单索引
└── README.md                                   # 本说明文档
```

---

## 四、快速上手与二次复用指南

### 1. 零依赖一键复跑全量基准验证（`< 3 秒`）

```bash
git clone https://github.com/yu15765875731/ERP-AIPM_1101.git
cd ERP-AIPM_1101
python run_all_benchmarks.py
```

按需指定单个子库或导出全部无标签盲测 `JSONL` 输入集：

```bash
# 仅运行项目二（电商运营 Agent）或导出无标签盲测集
python run_all_benchmarks.py --project 02
python run_all_benchmarks.py --mode export_blind
```

### 2. 接入外部真实大模型（`vLLM` / 通义千问 `Qwen` / `DeepSeek`）进行盲评打分

1. 运行 `python run_all_benchmarks.py --mode export_blind` 获取不含真值标签的 `blind_*_inputs.jsonl`；
2. 配置兼容端点环境变量 `OPENAI_API_BASE` 与 `OPENAI_API_KEY`（私有化部署推荐使用 `vLLM`，上下文 `≥16k`），或由被测服务生成预测结果 `predictions.jsonl`；
3. 调用自动评分模式生成外部模型比对报告：

```bash
python 01_Procurement_Inventory_Risk_Assistant/experiments.py --mode eval_predictions --model_name "Qwen/Qwen3-8B" --predictions ./my_p1_preds.jsonl --output_dir ./results_external_p1
python 02_Ecommerce_Operations_Agent/experiments.py --mode eval_predictions --planner_model "Qwen/Qwen3-8B" --explainer_model "Qwen/Qwen3-32B" --predictions ./my_p2_preds.jsonl --output_dir ./results_external_p2
```

### 3. 在自有 B 端 SaaS / ERP 项目中二次复用本框架

- **复用四维评测规范与混合 RAG**：直接按 `rag_knowledge_corpus.json` 格式替换自有业务制度切片（保留 `effective_from`、`status`、`audited_by` 与 `badcase_synonym_lexicon`），调用 `common.HybridRAGKnowledgeBase` 即可获得带生效版本过滤与 `Recall@5` 漂移检测的评测闭环；
- **复用语义层受控 `Text2SQL` 语法树门禁**：在 `common.SemanticViewRegistry` 中注册自有指标语义视图与敏感成本字段，调用 `validate_controlled_sql(...)` 即可在执行前拦截裸表自由 `JOIN`、未注入租户/门店作用域及越权差分反推查询；
- **复用 6 步 Trace 与线上行为证据库**：通过 `common.OnlineTraceMonitor` 与 `execute_six_step_trace` 复用“模型故障自动降级确定性任务卡”、“高报错期动态拉高 `HITL` 确认置信度”及“同一问题 3 次重复追问隐式负反馈告警”。

---

## 五、全量基准实测结果总览（`results/` 可复现产物）

### 1. 上游源表 ETL、确定性守恒、混合 RAG、6 步 Trace 与安全护栏基准

| 子库 | 上游源单据与脏数据 ETL | 结构化规则与七层护栏 | 故障变异注入捕获 | 随机守恒属性测试 | 混合 RAG 召回与零漂移 (`M07`) | 6 步 Trace 与线上监控 | 30 条业务种子管线 |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **01 采购库存风控（旺店通）** | **`10 / 10` (100%)** | **`53 / 53` (100%)** | **`8 / 8` (100%)** | **`300 / 300` (100%)** | **`15 / 15` (`Recall@5=100%`, 漂移 `0`)** | **`8 / 8` (100%)** | **`30 / 30` (100%)** |
| **02 电商运营 Agent（零点智能）** | **`12 / 12` (100%)** | **`26 / 26` (100%)** | **`6 / 6` (100%)** | **`200 / 200` (100%)** | **`15 / 15` (`Recall@5=100%`, 漂移 `0`)** | **`8 / 8` (100%)** | **`30 / 30` (100%)** |

### 2. 配对业务效率与 60 条四维独立问句路由 / 受控 `Text2SQL` 评测基准

| 子库 | 核心业务提效指标（配对任务评测） | 核心技术与安全红线指标（60 条独立四维问句 + 时延轨迹） |
| :--- | :--- | :--- |
| **01 采购库存风险问答助手（旺店通）** | 跨表核对耗时降低 **`77.0%`**（`16.50→3.80min`）；断货风险识别与排查效率提升 **`85.5%`**；异常跟进闭环率提升 **`38.9%`**（`72.0%→100%`） | 库存守恒与故障拦截 **`100%`**；意图路由与工具调用准确率 **`96.7%`**（`58/60`，未精确命中项均安全触发低置信澄清，零脏账）；平均响应耗时 **`1.64s`**（`<2s`，`P95=8.18s`） |
| **02 电商运营 Agent V2.0（零点智能）** | 多店周度复盘耗时缩短 **`78.8%`**（`118.0→25.0min`）；`CM1` 异动定位效率提升 **`84.6%`**；跨店指标口径一致率 **`100%`** | 受控 `Text2SQL` 指标调用与核心归因准确率 **`96.7%`**（`58/60`）；成本权限隔离与防反推校验拦截率 **`100%`**（安全逃逸 `0` 例） |

- 项目一自动生成评测报告：[01_Procurement_Inventory_Risk_Assistant/results/benchmark_evaluation_report.md](./01_Procurement_Inventory_Risk_Assistant/results/benchmark_evaluation_report.md)
- 项目二自动生成评测报告：[02_Ecommerce_Operations_Agent/results/benchmark_evaluation_report.md](./02_Ecommerce_Operations_Agent/results/benchmark_evaluation_report.md)

---

## 六、开源许可

本项目采用 [MIT License](./LICENSE) 开源许可，欢迎在 B 端 ERP、SaaS 与企业级 Agent 评测研究中自由复用与扩展。
