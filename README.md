# Docwise

Docwise is a document question-answering project. Upload a text-based document, ask a question in plain language, and inspect the source page or passage used for the answer.

**Live project overview:** [https://tdgher0.github.io/Docwise/](https://tdgher0.github.io/Docwise/)

**Important:** GitHub Pages hosts the static project website only. It does not run the FastAPI service, Gemini, uploads, or RAG question answering. Run both services locally to use the complete app.

## How the app works

1. The browser sends an uploaded PDF, DOCX, TXT, or Markdown document to the FastAPI service.
2. The API extracts text, splits it into passages, creates local embeddings, and stores the passages in ChromaDB.
3. A question is embedded and matched against document passages. Docwise uses retrieval and relevance checks to decide what evidence to send to the answer model.
4. The model drafts an answer from the retrieved evidence. Docwise displays the source document and page or passage so the answer can be checked.

The default embedding provider is local Chroma ONNX (`all-MiniLM-L6-v2`). The default answer provider is Gemini; it needs a Gemini API key on the API server. The API also includes Ollama and OpenAI provider options, but the free GitHub Pages site does not host any of them.

## Run the complete app on Windows

### 1. Install prerequisites

- Python 3.11 or newer
- Node.js 20.9 or newer, which includes npm
- Internet access for dependency installation and Gemini answers

After installing Node.js, close and reopen PowerShell so `node` and `npm` are available on `PATH`.

### 2. Install project dependencies

Open PowerShell in the repository folder and run:

```powershell
.\setup.ps1
```

This creates `api\.venv` and installs the locked Python dependencies there. It installs the web dependencies in `web\node_modules` using `npm ci` and creates `api\.env` from `api\.env.example` if the file does not exist. Python and Node use separate dependency managers, so the web packages are not stored inside the Python virtual environment.

### 3. Configure the answer provider

Open the private local API settings file:

```powershell
notepad .\api\.env
```

For Gemini answers, set these values and add your key:

```dotenv
CHAT_PROVIDER=gemini
GEMINI_MODEL=gemini-3.5-flash-lite
GEMINI_API_KEY=put-your-key-here
```

Keep the real key only in `api\.env` or a server-side secret setting. Never put it in frontend code, a `NEXT_PUBLIC_...` variable, GitHub, screenshots, or chat. Review the provider's current limits and billing terms before using a key. The API key is not included in this repository.

### 4. Start the API

Open a PowerShell window in the repository folder and run:

```powershell
.\start-api.ps1
```

Leave that window open. Confirm the API is running by opening [http://127.0.0.1:8000/health](http://127.0.0.1:8000/health). The interactive API reference is [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs).

### 5. Start the website

Open a second PowerShell window in the repository folder and run:

```powershell
.\start-web.ps1
```

Leave that window open and open [http://localhost:3000](http://localhost:3000) in your browser.

### 6. Use Docwise

1. Open **Documents** and choose a PDF, DOCX, TXT, or Markdown (`.md`) file.
2. Ask a question about information in the uploaded document.
3. Read the answer, then check its source page or passage and quote.
4. Remove a document from the Documents section when it is no longer needed.

The default per-file upload limit is 5 MB, and text extraction is limited to 40 pages per document. Scanned PDFs need OCR, which this project does not currently provide. Complex DOCX table layouts may not retain their original structure.

### If the page says “API offline”

The API and website run as separate processes. Check that the first PowerShell window is still running `start-api.ps1`, then open [http://127.0.0.1:8000/health](http://127.0.0.1:8000/health). A healthy response is `{"status":"ok"}`. If you chose another API port, set `NEXT_PUBLIC_API_URL` to that address in `web\.env.local` and restart the website.

## Temporary workspace mode

For an anonymous, short-lived workspace on a **separately hosted API**, set `TEMPORARY_WORKSPACES_ENABLED=true` and `DEMO_READ_ONLY=false` in the API environment. This mode limits a workspace to 3 documents and 15 MB total by default, with a 5 MB per-file limit. Inactive workspaces expire after 10 minutes. Restarting the API clears temporary workspace data. The token in the browser session is a bearer credential; do not share it.

This is not needed for the ordinary local setup. GitHub Pages cannot provide this API mode because it only serves static files.

## Repository layout

```text
api/
  app/                 FastAPI routes, settings, middleware, and services
  evals/               Retrieval and answer evaluation tools and fixtures
  tests/               API settings and behavior tests
  requirements.lock    Locked Python dependencies
  .env.example         Safe local configuration template
web/
  src/app/             Landing page and document workspace routes
  src/features/        Workspace UI, API client, session state, and citations
  src/styles/          Page styles
  package-lock.json    Locked Node.js dependencies
.github/workflows/     CI, retrieval evaluations, and GitHub Pages deployment
setup.ps1              Windows dependency setup
start-api.ps1          Windows FastAPI launcher
start-web.ps1          Windows Next.js launcher
SECURITY.md             Security model, limitations, and vulnerability reporting
```

## Evaluation and code checks

The retrieval evaluations use fictional, synthetic documents and do not need a model API key:

```powershell
cd api
.\.venv\Scripts\python.exe evals\run.py
.\.venv\Scripts\python.exe evals\compare_retrieval.py
```

The optional answer review calls Gemini and can use provider quota:

```powershell
.\.venv\Scripts\python.exe evals\run_answer_review.py
```

Read [api/evals/README.md](api/evals/README.md) for what the metrics mean and their limits. The GitHub workflows run API tests and deterministic retrieval evaluations, and frontend lint, type checking, and a production build. These project-authored synthetic checks are engineering signals, not independent proof of production accuracy.

## GitHub Pages and sharing

The repository is configured to publish the static frontend to [https://tdgher0.github.io/Docwise/](https://tdgher0.github.io/Docwise/). Web changes pushed to `main` run the frontend quality workflow and then deploy when it succeeds. You can share the Pages link on GitHub or LinkedIn. The site shows the project overview and a workspace shell; online document upload and answering require an API deployment that is not part of this free Pages setup.

## Security and privacy

Read [SECURITY.md](SECURITY.md) before using real documents, exposing the API, or reporting a vulnerability. This is a portfolio project and is not currently designed or audited for confidential, regulated, or business-critical data.

Do not commit `.env` files, API keys, `.venv`, `node_modules`, local Chroma indexes, uploaded documents, or generated evaluation reports. The repository `.gitignore` excludes these files. If a key is accidentally published, revoke it with its provider and replace it; removing it from the latest commit alone does not make the exposed key safe.

## License

Docwise is licensed under the MIT License. See [LICENSE](LICENSE).
