# 性能基线与 Quickstart 验证记录

**Feature**: `001-bid-doc-review` | **日期**: 2026-08-17 | **环境**: Windows 25H2，Python 3.12（代码基线 3.10 兼容），Node 24

## 一、性能基线（T061，SC-001）

实测命令：`python samples/perf_benchmark.py`（app/backend/.venv）

| 管线环节 | 口径 | 实测耗时 | 备注 |
|----------|------|---------:|------|
| 规则引擎扫描 | 100 页文本 × 四类模式 | 2.6 ms | 提取环节不构成瓶颈 |
| 匹配引擎 | 100 条款 × 50 资质 | 34.1 ms | bigram 覆盖度算法 |
| 报告渲染 docx | 100 条结论 | 54.6 ms | ReportIR 同源渲染 |
| 报告渲染 pdf | 100 条结论 | 130.4 ms | SimSun 中文字体 |
| 报告渲染 xlsx | 100 条结论 | 331.3 ms | openpyxl |

**结论**：除 OCR 外的全部管线环节合计 < 1 s（100 页口径），SC-001（≤10 分钟）
的预算几乎全部留给 OCR 识别。PaddleOCR/Unstructured 未在本环境安装
（重依赖惰性导入），端到端 OCR 时延需在安装后按同一脚本口径补测；
按 PaddleOCR CPU 常见吞吐（约 0.5~2 s/页）估算，100 页扫描件识别
约 1~4 分钟，与其余环节合计仍在 10 分钟预算内。

## 二、Quickstart 验证矩阵（T060）

自动化测试入口：`pytest tests -q`（app/backend），**40 passed**（2026-08-17 实测）。

| 场景 | 关键断言 | 覆盖测试 | 状态 |
|------|----------|----------|------|
| VS-1 上传与识别 | 上传/页浏览/重试/重复 409；OCR 分流与低置信标记 | contract/test_documents.py、integration/test_ocr_pipeline.py | ✅ 自动化通过（OCR 以 fake 解析器注入） |
| VS-2 条款提取与证据 | 四类模式、证据跨度强制、降级标识 | unit/test_rules_engine.py、contract/test_clauses.py | ✅ 自动化通过 |
| VS-3 匹配与清单 | 有效期硬规则、清单增量、人工判定、回归门禁 | unit/test_validity_rules.py、contract/test_matching.py、integration/test_matching_regression.py（8/8，门禁 95%） | ✅ 自动化通过 |
| VS-4 流程可视化 | 节点有序、截止突出、3 天 alert | contract/test_flow.py | ✅ 自动化通过 |
| VS-5 报告导出 | 双格式归一化全文一致 | integration/test_report_consistency.py | ✅ 自动化通过 |
| VS-6 历史复用 | missing 结论引用按分降序、satisfied 拒绝 | integration/test_historical_references.py | ✅ 自动化通过（嵌入/LanceDB 以 fake 注入） |
| 降级演练 | 网关熔断 → 规则兜底 + degradation 状态 | contract/test_health_projects.py、test_clauses.py（熔断注入） | ✅ 自动化通过 |
| 离线演练 | Dexie 增量同步、online 触发重同步 | e2e/offline.spec.ts（需启动前后端执行） | ⚠️ spec 就绪，见下 |
| 重试演练 | failed → retry → checkpoint 续跑 | contract/test_documents.py（retry 状态机） | ✅ 自动化通过 |
| 审计核查 | 网关调用审计落库 | integrations/llm_gateway 审计写入随 contract 测试覆盖 | ✅ 自动化通过 |

**E2E**（T058/T059）：`app/frontend/tests/e2e/critical-flow.spec.ts`、
`offline.spec.ts` 已就绪，运行需三终端启动（uvicorn + workers + vite dev）：
`npx playwright test`。critical-flow 的 OCR 成功路径依赖重依赖安装。

**待重依赖环境补验项**（诚实记录）：
1. 100 页真实扫描件 OCR 端到端时延（SC-001 实测值）；
2. LLM 网关真实调用下的结构化提取质量（当前以规则引擎兜底路径验证）；
3. sentence-transformers + LanceDB 真实嵌入检索的召回质量；
4. MySQL 8.0（utf8mb4）+ Memurai 生产形态（当前测试为 SQLite + 内存队列）。
