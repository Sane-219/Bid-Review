// 文档管理视图：任务进度轮询 + 文档状态列表 + 重试 + 按页浏览入口（T023，FR-005）。
import { useMutation, useQueries, useQuery, useQueryClient } from "@tanstack/react-query";
import { useMemo, useState } from "react";

import { DOC_STATUS_LABEL, ErrorMessage, KIND_LABEL } from "../../components/shared";
import { api } from "../../services/api";
import { useProjectId } from "../../store/useAppStore";
import PageViewer from "./PageViewer";
import UploadPanel from "./UploadPanel";

export default function DocumentsView() {
  const projectId = useProjectId();
  const queryClient = useQueryClient();
  const [viewer, setViewer] = useState<{ documentId: string; fileName: string } | null>(null);

  // 任务进度轮询：存在未完成任务时每 2s 刷新。
  const tasks = useQuery({
    queryKey: ["tasks", projectId],
    queryFn: () => api.getTasks(projectId),
    refetchInterval: (query) => {
      const data = query.state.data;
      const active = data?.some((t) => t.status === "queued" || t.status === "running");
      return active ? 2000 : 5000;
    },
  });

  // 由任务派生文档 ID（去重）并逐个拉取详情。
  const documentIds = useMemo(
    () => [...new Set((tasks.data ?? []).map((t) => t.document_id).filter((d): d is string => !!d))],
    [tasks.data],
  );
  const docQueries = useQueries({
    queries: documentIds.map((id) => ({
      queryKey: ["document", id],
      queryFn: () => api.getDocument(id),
      refetchInterval: 3000,
    })),
  });
  const documents = docQueries.map((q) => q.data).filter((d) => d !== undefined);

  const retry = useMutation({
    mutationFn: (documentId: string) => api.retryDocument(documentId),
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: ["tasks", projectId] }),
  });

  return (
    <div>
      <UploadPanel projectId={projectId} />

      <div className="card">
        <h3 className="card-title">处理任务</h3>
        {tasks.isError && <ErrorMessage error={tasks.error} />}
        {tasks.data?.length === 0 && <p className="muted">暂无处理任务。</p>}
        {(tasks.data?.length ?? 0) > 0 && (
          <table className="data">
            <thead>
              <tr>
                <th>类型</th>
                <th>状态</th>
                <th>进度</th>
                <th>错误</th>
              </tr>
            </thead>
            <tbody>
              {tasks.data?.map((t) => (
                <tr key={t.id}>
                  <td>{t.type}</td>
                  <td>
                    <span className={`badge ${t.status === "failed" ? "badge-bad" : t.status === "succeeded" ? "badge-ok" : "badge-info"}`}>
                      {t.status}
                    </span>
                  </td>
                  <td>
                    <div className="progress">
                      <div style={{ width: `${Math.round(t.progress * 100)}%` }} />
                    </div>
                  </td>
                  <td className="muted">{t.last_error ?? "—"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>

      <div className="card">
        <h3 className="card-title">已上传文档</h3>
        {documents.length === 0 && <p className="muted">尚未上传文档。</p>}
        {documents.length > 0 && (
          <table className="data">
            <thead>
              <tr>
                <th>文件名</th>
                <th>类型</th>
                <th>状态</th>
                <th>待复核页</th>
                <th>操作</th>
              </tr>
            </thead>
            <tbody>
              {documents.map((doc) => (
                <tr key={doc.id}>
                  <td>{doc.file_name}</td>
                  <td>{KIND_LABEL[doc.kind] ?? doc.kind}</td>
                  <td>
                    <span className={`badge ${doc.status === "failed" ? "badge-bad" : doc.status === "parsed" ? "badge-ok" : "badge-info"}`}>
                      {DOC_STATUS_LABEL[doc.status] ?? doc.status}
                    </span>
                    {doc.error_message && <div className="muted">{doc.error_message}</div>}
                  </td>
                  <td>{doc.needs_review_pages > 0 ? `${doc.needs_review_pages} 页` : "—"}</td>
                  <td>
                    <div className="form-row" style={{ margin: 0 }}>
                      <button
                        className="btn"
                        disabled={doc.status !== "parsed"}
                        onClick={() => setViewer({ documentId: doc.id, fileName: doc.file_name })}
                      >
                        浏览
                      </button>
                      {(doc.status === "failed" || doc.status === "parsed") && (
                        <button
                          className="btn"
                          disabled={retry.isPending}
                          onClick={() => retry.mutate(doc.id)}
                        >
                          重新识别
                        </button>
                      )}
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
        {retry.isError && <ErrorMessage error={retry.error} />}
      </div>

      {viewer && (
        <PageViewer
          documentId={viewer.documentId}
          fileName={viewer.fileName}
          onClose={() => setViewer(null)}
        />
      )}
    </div>
  );
}
