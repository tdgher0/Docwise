import type { Metadata } from "next";
import type { ReactNode } from "react";
import "./globals.css";
import "../styles/landing.css";
import "./workspace/workspace.css";

export const metadata: Metadata = {
  title: "Docwise | Document RAG, architecture and evaluation",
  description: "Explore Docwise, a document RAG project: how retrieval and grounded answers work, where the code lives, its technology stack, and evaluation results.",
};

export default function RootLayout({
  children,
}: Readonly<{ children: ReactNode }>) {
  return (
    <html lang="en" data-scroll-behavior="smooth">
      <body>{children}</body>
    </html>
  );
}
