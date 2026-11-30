const WORKSPACE_TOKEN_KEY = "knowledge-hub-workspace-token";

/** Reuse the same anonymous workspace token after reloads and React dev remounts. */
export function getWorkspaceToken(): string {
  return window.sessionStorage.getItem(WORKSPACE_TOKEN_KEY) ?? "";
}

export function createWorkspaceToken(): string {
  const bytes = new Uint8Array(32);
  window.crypto.getRandomValues(bytes);
  return window
    .btoa(String.fromCharCode(...bytes))
    .replace(/\+/g, "-")
    .replace(/\//g, "_")
    .replace(/=+$/, "");
}

export function saveWorkspaceToken(token: string): void {
  window.sessionStorage.setItem(WORKSPACE_TOKEN_KEY, token);
}

export function clearWorkspaceToken(): void {
  window.sessionStorage.removeItem(WORKSPACE_TOKEN_KEY);
}
