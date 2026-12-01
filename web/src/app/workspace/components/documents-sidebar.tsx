import type { ChangeEventHandler, RefObject } from "react";
import Link from "next/link";
import { API_CONFIGURED, apiUrl } from "@/features/workspace/api-client";
import { Icon } from "@/features/workspace/icons";
import type {
  KnowledgeDocument,
  UploadLimits,
} from "@/features/workspace/types";

type Props = {
  documents: KnowledgeDocument[];
  readOnlyDemo: boolean;
  temporaryWorkspacesEnabled: boolean;
  uploadLimits: UploadLimits;
  uploading: boolean;
  uploadDisabled: boolean;
  fileInput: RefObject<HTMLInputElement | null>;
  onUpload: ChangeEventHandler<HTMLInputElement>;
  onDelete: (sourceId: string) => void;
};

export function DocumentsSidebar({
  documents,
  readOnlyDemo,
  temporaryWorkspacesEnabled,
  uploadLimits,
  uploading,
  uploadDisabled,
  fileInput,
  onUpload,
  onDelete,
}: Props) {
  return (
    <aside
      className="documents-sidebar"
      id="library"
      aria-labelledby="library-title"
    >
      <div className="sidebar-heading">
        <div>
          <p className="eyebrow">WORKSPACE</p>
          <h2 id="library-title">
            Documents <span>{documents.length}</span>
          </h2>
        </div>
      </div>

      <div className="sidebar-document-list">
        {!documents.length ? (
          <div className="sidebar-empty">
            <Icon name="document" size={20} />
            <strong>No documents yet</strong>
            <span>Add a file to start asking questions.</span>
          </div>
        ) : (
          documents.map((document) => {
            const extension =
              document.filename.split(".").pop()?.toUpperCase() ?? "TXT";
            const color =
              extension === "PDF"
                ? "rose"
                : extension === "DOCX"
                  ? "blue"
                  : "violet";
            return (
              <article className="document-row" key={document.source_id}>
                <span className={"file-icon " + color}>
                  {extension.slice(0, 3)}
                </span>
                <span className="document-info">
                  <strong title={document.filename}>{document.filename}</strong>
                  <span>
                    {document.chunks} searchable{" "}
                    {document.chunks === 1 ? "passage" : "passages"}
                  </span>
                </span>
                {!readOnlyDemo && (
                  <button
                    className="remove-button"
                    type="button"
                    onClick={() => onDelete(document.source_id)}
                    aria-label={"Remove " + document.filename}
                  >
                    Remove
                  </button>
                )}
              </article>
            );
          })
        )}
      </div>

      {!readOnlyDemo ? (
        <div className="sidebar-upload">
          <input
            ref={fileInput}
            type="file"
            className="visually-hidden-file-input"
            aria-label="Choose a document to upload"
            accept=".pdf,.docx,.txt,.md,application/pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document,text/plain,text/markdown"
            disabled={uploadDisabled}
            onChange={onUpload}
          />
          <button
            className="upload-button"
            type="button"
            disabled={uploadDisabled}
            onClick={() => fileInput.current?.click()}
          >
            <Icon name="upload" size={18} />
            {uploading
              ? "Adding document…"
              : documents.length >= uploadLimits.documents &&
                  temporaryWorkspacesEnabled
                ? "Document limit reached"
                : "Add a document"}
          </button>
          <p className="upload-help">
            PDF, DOCX, TXT or Markdown
            {temporaryWorkspacesEnabled &&
              " · Up to " +
                Math.floor(uploadLimits.fileBytes / (1024 * 1024)) +
                " MB per file"}
          </p>
        </div>
      ) : (
        <p className="demo-notice">This sample workspace is read-only.</p>
      )}

      {temporaryWorkspacesEnabled && !readOnlyDemo && (
        <p className="privacy-note">
          <Icon name="clock" size={16} />
          <span>
            Files clear after {Math.round(uploadLimits.idleSeconds / 60)}{" "}
            minutes without activity. Avoid confidential files.
          </span>
        </p>
      )}
      <footer className="sidebar-footer">
        <Link href="/">Project overview</Link>
        {API_CONFIGURED && (
          <a href={apiUrl("/docs")} target="_blank" rel="noreferrer">
            API information
          </a>
        )}
      </footer>
    </aside>
  );
}
