// Dexie 清单离线缓存与增量同步（T040）：online 事件触发，since_version 增量语义。
import { db } from "./index";
import { api } from "../services/api";
import type { ChecklistBundle, FlowGraph } from "../types/api";

/**
 * 同步清单：在线时按 since_version 增量拉取；离线或无新版本时回退本地缓存。
 * force=true 跳过版本号短路（人工判定不 bump 版本，需全量拉取）。
 * 返回当前可用的 bundle（网络最新或缓存），无任何数据时返回 null。
 */
export async function syncChecklist(
  projectId: string,
  force = false,
): Promise<ChecklistBundle | null> {
  const cached = await db.checklists.get(projectId);
  if (!navigator.onLine) {
    return cached?.bundle ?? null;
  }
  try {
    const bundle = await api.getChecklist(
      projectId,
      force ? 0 : cached?.version ?? 0,
    );
    if (bundle) {
      await db.checklists.put({
        project_id: projectId,
        version: bundle.checklist.version,
        bundle,
        synced_at: new Date().toISOString(),
      });
      return bundle;
    }
    return cached?.bundle ?? null; // 无新版本 → 用缓存
  } catch {
    return cached?.bundle ?? null; // 网络异常 → 降级到缓存
  }
}

/** 缓存流程图（离线可用，US4）。 */
export async function cacheFlow(projectId: string, graph: FlowGraph): Promise<void> {
  await db.flows.put({ project_id: projectId, graph, cached_at: new Date().toISOString() });
}

export async function getCachedFlow(projectId: string): Promise<FlowGraph | null> {
  return (await db.flows.get(projectId))?.graph ?? null;
}

type SyncListener = (projectId: string) => void;
const listeners = new Set<SyncListener>();
const trackedProjects = new Set<string>();

export function trackProject(projectId: string): void {
  trackedProjects.add(projectId);
}

/** 注册全局 online 监听：恢复联网后自动重同步所有已跟踪项目（返回注销函数）。 */
export function registerOnlineSync(listener: SyncListener): () => void {
  listeners.add(listener);
  if (listeners.size === 1) {
    window.addEventListener("online", handleOnline);
  }
  return () => {
    listeners.delete(listener);
    if (listeners.size === 0) {
      window.removeEventListener("online", handleOnline);
    }
  };
}

function handleOnline(): void {
  for (const projectId of trackedProjects) {
    for (const listener of listeners) {
      listener(projectId);
    }
  }
}
