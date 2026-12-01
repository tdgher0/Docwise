import { useRef, useState, type ChangeEvent } from "react";
import { apiUrl } from "./api-client";
import type { KnowledgeDocument } from "./types";

type Options = {
  workspaceToken: string;
  workspaceReady: boolean;
  temporaryWorkspacesEnabled: boolean;
  readOnlyDemo: boolean;
  documentLimit: number;
  setMessage: (message: string) => void;
  onDocumentRemoved: (sourceId: string) => void;
};

export function useDocumentLibrary({
  workspaceToken,
  workspaceReady,
  temporaryWorkspacesEnabled,
  readOnlyDemo,
  documentLimit,
  setMessage,
  onDocumentRemoved,
}: Options) {
  const [documents, setDocuments] = useState<KnowledgeDocument[]>([]);
  const [uploading, setUploading] = useState(false);
  const fileInput = useRef<HTMLInputElement>(null);
  const uploadDisabled =
    uploading ||
    !workspaceReady ||
    (temporaryWorkspacesEnabled &&
      (!workspaceToken || documents.length >= documentLimit));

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

  async function uploadFile(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];
    if (!file) return;
    if (!workspaceReady) {
      setMessage(
        "The app is still connecting to its API. Wait a moment, then choose the file again.",
      );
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
      if (!response.ok) {
        throw new Error(
          response.status === 401
            ? "Your temporary workspace expired. Refresh the page to start a new one."
            : (payload.detail ?? "Upload failed. Try again."),
        );
      }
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
    if (
      readOnlyDemo ||
      !window.confirm("Remove this document and its searchable passages?")
    )
      return;
    try {
      const response = await fetch(apiUrl(`/documents/${sourceId}`), {
        method: "DELETE",
        headers: workspaceToken ? { "X-Workspace-Token": workspaceToken } : {},
      });
      if (!response.ok) {
        throw new Error(
          response.status === 401
            ? "Your temporary workspace expired. Refresh the page to start a new one."
            : "Could not delete this document.",
        );
      }
      setDocuments((current) =>
        current.filter((document) => document.source_id !== sourceId),
      );
      onDocumentRemoved(sourceId);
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
    documents,
    setDocuments,
    uploading,
    uploadDisabled,
    fileInput,
    uploadFile,
    deleteDocument,
  };
}
