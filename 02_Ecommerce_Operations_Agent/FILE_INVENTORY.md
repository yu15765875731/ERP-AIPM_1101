# FILE INVENTORY - 02_Ecommerce_Operations_Agent

| 路径 | 类型 | 用途说明 |
| --- | --- | --- |
| `README.md` | 文档 | 子库使用手册、四场景源单据与评测集说明及基准实测结果汇总 |
| `arguments.py` | 代码 | 命令行运行模式（`offline_verify / eval_predictions / export_blind`）、分层规划/解释模型与随机种子配置 |
| `experiments.py` | 代码 | 主评测执行入口（脏单 ETL 与 AST 校验、26 护栏、6 变异、200 有理数守恒、15 RAG、8 Trace 监控、30 种子与 60 Text2SQL 评测） |
| `models/deterministic_engine.py` | 代码 | 四场景源单据脏数据 ETL 编译器、三级可用度门禁、防差分反推锁、`Fraction` 有理数双桥、治理策略与 L1–L7 护栏 |
| `models/llm_adapter.py` | 代码 | 固定看板基线、轻量规划模型与推理大模型分层架构骨架（固化 `vLLM` 规范与 OpenAI 兼容接口） |
| `dataset/upstream_raw_vouchers_and_mapping.json` | 数据 | ERP 销售出库单（含0元赠品/换货/测试单）、售后退货入库单（良品vs残次）、千川/阿里妈妈 CSV、商品链接↔SKU映射表与加密底价主档 |
| `dataset/rag_knowledge_corpus.json` | 数据 | 12 条带生效期与双签元数据的业财口径/平台规则/大促蓄水切片、Bad Case 同义词表与 15 条检索防漂移评测题 |
| `dataset/sim_01_baseline_snapshot.json` | 数据 | `SIM-01` 两店四品标准经营语义视图快照、五项账单水位与双分解桥精确真值 |
| `dataset/structured_cases_26.json` | 数据 | 26 条带四维分类标签的确定性算术、覆盖度、权限与七层护栏断言集 |
| `dataset/seed_eval_30.json` | 数据 | 30 条带四维分类标签的 6 大类电商运营高仿真种子评估集（`OPS-01`–`OPS-30`） |
| `dataset/simulated_paired_ab_and_text2sql_60.json` | 数据 | 20 组跨渠道多店周度复盘配对计时记录与 60 条独立四维受控 `Text2SQL` 指标归因评测集 |
| `dataset/tuning_fewshot_dev.json` | 数据 | 4 条与评估集物理隔离的 Few-Shot 规划与解释调优示例 |
| `dataset/blind_*_inputs.jsonl` | 数据 | 自动导出的运营种子（30）、受控 `Text2SQL`（60）与 RAG（15）无真值盲测输入文件 |
| `dataset/schemas/t_plan.schema.json` & `t_explain.schema.json` | 契约 | Draft 2020-12 受控语义视图查询规划与 `FACT/ASSUMPTION` 分离解释 JSON Schema |
| `results/verification_manifest.json` | 结果 | 运行环境、四维校验统计、全模块通过计数与文件 SHA-256 指纹 |
| `results/upstream_etl_and_ast_results.json` | 结果 | 四场景源单据脏数据清洗汇入 `SIM-01` 及受控 SQL AST 白名单拦截明细 |
| `results/structured_26_results.json` | 结果 | 26 条确定性指标与护栏断言逐题明细 |
| `results/mutation_6_results.json` | 结果 | 6 类高危业财变异注入捕获明细 |
| `results/rag_15_results.json` | 结果 | 15 条混合 RAG `Recall@5` 与废止口径/跨商家零漂移评测明细 |
| `results/trace_and_monitor_results.json` | 结果 | 6 步 Trace、模型离线固定看板解耦、动态置信防橡皮图章与重复追问行为监控结果 |
| `results/seed_30_ops_results.json` & `.csv` | 结果 | 30 条运营种子管线评测 JSON 明细与 Excel 速览 CSV |
| `results/simulated_ab_and_text2sql_results.json` | 结果 | 多店复盘省时率、`CM1` 异动定位效率、受控 `Text2SQL` 准确率与防反推拦截率汇总 |
| `results/benchmark_evaluation_report.md` | 结果 | 自动生成的 Markdown 基准评测报告 |
| `scripts/export_blind_inputs.py` | 脚本 | 一键重新导出全套无标签盲测 JSONL |
| `docs/项目二PRD_V2.0.md` & `竞品分析-项目二_V2.0.md` | 文档 | 项目二正式 PRD 主文档与五大竞品深度对标报告 |
| `frontend/index.html` & `fig_use/*.png` | 可视化 | 全景三栏产品与技术白板及七层架构/泳道/UI 原型高清配图 |
