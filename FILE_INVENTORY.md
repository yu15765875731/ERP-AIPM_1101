# GLOBAL FILE INVENTORY - ERP-AIPM_1101

本清单索引仓库 `ERP-AIPM_1101`（`https://github.com/yu15765875731/ERP-AIPM_1101`）的全部核心目录与可复用工程资产：

1. **根目录总控与标准打包层**
   - `README.md`：双项目架构总览、四维评测用例规范、双 M01–M10 指标对照与二次复用指南
   - `run_all_benchmarks.py`：支持 `--project all|01|02` 与 `--mode offline_verify|export_blind` 的统一 CLI 总控入口
   - `pyproject.toml`：标准 Python 包元数据与 `erp-aipm-bench` 命令行入口声明
   - `LICENSE`：MIT 开源许可证
   - `schemas/eval_case_4d.schema.json`：四维评测用例（场景 / 能力 / P0-P2 梯队与置信度 / 风险类型）Draft 2020-12 JSON Schema
2. **可复用通用评测与护栏内核：`common/`**
   - `common/hybrid_rag.py`：五步混合 RAG 检索引擎（租户与生效期前置过滤、同义词反哺扩展、BM25 + N-gram 余弦 + RRF 重排）与 `Recall@5` 零漂移评测器
   - `common/sql_ast_validator.py`：语义层白名单受控 `Text2SQL` 语法树校验器（禁裸表自由 JOIN、禁 DML/通配符、强校验店铺作用域与 `R-DIFF-PERM` 成本防反推锁）
   - `common/trace_and_monitor.py`：6 步端到端 Trace 执行器、模型故障确定性任务卡解耦回退、动态置信度防橡皮图章门禁、多工具冲突确定性裁决与三层线上行为证据库监控
   - `common/openai_compat_client.py`：零第三方依赖标准库 OpenAI / `vLLM` HTTP 评测客户端
3. **项目一子库：`01_Procurement_Inventory_Risk_Assistant/`**
   - 详见 [01_Procurement_Inventory_Risk_Assistant/FILE_INVENTORY.md](./01_Procurement_Inventory_Risk_Assistant/FILE_INVENTORY.md)
4. **项目二子库：`02_Ecommerce_Operations_Agent/`**
   - 详见 [02_Ecommerce_Operations_Agent/FILE_INVENTORY.md](./02_Ecommerce_Operations_Agent/FILE_INVENTORY.md)
