import { useRef, useState, type FormEventHandler, type RefObject } from "react";
import { API_CONFIGURED } from "@/features/workspace/api-client";
import { conciseCitations } from "@/features/workspace/citations";
import { Icon } from "@/features/workspace/icons";
import type {
  ChatTurn,
  KnowledgeDocument,
  ApiStatus,
} from "@/features/workspace/types";
import { QuestionComposer } from "./question-composer";

const suggestions = [
  "What is this document about?",
  "What is our parental leave policy?",
  "How do I request software access?",
  "Summarize the security standards",
];

type Props = {
  history: ChatTurn[];
  updatingTurnId: string | null;
  currentQuestion: string;
  asking: boolean;
  busy: boolean;
  documents: KnowledgeDocument[];
  apiStatus: ApiStatus;
  message: string;
  question: string;
  workspaceReady: boolean;
  temporaryWorkspacesEnabled: boolean;
  workspaceToken: string;
  conversationEnd: RefObject<HTMLDivElement | null>;
  onQuestionChange: (question: string) => void;
  onAsk: FormEventHandler<HTMLFormElement>;
  onRetry: () => void;
  onUpdateQuestion: (id: string, question: string) => Promise<boolean>;
  onSetQuestion: (question: string) => void;
  onClearHistory: () => void;
};

export function ConversationPanel({
  history,
  updatingTurnId,
  currentQuestion,
  asking,
  busy,
  documents,
  apiStatus,
  message,
  question,
  workspaceReady,
  temporaryWorkspacesEnabled,
  workspaceToken,
  conversationEnd,
  onQuestionChange,
  onAsk,
  onRetry,
  onUpdateQuestion,
  onSetQuestion,
  onClearHistory,
}: Props) {
  const [editingTurnId, setEditingTurnId] = useState<string | null>(null);
  const [editDraft, setEditDraft] = useState("");
  const [updateError, setUpdateError] = useState("");
  const editInput = useRef<HTMLTextAreaElement>(null);
  const apiUnavailable = apiStatus === "offline" || apiStatus === "error";

  async function saveQuestionEdit(id: string) {
    setUpdateError("");
    if (await onUpdateQuestion(id, editDraft)) {
      setEditingTurnId(null);
      setEditDraft("");
      return;
    }
    setUpdateError(
      "Could not update this answer. Check the message above and try again.",
    );
  }

  return (
    <section className="chat-main" aria-labelledby="ask-title">
      {message && (
        <div
          className={
            "status-message chat-status" + (apiUnavailable ? " is-offline" : "")
          }
          role="status"
        >
          <span>{message}</span>
          {apiUnavailable && API_CONFIGURED && (
            <button className="retry-button" type="button" onClick={onRetry}>
              Retry connection
            </button>
          )}
        </div>
      )}
      <div className="chat-heading" id="ask">
        <h1 id="ask-title">Ask your documents</h1>
        <p>
          Answers stay in this session. Check the source shown under each
          response.
        </p>
        {history.length > 0 && (
          <button
            className="clear-history"
            type="button"
            onClick={onClearHistory}
          >
            Clear conversation
          </button>
        )}
      </div>

      <div
        className="conversation-scroll"
        id="history"
        aria-label="Conversation"
        aria-live="polite"
      >
        {history.length > 0 ? (
          <div className="chat-transcript">
            {[...history].reverse().map((turn) => (
              <article className="chat-turn" key={turn.id}>
                <div className="chat-user-row">
                  {editingTurnId === turn.id ? (
                    <div className="question-edit-panel">
                      <label
                        className="sr-only"
                        htmlFor={`edit-question-${turn.id}`}
                      >
                        Edit question
                      </label>
                      <textarea
                        ref={editInput}
                        id={`edit-question-${turn.id}`}
                        rows={2}
                        value={editDraft}
                        disabled={asking}
                        onChange={(event) => setEditDraft(event.target.value)}
                        autoFocus
                      />
                      <div className="question-edit-actions">
                        <button
                          className="question-edit-cancel"
                          type="button"
                          disabled={asking}
                          onClick={() => {
                            setEditingTurnId(null);
                            setEditDraft("");
                            setUpdateError("");
                          }}
                        >
                          Cancel
                        </button>
                        <button
                          className="ask-button question-edit-submit"
                          type="button"
                          disabled={busy}
                          onClick={() => void saveQuestionEdit(turn.id)}
                        >
                          {updatingTurnId === turn.id
                            ? "Updating…"
                            : "Update answer"}
                        </button>
                      </div>
                      {updateError && (
                        <p className="question-edit-error" role="alert">
                          {updateError}
                        </p>
                      )}
                    </div>
                  ) : (
                    <>
                      <p>{turn.question}</p>
                      <button
                        className="question-edit-button"
                        type="button"
                        disabled={busy}
                        aria-label={`Edit question: ${turn.question}`}
                        onClick={() => {
                          setEditDraft(turn.question);
                          setEditingTurnId(turn.id);
                          setUpdateError("");
                        }}
                      >
                        Edit
                      </button>
                    </>
                  )}
                </div>
                <div className="chat-response-row">
                  <span
                    className="chat-avatar assistant-avatar"
                    aria-hidden="true"
                  >
                    <Icon name="document" size={17} />
                  </span>
                  <div className="chat-response-content">
                    <span className="assistant-label">DOCWISE</span>
                    {updatingTurnId === turn.id ? (
                      <div className="pending-response">
                        <span className="working-indicator" /> Updating this
                        answer…
                      </div>
                    ) : (
                      <p className="chat-answer-text">
                        {turn.answer ||
                          "The answer service could not respond. Try asking again."}
                      </p>
                    )}
                    {updatingTurnId !== turn.id && turn.sources.length > 0 && (
                      <div className="chat-citations" aria-label="Sources">
                        {conciseCitations(turn.sources).map((source) => (
                          <span className="chat-source" key={source.chunk_id}>
                            <Icon name="document" size={14} />
                            <strong>{source.source}</strong>
                            <span>
                              {source.page_number
                                ? "Page " + source.page_number
                                : "Passage " + (Number(source.chunk_index) + 1)}
                            </span>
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
            <span className="welcome-mark">
              <Icon name="document" size={23} />
            </span>
            <h2>What would you like to find?</h2>
            <p>Add a document on the left, then ask a question about it.</p>
            {documents.length > 0 && (
              <div className="suggestion-row">
                {suggestions.map((suggestion) => (
                  <button
                    className="suggestion-chip"
                    key={suggestion}
                    type="button"
                    onClick={() => onSetQuestion(suggestion)}
                  >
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
              <span className="chat-avatar assistant-avatar" aria-hidden="true">
                <Icon name="document" size={17} />
              </span>
              <div className="pending-response">
                <span className="working-indicator" /> Searching your documents…
              </div>
            </div>
          </article>
        )}
        <div ref={conversationEnd} aria-hidden="true" />
      </div>
      <QuestionComposer
        question={question}
        busy={busy}
        workspaceReady={workspaceReady}
        temporaryWorkspacesEnabled={temporaryWorkspacesEnabled}
        workspaceToken={workspaceToken}
        asking={asking}
        onQuestionChange={onQuestionChange}
        onSubmit={onAsk}
      />
    </section>
  );
}
