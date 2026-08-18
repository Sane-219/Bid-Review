// 应用根组件：项目列表 ↔ 项目工作区切换 + 全局网络/降级状态监听。
import { useQuery } from "@tanstack/react-query";
import { useEffect } from "react";

import ProjectWorkspace from "./features/project/ProjectWorkspace";
import ProjectsPage from "./features/projects/ProjectsPage";
import { api } from "./services/api";
import { useAppStore } from "./store/useAppStore";

export default function App() {
  const { projectId, online, gatewayAvailable, setOnline, setGatewayAvailable } = useAppStore();

  // 全局网络状态跟踪（离线缓存切换）。
  useEffect(() => {
    const update = () => setOnline(navigator.onLine);
    window.addEventListener("online", update);
    window.addEventListener("offline", update);
    return () => {
      window.removeEventListener("online", update);
      window.removeEventListener("offline", update);
    };
  }, [setOnline]);

  // LLM 网关降级状态（在线时周期轮询）。
  useQuery({
    queryKey: ["degradation"],
    queryFn: async () => {
      const status = await api.degradation();
      setGatewayAvailable(status.gateway_available);
      return status;
    },
    refetchInterval: 30_000,
    enabled: online,
  });

  return (
    <div className="app">
      <header className="app-header">
        <div className="app-title" onClick={() => useAppStore.getState().exitProject()}>
          招投标文件智能审查平台
        </div>
        <div className="app-status">
          {gatewayAvailable === false && (
            <span className="badge badge-warn" title="LLM 网关熔断，已降级为规则匹配">
              智能服务降级
            </span>
          )}
          {!online && <span className="badge badge-warn">离线模式</span>}
        </div>
      </header>
      <main className="app-main">
        {projectId ? <ProjectWorkspace /> : <ProjectsPage />}
      </main>
    </div>
  );
}
