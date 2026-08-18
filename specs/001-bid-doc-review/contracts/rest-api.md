# REST API Contracts: 招投标文件智能审查平台基线功能

**Feature**: `001-bid-doc-review` | **Date**: 2026-08-17
**Base**: `/api/v1` | **风格**: REST + JSON；进度事件另提供 SSE
**认证**: v1 单机本地，默认免登录（宪法假设）；预留统一中间件位
**错误模型**: `{ "error": { "code": "STRING", "message": "STRING", "hint": "STRING?" } }`；
HTTP 状态码语义化（400 校验 / 404 不存在 / 409 冲突 / 422 业务规则 / 500 内部 /
503 降级中）

## 审查项目

| 方法 | 路径 | 说明 | 关联 |
|------|------|------|------|
| POST | /projects | 创建审查项目 `{name}` → `{id, status}` | FR-001 |
| GET | /projects | 项目列表（含离线同步 version） | FR-013 |
| GET | /projects/{id} | 项目详情（含 bid_deadline、各任务摘要） | FR-001 |
| PATCH | /projects/{id} | 归档等状态操作 `{action: "archive"}` | 数据模型 |

## 文档上传与浏览

| 方法 | 路径 | 说明 | 关联 |
|------|------|------|------|
| POST | /projects/{id}/documents | multipart 上传 `{file, kind}` → `{document_id, task_id}`；kind=tender/qualification/historical；sha256 重复返回 409 + 保留策略选项 | FR-002 |
| GET | /documents/{id} | 文档状态/进度/needs_review_pages/error | FR-003, FR-005 |
| GET | /documents/{id}/pages?offset&limit | 分页获取页文本与置信度 | FR-003 |
| POST | /documents/{id}/retry | 失败文档重新入队（断点续跑） | FR-005 |

## 条款提取与资质

| 方法 | 路径 | 说明 | 关联 |
|------|------|------|------|
| GET | /projects/{id}/clauses?category | 四类条款分组列表；每条含 excerpt/location/degraded/needs_review | FR-004 |
| GET | /clauses/{id} | 条款详情（含原文定位信息） | FR-004 |
| GET | /projects/{id}/qualifications | 资质库列表（含有效期） | FR-006 |

## 匹配与清单

| 方法 | 路径 | 说明 | 关联 |
|------|------|------|------|
| POST | /projects/{id}/match | 发起匹配任务 → `{task_id}` | FR-007 |
| GET | /projects/{id}/checklist?since_version | 清单 + 结论数组；每条结论含双方证据、suggestion、needs_human_review；响应含 `version` 与 `degradation_notice` | FR-007~FR-009, FR-013, FR-014 |
| PATCH | /conclusions/{id} | 人工判定 `{decision, note}` → 更新 human_decision | FR-016 |
| GET | /conclusions/{id}/references | 历史投标书参考引用列表（摘录+来源） | FR-015 |

## 流程可视化

| 方法 | 路径 | 说明 | 关联 |
|------|------|------|------|
| GET | /projects/{id}/flow | 节点/边数组 `{nodes:[{id,label,occurs_at,deadline_flag,alert,clause_ids}], edges:[...]}`；alert 按 3 天阈值（可配置） | FR-010 |

## 报告导出

| 方法 | 路径 | 说明 | 关联 |
|------|------|------|------|
| POST | /projects/{id}/reports | 发起导出任务 → `{task_id, report_id}` | FR-011 |
| GET | /reports/{id} | 状态 + 下载链接（word/pdf/xlsx）+ content_hash | FR-011, FR-012 |
| GET | /reports/{id}/download?format=word\|pdf\|xlsx | 文件流下载 | FR-011 |

## 任务与进度

| 方法 | 路径 | 说明 | 关联 |
|------|------|------|------|
| GET | /tasks/{id} | 任务状态/progress/attempts/last_error | FR-005 |
| POST | /tasks/{id}/retry | 重试（attempts+1，checkpoint 续跑） | FR-005 |
| GET | /tasks/{id}/events | SSE 流：`{type: "progress"\|"succeeded"\|"failed", progress?, error?}` | FR-005 |

## 健康与审计

| 方法 | 路径 | 说明 | 关联 |
|------|------|------|------|
| GET | /health | 组件健康（db/queue/lancedb/gateway） | 运维 |
| GET | /health/degradation | 网关可用性状态；不可用时返回 503 + 降级说明 | FR-014 |
| GET | /audit-logs?project_id&since | 审计日志查询（时间/类别/回执） | FR-017 |

## 关键响应示例（schema 摘要）

**Checklist 结论项**:
```json
{
  "id": "uuid", "result": "at_risk",
  "requirement": {"summary": "...", "excerpt": "...", "location": "P12"},
  "qualification": {"name": "...", "evidence": "...", "valid_to": "2026-09-01"},
  "reason": "资质有效期早于投标截止日",
  "suggestion": "请于截止前完成续期或提供替代证明",
  "needs_human_review": false
}
```

**Flow 节点项**:
```json
{"id": "n3", "label": "投标文件递交", "occurs_at": "2026-09-10T09:00:00",
 "deadline_flag": true, "alert": true, "clause_ids": ["uuid"]}
```

## 契约约束

- 所有清单结论响应 MUST 携带非空 `requirement.excerpt`（FR-008 在接口层的体现）。
- 降级期间所有提取/匹配响应 MUST 携带 `degraded: true` 与清单级
  `degradation_notice`（FR-014）。
- 列表接口 MUST 支持 `since_version` 增量语义，服务前端离线同步（FR-013）。
