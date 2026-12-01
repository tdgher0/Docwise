"use client";

import { useState } from "react";
import Link from "next/link";
import { conciseCitations } from "@/features/workspace/citations";
import { Icon } from "@/features/workspace/icons";
import { API_CONFIGURED, apiUrl } from "@/features/workspace/api-client";
import { useWorkspace } from "@/features/workspace/use-workspace";

const suggestions = [
  "What is this document about?",
  "What is our parental leave policy?",
  "How do I request software access?",
  "Summarize the security standards",
];

export default function WorkspacePage() {
  const {
    question, setQuestion, currentQuestion, documents, history, updatingTurnId,
    asking, uploading, readOnlyDemo, temporaryWorkspacesEnabled, workspaceToken,
    apiStatus, setApiStatus, setMessage, setConnectionAttempt,
    uploadLimits, message, shareOpen, setShareOpen, shareUrl, shareCopied, qrError,
    fileInput, qrCanvas, shareCloseButton, conversationEnd, busy, workspaceReady, uploadDisabled,
    openShare, copyShareLink, downloadQrCode, askQuestion, uploadFile, deleteDocument, clearHistory,
    updateQuestion,
  } = useWorkspace();
  const [editingTurnId, setEditingTurnId] = useState<string | null>(null);
  const [editDraft, setEditDraft] = useState("");
  const apiUnavailable = apiStatus === "offline" || apiStatus === "error";

  async function saveQuestionEdit(id: string) {
    if (await updateQuestion(id, editDraft)) {
      setEditingTurnId(null);
      setEditDraft("");
    }
  }
  return (
    <main className="app-shell workspace-shell" id="home">
      <header className="site-header">
        <div className="header-inner">
          <Link className="brand" href="/" aria-label="Docwise home">
            <span className="brand-mark"><Icon name="document" size={22} /></span>
            <span className="brand-name">Docwise</span>
          </Link>
          <nav className="main-nav" aria-label="Main navigation">
            <a href="#ask">Ask</a>
            <a href="#library">Documents <span className="nav-count">{documents.length}</span></a>
            <a href="#history">Conversation</a>
          </nav>
          <div className="header-actions">
            <span className={"status-pill" + (apiUnavailable ? " is-offline" : "")}>
              <span className="status-dot" />
              {workspaceReady
                ? readOnlyDemo ? "Sample workspace" : temporaryWorkspacesEnabled ? "Temporary workspace" : "Local workspace"
                : !API_CONFIGURED ? "API not hosted" : apiStatus === "offline" ? "API offline" : apiStatus === "error" ? "API error" : "Connecting"}
            </span>
            <button className="share-button" type="button" onClick={openShare}>
              <Icon name="share" size={17} />
              <span>Share</span>
            </button>
          </div>
        </div>
      </header>

      <div className="content-wrap workspace-wrap">
        <div className="workspace-layout">
          <aside className="documents-sidebar" id="library" aria-labelledby="library-title">
            <div className="sidebar-heading">
              <div>
                <p className="eyebrow">WORKSPACE</p>
                <h2 id="library-title">Documents <span>{documents.length}</span></h2>
              </div>
            </div>

            <div className="sidebar-document-list">
              {!documents.length ? (
                <div className="sidebar-empty">
                  <Icon name="document" size={20} />
                  <strong>No documents yet</strong>
                  <span>Add a file to start asking questions.</span>
                </div>
              ) : documents.map((document) => {
                const extension = document.filename.split(".").pop()?.toUpperCase() ?? "TXT";
                const color = extension === "PDF" ? "rose" : extension === "DOCX" ? "blue" : "violet";
                return (
                  <article className="document-row" key={document.source_id}>
                    <span className={"file-icon " + color}>{extension.slice(0, 3)}</span>
                    <span className="document-info">
                      <strong title={document.filename}>{document.filename}</strong>
                      <span>{document.chunks} searchable {document.chunks === 1 ? "passage" : "passages"}</span>
                    </span>
                    {!readOnlyDemo && (
                      <button className="remove-button" type="button" onClick={() => void deleteDocument(document.source_id)} aria-label={"Remove " + document.filename}>
                        Remove
                      </button>
                    )}
                  </article>
                );
              })}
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
                  onChange={uploadFile}
                />
                <button className="upload-button" type="button" disabled={uploadDisabled} onClick={() => fileInput.current?.click()}>
                  <Icon name="upload" size={18} />
                  {uploading ? "Adding document…" : documents.length >= uploadLimits.documents && temporaryWorkspacesEnabled ? "Document limit reached" : "Add a document"}
                </button>
                <p className="upload-help">
                  PDF, DOCX, TXT or Markdown
                  {temporaryWorkspacesEnabled && " · Up to " + Math.floor(uploadLimits.fileBytes / (1024 * 1024)) + " MB per file"}
                </p>
              </div>
            ) : (
              <p className="demo-notice">This sample workspace is read-only.</p>
            )}

            {temporaryWorkspacesEnabled && !readOnlyDemo && (
              <p className="privacy-note">
                <Icon name="clock" size={16} />
                <span>Files clear after {Math.round(uploadLimits.idleSeconds / 60)} minutes without activity. Avoid confidential files.</span>
              </p>
            )}
            <footer className="sidebar-footer">
              <Link href="/">Project overview</Link>
              {API_CONFIGURED && <a href={apiUrl("/docs")} target="_blank" rel="noreferrer">API information</a>}
            </footer>
          </aside>

          <section className="chat-main" aria-labelledby="ask-title">
            {message && (
              <div className={"status-message chat-status" + (apiUnavailable ? " is-offline" : "")} role="status">
                <span>{message}</span>
                {apiUnavailable && API_CONFIGURED && (
                  <button className="retry-button" type="button" onClick={() => { setMessage(""); setApiStatus("connecting"); setConnectionAttempt((attempt) => attempt + 1); }}>
                    Retry connection
                  </button>
                )}
              </div>
            )}

            <div className="chat-heading" id="ask">
              <h1 id="ask-title">Ask your documents</h1>
              <p>Answers stay in this session. Check the source shown under each response.</p>
              {history.length > 0 && <button className="clear-history" type="button" onClick={clearHistory}>Clear conversation</button>}
            </div>

            <div className="conversation-scroll" id="history" aria-label="Conversation" aria-live="polite">
              {history.length > 0 ? (
                <div className="chat-transcript">
                  {[...history].reverse().map((turn) => (
                    <article className="chat-turn" key={turn.id}>
                      <div className="chat-user-row">
                        {editingTurnId === turn.id ? (
                          <div className="question-edit-panel">
                            <label className="sr-only" htmlFor={`edit-question-${turn.id}`}>Edit question</label>
                            <textarea
                              id={`edit-question-${turn.id}`}
                              rows={2}
                              value={editDraft}
                              disabled={asking}
                              onChange={(event) => setEditDraft(event.target.value)}
                              autoFocus
                            />
                            <div className="question-edit-actions">
                              <button className="question-edit-cancel" type="button" disabled={asking} onClick={() => { setEditingTurnId(null); setEditDraft(""); }}>Cancel</button>
                              <button className="ask-button question-edit-submit" type="button" disabled={busy} onClick={() => void saveQuestionEdit(turn.id)}>
                                {updatingTurnId === turn.id ? "Updating…" : "Update answer"}
                              </button>
                            </div>
                          </div>
                        ) : (
                          <>
                            <p>{turn.question}</p>
                            <button
                              className="question-edit-button"
                              type="button"
                              disabled={busy}
                              aria-label={`Edit question: ${turn.question}`}
                              onClick={() => { setEditDraft(turn.question); setEditingTurnId(turn.id); }}
                            >Edit</button>
                          </>
                        )}
                      </div>
                      <div className="chat-response-row">
                        <span className="chat-avatar assistant-avatar" aria-hidden="true"><Icon name="document" size={17} /></span>
                        <div className="chat-response-content">
                          <span className="assistant-label">DOCWISE</span>
                          {updatingTurnId === turn.id ? (
                            <div className="pending-response"><span className="working-indicator" /> Updating this answer…</div>
                          ) : <p className="chat-answer-text">{turn.answer || "The answer service could not respond. Try asking again."}</p>}
                          {updatingTurnId !== turn.id && turn.sources.length > 0 && (
                            <div className="chat-citations" aria-label="Sources">
                              {conciseCitations(turn.sources).map((source) => (
                                <span className="chat-source" key={source.chunk_id}>
                                  <Icon name="document" size={14} />
                                  <strong>{source.source}</strong>
                                  <span>{source.page_number ? "Page " + source.page_number : "Passage " + (Number(source.chunk_index) + 1)}</span>
                                </span>
                              ))}
                            </div>
                          )}
                        </div>
                      </div>
                    </article>
                  ))}
                </div>
              ) : (
                <div className="chat-welcome">
                  <span className="welcome-mark"><Icon name="document" size={23} /></span>
                  <h2>What would you like to find?</h2>
                  <p>Add a document on the left, then ask a question about it.</p>
                  {documents.length > 0 && (
                    <div className="suggestion-row">
                      {suggestions.map((suggestion) => (
                        <button className="suggestion-chip" key={suggestion} type="button" onClick={() => setQuestion(suggestion)}>
                          {suggestion}
                        </button>
                      ))}
                    </div>
                  )}
                </div>
              )}

              {asking && currentQuestion && (
                <article className="chat-turn pending-turn">
                  <div className="chat-user-row">
                    <p>{currentQuestion}</p>
                  </div>
                  <div className="chat-response-row">
                    <span className="chat-avatar assistant-avatar" aria-hidden="true"><Icon name="document" size={17} /></span>
                    <div className="pending-response"><span className="working-indicator" /> Searching your documents…</div>
                  </div>
                </article>
              )}
              <div ref={conversationEnd} aria-hidden="true" />
            </div>

            <div className="composer-dock">
              <form className="question-form" onSubmit={askQuestion}>
                <label className="sr-only" htmlFor="question">Ask your documents a question</label>
                <textarea
                  id="question"
                  name="question"
                  placeholder="Ask a question about your files…"
                  rows={1}
                  value={question}
                  onChange={(event) => setQuestion(event.target.value)}
                  onKeyDown={(event) => {
                    if (event.key === "Enter" && !event.shiftKey) {
                      event.preventDefault();
                      if (!busy && workspaceReady && (!temporaryWorkspacesEnabled || workspaceToken)) {
                        event.currentTarget.form?.requestSubmit();
                      }
                    }
                  }}
                />
                <div className="question-footer">
                  <span className="input-hint">Press <kbd>Enter</kbd> to search · <kbd>Shift + Enter</kbd> for a new line</span>
                  <button className="ask-button" type="submit" disabled={busy || !workspaceReady || (temporaryWorkspacesEnabled && !workspaceToken)}>
                    {asking ? "Searching…" : "Ask"}
                    <Icon name="search" size={17} />
                  </button>
                </div>
              </form>
            </div>
          </section>
        </div>
      </div>

      {shareOpen && (
        <div className="share-backdrop" onMouseDown={(event) => { if (event.target === event.currentTarget) setShareOpen(false); }}>
          <section className="share-dialog" role="dialog" aria-modal="true" aria-labelledby="share-title" onKeyDown={(event) => { if (event.key === "Escape") setShareOpen(false); }}>
            <div className="share-dialog-heading">
              <div>
                <p className="eyebrow">PASS IT ALONG</p>
                <h2 id="share-title">Share Docwise</h2>
                <p>Copy the link, scan the code, or save this session’s Q&amp;A as a PDF.</p>
              </div>
              <button ref={shareCloseButton} className="close-button" type="button" aria-label="Close share window" onClick={() => setShareOpen(false)}>
                <Icon name="close" size={19} />
              </button>
            </div>
            <div className="qr-panel">
              <canvas ref={qrCanvas} aria-label="QR code for this Docwise website" />
              {qrError && <p className="qr-error" role="status">{qrError}</p>}
              <span>Scan to open Docwise</span>
            </div>
            <label className="share-link-label" htmlFor="share-url">Website link</label>
            <div className="share-link-row">
              <input id="share-url" value={shareUrl || "Preparing link…"} readOnly onFocus={(event) => event.currentTarget.select()} />
              <button className="copy-button" type="button" onClick={() => void copyShareLink()} disabled={!shareUrl}>
                <Icon name={shareCopied ? "check" : "copy"} size={16} />
                {shareCopied ? "Copied" : "Copy link"}
              </button>
            </div>
            <button className="download-button" type="button" onClick={downloadQrCode} disabled={!shareUrl || Boolean(qrError)}>
              Download QR image
            </button>
            <div className="session-export">
              <div>
                <strong>Session questions</strong>
                <span>{history.length} {history.length === 1 ? "question" : "questions"} · one question per page</span>
              </div>
              <button className="print-session-button" type="button" disabled={!history.length} onClick={() => window.print()}>
                Save as PDF
              </button>
            </div>
            {shareUrl && ["localhost", "127.0.0.1"].includes(new URL(shareUrl).hostname) && (
              <p className="local-share-note">This is a local preview address. Deploy Docwise before sharing so other people can open this link.</p>
            )}
          </section>
        </div>
      )}

      <section className="print-session" id="session-print" aria-label="Printable session questions">
        <header className="print-session-header">
          <strong>Docwise</strong>
          <span>Session record</span>
        </header>
        {[...history].reverse().map((turn, index) => (
          <article className="print-question-page" key={turn.id}>
            <p className="print-question-number">QUESTION {String(index + 1).padStart(2, "0")}</p>
            <h1>{turn.question}</h1>
            <div className="print-answer">
              <h2>Answer</h2>
              <p>{turn.answer || "The answer service could not respond for this question."}</p>
            </div>
            {turn.sources.length > 0 && (
              <div className="print-sources">
                <h2>Sources</h2>
                {conciseCitations(turn.sources).map((source) => (
                  <p key={source.chunk_id}>
                    {source.source} · {source.page_number ? "Page " + source.page_number : "Passage " + (Number(source.chunk_index) + 1)}
                  </p>
                ))}
              </div>
            )}
          </article>
        ))}
      </section>
    </main>
  );
}

