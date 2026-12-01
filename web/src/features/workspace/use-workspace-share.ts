import { useEffect, useRef, useState } from "react";
import QRCode from "qrcode";

export function useWorkspaceShare(setMessage: (message: string) => void) {
  const [shareOpen, setShareOpen] = useState(false);
  const [shareUrl, setShareUrl] = useState("");
  const [shareCopied, setShareCopied] = useState(false);
  const [qrError, setQrError] = useState("");
  const qrCanvas = useRef<HTMLCanvasElement>(null);
  const shareCloseButton = useRef<HTMLButtonElement>(null);

  function openShare() {
    setShareUrl(`${window.location.origin}${window.location.pathname}`);
    setShareCopied(false);
    setQrError("");
    setShareOpen(true);
  }

  useEffect(() => {
    if (!shareOpen) return;
    shareCloseButton.current?.focus();
    if (!qrCanvas.current) return;
    void QRCode.toCanvas(qrCanvas.current, shareUrl, {
      width: 216,
      margin: 2,
      errorCorrectionLevel: "H",
      color: { dark: "#183a32", light: "#ffffff" },
    }).catch(() =>
      setQrError("Could not create the QR code. You can still copy the link."),
    );
  }, [shareOpen, shareUrl]);

  async function copyShareLink() {
    if (!shareUrl) return;
    try {
      await navigator.clipboard.writeText(shareUrl);
      setShareCopied(true);
      window.setTimeout(() => setShareCopied(false), 2200);
    } catch {
      setMessage(
        "Clipboard access is blocked by this browser. Select and copy the address in the share window.",
      );
    }
  }

  function downloadQrCode() {
    const canvas = qrCanvas.current;
    if (!canvas) return;
    const download = document.createElement("a");
    download.download = "docwise-qr.png";
    download.href = canvas.toDataURL("image/png");
    download.click();
  }

  return {
    shareOpen,
    setShareOpen,
    shareUrl,
    shareCopied,
    qrError,
    qrCanvas,
    shareCloseButton,
    openShare,
    copyShareLink,
    downloadQrCode,
  };
}
