# Security policy

## Project status

Docwise is a portfolio and learning project. It has useful safeguards, but it has **not** had an independent security audit and is not approved for confidential, regulated, or business-critical information. The public [GitHub Pages site](https://tdgher0.github.io/Docwise/) is static; it does not run the API or accept documents. The security notes below describe the source code when the API is run locally or separately hosted.

## Reporting a vulnerability

Please do not publish exploit details, API keys, personal data, or sensitive documents in a public issue or discussion. If GitHub's **Report a vulnerability** option is available under this repository's **Security** tab, use that private reporting flow. Otherwise, contact the repository maintainer through their GitHub profile and ask for a private channel. Include the affected file or endpoint, impact, and safe reproduction steps. Do not include real documents, credentials, or other people's data.

There is no paid bug bounty or guaranteed response time. Please allow the maintainer time to investigate before making technical details public.

## Current safeguards

- The API listens on `127.0.0.1` when started with the supplied local Windows script.
- Allowed web origins and request hostnames use explicit lists; wildcard values are rejected. Production settings require HTTPS origins and reject the local development hostnames.
- Uploads are restricted to PDF, DOCX, TXT, and Markdown, with a 5 MB default per-file limit. The API also limits request-body size and simultaneous upload processing.
- PDF and DOCX content is checked before extraction. DOCX expanded archive size is bounded. Text files must be valid UTF-8.
- Default document processing limits include 40 pages, 250,000 characters, and 300 chunks per document. Temporary workspaces default to 3 documents and 15 MB total.
- Temporary workspace tokens are generated with the browser crypto API. The API stores a hash of each token in memory, and removes inactive workspace data after 10 minutes by default. Temporary workspace data is cleared when the API process restarts.
- Public demo question and upload limits are applied in memory. They reset when the API restarts and are not shared between API instances.
- The API sends common response security headers. HSTS is added in production mode.
- Application request logs include request IDs, method, path, status, and duration, but the application logger does not intentionally log question text, document contents, workspace tokens, or visitor IP addresses. Hosting providers or reverse proxies may keep separate access logs under their own policies.
- Retrieved document passages are explicitly treated as untrusted evidence in the answer prompt to reduce prompt-injection risk. This is a mitigation, not a guarantee that prompt injection or incorrect answers are impossible.

## Important limitations and data handling

- The API has no user login or account-level authorization. In the default non-temporary mode, documents are stored in one local collection. Do not expose that mode to the public internet.
- Temporary workspaces are anonymous, process-local demo workspaces, not durable tenant isolation. A workspace token acts like a password for that workspace while it remains active. Anyone who obtains the token may be able to access its workspace until it expires.
- Temporary data cleanup is application-level deletion, not a promise of secure erasure from disks, backups, host snapshots, or provider storage.
- Local ChromaDB and uploaded files are not encrypted by this application. They are written under the configured `CHROMA_PATH` and `UPLOADS_PATH` (defaults are beneath `api/data/`). Protect the machine and its backups.
- With `CHAT_PROVIDER=gemini`, the question and retrieved passages are sent to Google's Gemini API to draft an answer. With `EMBEDDING_PROVIDER=openai`, document text is sent to OpenAI to create embeddings. Review the selected provider's current terms and data controls before sending any sensitive content. Local embeddings do not send text to a hosted embedding provider. Ollama answering runs against the configured local Ollama service.
- The API's in-memory request limits are not a substitute for a shared rate limiter, firewall, authentication, abuse monitoring, or denial-of-service protection.
- File type checks and parser limits reduce some risks but do not replace malware scanning or sandboxed document parsing. Scanned PDF OCR is not included.
- CORS controls browser cross-origin behavior; it is not authentication and does not prevent direct API requests from scripts or other clients.

## Safe local use

1. Keep real keys in the ignored local file `api/.env` or in the API host's secret manager. Never put secrets in `web/.env.local`, any `NEXT_PUBLIC_...` variable, source control, logs, screenshots, or public discussions.
2. Do not commit `api/.env`, uploaded files, Chroma data, virtual environments, `node_modules`, or evaluation reports. The repository `.gitignore` excludes these local artifacts.
3. Use fictional or non-sensitive sample files while evaluating the project. Remove documents when finished and protect or delete local `api/data/` files if they contain material you should not retain.
4. If a key is exposed, revoke it with the provider immediately and replace it. Deleting it from the latest version of a file does not invalidate an exposed key.

## Before exposing a separately hosted API

The supplied API is not hosted by GitHub Pages. If you choose to deploy it elsewhere, do not expose the default persistent, unauthenticated mode. Use an explicit HTTPS `ALLOWED_ORIGINS` list and the API host in `ALLOWED_HOSTS`; keep `ENVIRONMENT=production`; configure either `DEMO_READ_ONLY=true` or `TEMPORARY_WORKSPACES_ENABLED=true` (production settings require exactly one); store `GEMINI_API_KEY` as a server-side secret; and review storage, logging, provider data handling, rate limits, backups, and deletion behavior for that host. These settings checks do not turn the project into an audited or fully production-ready multi-tenant service.
