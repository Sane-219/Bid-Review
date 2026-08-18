// 投标流程视图：React Flow 自定义截止节点、条款抽屉联动、离线缓存（T046，FR-010）。
import { useQuery } from "@tanstack/react-query";
import { useCallback, useMemo, useState, type MouseEvent as ReactMouseEvent } from "react";
import ReactFlow, {
  Background,
  type Edge,
  type Node,
  type NodeProps,
} from "reactflow";
import "reactflow/dist/style.css";

import { CATEGORY_LABEL, Drawer, ErrorMessage } from "../../components/shared";
import { cacheFlow, getCachedFlow } from "../../db/sync";
import { api } from "../../services/api";
import { useAppStore, useProjectId } from "../../store/useAppStore";
import type { FlowGraph, FlowNode } from "../../types/api";

/** 自定义节点：截止节点红色边框，预警节点红色光晕。 */
function TimelineNode({ data }: NodeProps<{ node: FlowNode }>) {
  const { node } = data;
  const cls = [
    "flow-node",
    node.is_deadline ? "deadline" : "",
    node.alert ? "alert" : "",
  ]
    .filter(Boolean)
    .join(" ");
  return (
    <div className={cls}>
      <div>
        {node.is_deadline ? "⏰ " : ""}
        {node.label}
      </div>
      {node.date && <div className="flow-date">{node.date.slice(0, 10)}</div>}
      {node.alert && <div className="flow-alert">{node.alert_message}</div>}
    </div>
  );
}

const nodeTypes = { timeline: TimelineNode };

export default function FlowView() {
  const projectId = useProjectId();
  const online = useAppStore((s) => s.online);
  const [clauseId, setClauseId] = useState<string | null>(null);

  const flow = useQuery({
    queryKey: ["flow", projectId],
    queryFn: async () => {
      if (!online) {
        return (await getCachedFlow(projectId)) as FlowGraph | null;
      }
      try {
        const graph = await api.getFlow(projectId);
        await cacheFlow(projectId, graph); // 成功后写入离线缓存
        return graph;
      } catch (err) {
        const cached = await getCachedFlow(projectId);
        if (cached) return cached; // 网络异常回退缓存
        throw err;
      }
    },
  });

  const { nodes, edges } = useMemo(() => {
    const graph = flow.data;
    if (!graph) return { nodes: [] as Node[], edges: [] as Edge[] };
    const nodes: Node[] = graph.nodes.map((n, i) => ({
      id: n.id,
      type: "timeline",
      position: { x: (i % 4) * 240, y: Math.floor(i / 4) * 140 },
      data: { node: n },
    }));
    const edges: Edge[] = graph.edges.map((e) => ({
      id: e.id,
      source: e.source,
      target: e.target,
      animated: false,
      style: { stroke: "#8b949e" },
    }));
    return { nodes, edges };
  }, [flow.data]);

  const onNodeClick = useCallback(
    (_event: ReactMouseEvent, node: Node) => {
      const flowNode = (node.data as { node: FlowNode }).node;
      if (flowNode.clause_id) {
        setClauseId(flowNode.clause_id);
      }
    },
    [],
  );

  return (
    <div>
      <div className="card">
        <div className="form-row">
          <h3 className="card-title" style={{ margin: 0 }}>
            投标流程时间线
          </h3>
          {flow.data && (
            <span className="muted">截止预警阈值：{flow.data.alert_days} 天</span>
          )}
          {!online && <span className="badge badge-warn">离线缓存</span>}
        </div>
        {flow.isError && <ErrorMessage error={flow.error} />}
        {!flow.isLoading && flow.data?.nodes.length === 0 && (
          <p className="muted">暂无时间节点：请先提取招标文件中的时间类条款。</p>
        )}
      </div>

      {(flow.data?.nodes.length ?? 0) > 0 && (
        <div className="flow-wrap">
          <ReactFlow
            nodes={nodes}
            edges={edges}
            nodeTypes={nodeTypes}
            onNodeClick={onNodeClick}
            fitView
            proOptions={{ hideAttribution: true }}
          >
            <Background />
          </ReactFlow>
        </div>
      )}

      {clauseId && <FlowClauseDrawer clauseId={clauseId} onClose={() => setClauseId(null)} />}
    </div>
  );
}

/** 节点关联条款抽屉（联动查看原文条款）。 */
function FlowClauseDrawer({ clauseId, onClose }: { clauseId: string; onClose: () => void }) {
  const clause = useQuery({
    queryKey: ["clause", clauseId],
    queryFn: () => api.getClause(clauseId),
    retry: false,
  });

  return (
    <Drawer title="关联条款" onClose={onClose}>
      {clause.isLoading && <p className="muted">加载中…</p>}
      {clause.isError && <ErrorMessage error={clause.error} />}
      {clause.data && (
        <>
          <p>
            <span className="badge badge-info">
              {CATEGORY_LABEL[clause.data.category] ?? clause.data.category}
            </span>{" "}
            <span className="muted">P{clause.data.page_no}</span>
          </p>
          <p>{clause.data.content}</p>
          <div className="evidence">{clause.data.excerpt}</div>
        </>
      )}
    </Drawer>
  );
}
