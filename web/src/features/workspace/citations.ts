import type { Citation } from "./types";

export function conciseCitations(sources: Citation[]): Citation[] {
  const unique = new Map<string, Citation>();
  for (const source of sources) {
    const location = source.page_number
      ? `page-${source.page_number}`
      : `passage-${source.chunk_index}`;
    unique.set(`${source.source_id}:${location}`, source);
  }
  return [...unique.values()];
}
