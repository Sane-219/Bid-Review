// 报告导出面板：三格式导出、状态轮询、下载（T052，FR-011/FR-012）。
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ErrorMessage } from "../../components/shared";
import { api } from "../../services/api";
import { useAppStore, useProjectId } from "../../store/useAppStore";
import type { ReportFormat } from "../../types/api";

const FORMATS: { key: ReportFormat; label: string }[] = [
  { key: "docx", label: "Word (.docx)" },
  { key: "pdf", label: "PDF (.pdf)" },
  { key: "xlsx", label: "Excel (.xlsx)" },
];

const STATUS_LABEL: Record<string, string> = {
  queued: "排队中",
  running: "渲染中",
  ready: "已完成",
  failed: "失败",
};

export default function ReportsPanel() {
  const projectId = useProjectId();
  const online = useAppStore((s) => s.online);
  const queryClient = useQueryClient();

  // 报告列表轮询：存在未就绪报告时每 2s 刷新。
  const reports = useQuery({
    queryKey: ["reports", projectId],
    queryFn: () => api.listReports(projectId),
    refetchInterval: (query) => {
      const active = query.state.data?.some((r) => r.status === "queued" || r.status === "running");
      return active ? 2000 : false;
    },
  });

  const create = useMutation({
    mutationFn: (format: ReportFormat) => api.createReport(projectId, format),
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: ["reports", projectId] }),
  });

  return (
    <div>
      <div className="card">
        <h3 className="card-title">导出审查报告</h3>
        <div className="form-row">
          {FORMATS.map((f) => (
            <button
              key={f.key}
              className="btn btn-primary"
              disabled={create.isPending || !online}
              onClick={() => create.mutate(f.key)}
            >
              导出 {f.label}
            </button>
          ))}
        </div>
        {create.isError && <ErrorMessage error={create.error} />}
        <p className="muted">
          报告从同一 ReportIR 渲染，Word/PDF 内容同源；下载响应携带 X-Content-Hash 校验头。
        </p>
      </div>

      <div className="card">
        <h3 className="card-title">历史报告</h3>
        {reports.isError && <ErrorMessage error={reports.error} />}
        {reports.data?.length === 0 && <p className="muted">尚未导出报告。</p>}
        {(reports.data?.length ?? 0) > 0 && (
          <table className="data">
            <thead>
              <tr>
                <th>格式</th>
                <th>状态</th>
                <th>内容校验</th>
                <th>操作</th>
              </tr>
            </thead>
            <tbody>
              {reports.data?.map((r) => (
                <tr key={r.id}>
                  <td>{r.format.toUpperCase()}</td>
                  <td>
                    <span
                      className={`badge ${
                        r.status === "ready"
                          ? "badge-ok"
                          : r.status === "failed"
                            ? "badge-bad"
                            : "badge-info"
                      }`}
                    >
                      {STATUS_LABEL[r.status] ?? r.status}
                    </span>
                    {r.error_message && <div className="muted">{r.error_message}</div>}
                  </td>
                  <td className="muted" title={r.content_hash ?? undefined}>
                    {r.content_hash ? r.content_hash.slice(0, 12) + "…" : "—"}
                  </td>
                  <td>
                    {r.status === "ready" ? (
                      <a
                        className="btn"
                        href={api.reportDownloadUrl(r.id)}
                        download
                        style={{ textDecoration: "none" }}
                      >
                        下载
                      </a>
                    ) : (
                      <span className="muted">等待完成…</span>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </div>
  );
}
