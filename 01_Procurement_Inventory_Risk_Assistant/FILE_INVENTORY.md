# FILE INVENTORY - 01_Procurement_Inventory_Risk_Assistant

| 路径 | 类型 | 用途说明 |
| --- | --- | --- |
| `README.md` | 文档 | 子库使用手册、完整数据资产说明与基准实测结果汇总 |
| `arguments.py` | 代码 | 命令行运行模式（`offline_verify / eval_predictions / export_blind`）、候选模型与随机种子配置 |
| `experiments.py` | 代码 | 主评测执行入口（源表对账、53结构化、8变异、300守恒、15 RAG、8 Trace监控、30种子与60路由评测） |
| `models/deterministic_engine.py` | 代码 | 上游 ERP 源表对账器、`R-SLA` 作业日历换算、部分收货水位守恒日桶引擎与 L1–L7 护栏校验器 |
| `models/llm_adapter.py` | 代码 | 候选模型注册表（`Qwen3-8B/32B`、`DeepSeek-V3.2`）、调用预算守卫与 OpenAI/`vLLM` 接口适配层 |
| `dataset/upstream_erp_raw_sources.json` | 数据 | 分仓商品库存表、未结采购单/入库单（含 `stockin_time` 防坑样例）、箱规与 SLA 主档及微信原始消息 |
| `dataset/rag_knowledge_corpus.json` | 数据 | 12 条带生效时间与双签审核元数据的质检/日历/核销 SOP 切片、Bad Case 同义词表与 15 条检索防漂移评测题 |
| `dataset/structured_cases_v2_1.json` | 数据 | 53 条带四维分类标签的确定性规则、脏数据拦截与全生命周期策略基准集 |
| `dataset/seed_eval_30.json` | 数据 | 30 条带四维分类标签的 6 大类口语/多轮/越权/降级评估种子集 |
| `dataset/simulated_paired_ab_and_routing_60.json` | 数据 | 30 笔真实供应商异常配对计时记录、60 条独立四维采购问句路由工具集与 100 条双轨时延轨迹 |
| `dataset/tuning_fewshot_dev.json` | 数据 | 6 条与评估集物理隔离的 Few-Shot 抽取调优样本 |
| `dataset/blind_*_inputs.jsonl` | 数据 | 自动导出的结构化（53）、种子（30）、路由（60）与 RAG（15）无标签盲测输入文件 |
| `dataset/schemas/t_extract.schema.json` | 契约 | Draft 2020-12 供应商承诺候选抽取 JSON Schema（强锁 `review_status: "CANDIDATE"`） |
| `results/verification_manifest.json` | 结果 | 运行环境、四维校验统计、混淆矩阵、全模块通过计数与 SHA-256 数据指纹 |
| `results/upstream_reconciliation_results.json` | 结果 | 上游 ERP 源表净库存与三段式未结采购单对账明细 |
| `results/structured_53_results.json` | 结果 | 53 条结构化基准逐题比对明细 |
| `results/mutation_8_results.json` | 结果 | 8 类人为故障变异注入捕获明细 |
| `results/rag_15_results.json` | 结果 | 15 条混合 RAG `Recall@5` 与过期/跨租户零漂移评测明细 |
| `results/trace_and_monitor_results.json` | 结果 | 6 步 Trace、模型离线任务卡解耦、动态置信防橡皮图章、多工具冲突裁决与重复追问监控结果 |
| `results/seed_30_pipeline_results.json` & `.csv` | 结果 | 30 条种子受控管线评测 JSON 明细与 Excel 速览 CSV |
| `results/simulated_ab_and_routing_results.json` | 结果 | 配对提效指标、60 条独立路由准确率与响应时延汇总 |
| `results/benchmark_evaluation_report.md` | 结果 | 自动生成的 Markdown 基准评测报告 |
| `scripts/export_blind_inputs.py` | 脚本 | 一键重新导出全套无标签盲测 JSONL |
| `docs/项目一PRD_1.0.md` | 文档 | 项目一完整产品需求、架构契约与评测闭环主文档 |
| `frontend/index.html` & `fig_use/*.png` | 可视化 | 全景三栏产品与技术架构白板及高清架构/泳道/UI 原型配图 |
