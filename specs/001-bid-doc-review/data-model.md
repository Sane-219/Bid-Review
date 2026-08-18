# Phase 1 Data Model: 招投标文件智能审查平台基线功能

**Feature**: `001-bid-doc-review` | **Date**: 2026-08-17
**持久化**: MySQL 8.0（utf8mb4，SQLAlchemy 2.0 async + Alembic）+ LanceDB（向量，本地文件）
**实体来源**: spec.md Key Entities；命名采用英文标识，中文为业务释义。

## 实体关系总览

```text
ReviewProject 1─n Document
ReviewProject 1─n ExtractedClause n─1 Document(source)
ReviewProject 1─n QualificationItem n─1 Document(source)
ReviewProject 1─1 ReviewChecklist 1─n MatchConclusion
MatchConclusion n─1 ExtractedClause(requirement) , n─0..1 QualificationItem
ReviewProject 1─n ReviewReport
ReviewProject 1─n ProcessingTask
ReviewProject 1─n AuditLog（按项目+全局双索引）
Document 1─n DocumentPage
Document ─(异步)→ LanceDB: tender_chunks / historical_chunks
```

## ReviewProject（审查项目）

| 字段 | 类型 | 约束 |
|------|------|------|
| id | UUID | PK |
| name | VARCHAR(200) | NOT NULL |
| bid_deadline | DATETIME | NULL，提取后回填 |
| status | ENUM | draft / reviewing / completed / archived，默认 draft |
| created_at / updated_at | DATETIME | NOT NULL，自动维护 |

- 校验：name 非空；status 迁移见下。
- 状态迁移：draft → reviewing（首个文档进入处理）→ completed（清单生成）→
  archived（用户归档）；archived 只读。

## Document（文档）

| 字段 | 类型 | 约束 |
|------|------|------|
| id | UUID | PK |
| project_id | UUID | FK → ReviewProject，NOT NULL |
| kind | ENUM | tender / qualification / historical |
| file_name | VARCHAR(255) | NOT NULL |
| mime | VARCHAR(100) | NOT NULL |
| size_bytes | BIGINT | NOT NULL，>0 |
| sha256 | CHAR(64) | NOT NULL，同 project+kind 重复时触发保留策略提示 |
| status | ENUM | uploaded / validating / processing / processed / failed |
| needs_review_pages | INT | 默认 0 |
| error_message | TEXT | NULL |
| created_at | DATETIME | NOT NULL |

- 状态迁移：uploaded → validating → processing → processed；任意阶段异常 →
  failed（可经任务重试回到 processing）。
- 校验：格式白名单（png/jpg/tiff/pdf/docx）；加密/损坏 → failed + error_message。

## DocumentPage（文档页）

| 字段 | 类型 | 约束 |
|------|------|------|
| id | UUID | PK |
| document_id | UUID | FK → Document |
| page_no | INT | NOT NULL，文档内唯一 |
| text | MEDIUMTEXT | 识别/原生文本 |
| confidence | FLOAT | 0..1；原生解析页 = 1.0 |
| needs_review | BOOL | confidence < 0.6（可配置）时为 true |
| image_path | VARCHAR(500) | NULL，扫描页原图本地路径 |

## ExtractedClause（提取条款）

| 字段 | 类型 | 约束 |
|------|------|------|
| id | UUID | PK |
| project_id | UUID | FK |
| source_document_id | UUID | FK → Document（kind=tender） |
| category | ENUM | qualification / scoring / rejection / timeline |
| summary | VARCHAR(500) | NOT NULL |
| excerpt | TEXT | NOT NULL（证据原文摘录，FR-008） |
| location | VARCHAR(100) | NOT NULL（页码/段落） |
| occurs_at | DATETIME | NULL，仅 timeline 类必填 |
| confidence | FLOAT | 0..1 |
| needs_review | BOOL | 低置信或矛盾检测命中时为 true |
| degraded | BOOL | 规则引擎降级产出时为 true |

- 校验：excerpt/location 非空（无证据不入库）。

## QualificationItem（资质项）

| 字段 | 类型 | 约束 |
|------|------|------|
| id | UUID | PK |
| project_id | UUID | FK |
| source_document_id | UUID | FK → Document（kind=qualification） |
| name | VARCHAR(200) | NOT NULL |
| category | VARCHAR(100) | 证照/业绩/人员/财务等 |
| valid_from / valid_to | DATE | valid_to NULL 表示长期有效 |
| evidence_excerpt | TEXT | NOT NULL |
| evidence_location | VARCHAR(100) | NOT NULL |

## ReviewChecklist（审查清单）

| 字段 | 类型 | 约束 |
|------|------|------|
| id | UUID | PK |
| project_id | UUID | FK，项目内唯一 |
| version | INT | 单调递增，离线同步依据 |
| generated_at | DATETIME | NOT NULL |
| degradation_notice | VARCHAR(500) | NULL，降级时写入提示文案 |

## MatchConclusion（匹配结论）

| 字段 | 类型 | 约束 |
|------|------|------|
| id | UUID | PK |
| checklist_id | UUID | FK → ReviewChecklist |
| clause_id | UUID | FK → ExtractedClause（requirement 侧，category=qualification 为主） |
| qualification_id | UUID | FK → QualificationItem，NULL 表示缺失 |
| result | ENUM | satisfied / missing / at_risk |
| reason | TEXT | NOT NULL |
| suggestion | TEXT | NULL（缺失/风险时的补齐建议） |
| tender_evidence | TEXT | NOT NULL（招标原文摘录+位置） |
| qualification_evidence | TEXT | NULL（资质材料引用） |
| needs_human_review | BOOL | 默认 false |
| human_decision | VARCHAR(500) | NULL，人工判定记录 + decided_at |

- 校验：tender_evidence 非空（FR-008 强制）；result=missing 时
  qualification_evidence 必为 NULL。
- 规则层硬约束：valid_to < bid_deadline 或 (bid_deadline - valid_to) ≤ 30 天 →
  result=at_risk，reason 写明有效期不覆盖/临期（FR-009）。

## ReviewReport（审查报告）

| 字段 | 类型 | 约束 |
|------|------|------|
| id | UUID | PK |
| project_id | UUID | FK |
| checklist_version | INT | 报告对应的清单版本 |
| status | ENUM | queued / rendering / succeeded / failed |
| word_path / pdf_path / xlsx_path | VARCHAR(500) | succeeded 时非空 |
| content_hash | CHAR(64) | Word 与 PDF 归一化全文哈希，一致性凭证 |
| created_at | DATETIME | NOT NULL |

## ProcessingTask（处理任务）

| 字段 | 类型 | 约束 |
|------|------|------|
| id | UUID | PK（与队列 jobId 一致） |
| project_id | UUID | FK |
| document_id | UUID | NULL，文档级任务时非空 |
| type | ENUM | ingest / ocr / extract / embed / match / export |
| status | ENUM | queued / running / succeeded / failed |
| progress | INT | 0..100 |
| checkpoint | JSON | 断点续跑信息（已处理页/已分块数等） |
| attempts | INT | 默认 0，重试 +1，上限 3（可配置） |
| last_error | TEXT | NULL |
| created_at / updated_at | DATETIME | NOT NULL |

- 状态迁移：queued → running → succeeded / failed；failed → queued（retry，
  携带 checkpoint 续跑）；attempts 达上限保持 failed 并提示人工介入。

## AuditLog（审计日志）

| 字段 | 类型 | 约束 |
|------|------|------|
| id | BIGINT | PK，自增 |
| project_id | UUID | NULL（网关级事件可跨项目） |
| channel | VARCHAR(50) | 固定 llm_gateway |
| data_category | VARCHAR(100) | 如 tender_excerpt / qualification_meta |
| receipt | VARCHAR(200) | 网关回执 ID |
| payload_hash | CHAR(64) | 发送内容哈希 |
| occurred_at | DATETIME | NOT NULL |

- 只增不改（append-only）。

## LanceDB 表（向量存储，本地文件）

**tender_chunks / historical_chunks**（结构相同，按 kind 分表）：

| 字段 | 说明 |
|------|------|
| id | 子块 ID |
| doc_id | 来源 Document |
| page | 页码 |
| parent_id | 父块 ID（回溯证据上下文） |
| text | 子块文本（≤400 token） |
| vector | 384 维（multilingual-MiniLM） |

- 父子关系：父块 1500 token 存于 parent 记录（parent_id=NULL 的行携带
  parent_text），子块检索命中后 join 父块输出。

## 离线缓存模型（前端 Dexie.js）

- 表：projects / checklists / conclusions / flow_nodes / history，均含
  `server_version` 字段；同步策略：online 事件触发 → 比较 version → 增量拉取
  （对应 R-06）。
