// 历史投标书参考引用面板：结论抽屉内按相似度降序展示（T057，FR-015）。
import { useQuery } from "@tanstack/react-query";

import { ErrorMessage } from "../../components/shared";
import { api } from "../../services/api";

export default function ReferencesPanel({ conclusionId }: { conclusionId: string }) {
  const refs = useQuery({
    queryKey: ["references", conclusionId],
    queryFn: () => api.getReferences(conclusionId, 5),
    retry: false,
  });

  return (
    <div style={{ marginTop: 16 }}>
      <p>
        <strong>历史投标书参考</strong>
      </p>
      {refs.isLoading && <p className="muted">检索历史片段中…</p>}
      {refs.isError && (
        <>
          <p className="muted">历史引用暂不可用：</p>
          <ErrorMessage error={refs.error} />
        </>
      )}
      {refs.data && (
        <>
          <div className="degraded-banner">{refs.data.suggestion}</div>
          {refs.data.references.length === 0 && (
            <p className="muted">未检索到相关历史片段（请先上传历史投标书并完成入库）。</p>
          )}
          {refs.data.references.map((ref) => (
            <div key={ref.chunk_id} className="evidence">
              <div className="page-meta">
                <span className="badge badge-info">相似度 {ref.score.toFixed(2)}</span>
              </div>
              {ref.text}
            </div>
          ))}
        </>
      )}
    </div>
  );
}
