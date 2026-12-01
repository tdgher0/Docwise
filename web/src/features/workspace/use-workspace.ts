import { useEffect, useState } from "react";
import { API_BASE_URL, API_CONFIGURED, apiUrl } from "./api-client";
import {
  clearWorkspaceToken,
  createWorkspaceToken,
  getWorkspaceToken,
  saveWorkspaceToken,
} from "./workspace-session";
import { useConversation } from "./use-conversation";
import { useDocumentLibrary } from "./use-document-library";
import { useWorkspaceShare } from "./use-workspace-share";
import type { ApiStatus, KnowledgeDocument, UploadLimits } from "./types";

const DEFAULT_UPLOAD_LIMITS: UploadLimits = {
  documents: 3,
  fileBytes: 5 * 1024 * 1024,
  workspaceBytes: 15 * 1024 * 1024,
  pages: 40,
  idleSeconds: 600,
};

const DEMO_API_MESSAGE =
  "This GitHub Pages demo hosts the project website only. Document upload and question answering need the separate Docwise API service, which is not hosted in this free setup.";

async function createTemporaryWorkspace(signal: AbortSignal): Promise<string> {
  const token = createWorkspaceToken();
  saveWorkspaceToken(token);
  const response = await fetch(apiUrl("/workspaces"), {
    method: "POST",
    signal,
    headers: { "X-Workspace-Token": token },
  });
  const payload = await response.json();
  if (!response.ok)
    throw new Error(
      payload.detail ?? "Could not create a temporary workspace.",
    );
  const workspaceToken = payload.workspace_token ?? token;
  saveWorkspaceToken(workspaceToken);
  return workspaceToken;
}

export function useWorkspace() {
  const [apiStatus, setApiStatus] = useState<ApiStatus>(
    API_CONFIGURED ? "connecting" : "offline",
  );
  const [connectionAttempt, setConnectionAttempt] = useState(0);
  const [readOnlyDemo, setReadOnlyDemo] = useState(false);
  const [temporaryWorkspacesEnabled, setTemporaryWorkspacesEnabled] =
    useState(false);
  const [workspaceToken, setWorkspaceToken] = useState("");
  const [uploadLimits, setUploadLimits] = useState(DEFAULT_UPLOAD_LIMITS);
  const [message, setMessage] = useState(
    API_CONFIGURED ? "" : DEMO_API_MESSAGE,
  );
  const conversation = useConversation(workspaceToken, setMessage);
  const workspaceReady = apiStatus === "ready";
  const library = useDocumentLibrary({
    workspaceToken,
    workspaceReady,
    temporaryWorkspacesEnabled,
    readOnlyDemo,
    documentLimit: uploadLimits.documents,
    setMessage,
    onDocumentRemoved: conversation.removeDocumentSources,
  });
  const setWorkspaceDocuments = library.setDocuments;
  const share = useWorkspaceShare(setMessage);
  const busy = conversation.asking || library.uploading;

  useEffect(() => {
    if (!API_CONFIGURED) return;

    const controller = new AbortController();
    let didTimeOut = false;
    const timeout = window.setTimeout(() => {
      didTimeOut = true;
      controller.abort();
    }, 10000);

    async function connectWorkspace() {
      try {
        const configResponse = await fetch(apiUrl("/config"), {
          signal: controller.signal,
        });
        if (!configResponse.ok)
          throw new Error(
            `API /config returned HTTP ${configResponse.status}.`,
          );
        const config = await configResponse.json();
        setReadOnlyDemo(Boolean(config.read_only_demo));
        setTemporaryWorkspacesEnabled(
          Boolean(config.temporary_workspaces_enabled),
        );
        setUploadLimits({
          documents: Number(
            config.max_documents_per_workspace ??
              DEFAULT_UPLOAD_LIMITS.documents,
          ),
          fileBytes: Number(
            config.max_upload_bytes ?? DEFAULT_UPLOAD_LIMITS.fileBytes,
          ),
          workspaceBytes: Number(
            config.max_workspace_storage_bytes ??
              DEFAULT_UPLOAD_LIMITS.workspaceBytes,
          ),
          pages: Number(
            config.max_document_pages ?? DEFAULT_UPLOAD_LIMITS.pages,
          ),
          idleSeconds: Number(
            config.workspace_idle_seconds ?? DEFAULT_UPLOAD_LIMITS.idleSeconds,
          ),
        });
        await loadWorkspaceDocuments(config, controller.signal);
        setApiStatus("ready");
      } catch (error) {
        if (controller.signal.aborted && !didTimeOut) return;
        const reason =
          error instanceof Error ? error.message : "Unknown connection error.";
        const networkFailure = error instanceof TypeError;
        setApiStatus(didTimeOut || networkFailure ? "offline" : "error");
        setMessage(
          didTimeOut
            ? `The API did not respond at ${API_BASE_URL} within 10 seconds. Check the API terminal.`
            : networkFailure
              ? `The browser could not reach ${API_BASE_URL}. Check that the API is running and that this page uses localhost.`
              : `The API responded, but workspace setup failed: ${reason}`,
        );
      } finally {
        window.clearTimeout(timeout);
      }
    }

    async function loadWorkspaceDocuments(
      config: Record<string, unknown>,
      signal: AbortSignal,
    ) {
      let token = "";
      let documents: KnowledgeDocument[] | null = null;
      if (config.temporary_workspaces_enabled) {
        token = getWorkspaceToken();
        if (token) {
          const existing = await fetch(apiUrl("/documents"), {
            signal,
            headers: { "X-Workspace-Token": token },
          });
          if (existing.ok) documents = await existing.json();
          else if (existing.status === 401) {
            clearWorkspaceToken();
            token = "";
          } else
            throw new Error(
              `API /documents returned HTTP ${existing.status} while restoring your workspace.`,
            );
        }
        if (!token) token = await createTemporaryWorkspace(signal);
        setWorkspaceToken(token);
        if (documents === null) {
          const response = await fetch(apiUrl("/documents"), {
            signal,
            headers: { "X-Workspace-Token": token },
          });
          if (!response.ok)
            throw new Error(
              `API /documents returned HTTP ${response.status} while loading your workspace.`,
            );
          documents = await response.json();
        }
      } else {
        const response = await fetch(apiUrl("/documents"), { signal });
        if (!response.ok)
          throw new Error(`API /documents returned HTTP ${response.status}.`);
        documents = await response.json();
      }
      setWorkspaceDocuments(documents ?? []);
    }

    void connectWorkspace();

    return () => {
      controller.abort();
      window.clearTimeout(timeout);
    };
  }, [connectionAttempt, setWorkspaceDocuments]);

  return {
    ...conversation,
    ...library,
    ...share,
    readOnlyDemo,
    temporaryWorkspacesEnabled,
    workspaceToken,
    apiStatus,
    setApiStatus,
    setMessage,
    setConnectionAttempt,
    uploadLimits,
    message,
    busy,
    workspaceReady,
  };
}
