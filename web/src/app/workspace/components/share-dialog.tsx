import type { RefObject } from "react";
import { conciseCitations } from "@/features/workspace/citations";
import { Icon } from "@/features/workspace/icons";
import type { ChatTurn } from "@/features/workspace/types";

type Props = {
  shareUrl: string;
  shareCopied: boolean;
  qrError: string;
  historyCount: number;
  qrCanvas: RefObject<HTMLCanvasElement | null>;
  closeButton: RefObject<HTMLButtonElement | null>;
  onClose: () => void;
  onCopy: () => void;
  onDownloadQr: () => void;
};

export function ShareDialog({
  shareUrl,
  shareCopied,
  qrError,
  historyCount,
  qrCanvas,
  closeButton,
  onClose,
  onCopy,
  onDownloadQr,
}: Props) {
  const isLocalLink =
    shareUrl && ["localhost", "127.0.0.1"].includes(new URL(shareUrl).hostname);

  return (
    <div
      className="share-backdrop"
      onMouseDown={(event) => {
        if (event.target === event.currentTarget) onClose();
      }}
    >
      <section
        className="share-dialog"
        role="dialog"
        aria-modal="true"
        aria-labelledby="share-title"
        onKeyDown={(event) => {
          if (event.key === "Escape") onClose();
        }}
      >
        <div className="share-dialog-heading">
          <div>
            <p className="eyebrow">PASS IT ALONG</p>
            <h2 id="share-title">Share Docwise</h2>
            <p>
              Copy the link, scan the code, or save this session’s Q&amp;A as a
              PDF.
            </p>
          </div>
          <button
            ref={closeButton}
            className="close-button"
            type="button"
            aria-label="Close share window"
            onClick={onClose}
          >
            <Icon name="close" size={19} />
          </button>
        </div>
        <div className="qr-panel">
          <canvas
            ref={qrCanvas}
            aria-label="QR code for this Docwise website"
          />
          {qrError && (
            <p className="qr-error" role="status">
              {qrError}
            </p>
          )}
          <span>Scan to open Docwise</span>
        </div>
        <label className="share-link-label" htmlFor="share-url">
          Website link
        </label>
        <div className="share-link-row">
          <input
            id="share-url"
            value={shareUrl || "Preparing link…"}
            readOnly
            onFocus={(event) => event.currentTarget.select()}
          />
          <button
            className="copy-button"
            type="button"
            onClick={onCopy}
            disabled={!shareUrl}
          >
            <Icon name={shareCopied ? "check" : "copy"} size={16} />
            {shareCopied ? "Copied" : "Copy link"}
          </button>
        </div>
        <button
          className="download-button"
          type="button"
          onClick={onDownloadQr}
          disabled={!shareUrl || Boolean(qrError)}
        >
          Download QR image
        </button>
        <div className="session-export">
          <div>
            <strong>Session questions</strong>
            <span>
              {historyCount} {historyCount === 1 ? "question" : "questions"} ·
              one question per page
            </span>
          </div>
          <button
            className="print-session-button"
            type="button"
            disabled={!historyCount}
            onClick={() => window.print()}
          >
            Save as PDF
          </button>
        </div>
        {isLocalLink && (
          <p className="local-share-note">
            This is a local preview address. Deploy Docwise before sharing so
            other people can open this link.
          </p>
        )}
      </section>
    </div>
  );
}

export function PrintSession({ history }: { history: ChatTurn[] }) {
  return (
    <section
      className="print-session"
      id="session-print"
      aria-label="Printable session questions"
    >
      <header className="print-session-header">
        <strong>Docwise</strong>
        <span>Session record</span>
      </header>
      {[...history].reverse().map((turn, index) => (
        <article className="print-question-page" key={turn.id}>
          <p className="print-question-number">
            QUESTION {String(index + 1).padStart(2, "0")}
          </p>
          <h1>{turn.question}</h1>
          <div className="print-answer">
            <h2>Answer</h2>
            <p>
              {turn.answer ||
                "The answer service could not respond for this question."}
            </p>
          </div>
          {turn.sources.length > 0 && (
            <div className="print-sources">
              <h2>Sources</h2>
              {conciseCitations(turn.sources).map((source) => (
                <p key={source.chunk_id}>
                  {source.source} ·{" "}
                  {source.page_number
                    ? "Page " + source.page_number
                    : "Passage " + (Number(source.chunk_index) + 1)}
                </p>
              ))}
            </div>
          )}
        </article>
      ))}
    </section>
  );
}
