export type KnowledgeDocument = {
  source_id: string;
  filename: string;
  chunks: number;
};

export type Citation = {
  label?: string;
  source: string;
  source_id: string;
  chunk_id: string;
  chunk_index: number;
  page_number?: number | null;
  quote?: string;
  text?: string;
};

export type ChatTurn = {
  id: string;
  question: string;
  answer: string;
  sources: Citation[];
};

export type UploadLimits = {
  documents: number;
  fileBytes: number;
  workspaceBytes: number;
  pages: number;
  idleSeconds: number;
};

export type ApiStatus = "connecting" | "ready" | "offline" | "error";
