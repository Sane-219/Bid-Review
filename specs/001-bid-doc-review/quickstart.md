# Quickstart 验证指南: 招投标文件智能审查平台基线功能

**Feature**: `001-bid-doc-review` | **Date**: 2026-08-17
**用途**: 以可运行方式端到端验证特性成立；实现细节见 tasks.md 与代码。
**关联**: [contracts/rest-api.md](contracts/rest-api.md)、[data-model.md](data-model.md)、
[research.md](research.md)

## 前置条件

- Windows 内网环境；Python 3.10、Node.js 20+、MySQL 8.0（utf8mb4）、Memurai 已安装并启动。
- 企业脱敏网关可达（或准备网关不可用场景以验证降级）。
- 样例数据：`samples/` 目录（实施阶段提供）含：100 页含扫描页的招标文件、
  一组企业资质文件（含一份临期证照）、一份历史投标书、人工标注基线 JSON。

## 环境搭建（一次性）

```powershell
# 后端
cd app/backend
python -m venv .venv; .\.venv\Scripts\Activate.ps1
pip install -r requirements.txt          # 版本以宪法基线为准
alembic upgrade head                     # 建表（MySQL utf8mb4）

# 前端
cd app/frontend
npm install
```

## 启动与停止

```powershell
# 终端 1：API
cd app/backend; uvicorn app.main:app --port 8010
# 终端 2：workers（OCR/分块/嵌入/匹配/导出）
cd app/backend; python -m app.workers.run
# 终端 3：前端
cd app/frontend; npm run dev             # http://localhost:5173
```

## 验证场景（对应 spec 用户故事）

### VS-1 上传与扫描件识别（US1 / FR-002, FR-003, FR-005）

1. `POST /api/v1/projects {name:"XX 项目投标审查"}` → 201。
2. `POST /api/v1/projects/{id}/documents`（kind=tender，100 页含扫描样张）。
3. 观察 `GET /tasks/{id}` 进度递增或 SSE `/tasks/{id}/events`；
   `GET /documents/{id}/pages` 抽查扫描页文本与置信度。
- **预期**: 状态 uploaded→processing→processed；低置信页 needs_review=true；
  总耗时满足 SC-001 口径（上传到清单 ≤10 分钟，见 VS-3 结束计时）。

### VS-2 条款提取与证据定位（US2 / FR-004, FR-016）

1. `GET /projects/{id}/clauses?category=rejection` 等四类轮询。
2. 前端打开条款页，点击“查看原文”。
- **预期**: 四类齐全且每条含 excerpt/location；前端跳转对应页并高亮；
  与 `samples/` 标注基线比对覆盖率 ≥90%（SC-002）。

### VS-3 资质匹配与清单（US3 / FR-006~FR-009）

1. 上传资质文件（kind=qualification）→ 资质库生成。
2. `POST /projects/{id}/match` → 等待任务成功。
3. `GET /projects/{id}/checklist`。
- **预期**: 三种结论齐备；临期证照结论为 at_risk 且 reason 含有效期说明；
  缺失项含 suggestion；每条 conclusion 的 requirement.excerpt 非空（FR-008）；
  准确率对照标注 ≥85%（SC-003）。VS-1 起计时到此 ≤10 分钟（SC-001）。

### VS-4 流程可视化（US4 / FR-010）

1. `GET /projects/{id}/flow`；前端打开流程视图。
- **预期**: 节点按时间有序；截止节点突出；临近 3 天阈值节点 alert=true；
  点击节点弹出关联条款原文。

### VS-5 报告导出与一致性（US5 / FR-011, FR-012, SC-005）

1. `POST /projects/{id}/reports` → 任务成功后下载 word/pdf/xlsx。
2. 运行一致性校验脚本（归一化全文比对，产出哈希与 content_hash 对照）。
- **预期**: 两格式章节/结论/证据一致；导出成功率与一致性满足 SC-005。

### VS-6 历史复用（US6 / FR-015）

1. 上传历史投标书（kind=historical）→ 嵌入入库。
2. `GET /conclusions/{id}/references`（选一条 missing 结论）。
- **预期**: 返回相关历史摘录与来源文档。

## 韧性演练（宪法原则 I/II/IV）

- **降级演练**: 停止网关模拟（或断开网关路由）→ 重新发起提取/匹配 →
  响应 `degraded=true`、清单含 degradation_notice，结果非空（FR-014）；
  `GET /health/degradation` 返回 503 说明。
- **离线演练**: 前端 DevTools 切 Offline → 清单/流程/历史仍可读；切回 Online →
  自动增量同步（version 对齐）。
- **重试演练**: 处理中强制重启 worker → 任务 failed → `POST /tasks/{id}/retry`
  → 从 checkpoint 续跑至 succeeded（FR-005）。
- **审计核查**: `GET /audit-logs` 应见每次网关调用的时间/类别/回执（FR-017）。

## 自动化测试入口

```powershell
cd app/backend
pytest tests/contract -q        # API 契约测试（对照 contracts/rest-api.md）
pytest tests/unit -q            # 规则层/有效期/证据校验等单元测试
pytest tests/integration -q     # 队列往返、LanceDB、报告一致性
cd app/frontend
npx playwright test             # E2E：上传→清单→导出 关键流程
```

- **匹配回归**: `pytest tests/integration/test_matching_regression.py`
  以 `samples/` 标注集计算准确率/召回率，低于基线即失败（SC-002/SC-003 门禁）。

## 预期结果汇总

| 场景 | 关键断言 | 对应 SC |
|------|----------|---------|
| VS-1~VS-3 | 端到端 ≤10 分钟 | SC-001 |
| VS-2 | 覆盖率 ≥90% | SC-002 |
| VS-3 | 准确率 ≥85%、证据 100% | SC-003 |
| VS-5 | 导出成功率 ≥99%、一致性 100% | SC-005 |
| 离线演练 | 成果可恢复、自动同步 | SC-006 |
