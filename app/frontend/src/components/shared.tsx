// 共享标签映射与小部件（三态结论/类别/任务状态）。
import type { ReactNode } from "react";

export const RESULT_LABEL: Record<string, string> = {
  satisfied: "满足",
  missing: "缺失",
  at_risk: "存在风险",
};

export const CATEGORY_LABEL: Record<string, string> = {
  qualification: "资格条件",
  scoring: "评分标准",
  disqualification: "废标条款",
  timeline: "时间节点",
};

export const KIND_LABEL: Record<string, string> = {
  tender: "招标文件",
  qualification: "企业资质",
  historical: "历史投标书",
};

export const DOC_STATUS_LABEL: Record<string, string> = {
  uploaded: "已上传",
  queued: "排队中",
  parsing: "识别中",
  parsed: "已完成",
  failed: "失败",
};

export function resultBadgeClass(result: string): string {
  if (result === "satisfied") return "badge badge-ok";
  if (result === "missing") return "badge badge-bad";
  return "badge badge-warn";
}

/** 侧边抽屉：条款原文/证据详情展示。 */
export function Drawer({
  title,
  onClose,
  children,
}: {
  title: string;
  onClose: () => void;
  children: ReactNode;
}) {
  return (
    <div className="drawer-mask" onClick={onClose}>
      <div className="drawer" onClick={(e) => e.stopPropagation()}>
        <div className="drawer-header">
          <h3>{title}</h3>
          <button className="btn btn-ghost" onClick={onClose} aria-label="关闭">
            ✕
          </button>
        </div>
        <div className="drawer-body">{children}</div>
      </div>
    </div>
  );
}

/** 错误提示（ApiError 支持 hint）。 */
export function ErrorMessage({ error }: { error: unknown }) {
  const message = error instanceof Error ? error.message : String(error);
  const hint = (error as { hint?: string })?.hint;
  return (
    <div className="error-box" role="alert">
      {message}
      {hint ? <div className="error-hint">提示：{hint}</div> : null}
    </div>
  );
}
