// Dexie 本地库：清单与流程图的离线缓存（T015，PWA 离线原则）。
import Dexie, { type Table } from "dexie";

import type { ChecklistBundle, FlowGraph } from "../types/api";

export interface CachedChecklist {
  project_id: string;
  version: number;
  bundle: ChecklistBundle;
  synced_at: string;
}

export interface CachedFlow {
  project_id: string;
  graph: FlowGraph;
  cached_at: string;
}

export class BidReviewDB extends Dexie {
  checklists!: Table<CachedChecklist, string>;
  flows!: Table<CachedFlow, string>;

  constructor() {
    super("bid-review");
    this.version(1).stores({
      checklists: "project_id",
      flows: "project_id",
    });
  }
}

export const db = new BidReviewDB();
