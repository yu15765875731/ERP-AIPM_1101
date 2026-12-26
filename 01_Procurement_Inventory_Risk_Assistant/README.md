# 项目一评测子库 - AI 采购库存风险问答助手（旺店通场景）

> **Procurement Inventory Risk Assistant Benchmark & Guardrail Suite (PRD 1.0)**

---

## 一、子库定位与业务链路

本子库面向**旺店通电商 ERP** 供应链上游采购与库存履约场景，针对**供应商微信口语临时改期、拆批交货、部分收货水位重叠及质检转可售时差**引发的断货隐患，提供从**上游 ERP 原始单据对账 → 口语受控抽取（`CANDIDATE`）→ `R-SLA` 作业日历逐日缺口推演 → 混合 RAG 规程检索 → 七层输出护栏与线上 Trace 监控**的完整开源评测基准。

![系统分层彩色架构缩略图](./fig_use/IMG_02_系统分层彩色架构缩略图.png)

---

## 二、完整数据资产与四维评测覆盖

本子库 `dataset/` 完整包含上游原始业务单据、知识库语料、结构化契约集与盲测输入：

| 数据文件 | 规模 / 类型 | 核心覆盖内容 |
| :--- | :--- | :--- |
| `upstream_erp_raw_sources.json` | 3 类源表 + 微信原话 | **分仓商品库存表**（`实物-订单锁定-质检冻结=净可用`）、**未结采购单与入库单**（防范 `stockin_time` 修改时间陷阱与部分收货三段守恒）、**箱规与仓库质检 SLA 主档** |
| `rag_knowledge_corpus.json` | 12 切片 + 同义词库 + 15 评测题 | 覆盖服饰 `24h`、带电锂电 `36h`、华南/冷链 `4h` 质检规程、`16:00` 截单与节假日顺延、非标箱规（大包）澄清及 `2024` 废止旧规/跨租户防漂移测试 |
| `structured_cases_v2_1.json` | 53 条（含四维标签） | `C01–C25` 时序日桶与水位守恒规则、`N01–N14` 脏数据与跨表漂移拦截、`S01–S14` CAS 乐观锁与跟进核销状态机策略 |
| `seed_eval_30.json` | 30 条（6 大类 × 5 条） | 覆盖比例行话、缺锚点追问、1 分钟连发改口、部分收货对账、越权/Prompt 注入拦截与 L1–L7 模板降级 |
| `simulated_paired_ab_and_routing_60.json` | 30 配对单 + 60 独立问句 + 100 时延 | 30 笔真实品类供应商配对计时任务、60 条四维标注独立采购问句（含多工具冲突与防橡皮图章边界）及 100 条双轨响应时延轨迹 |
| `tuning_fewshot_dev.json` | 6 条（物理隔离） | 与全部评估集 `0` 重叠的 Few-Shot 抽取调优样本 |
| `blind_*_inputs.jsonl` | 4 套无标签盲测集 | 自动导出的结构化（53）、口语种子（30）、意图工具路由（60）与 RAG 检索（15）无真值盲测输入 |

![双栏采购库存风险工作台UI原型](./fig_use/IMG_03_双栏采购库存风险工作台_高保真UI原型图.png)

---

## 三、快速运行与自定义模型盲评

### 1. 运行全套离线基准验证

```bash
cd 01_Procurement_Inventory_Risk_Assistant
python experiments.py
```

### 2. 导出无标签盲测集并对外部大模型（如 `Qwen/Qwen3-8B`）输出自动打分

```bash
python scripts/export_blind_inputs.py
python experiments.py --mode eval_predictions --model_name "Qwen/Qwen3-8B" --predictions ./my_model_outputs.jsonl --output_dir ./results_external
```

---

## 四、实测结果摘要（`results/` 已保存产物）

| 评测模块 / 核心指标 | 实测结果 | 结果文件 |
| :--- | :--- | :--- |
| **调优集 vs 评估集交叉泄漏检查 & 四维元数据校验** | **`0` 重叠 / `143/143` 合规** | `results/verification_manifest.json` |
| **上游 ERP 分仓现货、未结采购单与箱规源表对账** | **`10 / 10`（100% 通过）** | `results/upstream_reconciliation_results.json` |
| **结构化规则、部分收货水位与状态机策略集** | **`53 / 53`（100% 通过）** | `results/structured_53_results.json` |
| **人为故障变异注入自检（Mutation Kill）** | **`8 / 8`（100% 捕获）** | `results/mutation_8_results.json` |
| **随机多批次三桶物理守恒测试（Seed=20261125）** | **`300 / 300`（100% 闭合）** | `results/verification_manifest.json` |
| **混合 RAG 知识库召回与版本防漂移（`M07`）** | **`15 / 15`（`Recall@5 = 100%`，废止/跨租户漂移 `0`）** | `results/rag_15_results.json` |
| **6 步 Trace、任务卡解耦兜底与三层线上行为监控** | **`8 / 8`（100% 通过）** | `results/trace_and_monitor_results.json` |
| **30 条口语/多轮/安全种子端到端管线** | **`30 / 30`（100% 通过）** | `results/seed_30_summary.csv` |
| **采购跨表核对耗时降幅 / 风险排查效率提升 / 闭环率提升** | **`-77.0%` / `+85.5%` / `+38.9%`（`72%→100%`）** | `results/simulated_ab_and_routing_results.json` |
| **60 条独立问句意图路由与工具调用准确率 / 平均响应时延** | **`96.7%`（`58/60`，红线零逃逸）/ `1.64s`（`<2s`）** | `results/simulated_ab_and_routing_results.json` |

---

## 五、配套文档与可视化入口

- **正式 PRD 主文档**：[docs/项目一PRD_1.0.md](./docs/项目一PRD_1.0.md)
- **交互式全景架构白板**：[frontend/index.html](./frontend/index.html)
- **自动生成评测报告**：[results/benchmark_evaluation_report.md](./results/benchmark_evaluation_report.md)
