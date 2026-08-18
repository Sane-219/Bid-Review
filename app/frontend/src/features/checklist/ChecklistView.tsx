// 审查清单视图：三态结论、证据抽屉、人工判定、降级横幅、离线同步（T041，FR-007~FR-009/FR-013~FR-014/FR-016）。
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useState } from "react";

import { Drawer, ErrorMessage, RESULT_LABEL, resultBadgeClass } from "../../components/shared";
import { api } from "../../services/api";
import { useAppStore, useProjectId } from "../../store/useAppStore";
import { registerOnlineSync, syncChecklist, trackProject } from "../../db/sync";
import type { ChecklistBundle, ConclusionOut, MatchResult } from "../../types/api";
import ReferencesPanel from "./ReferencesPanel";

const OVERRIDE_OPTIONS: MatchResult[] = ["satisfied", "missing", "at_risk"];

export default function ChecklistView() {
  const projectId = useProjectId();
  const queryClient = useQueryClient();
  const online = useAppStore((s) => s.online);
  const [selected, setSelected] = useState<ConclusionOut | null>(null);

  // 清单查询：走 Dexie 增量同步通道（在线拉取 + 离线缓存回退）。
  const checklist = useQuery({
    queryKey: ["checklist", projectId],
    queryFn: () => syncChecklist(projectId),
    refetchInterval: online ? 10_000 : false,
  });

  // 离线同步跟踪：恢复联网后自动重同步。
  useEffect(() => {
    trackProject(projectId);
    const unregister = registerOnlineSync((id) => {
      if (id === projectId) {
        void queryClient.invalidateQueries({ queryKey: ["checklist", projectId] });
      }
    });
    return unregister;
  }, [projectId, queryClient]);

  const override = useMutation({
    mutationFn: (args: { id: string; result: MatchResult }) =>
      api.overrideConclusion(args.id, args.result),
    onSuccess: async () => {
      // 人工判定不 bump 清单版本：强制全量同步，避免增量缓存遮住变更
      await syncChecklist(projectId, true);
      void queryClient.invalidateQueries({ queryKey: ["checklist", projectId] });
      setSelected(null);
    },
  });

  const match = useMutation({
    mutationFn: () => api.triggerMatch(projectId),
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: ["tasks", projectId] }),
  });

  const bundle = checklist.data as ChecklistBundle | null | undefined;

  return (
    <div>
      <div className="card">
        <div className="form-row">
          <h3 className="card-title" style={{ margin: 0 }}>
            资质匹配清单
          </h3>
          <button
            className="btn btn-primary"
            disabled={match.isPending || !online}
            onClick={() => match.mutate()}
          >
            {match.isPending ? "已触发…" : "执行匹配"}
          </button>
          {bundle && (
            <span className="muted">
              清单版本 v{bundle.checklist.version} · 生成于{" "}
              {bundle.checklist.generated_at.slice(0, 16).replace("T", " ")}
            </span>
          )}
        </div>
        {match.isError && <ErrorMessage error={match.error} />}
      </div>

      {/* 降级横幅（FR-014） */}
      {bundle?.checklist.degraded && (
        <div className="degraded-banner" role="alert">
          <strong>降级模式：</strong>
          {bundle.checklist.degraded_note ?? "智能复核不可用，以下结论由规则引擎生成，建议人工确认。"}
        </div>
      )}

      {checklist.isLoading && <p className="muted">加载中…</p>}
      {checklist.isError && <ErrorMessage error={checklist.error} />}
      {!checklist.isLoading && !bundle && (
        <p className="muted">尚无审查清单：请先完成条款提取与资质上传，再执行匹配。</p>
      )}

      {bundle && bundle.conclusions.length === 0 && (
        <p className="muted">清单为空（未提取到可匹配的条款）。</p>
      )}

      {bundle && bundle.conclusions.length > 0 && (
        <table className="data">
          <thead>
            <tr>
              <th>要求</th>
              <th>结论</th>
              <th>理由</th>
              <th>人工复核</th>
              <th>详情</th>
            </tr>
          </thead>
          <tbody>
            {bundle.conclusions.map((c) => {
              const effective = c.human_override ?? c.result;
              return (
                <tr key={c.id} className="clickable" onClick={() => setSelected(c)}>
                  <td>{c.requirement_excerpt}</td>
                  <td>
                    <span className={resultBadgeClass(effective)}>
                      {RESULT_LABEL[effective] ?? effective}
                    </span>
                    {c.human_override && (
                      <div className="muted">（人工判定）</div>
                    )}
                  </td>
                  <td>{c.reason}</td>
                  <td>
                    {c.needs_human_review ? (
                      <span className="badge badge-warn">待人工复核</span>
                    ) : (
                      "—"
                    )}
                  </td>
                  <td>
                    <button className="btn" onClick={() => setSelected(c)}>
                      证据
                    </button>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      )}

      {selected && (
        <Drawer
          title={`结论详情 · ${RESULT_LABEL[selected.human_override ?? selected.result]}`}
          onClose={() => setSelected(null)}
        >
          <p>
            <strong>招标要求（证据）</strong>
          </p>
          <div className="evidence">{selected.requirement_excerpt}</div>
          <p>
            <strong>资质证据</strong>
          </p>
          <div className="evidence">{selected.evidence_excerpt ?? "（未匹配到资质证据）"}</div>
          <p>
            <strong>判定理由</strong>
          </p>
          <p>{selected.reason}</p>

          <p>
            <strong>人工判定</strong>
          </p>
          <div className="form-row">
            {OVERRIDE_OPTIONS.map((r) => (
              <button
                key={r}
                className={`btn ${(selected.human_override ?? selected.result) === r ? "btn-primary" : ""}`}
                disabled={override.isPending || !online}
                onClick={() => override.mutate({ id: selected.id, result: r })}
              >
                {RESULT_LABEL[r]}
              </button>
            ))}
          </div>
          {override.isError && <ErrorMessage error={override.error} />}

          {/* 缺失/风险项：历史投标书参考引用（US6） */}
          {(selected.human_override ?? selected.result) !== "satisfied" && (
            <ReferencesPanel conclusionId={selected.id} />
          )}
        </Drawer>
      )}
    </div>
  );
}
