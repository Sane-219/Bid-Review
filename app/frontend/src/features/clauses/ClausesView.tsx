// 条款视图：四类分组 + 触发提取 + 原文跳转高亮抽屉（T032，FR-004/FR-006~FR-009）。
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";

import { CATEGORY_LABEL, Drawer, ErrorMessage } from "../../components/shared";
import { api } from "../../services/api";
import { useProjectId } from "../../store/useAppStore";
import type { ClauseOut } from "../../types/api";

const CATEGORIES = Object.keys(CATEGORY_LABEL);

export default function ClausesView() {
  const projectId = useProjectId();
  const queryClient = useQueryClient();
  const [category, setCategory] = useState<string>("");
  const [selected, setSelected] = useState<ClauseOut | null>(null);

  const clauses = useQuery({
    queryKey: ["clauses", projectId, category],
    queryFn: () => api.getClauses(projectId, category || undefined),
  });

  const extract = useMutation({
    mutationFn: () => api.triggerExtract(projectId),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["clauses", projectId] });
      void queryClient.invalidateQueries({ queryKey: ["tasks", projectId] });
    },
  });

  return (
    <div>
      <div className="card">
        <div className="form-row">
          <h3 className="card-title" style={{ margin: 0 }}>
            关键条款提取
          </h3>
          <button
            className="btn btn-primary"
            disabled={extract.isPending}
            onClick={() => extract.mutate()}
          >
            {extract.isPending ? "已触发…" : "提取条款"}
          </button>
        </div>
        {extract.isError && <ErrorMessage error={extract.error} />}
        {extract.isSuccess && (
          <p className="muted">提取任务已入队（任务 ID: {extract.data.task_id}），可在文档管理中查看进度。</p>
        )}
      </div>

      <nav className="tabs">
        <button
          className={`tab ${category === "" ? "active" : ""}`}
          onClick={() => setCategory("")}
        >
          全部
        </button>
        {CATEGORIES.map((c) => (
          <button
            key={c}
            className={`tab ${category === c ? "active" : ""}`}
            onClick={() => setCategory(c)}
          >
            {CATEGORY_LABEL[c]}
          </button>
        ))}
      </nav>

      {clauses.isLoading && <p className="muted">加载中…</p>}
      {clauses.isError && <ErrorMessage error={clauses.error} />}
      {clauses.data?.length === 0 && <p className="muted">尚未提取到条款，请先上传招标文件并触发提取。</p>}

      {(clauses.data?.length ?? 0) > 0 && (
        <table className="data">
          <thead>
            <tr>
              <th>类别</th>
              <th>条款内容</th>
              <th>页码</th>
              <th>来源</th>
              <th>置信度</th>
            </tr>
          </thead>
          <tbody>
            {clauses.data?.map((clause) => (
              <tr key={clause.id} className="clickable" onClick={() => setSelected(clause)}>
                <td>{CATEGORY_LABEL[clause.category] ?? clause.category}</td>
                <td>{clause.content}</td>
                <td>P{clause.page_no}</td>
                <td>
                  <span className={`badge ${clause.source === "llm" ? "badge-info" : ""}`}>
                    {clause.source === "llm" ? "智能提取" : "规则提取"}
                  </span>
                </td>
                <td>{(clause.confidence * 100).toFixed(0)}%</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}

      {selected && <ClauseDrawer clause={selected} onClose={() => setSelected(null)} />}
    </div>
  );
}

/** 条款详情抽屉：原文定位 + 高亮跳转。 */
function ClauseDrawer({ clause, onClose }: { clause: ClauseOut; onClose: () => void }) {
  const pages = useQuery({
    queryKey: ["pages", clause.document_id],
    queryFn: () => api.getPages(clause.document_id),
  });
  const targetPage = pages.data?.find((p) => p.page_no === clause.page_no);

  return (
    <Drawer title={`${CATEGORY_LABEL[clause.category]} · P${clause.page_no}`} onClose={onClose}>
      <p>
        <strong>条款内容</strong>
      </p>
      <p>{clause.content}</p>
      <p>
        <strong>原文摘录（证据）</strong>
      </p>
      <div className="evidence">{clause.excerpt}</div>
      <p>
        <strong>原文第 {clause.page_no} 页</strong>
        <span className="muted">（摘录位置已高亮）</span>
      </p>
      {pages.isLoading && <p className="muted">加载中…</p>}
      {targetPage ? (
        <div className="page-card">
          <div className="page-text">{highlight(targetPage.text, clause.excerpt)}</div>
        </div>
      ) : (
        !pages.isLoading && <p className="muted">未找到对应页面文本。</p>
      )}
    </Drawer>
  );
}

function highlight(text: string, keyword: string) {
  if (!keyword || !text.includes(keyword)) return text;
  const parts = text.split(keyword);
  return parts.map((part, i) => (
    <span key={i}>
      {part}
      {i < parts.length - 1 && <mark>{keyword}</mark>}
    </span>
  ));
}
