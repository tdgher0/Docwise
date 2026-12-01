import Link from "next/link";
import { API_CONFIGURED } from "@/features/workspace/api-client";
import { Icon } from "@/features/workspace/icons";
import type { ApiStatus } from "@/features/workspace/types";

type Props = {
  documentCount: number;
  apiStatus: ApiStatus;
  workspaceReady: boolean;
  readOnlyDemo: boolean;
  temporaryWorkspacesEnabled: boolean;
  onShare: () => void;
};

export function WorkspaceHeader({
  documentCount,
  apiStatus,
  workspaceReady,
  readOnlyDemo,
  temporaryWorkspacesEnabled,
  onShare,
}: Props) {
  const apiUnavailable = apiStatus === "offline" || apiStatus === "error";
  const status = workspaceReady
    ? readOnlyDemo
      ? "Sample workspace"
      : temporaryWorkspacesEnabled
        ? "Temporary workspace"
        : "Local workspace"
    : !API_CONFIGURED
      ? "API not hosted"
      : apiStatus === "offline"
        ? "API offline"
        : apiStatus === "error"
          ? "API error"
          : "Connecting";

  return (
    <header className="site-header">
      <div className="header-inner">
        <Link className="brand" href="/" aria-label="Docwise home">
          <span className="brand-mark">
            <Icon name="document" size={22} />
          </span>
          <span className="brand-name">Docwise</span>
        </Link>
        <nav className="main-nav" aria-label="Main navigation">
          <a href="#ask">Ask</a>
          <a href="#library">
            Documents <span className="nav-count">{documentCount}</span>
          </a>
          <a href="#history">Conversation</a>
        </nav>
        <div className="header-actions">
          <span
            className={"status-pill" + (apiUnavailable ? " is-offline" : "")}
          >
            <span className="status-dot" />
            {status}
          </span>
          <button className="share-button" type="button" onClick={onShare}>
            <Icon name="share" size={17} />
            <span>Share</span>
          </button>
        </div>
      </div>
    </header>
  );
}
