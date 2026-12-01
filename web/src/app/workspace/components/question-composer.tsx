import type { FormEventHandler, KeyboardEventHandler } from "react";
import { Icon } from "@/features/workspace/icons";

type Props = {
  question: string;
  busy: boolean;
  workspaceReady: boolean;
  temporaryWorkspacesEnabled: boolean;
  workspaceToken: string;
  asking: boolean;
  onQuestionChange: (question: string) => void;
  onSubmit: FormEventHandler<HTMLFormElement>;
};

export function QuestionComposer({
  question,
  busy,
  workspaceReady,
  temporaryWorkspacesEnabled,
  workspaceToken,
  asking,
  onQuestionChange,
  onSubmit,
}: Props) {
  const canSubmit =
    !busy &&
    workspaceReady &&
    (!temporaryWorkspacesEnabled || Boolean(workspaceToken));
  const handleKeyDown: KeyboardEventHandler<HTMLTextAreaElement> = (event) => {
    if (event.key !== "Enter" || event.shiftKey) return;
    event.preventDefault();
    if (canSubmit) event.currentTarget.form?.requestSubmit();
  };

  return (
    <div className="composer-dock">
      <form className="question-form" onSubmit={onSubmit}>
        <label className="sr-only" htmlFor="question">
          Ask your documents a question
        </label>
        <textarea
          id="question"
          name="question"
          placeholder="Ask a question about your files…"
          rows={1}
          value={question}
          onChange={(event) => onQuestionChange(event.target.value)}
          onKeyDown={handleKeyDown}
        />
        <div className="question-footer">
          <span className="input-hint">
            Press <kbd>Enter</kbd> to search · <kbd>Shift + Enter</kbd> for a
            new line
          </span>
          <button className="ask-button" type="submit" disabled={!canSubmit}>
            {asking ? "Searching…" : "Ask"}
            <Icon name="search" size={17} />
          </button>
        </div>
      </form>
    </div>
  );
}
