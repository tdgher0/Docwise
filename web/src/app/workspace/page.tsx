"use client";

import { useWorkspace } from "@/features/workspace/use-workspace";
import { ConversationPanel } from "./components/conversation-panel";
import { DocumentsSidebar } from "./components/documents-sidebar";
import { PrintSession, ShareDialog } from "./components/share-dialog";
import { WorkspaceHeader } from "./components/workspace-header";
import "./workspace-layout.css";
import "./conversation.css";
import "./workspace-responsive.css";
import "./share-dialog.css";

export default function WorkspacePage() {
  const workspace = useWorkspace();
  const retryConnection = () => {
    workspace.setMessage("");
    workspace.setApiStatus("connecting");
    workspace.setConnectionAttempt((attempt) => attempt + 1);
  };

  return (
    <main className="app-shell workspace-shell" id="home">
      <WorkspaceHeader
        documentCount={workspace.documents.length}
        apiStatus={workspace.apiStatus}
        workspaceReady={workspace.workspaceReady}
        readOnlyDemo={workspace.readOnlyDemo}
        temporaryWorkspacesEnabled={workspace.temporaryWorkspacesEnabled}
        onShare={workspace.openShare}
      />
      <div className="content-wrap workspace-wrap">
        <div className="workspace-layout">
          <DocumentsSidebar
            documents={workspace.documents}
            readOnlyDemo={workspace.readOnlyDemo}
            temporaryWorkspacesEnabled={workspace.temporaryWorkspacesEnabled}
            uploadLimits={workspace.uploadLimits}
            uploading={workspace.uploading}
            uploadDisabled={workspace.uploadDisabled}
            fileInput={workspace.fileInput}
            onUpload={workspace.uploadFile}
            onDelete={(sourceId) => void workspace.deleteDocument(sourceId)}
          />
          <ConversationPanel
            history={workspace.history}
            updatingTurnId={workspace.updatingTurnId}
            currentQuestion={workspace.currentQuestion}
            asking={workspace.asking}
            busy={workspace.busy}
            documents={workspace.documents}
            apiStatus={workspace.apiStatus}
            message={workspace.message}
            question={workspace.question}
            workspaceReady={workspace.workspaceReady}
            temporaryWorkspacesEnabled={workspace.temporaryWorkspacesEnabled}
            workspaceToken={workspace.workspaceToken}
            conversationEnd={workspace.conversationEnd}
            onQuestionChange={workspace.setQuestion}
            onAsk={workspace.askQuestion}
            onRetry={retryConnection}
            onUpdateQuestion={workspace.updateQuestion}
            onSetQuestion={workspace.setQuestion}
            onClearHistory={workspace.clearHistory}
          />
        </div>
      </div>

      {workspace.shareOpen && (
        <ShareDialog
          shareUrl={workspace.shareUrl}
          shareCopied={workspace.shareCopied}
          qrError={workspace.qrError}
          historyCount={workspace.history.length}
          qrCanvas={workspace.qrCanvas}
          closeButton={workspace.shareCloseButton}
          onClose={() => workspace.setShareOpen(false)}
          onCopy={() => void workspace.copyShareLink()}
          onDownloadQr={workspace.downloadQrCode}
        />
      )}
      <PrintSession history={workspace.history} />
    </main>
  );
}
