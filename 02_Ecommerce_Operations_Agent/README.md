# 项目二评测子库 - 电商运营 Agent V2.0（零点智能场景）

> **E-Commerce Multi-Shop Operations Agent Benchmark, Semantic-Layer Text2SQL & Guardrail Suite (PRD V2.0)**

---

## 一、子库定位与全链路业财闭环

本子库面向**杭州零点智能科技有限公司（简称零点智能）多店铺电商 ERP** 经营复盘场景，针对跨平台商家在周度复盘中面临的**“多源异构账单主键不通、销售额涨但贡献利润 `CM1` 下滑难定位、敏感拿货底价易被减法反推、周会派单无闭环”**痛点，提供从**四类上游原始单据与脏单清洗 → 语义层白名单受控 `Text2SQL`（含 AST 校验）→ `TIER_1~3` 可用度与 `R-DIFF-PERM` 权限护栏 → `Fraction` 有理数双利润桥 → 混合 RAG 财务口径检索 → 6 步 Trace 与线上监控**的完整开源评测基准。

![电商运营Agent七层彩色架构缩略图](./fig_use/IMG_02_电商运营Agent_七层彩色架构缩略图.png)

---

## 二、完整数据资产（从上游源单据到四维问数归因集）

本子库 `dataset/` 完整覆盖真实多店铺经营分析所需的全链路上游源数据、映射主档、知识语料与评测集：

| 数据文件 | 规模 / 类型 | 核心覆盖内容 |
| :--- | :--- | :--- |
| `upstream_raw_vouchers_and_mapping.json` | 4 类源表 + 脏单清洗样本 | ① **ERP 销售出库单明细**（含正常发货单、`0元满赠小样单`、`售后0元换货单`、`内部测试异常旗帜单`）；<br>② **ERP 售后退货入库单**（区分 `RESTOCK_GOOD` 良品入库冲回成本 vs `DAMAGED_SCRAP` 残次报损 / `REFUND_ONLY` 仅退款不冲回成本）；<br>③ **巨量千川/阿里妈妈原生推广消耗 CSV +《平台商品链接 ID ↔ ERP 商家 SKU 编码映射表》**（处理单链接下多尺码聚合及无链接直播间/品销宝 `SHOP_ONLY` 公共池）；<br>④ **财务加密《SKU 核算底价主档表》**（经 ETL 清洗后分毫不差编译汇入 `SIM-01` 语义视图） |
| `rag_knowledge_corpus.json` | 12 切片 + 同义词库 + 15 评测题 | 覆盖 `CM1_v1` 现行公式（及 `2025` 旧版不扣广告费废止切片）、良品/仅退款货损细则、赠品换货清洗准则、`TIER_1~3` 分摊红线、大促蓄水期费率容忍档案与 `CheckItem` 核查规范 |
| `sim_01_baseline_snapshot.json` | 2 期 × 2 店 × 4 款式 | 标准周度经营语义视图快照、五项账单同水位时间戳与有理数双分解桥（`-6,000` 主桥 vs `-8,000` 反事实参照）真值 |
| `structured_cases_26.json` | 26 条（含四维标签） | `C01–C19` 算术守恒、三级覆盖度、防静默裁剪、防差分反推与跨表水位锁断言 ＋ `G01–G07` 七层解释输出护栏断言 |
| `seed_eval_30.json` | 30 条（`OPS-01..30`） | 6 大类 × 5 条完整电商运营高仿真种子集（全量实跑确定性引擎、AST、RAG、CAS、幂等键与轮次预算校验） |
| `simulated_paired_ab_and_text2sql_60.json` | 20 多店组配对 + 60 独立问句 | 20 组跨天猫/抖音/京东/唯品会多店周度复盘配对计时记录 ＋ 60 条四维标注独立受控 `Text2SQL` 与归因评测问句 |
| `tuning_fewshot_dev.json` | 4 条（物理隔离） | 与全部评估集 `0` 重叠的 Few-Shot 规划与事实/假设分离调优样本 |
| `blind_*_inputs.jsonl` | 3 套无标签盲测集 | 自动导出的运营种子（30）、受控 `Text2SQL`（60）与 RAG 检索（15）无真值盲测输入 |

![P1_P2双栏经营复盘工作台UI原型](./fig_use/IMG_03_P1_P2双栏经营复盘工作台_高保真UI原型图.png)

---

## 三、快速运行与自定义模型盲评

### 1. 运行全套离线基准验证

```bash
cd 02_Ecommerce_Operations_Agent
python experiments.py
```

### 2. 导出无标签盲测集并对外部规划/解释模型输出自动打分

```bash
python scripts/export_blind_inputs.py
python experiments.py --mode eval_predictions --planner_model "Qwen/Qwen3-8B" --explainer_model "Qwen/Qwen3-32B" --predictions ./my_ops_outputs.jsonl --output_dir ./results_external
```

---

## 四、实测结果摘要（`results/` 已保存产物）

| 评测模块 / 核心指标 | 实测结果 | 结果文件 |
| :--- | :--- | :--- |
| **调优集 vs 评估集交叉泄漏检查 & 四维元数据校验** | **`0` 重叠 / `116/116` 合规** | `results/verification_manifest.json` |
| **四场景上游源单据脏数据清洗与受控 SQL AST 语法树校验** | **`12 / 12`（100% 通过）** | `results/upstream_etl_and_ast_results.json` |
| **确定性指标、三级覆盖度、防差分反推与七层护栏集** | **`26 / 26`（100% 通过）** | `results/structured_26_results.json` |
| **高危业财缺陷变异注入自检（Mutation Kill）** | **`6 / 6`（100% 捕获）** | `results/mutation_6_results.json` |
| **随机多店多品有理数双桥守恒测试（跨店口径一致率）** | **`200 / 200`（100% 一致）** | `results/verification_manifest.json` |
| **混合 RAG 知识库召回与版本防漂移（`M07`）** | **`15 / 15`（`Recall@5 = 100%`，废止/跨商家漂移 `0`）** | `results/rag_15_results.json` |
| **6 步 Trace、固定看板解耦兜底与三层线上行为监控** | **`8 / 8`（100% 通过）** | `results/trace_and_monitor_results.json` |
| **30 条电商运营种子受控管线（`OPS-01`–`OPS-30`）** | **`30 / 30`（100% 通过）** | `results/seed_30_ops_summary.csv` |
| **多店铺周度复盘耗时缩短 / `CM1` 异动定位效率提升** | **缩短 `78.8%`（`118→25min`）/ 提升 `84.6%`** | `results/simulated_ab_and_text2sql_results.json` |
| **60 条独立问句受控 `Text2SQL` 归因准确率 / 防反推拦截率** | **`96.7%`（`58/60`）/ `100%`（安全逃逸 `0` 例）** | `results/simulated_ab_and_text2sql_results.json` |

---

## 五、配套文档与可视化入口

- **项目二正式 PRD 主文档**：[docs/项目二PRD_V2.0.md](./docs/项目二PRD_V2.0.md)
- **五大竞品深度对标报告**：[docs/竞品分析-项目二_V2.0.md](./docs/竞品分析-项目二_V2.0.md)
- **交互式全景架构白板**：[frontend/index.html](./frontend/index.html)
- **自动生成评测报告**：[results/benchmark_evaluation_report.md](./results/benchmark_evaluation_report.md)
