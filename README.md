# Docwise

Docwise lets someone upload documents, ask questions about them, and check each answer against its source page.

## What it does

1. The browser uploads a PDF, Word document, text file, or Markdown file.
2. The API extracts and splits the text, then indexes it in ChromaDB.
3. A question searches for relevant passages. The answer service drafts a concise response from those passages.
4. The page shows the source document and page or passage for checking.

The home page is `/`. The app is `/workspace`.

## Project layout

```text
api/
  app/
    routers/       HTTP endpoints grouped by feature
    services/      document, search, workspace, and answer logic
    settings.py    environment configuration
    schemas.py     API request and response models
    observability.py request IDs and privacy-conscious JSON logs
  evals/           retrieval and answer evaluation tools
  tests/           API tests
  .env.example     safe configuration template
web/
  src/app/         Next.js routes and shared page styles
  src/features/    workspace UI, state, types, and helpers
  src/styles/      page-specific styles
  package.json     frontend scripts and dependencies
setup.ps1          installs the local development dependencies
start-api.ps1      starts FastAPI on port 8000 (configurable)
start-web.ps1      starts Next.js on port 3000
```

The API uses FastAPI and ChromaDB. Local text embeddings use Chroma’s ONNX `all-MiniLM-L6-v2` model. Gemini can generate answers when `GEMINI_API_KEY` is configured on the API server. The key must never go into frontend code or GitHub. PDF files must contain selectable text; OCR for scanned pages is not implemented. DOCX tables are flattened into text, so complex layouts may lose structure.

## Run on Windows

Install Python 3.11+ and Node.js 20.9+. Open PowerShell in the project folder and run:

```powershell
.\setup.ps1
```

Create a local API configuration from the safe template if setup did not create one:

```powershell
Copy-Item api\.env.example api\.env
```

Add `GEMINI_API_KEY` to `api\.env` if you want AI-generated answers. Keep that file private. Start the API and website in two PowerShell windows from the project folder:

```powershell
.\start-api.ps1
```

```powershell
.\start-web.ps1
```

Open [http://localhost:3000](http://localhost:3000). The API health page is [http://127.0.0.1:8000/health](http://127.0.0.1:8000/health), and its interactive documentation is [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs). If Windows blocks that port, start the API with `.\start-api.ps1 -Port 8080`, set `NEXT_PUBLIC_API_URL=http://127.0.0.1:8080` in `web/.env.local`, and restart Next.js.

## GitHub CI/CD and deployment

The project is licensed under MIT; see [LICENSE](LICENSE). Commit the source code, lock files, public evaluation fixtures, and `.env.example`. Do not commit `api/.env`, API keys, `.venv`, `node_modules`, Chroma indexes, uploaded files, or eval reports. The root `.gitignore` excludes these local and generated files.

CI runs the API tests and retrieval evaluations, plus frontend lint, type checks, and a production build. The API blueprint uses Render and deploys after checks pass. A successful frontend quality workflow triggers the Cloudflare Pages deployment workflow. The frontend is exported as static files; API requests go directly from the browser to the deployed FastAPI service.

### Deployment setup

1. Push this repository to GitHub and connect it to Render. Create the API service from `render.yaml`; set `GEMINI_API_KEY` and `ALLOWED_ORIGINS` in the Render service environment. `ALLOWED_ORIGINS` must be the deployed Cloudflare Pages origin, such as `https://your-project.pages.dev`.
2. Create a Cloudflare Pages project with the same name you will use for the GitHub variable below. Cloudflare Pages project names are unique, so use the exact name Cloudflare assigns.
3. In GitHub, open **Settings → Secrets and variables → Actions**. Add variables `DOCWISE_API_URL` (the full Render API URL, for example `https://docwise-api.onrender.com`) and `CLOUDFLARE_PAGES_PROJECT_NAME` (the Pages project name).
4. Add secrets `CLOUDFLARE_ACCOUNT_ID` and `CLOUDFLARE_API_TOKEN`. Create a Cloudflare API token with permission to deploy to the selected Pages project. Keep the token in GitHub Secrets; never put it in the repository.
5. Push a commit to `main`. GitHub Actions checks the code, deploys the API after its checks pass, and deploys the website after web quality checks pass.

The hosted demo is intended for sample documents, not confidential or regulated files: visitor workspaces are temporary, and free hosting may sleep or restart.

## Evaluation and quality checks

The original retrieval eval checks evidence and abstention without a model API. A second public, synthetic fixture set compares dense retrieval, a small BM25 baseline, and reciprocal-rank fusion. It includes paraphrases, multi-fact questions, conflicting policy versions, embedded prompt injection, and unsupported questions. These are development benchmarks, not independent expert-reviewed results.

For answer review, the runner sends retrieved passages to Gemini and records the model, prompt version, sources, and reference facts. It verifies quote text against its source, but semantic correctness and faithfulness still require a human to fill in the review scores. See [api/evals/README.md](api/evals/README.md). GitHub Actions run API tests, retrieval evaluations, frontend lint, type checks, and a production build.

Run the retrieval evaluation from PowerShell:

```powershell
cd api
.\.venv\Scripts\python.exe evals\run.py
```

## Known limits

The hosted demo uses temporary workspaces and in-memory rate limits. Request and provider events are emitted as JSON logs without question text, document contents, workspace tokens, or visitor IP addresses. Limits still reset on restart and are not shared between API instances. These features are intended for a small portfolio demonstration, not multi-instance commercial use. Before handling private business data, add authentication, durable shared file/vector storage, a persistent cross-instance rate-limit store, backups, alerting, and a privacy/security review. The request logs are a starting point, not a complete monitoring system.
