// 项目创建/列表页（T017，FR-001）。
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";

import { ErrorMessage } from "../../components/shared";
import { api } from "../../services/api";
import { useAppStore } from "../../store/useAppStore";

export default function ProjectsPage() {
  const queryClient = useQueryClient();
  const enterProject = useAppStore((s) => s.enterProject);
  const online = useAppStore((s) => s.online);
  const [name, setName] = useState("");

  const projects = useQuery({
    queryKey: ["projects"],
    queryFn: api.listProjects,
    enabled: online,
  });

  const create = useMutation({
    mutationFn: (projectName: string) => api.createProject(projectName),
    onSuccess: () => {
      setName("");
      void queryClient.invalidateQueries({ queryKey: ["projects"] });
    },
  });

  const remove = useMutation({
    mutationFn: (id: string) => api.deleteProject(id),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["projects"] });
    },
  });

  return (
    <div>
      <h2>审查项目</h2>
      <div className="card">
        <div className="form-row">
          <input
            className="input"
            placeholder="输入审查项目名称"
            value={name}
            onChange={(e) => setName(e.target.value)}
            maxLength={200}
          />
          <button
            className="btn btn-primary"
            disabled={!name.trim() || create.isPending}
            onClick={() => create.mutate(name.trim())}
          >
            新建审查项目
          </button>
        </div>
        {create.isError && <ErrorMessage error={create.error} />}
      </div>

      {projects.isLoading && <p className="muted">加载中…</p>}
      {projects.isError && <ErrorMessage error={projects.error} />}
      {projects.data && projects.data.length === 0 && (
        <p className="muted">暂无项目，请先创建。</p>
      )}

      <table className="data">
        <thead>
          <tr>
            <th>项目名称</th>
            <th>状态</th>
            <th>投标截止</th>
            <th>创建时间</th>
            <th />
          </tr>
        </thead>
        <tbody>
          {projects.data?.map((p) => (
            <tr key={p.id} className="clickable" onClick={() => enterProject(p.id, p.name)}>
              <td>{p.name}</td>
              <td>
                <span className="badge badge-info">{p.status}</span>
              </td>
              <td>{p.bid_deadline ? p.bid_deadline.slice(0, 10) : "—"}</td>
              <td>{p.created_at.slice(0, 10)}</td>
              <td>
                <button className="btn" onClick={() => enterProject(p.id, p.name)}>
                  进入
                </button>{" "}
                <button
                  className="btn btn-danger"
                  disabled={remove.isPending}
                  onClick={(e) => {
                    e.stopPropagation();
                    if (
                      window.confirm(
                        `确定删除项目「${p.name}」？其下文档、条款、清单与报告将一并删除，不可恢复。`,
                      )
                    ) {
                      remove.mutate(p.id);
                    }
                  }}
                >
                  删除
                </button>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      {remove.isError && <ErrorMessage error={remove.error} />}
    </div>
  );
}
