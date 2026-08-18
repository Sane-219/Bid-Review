// 全局应用状态（Zustand 5）：当前项目、工作区页签、网络状态。
import { create } from "zustand";

export type WorkspaceView = "documents" | "clauses" | "checklist" | "flow" | "reports";

interface AppState {
  projectId: string | null;
  projectName: string;
  view: WorkspaceView;
  online: boolean;
  gatewayAvailable: boolean | null;
  enterProject: (id: string, name: string) => void;
  exitProject: () => void;
  setView: (view: WorkspaceView) => void;
  setOnline: (online: boolean) => void;
  setGatewayAvailable: (available: boolean) => void;
}

export const useAppStore = create<AppState>((set) => ({
  projectId: null,
  projectName: "",
  view: "documents",
  online: navigator.onLine,
  gatewayAvailable: null,
  enterProject: (id, name) => set({ projectId: id, projectName: name, view: "documents" }),
  exitProject: () => set({ projectId: null, projectName: "", view: "documents" }),
  setView: (view) => set({ view }),
  setOnline: (online) => set({ online }),
  setGatewayAvailable: (gatewayAvailable) => set({ gatewayAvailable }),
}));

/** 工作区组件专用：仅在项目已选中时渲染，否则抛错（由上层路由保证）。 */
export function useProjectId(): string {
  const projectId = useAppStore((s) => s.projectId);
  if (projectId === null) {
    throw new Error("useProjectId 必须在进入项目后使用");
  }
  return projectId;
}
