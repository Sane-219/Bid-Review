// 按页浏览器：OCR 文本、置信度与需人工复核标记（T024，FR-003）。
import { useQuery } from "@tanstack/react-query";

import { Drawer, ErrorMessage } from "../../components/shared";
import { api } from "../../services/api";

export default function PageViewer({
  documentId,
  fileName,
  highlight,
  onClose,
}: {
  documentId: string;
  fileName: string;
  highlight?: string;
  onClose: () => void;
}) {
  const pages = useQuery({
    queryKey: ["pages", documentId],
    queryFn: () => api.getPages(documentId),
  });

  return (
    <Drawer title={`原文浏览 · ${fileName}`} onClose={onClose}>
      {pages.isLoading && <p className="muted">加载中…</p>}
      {pages.isError && <ErrorMessage error={pages.error} />}
      {pages.data?.length === 0 && <p className="muted">该文档尚无识别结果。</p>}
      {pages.data?.map((page) => (
        <div
          key={page.id}
          className={`page-card ${page.needs_review ? "needs-review" : ""}`}
        >
          <div className="page-meta">
            <strong>第 {page.page_no} 页</strong>
            <span>置信度 {(page.confidence * 100).toFixed(0)}%</span>
            {page.needs_review && <span className="badge badge-warn">需人工复核</span>}
          </div>
          <div className="page-text">{renderHighlighted(page.text, highlight)}</div>
        </div>
      ))}
    </Drawer>
  );
}

/** 关键词高亮渲染（条款跳转定位）。 */
function renderHighlighted(text: string, keyword?: string) {
  if (!keyword || !text.includes(keyword)) {
    return text;
  }
  const parts = text.split(keyword);
  return parts.map((part, i) => (
    <span key={i}>
      {part}
      {i < parts.length - 1 && <mark>{keyword}</mark>}
    </span>
  ));
}
