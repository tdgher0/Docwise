"use client";

import { useEffect, useRef, useState, type ChangeEvent, type FormEvent } from "react";
import QRCode from "qrcode";
import { API_BASE_URL, API_CONFIGURED, apiUrl } from "./api-client";
import { clearWorkspaceToken, createWorkspaceToken, getWorkspaceToken, saveWorkspaceToken } from "./workspace-session";
import type { ChatTurn, Citation, KnowledgeDocument } from "./types";

export function useWorkspace() {
  const [question, setQuestion] = useState("");
  const [currentQuestion, setCurrentQuestion] = useState("");
  const [documents, setDocuments] = useState<KnowledgeDocument[]>([]);
  const [history, setHistory] = useState<ChatTurn[]>([]);
  const [historyLoaded, setHistoryLoaded] = useState(false);
  const [asking, setAsking] = useState(false);
  const [updatingTurnId, setUpdatingTurnId] = useState<string | null>(null);
  const [uploading, setUploading] = useState(false);
  const [readOnlyDemo, setReadOnlyDemo] = useState(false);
  const [temporaryWorkspacesEnabled, setTemporaryWorkspacesEnabled] = useState(false);
  const [workspaceToken, setWorkspaceToken] = useState("");
  const [apiStatus, setApiStatus] = useState<"connecting" | "ready" | "offline" | "error">(API_CONFIGURED ? "connecting" : "offline");
  const [connectionAttempt, setConnectionAttempt] = useState(0);
  const [uploadLimits, setUploadLimits] = useState({ documents: 3, fileBytes: 5 * 1024 * 1024, workspaceBytes: 15 * 1024 * 1024, pages: 40, idleSeconds: 600 });
  const [message, setMessage] = useState(API_CONFIGURED
    ? ""
    : "This GitHub Pages demo hosts the project website only. Document upload and question answering need the separate Docwise API service, which is not hosted in this free setup.");
  const [shareOpen, setShareOpen] = useState(false);
  const [shareUrl, setShareUrl] = useState("");
  const [shareCopied, setShareCopied] = useState(false);
  const [qrError, setQrError] = useState("");
  const fileInput = useRef<HTMLInputElement>(null);
  const qrCanvas = useRef<HTMLCanvasElement>(null);
  const shareCloseButton = useRef<HTMLButtonElement>(null);
  const conversationEnd = useRef<HTMLDivElement>(null);
  const busy = asking || uploading;
  const workspaceReady = apiStatus === "ready";
  const uploadDisabled = busy || !workspaceReady || (temporaryWorkspacesEnabled && (!workspaceToken || documents.length >= uploadLimits.documents));

  function openShare() {
    setShareUrl(`${window.location.origin}${window.location.pathname}`);
    setShareCopied(false);
    setQrError("");
    setShareOpen(true);
  }

  useEffect(() => {
    if (!shareOpen) return;
    shareCloseButton.current?.focus();
    if (qrCanvas.current) {
      void QRCode.toCanvas(qrCanvas.current, shareUrl, {
        width: 216,
        margin: 2,
        errorCorrectionLevel: "H",
        color: { dark: "#183a32", light: "#ffffff" },
      }).catch(() => setQrError("Could not create the QR code. You can still copy the link."));
    }
  }, [shareOpen, shareUrl]);

  async function copyShareLink() {
    if (!shareUrl) return;
    try {
      await navigator.clipboard.writeText(shareUrl);
      setShareCopied(true);
      window.setTimeout(() => setShareCopied(false), 2200);
    } catch {
      setMessage("Clipboard access is blocked by this browser. Select and copy the address in the share window.");
    }
  }

  function downloadQrCode() {
    const canvas = qrCanvas.current;
    if (!canvas) return;
    const download = document.createElement("a");
    download.download = "docwise-qr.png";
    download.href = canvas.toDataURL("image/png");
    download.click();
  }

  async function refreshDocuments() {
    try {
      const response = await fetch(apiUrl("/documents"), {
        headers: workspaceToken ? { "X-Workspace-Token": workspaceToken } : {},
      });
      if (response.ok) setDocuments(await response.json());
    } catch {
      setMessage("Start the API service to connect your knowledge base.");
    }
  }

  useEffect(() => {
    if (!API_CONFIGURED) {
      const historyTimer = window.setTimeout(() => {
        try {
          const savedHistory = window.sessionStorage.getItem("knowledge-hub-chat-history");
          if (savedHistory) {
            const parsedHistory: unknown = JSON.parse(savedHistory);
            if (Array.isArray(parsedHistory)) setHistory(parsedHistory as ChatTurn[]);
          }
        } catch {
          setHistory([]);
        }
        setHistoryLoaded(true);
      }, 0);
      return () => window.clearTimeout(historyTimer);
    }

    const controller = new AbortController();
    let didTimeOut = false;
    const connectionTimeout = window.setTimeout(() => {
      didTimeOut = true;
      controller.abort();
    }, 10000);
    void (async () => {
      try {
        const configResponse = await fetch(apiUrl("/config"), { signal: controller.signal });
        if (!configResponse.ok) throw new Error(`API /config returned HTTP ${configResponse.status}.`);
        const config = await configResponse.json();
        setReadOnlyDemo(Boolean(config.read_only_demo));
        setTemporaryWorkspacesEnabled(Boolean(config.temporary_workspaces_enabled));
        setUploadLimits({
          documents: Number(config.max_documents_per_workspace ?? 3),
          fileBytes: Number(config.max_upload_bytes ?? 5 * 1024 * 1024),
          workspaceBytes: Number(config.max_workspace_storage_bytes ?? 15 * 1024 * 1024),
          pages: Number(config.max_document_pages ?? 40),
          idleSeconds: Number(config.workspace_idle_seconds ?? 600),
        });

        let token = "";
        let temporaryDocuments: KnowledgeDocument[] | null = null;
        if (config.temporary_workspaces_enabled) {
          token = getWorkspaceToken();
          if (token) {
            const existing = await fetch(apiUrl("/documents"), {
              signal: controller.signal,
              headers: { "X-Workspace-Token": token },
            });
            if (existing.ok) temporaryDocuments = await existing.json();
            else if (existing.status === 401) {
              clearWorkspaceToken();
              token = "";
            } else throw new Error(`API /documents returned HTTP ${existing.status} while restoring your workspace.`);
          }
          if (!token) {
            // Save before the request so a dev-mode remount/retry sends the same
            // idempotency token instead of consuming another workspace slot.
            token = createWorkspaceToken();
            saveWorkspaceToken(token);
            const created = await fetch(apiUrl("/workspaces"), {
              method: "POST",
              signal: controller.signal,
              headers: { "X-Workspace-Token": token },
            });
            const payload = await created.json();
            if (!created.ok) throw new Error(payload.detail ?? "Could not create a temporary workspace.");
            token = payload.workspace_token ?? token;
            saveWorkspaceToken(token);
          }
          setWorkspaceToken(token);
          if (temporaryDocuments === null) {
            const response = await fetch(apiUrl("/documents"), {
              signal: controller.signal,
              headers: { "X-Workspace-Token": token },
            });
            if (!response.ok) throw new Error(`API /documents returned HTTP ${response.status} while loading your workspace.`);
            temporaryDocuments = await response.json();
          }
          if (temporaryDocuments !== null) setDocuments(temporaryDocuments);
        } else {
          const response = await fetch(apiUrl("/documents"), { signal: controller.signal });
          if (!response.ok) throw new Error(`API /documents returned HTTP ${response.status}.`);
          setDocuments(await response.json());
        }
        setApiStatus("ready");
      } catch (error) {
        if (controller.signal.aborted && !didTimeOut) return;
        const reason = error instanceof Error ? error.message : "Unknown connection error.";
        const networkFailure = error instanceof TypeError;
        setApiStatus(didTimeOut || networkFailure ? "offline" : "error");
        setMessage(didTimeOut
          ? `The API did not respond at ${API_BASE_URL} within 10 seconds. Check the API terminal.`
          : networkFailure
            ? `The browser could not reach ${API_BASE_URL}. Check that the API is running and that this page uses localhost.`
            : `The API responded, but workspace setup failed: ${reason}`);
      } finally {
        window.clearTimeout(connectionTimeout);
      }
    })();
    const historyTimer = window.setTimeout(() => {
      try {
        const savedHistory = window.sessionStorage.getItem(
          "knowledge-hub-chat-history",
        );
        if (savedHistory) {
          const parsedHistory: unknown = JSON.parse(savedHistory);
          if (Array.isArray(parsedHistory))
            setHistory(parsedHistory as ChatTurn[]);
        }
      } catch {
        setHistory([]);
      }
      setHistoryLoaded(true);
    }, 0);
    return () => {
      controller.abort();
      window.clearTimeout(historyTimer);
    };
  }, [connectionAttempt]);

  useEffect(() => {
    if (historyLoaded) {
      window.sessionStorage.setItem(
        "knowledge-hub-chat-history",
        JSON.stringify(history),
      );
    }
  }, [history, historyLoaded]);

  useEffect(() => {
    conversationEnd.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [history.length, asking]);

  async function requestAnswer(askedQuestion: string, turnId?: string): Promise<boolean> {
    if (askedQuestion.length < 3) {
      setMessage("Enter a question with at least 3 characters.");
      return false;
    }
    setAsking(true);
    setMessage("");
    setUpdatingTurnId(turnId ?? null);
    setCurrentQuestion(turnId ? "" : askedQuestion);
    try {
      const response = await fetch(apiUrl("/questions/answer"), {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          ...(workspaceToken ? { "X-Workspace-Token": workspaceToken } : {}),
        },
        body: JSON.stringify({ question: askedQuestion, limit: 5 }),
      });
      const payload = await response.json();
      if (!response.ok)
        throw new Error(response.status === 401
          ? "Your temporary workspace expired after 10 minutes without activity. Refresh the page to start a new one."
          : payload.detail ?? "Search failed. Try again.");
      const answerText = payload.answer ?? "";
      const answerSources = (payload.sources ?? []) as Citation[];
      window.setTimeout(() => conversationEnd.current?.scrollIntoView({ behavior: "smooth", block: "end" }), 80);
      setHistory((current) => turnId
        ? current.map((turn) => turn.id === turnId
          ? { ...turn, question: askedQuestion, answer: answerText, sources: answerSources }
          : turn)
        : [{ id: `${Date.now()}`, question: askedQuestion, answer: answerText, sources: answerSources }, ...current]);
      return true;
    } catch (error) {
      setMessage(
        error instanceof Error
          ? error.message
          : "Could not reach the API. Check that it is running.",
      );
      return false;
    } finally {
      setAsking(false);
      setUpdatingTurnId(null);
    }
  }

  async function askQuestion(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    await requestAnswer(question.trim());
  }

  async function updateQuestion(id: string, updatedQuestion: string) {
    return requestAnswer(updatedQuestion.trim(), id);
  }

  async function uploadFile(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];
    if (!file) return;
    if (!workspaceReady) {
      setMessage("The app is still connecting to its API. Wait a moment, then choose the file again.");
      event.target.value = "";
      return;
    }
    setUploading(true);
    setMessage("");
    const form = new FormData();
    form.append("file", file);
    try {
      const response = await fetch(apiUrl("/documents/upload"), {
        method: "POST",
        headers: workspaceToken ? { "X-Workspace-Token": workspaceToken } : {},
        body: form,
      });
      const payload = await response.json();
      if (!response.ok)
        throw new Error(response.status === 401
          ? "Your temporary workspace expired. Refresh the page to start a new one."
          : payload.detail ?? "Upload failed. Try again.");
      setMessage(
        `Indexed ${payload.chunks_indexed} passages from ${payload.filename}.`,
      );
      await refreshDocuments();
    } catch (error) {
      setMessage(
        error instanceof Error
          ? error.message
          : "Upload failed. Check that the API is running.",
      );
    } finally {
      setUploading(false);
      event.target.value = "";
    }
  }

  async function deleteDocument(sourceId: string) {
    if (!window.confirm("Remove this document and its searchable passages?"))
      return;
    try {
      const response = await fetch(apiUrl(`/documents/${sourceId}`), {
        method: "DELETE",
        headers: workspaceToken ? { "X-Workspace-Token": workspaceToken } : {},
      });
      if (!response.ok) throw new Error(response.status === 401
        ? "Your temporary workspace expired. Refresh the page to start a new one."
        : "Could not delete this document.");
      setDocuments((current) =>
        current.filter((document) => document.source_id !== sourceId),
      );
      setHistory((current) =>
        current.map((turn) => ({
          ...turn,
          sources: turn.sources.filter(
            (citation) => citation.source_id !== sourceId,
          ),
        })),
      );
      setMessage("Document removed from search.");
    } catch (error) {
      setMessage(
        error instanceof Error
          ? error.message
          : "Could not delete this document.",
      );
    }
  }

  return {
    question, setQuestion, currentQuestion, documents, history, updatingTurnId,
    asking, uploading, readOnlyDemo, temporaryWorkspacesEnabled, workspaceToken,
    apiStatus, setApiStatus, setMessage, setConnectionAttempt,
    uploadLimits, message, shareOpen, setShareOpen, shareUrl, shareCopied, qrError,
    fileInput, qrCanvas, shareCloseButton, conversationEnd, busy, workspaceReady, uploadDisabled,
    openShare, copyShareLink, downloadQrCode, askQuestion, updateQuestion, uploadFile, deleteDocument,
    clearHistory: () => setHistory([]),
  };
}

