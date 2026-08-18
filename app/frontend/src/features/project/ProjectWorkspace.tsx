// 项目工作区：页签切换 文档/条款/清单/流程/报告。
import ChecklistView from "../checklist/ChecklistView";
import ClausesView from "../clauses/ClausesView";
import DocumentsView from "../documents/DocumentsView";
import FlowView from "../flow/FlowView";
import ReportsPanel from "../reports/ReportsPanel";
import { useAppStore, type WorkspaceView } from "../../store/useAppStore";

const TABS: { key: WorkspaceView; label: string }[] = [
  { key: "documents", label: "文档管理" },
  { key: "clauses", label: "关键条款" },
  { key: "checklist", label: "审查清单" },
  { key: "flow", label: "投标流程" },
  { key: "reports", label: "报告导出" },
];

export default function ProjectWorkspace() {
  const { projectName, view, setView, exitProject } = useAppStore();

  return (
    <div>
      <div className="form-row">
        <h2 style={{ margin: 0 }}>{projectName}</h2>
        <button className="btn" onClick={exitProject}>
          返回项目列表
        </button>
      </div>
      <nav className="tabs">
        {TABS.map((tab) => (
          <button
            key={tab.key}
            className={`tab ${view === tab.key ? "active" : ""}`}
            onClick={() => setView(tab.key)}
          >
            {tab.label}
          </button>
        ))}
      </nav>
      {view === "documents" && <DocumentsView />}
      {view === "clauses" && <ClausesView />}
      {view === "checklist" && <ChecklistView />}
      {view === "flow" && <FlowView />}
      {view === "reports" && <ReportsPanel />}
    </div>
  );
}
