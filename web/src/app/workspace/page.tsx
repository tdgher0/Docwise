"use client";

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
    question, setQuestion, currentQuestion, documents, answer, citations, history,
    asking, uploading, readOnlyDemo, temporaryWorkspacesEnabled, workspaceToken,
    apiStatus, setApiStatus, setMessage, setConnectionAttempt,
    uploadLimits, message, shareOpen, setShareOpen, shareUrl, shareCopied, qrError,
    fileInput, qrCanvas, shareCloseButton, answerPanel, busy, workspaceReady, uploadDisabled,
    openShare, copyShareLink, downloadQrCode, askQuestion, uploadFile, deleteDocument, clearHistory,
    removeHistoryItem,
  } = useWorkspace();
  const apiUnavailable = apiStatus === "offline" || apiStatus === "error";
  return (
    <main className="app-shell" id="home">
      <header className="site-header">
        <div className="header-inner">
          <Link className="brand" href="/" aria-label="Docwise home">
            <span className="brand-mark"><Icon name="document" size={22} /></span>
            <span className="brand-name">Docwise</span>
          </Link>
          <nav className="main-nav" aria-label="Main navigation">
            <a href="#ask">Ask</a>
            <a href="#library">Documents <span className="nav-count">{documents.length}</span></a>
            <a href="#history">Recent questions</a>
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

      <div className="content-wrap">
        <div className="workspace-grid">
          <section className="ask-card" id="ask" aria-labelledby="ask-title">
            <div className="card-heading">
              <div>
                <h2 id="ask-title">Ask your documents</h2>
                <p>Get a draft answer and inspect the passages behind it.</p>
              </div>
            </div>
            <form className="question-form" onSubmit={askQuestion}>
              <label className="sr-only" htmlFor="question">Ask your documents a question</label>
              <textarea
                id="question"
                name="question"
                placeholder="For example, what is the parental leave policy?"
                rows={4}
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
                  {asking ? "Searching…" : "Find an answer"}
                  <Icon name="search" size={17} />
                </button>
              </div>
            </form>
            <div className="suggestion-block">
              <p className="suggestion-label">Need an idea?</p>
              <div className="suggestion-row">
                {suggestions.map((suggestion) => (
                  <button className="suggestion-chip" key={suggestion} type="button" onClick={() => setQuestion(suggestion)}>
                    {suggestion}
                  </button>
                ))}
              </div>
            </div>
          </section>

        </div>

        {message && (
          <div className={"status-message" + (apiUnavailable ? " is-offline" : "")} role="status">
            <span>{message}</span>
            {apiUnavailable && API_CONFIGURED && (
              <button className="retry-button" type="button" onClick={() => { setMessage(""); setApiStatus("connecting"); setConnectionAttempt((attempt) => attempt + 1); }}>
                Retry connection
              </button>
            )}
          </div>
        )}

        {(answer || citations.length > 0) ? (
          <section className="answer-section has-answer" id="answer" ref={answerPanel} aria-live="polite" aria-labelledby="answer-title">
            <div className="answer-section-heading">
              <div>
                <h2 id="answer-title">Answer</h2>
                <p>Drafted from matching passages. Check the sources below.</p>
              </div>
              {citations.length > 0 && <span className="citation-count">{citations.length} {citations.length === 1 ? "source" : "sources"}</span>}
            </div>
            <article className="answer-card">
              {currentQuestion && <div className="question-echo"><span>Your question</span><p>{currentQuestion}</p></div>}
              {answer ? (
                <p className="answer-text">{answer}</p>
              ) : (
                <p className="answer-text muted-answer">Relevant passages were found, but the answer service could not respond. Please try again in a moment.</p>
              )}
              {citations.length > 0 && (
                <div className="citation-list">
                  <h3>Sources</h3>
                  {conciseCitations(citations).map((citation) => (
                    <article className="citation-row" key={citation.chunk_id}>
                      <Icon name="document" size={17} />
                      <strong>{citation.source}</strong>
                      <span>{citation.page_number ? "Page " + citation.page_number : "Passage " + (Number(citation.chunk_index) + 1)}</span>
                    </article>
                  ))}
                </div>
              )}
            </article>
          </section>
        ) : asking ? (
          <section className="answer-section is-working" id="answer" aria-live="polite">
            <div className="working-indicator" />
            <span>Searching your documents…</span>
          </section>
        ) : null}

        <section className="library-card" id="library" aria-labelledby="library-title">
            <div className="card-heading library-heading">
              <div>
                <h2 id="library-title">Your documents</h2>
                <p>{documents.length} {documents.length === 1 ? "document" : "documents"} in this workspace</p>
              </div>
            </div>

            {!documents.length && (
              <div className="library-empty">
                <span className="empty-file"><Icon name="document" size={23} /></span>
                <strong>Your library is empty</strong>
                <p>Add a document to start asking questions.</p>
              </div>
            )}

            {documents.length > 0 && (
              <div className="documents-list">
                {documents.map((document) => {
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
            )}

            {!readOnlyDemo ? (
              <div className="upload-area">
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
                <span>Files are private to this browser session and clear after {Math.round(uploadLimits.idleSeconds / 60)} minutes of inactivity. Please avoid confidential files.</span>
              </p>
            )}
          </section>

        <section className="history-section" id="history" aria-labelledby="history-title">
          <div className="section-heading">
            <div>
              <p className="eyebrow">YOUR SESSION</p>
              <h2 id="history-title">Recent questions</h2>
            </div>
            {history.length > 0 && (
              <button className="clear-history" type="button" onClick={clearHistory}>Clear history</button>
            )}
          </div>
          {history.length > 0 ? (
            <div className="history-list">
              {history.map((turn) => (
                <div className="history-entry" key={turn.id}>
                  <details className="history-item">
                    <summary>
                      <span>{turn.question}</span>
                      <span className="history-count">{turn.sources.length} {turn.sources.length === 1 ? "source" : "sources"}</span>
                    </summary>
                    <div className="history-answer">
                      <p>{turn.answer || "The answer service could not respond. Try asking again."}</p>
                      {conciseCitations(turn.sources).map((source) => (
                        <span className="history-source" key={source.chunk_id}>
                          {source.source} · {source.page_number ? "Page " + source.page_number : "Passage " + (Number(source.chunk_index) + 1)}
                        </span>
                      ))}
                    </div>
                  </details>
                  <button
                    className="history-remove-button"
                    type="button"
                    aria-label={"Remove question: " + turn.question}
                    onClick={() => removeHistoryItem(turn.id)}
                  >
                    Remove
                  </button>
                </div>
              ))}
            </div>
          ) : (
            <p className="history-empty">Your questions will appear here while this browser session is open.</p>
          )}
        </section>

        <footer className="page-footer">
          <Link className="footer-brand" href="/"><Icon name="document" size={17} /> Docwise</Link>
          <Link href="/">Project overview</Link>
          {API_CONFIGURED && <a href={apiUrl("/docs")} target="_blank" rel="noreferrer">API information</a>}
        </footer>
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
        {history.map((turn, index) => (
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

