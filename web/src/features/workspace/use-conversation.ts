import { useEffect, useRef, useState, type FormEvent } from "react";
import { apiUrl } from "./api-client";
import type { ChatTurn, Citation } from "./types";

const HISTORY_KEY = "knowledge-hub-chat-history";

export function useConversation(
  workspaceToken: string,
  setMessage: (message: string) => void,
) {
  const [question, setQuestion] = useState("");
  const [currentQuestion, setCurrentQuestion] = useState("");
  const [history, setHistory] = useState<ChatTurn[]>([]);
  const [historyLoaded, setHistoryLoaded] = useState(false);
  const [asking, setAsking] = useState(false);
  const [updatingTurnId, setUpdatingTurnId] = useState<string | null>(null);
  const conversationEnd = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const timer = window.setTimeout(() => {
      try {
        const saved = window.sessionStorage.getItem(HISTORY_KEY);
        if (saved) {
          const parsed: unknown = JSON.parse(saved);
          if (Array.isArray(parsed)) setHistory(parsed as ChatTurn[]);
        }
      } catch {
        setHistory([]);
      }
      setHistoryLoaded(true);
    }, 0);
    return () => window.clearTimeout(timer);
  }, []);

  useEffect(() => {
    if (historyLoaded)
      window.sessionStorage.setItem(HISTORY_KEY, JSON.stringify(history));
  }, [history, historyLoaded]);

  useEffect(() => {
    conversationEnd.current?.scrollIntoView({
      behavior: "smooth",
      block: "end",
    });
  }, [history.length, asking]);

  async function requestAnswer(
    askedQuestion: string,
    turnId?: string,
  ): Promise<boolean> {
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
      if (!response.ok) {
        throw new Error(
          response.status === 401
            ? "Your temporary workspace expired after 10 minutes without activity. Refresh the page to start a new one."
            : (payload.detail ?? "Search failed. Try again."),
        );
      }
      const answerText = payload.answer ?? "";
      const answerSources = (payload.sources ?? []) as Citation[];
      window.setTimeout(
        () =>
          conversationEnd.current?.scrollIntoView({
            behavior: "smooth",
            block: "end",
          }),
        80,
      );
      setHistory((current) =>
        turnId
          ? current.map((turn) =>
              turn.id === turnId
                ? {
                    ...turn,
                    question: askedQuestion,
                    answer: answerText,
                    sources: answerSources,
                  }
                : turn,
            )
          : [
              {
                id: `${Date.now()}`,
                question: askedQuestion,
                answer: answerText,
                sources: answerSources,
              },
              ...current,
            ],
      );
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

  function removeDocumentSources(sourceId: string) {
    setHistory((current) =>
      current.map((turn) => ({
        ...turn,
        sources: turn.sources.filter(
          (citation) => citation.source_id !== sourceId,
        ),
      })),
    );
  }

  return {
    question,
    setQuestion,
    currentQuestion,
    history,
    setHistory,
    updatingTurnId,
    asking,
    conversationEnd,
    askQuestion,
    updateQuestion,
    removeDocumentSources,
    clearHistory: () => setHistory([]),
  };
}
