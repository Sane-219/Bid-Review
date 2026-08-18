# Phase 0 Research: 招投标文件智能审查平台基线功能

**Feature**: `001-bid-doc-review` | **Date**: 2026-08-17
**输入**: spec.md + `.specify/memory/constitution.md`（技术栈已锁定，无 NEEDS CLARIFICATION）

## R-01 任务队列的 Python 落地

- **Decision**: 采用 BullMQ 官方 Python 客户端（`bullmq` PyPI 包）连接 Memurai
  （Redis 兼容），worker 以独立进程运行（OCR/分块/嵌入/匹配/导出各队列）。
- **Rationale**: 宪法锁定 BullMQ + Memurai；官方 Python 客户端与 Node 版共享同一
  队列协议，无需引入第二运行时；独立 worker 进程避免重计算阻塞 API。
- **Alternatives considered**: Node 侧车 + BullMQ（拒绝：双运行时与跨进程调用，
  违背简洁性原则）；Celery / ARQ（拒绝：非 BullMQ 协议，违背宪法锁定）。
- **风险与回退**: 固定客户端版本并在 quickstart 中验证任务往返；若协议不兼容，
  回退 Node 侧车方案（仅记录，默认不启用）。

## R-02 扫描件识别与文档解析分工

- **Decision**: Unstructured.io 负责原生 PDF/Word 的分区与文本提取；PaddleOCR 负责
  扫描图片与“文本稀疏页”；页级置信度低于阈值（默认 0.6）的页面标记“需人工复核”。
- **Rationale**: 宪法同时锁定两者；原生页走解析器零误差、扫描页走 OCR，按页分流
  兼顾质量与算力；中文识别为 PaddleOCR 强项。
- **Alternatives considered**: Tesseract（拒绝：中文准确率不足）；EasyOCR（拒绝：
  速度慢、复杂版面弱）；全页统一 OCR（拒绝：对原生文本页浪费算力且引入识别误差）。

## R-03 条款提取与降级策略

- **Decision**: 经企业脱敏网关调用 Claude 做四类条款（资格条件/评分标准/废标条款/
  时间节点）结构化提取，输出 JSON 且强制携带证据跨度（原文摘录 + 页码/段落）；
  网关不可用时熔断器切换规则引擎（四类条款的关键词/正则/版面模式库），并在响应中
  附降级标识。
- **Rationale**: 宪法要求网关为唯一对外出口且不可用时必须降级而非失败；证据跨度
  强制对应 FR-008。
- **Alternatives considered**: 纯规则提取（拒绝：覆盖率达不到 SC-002 的 90%）；
  本地大模型（拒绝：硬件与运维成本，违背简洁性）。

## R-04 分块 / 嵌入 / 向量检索

- **Decision**: LangChain `RecursiveCharacterTextSplitter` 父 1500 / 子 400 token；
  sentence-transformers `paraphrase-multilingual-MiniLM-L12-v2`（384 维）；LanceDB
  本地文件存储，按文档类型分表（tender_chunks / historical_chunks）；检索命中子块后
  回溯父块作为证据上下文。
- **Rationale**: 宪法固定分块尺寸、模型与向量库；父子结构兼顾检索粒度与证据完整。
- **Alternatives considered**: 云端嵌入服务（拒绝：数据出境，违背宪法原则 I）；
  FAISS / Chroma（拒绝：宪法锁定 LanceDB）。

## R-05 匹配引擎

- **Decision**: 双层判定：① 确定性规则层（资质有无、有效期 vs 投标截止日、阈值
  配置）；② LLM 语义层（要求-材料语义匹配、多处表述矛盾检测）。结论枚举
  satisfied / missing / at_risk，均附双方证据；矛盾或低置信 → at_risk 并置
  needs_human_review。
- **Rationale**: 日期等硬约束必须确定性零差错；语义层覆盖表述变体；与证据强制、
  人工兜底原则一致（FR-007~FR-009、FR-016）。
- **Alternatives considered**: 纯 LLM（拒绝：硬约束不可概率化）；纯规则（拒绝：
  无法理解语义变体，准确率达不到 SC-003）。

## R-06 离线缓存与同步

- **Decision**: Dexie.js 缓存清单/流程图/历史记录快照（含版本号），PWA Service
  Worker 缓存应用外壳；网络恢复后按 last-version 增量拉取同步。
- **Rationale**: 宪法原则 II 与 FR-013 要求离线可读 + 自动同步；IndexedDB 支持
  MB 级快照。
- **Alternatives considered**: localStorage（拒绝：5MB 限制且同步阻塞）；每次全量
  重拉（拒绝：大数据量下体验差）。

## R-07 报告双格式一致性

- **Decision**: 先生成格式无关中间表示 ReportIR（章节/结论/证据/表格），python-docx
  与 ReportLab 分别从同一 IR 渲染 Word 与 PDF；openpyxl 生成清单表格附录随包导出；
  一致性由“两格式归一化全文比对”测试守护（SC-005）。
- **Rationale**: 宪法要求同一数据源；IR 解耦双渲染器，避免双份维护。
- **Alternatives considered**: Word 转 PDF（拒绝：依赖 Office/LibreOffice 外部进程，
  Windows 服务器不稳定，违背本地可控）。

## R-08 异步数据库驱动

- **Decision**: SQLAlchemy 2.0 async + aiomysql（纯 Python，基于 PyMySQL）。
- **Rationale**: 无 C 扩展编译需求，Windows 内网兼容最佳；宪法锁定 SQLAlchemy 2.0
  async + MySQL 8.0 utf8mb4。
- **Alternatives considered**: asyncmy（拒绝：C 扩展，在内网 Windows 存在 wheel/编译
  风险）。

## R-09 前端状态与流程图

- **Decision**: TanStack Query 5 管理服务端状态（任务进度轮询 + SSE 订阅），Zustand 5
  管理 UI 状态与离线待同步队列；React Flow 11 以自定义“截止节点”组件渲染流程图，
  节点点击联动条款原文抽屉。
- **Rationale**: 三者为宪法锁定；职责分离清晰（服务端缓存 vs 客户端状态 vs 可视化）。
- **Alternatives considered**: Redux 系（拒绝：宪法未锁定且样板代码多）。

## R-10 网关客户端与审计

- **Decision**: 统一 LLM Gateway Client（超时/重试/熔断/审计头）集中所有对外调用；
  每次调用写 AuditLog（时间、数据类别、回执、payload 哈希）。
- **Rationale**: 宪法原则 I 要求唯一出口与可审计（FR-017）。
- **Alternatives considered**: 各服务直连网关（拒绝：出口分散、审计遗漏）。
