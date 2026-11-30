import Link from "next/link";

const steps = [
  {
    number: "01",
    title: "Add your files",
    detail: "Upload a PDF, Word document, text file or Markdown note.",
    icon: "document",
  },
  {
    number: "02",
    title: "Ask in plain language",
    detail: "Type the question the way you would ask a colleague.",
    icon: "question",
  },
  {
    number: "03",
    title: "Check the answer",
    detail: "Read a concise answer, then open the cited page or passage.",
    icon: "cite",
  },
];

const pipeline = [
  ["01", "Ingest", "PDF, DOCX, TXT, Markdown", "Text extraction · validation"],
  ["02", "Index", "Clean text → overlapping chunks", "ChromaDB · MiniLM embeddings"],
  ["03", "Retrieve", "Question → ranked passages", "Dense similarity · distance gate"],
  ["04", "Answer", "Passages → grounded draft", "Gemini when configured · source citations"],
];

const stack = [
  ["Web", "Next.js · React · TypeScript", "Responsive product UI"],
  ["API", "Python · FastAPI · Pydantic", "Validated endpoints and upload limits"],
  ["Retrieval", "ChromaDB · ONNX MiniLM", "Local embeddings; no embedding API key"],
  ["Generation", "Google Gemini API", "Optional answer generation from evidence"],
  ["Quality", "unittest · retrieval evals · CI", "Regression checks and human answer review"],
];

function BrandMark() {
  return (
    <span className="brand-mark" aria-hidden="true">
      <svg viewBox="0 0 24 24" fill="none">
        <path d="M7 3.75h7l4.25 4.5v12A.75.75 0 0 1 17.5 21h-10a.75.75 0 0 1-.75-.75V4.5A.75.75 0 0 1 7.5 3.75Z" />
        <path d="M14 4v5h4M9 13h6m-6 3.5h6" />
      </svg>
    </span>
  );
}

function StepIcon({ name }: { name: string }) {
  if (name === "document") {
    return <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M7 3.75h7l4.25 4.5v12A.75.75 0 0 1 17.5 21h-10a.75.75 0 0 1-.75-.75V4.5A.75.75 0 0 1 7.5 3.75Z" /><path d="M14 4v5h4M9 13h6m-6 3.5h6" /></svg>;
  }
  if (name === "question") {
    return <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 5.5A2.5 2.5 0 0 1 6.5 3h11A2.5 2.5 0 0 1 20 5.5v8a2.5 2.5 0 0 1-2.5 2.5H10l-5 4v-6.5a2.5 2.5 0 0 1-1-2Z" /><path d="M9.5 8.7a2.55 2.55 0 1 1 4.55 1.6c-.8.9-2.05 1.25-2.05 2.45m.01 2.2h.01" /></svg>;
  }
  return <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M5 4.5h14v15H5zM8 8h8M8 11.5h5" /><path d="m8 16 1.7 1.7L16.5 11" /></svg>;
}

export default function Home() {
  return (
    <main className="landing-shell">
      <header className="site-header landing-header">
        <div className="header-inner landing-header-inner">
          <Link className="brand" href="/" aria-label="Docwise home">
            <BrandMark />
            <span className="brand-name">Docwise</span>
          </Link>
          <nav className="landing-nav" aria-label="Main navigation">
            <a href="#workflow">How it works</a>
            <a href="#codebase">Codebase</a>
            <a href="#technology">Stack</a>
            <a href="#evaluation">Evaluation</a>
          </nav>
          <Link className="landing-nav-cta" href="/workspace">
            Open workspace <span aria-hidden="true">↗</span>
          </Link>
        </div>
      </header>

      <div className="landing-content">
        <section className="landing-hero" aria-labelledby="landing-title">
          <div className="landing-hero-copy">
            <p className="landing-kicker">DOCWISE · RAG PROJECT</p>
            <h1 id="landing-title">A document question answering system you can inspect.</h1>
            <p className="landing-intro">
              Docwise retrieves evidence from your files, drafts an answer from those passages, and shows the source location. This page explains the product, its codebase, and how its retrieval is evaluated.
            </p>
            <div className="landing-actions">
              <Link className="landing-primary" href="/workspace">
                Open the workspace <span aria-hidden="true">→</span>
              </Link>
              <a className="landing-secondary" href="#workflow">Explore the system</a>
            </div>
            <p className="landing-format-note">PDF · DOCX · TXT · Markdown &nbsp; / &nbsp; source-grounded answers</p>
          </div>

          <aside className="answer-preview" aria-label="Example answer with a source">
            <div className="preview-topline">
              <span>ANSWER WITH TRACEABLE EVIDENCE</span>
              <span className="preview-dot" aria-hidden="true" />
            </div>
            <p className="preview-question">How much paid leave is available?</p>
            <p className="preview-answer">Eligible employees can take up to twelve weeks of paid parental leave.</p>
            <div className="preview-citation">
              <BrandMark />
              <span><strong>Employee handbook</strong><small>Page 1</small></span>
              <span className="citation-check" aria-label="Source included">✓</span>
            </div>
          </aside>
        </section>

        <section className="workflow-section" id="workflow" aria-labelledby="workflow-title">
          <div className="workflow-heading">
            <p className="landing-kicker">THE USER JOURNEY</p>
            <h2 id="workflow-title">From a file to a sourced answer.</h2>
            <p>Use a temporary workspace to upload text-based documents, ask questions, and inspect where an answer came from.</p>
          </div>
          <div className="workflow-list">
            {steps.map((step, index) => (
              <article className="workflow-step" key={step.number}>
                <div className="workflow-step-top">
                  <span className="workflow-icon"><StepIcon name={step.icon} /></span>
                  <span className="workflow-number">{step.number}</span>
                </div>
                <h3>{step.title}</h3>
                <p>{step.detail}</p>
                {index < steps.length - 1 && <span className="workflow-connector" aria-hidden="true">→</span>}
              </article>
            ))}
          </div>
        </section>

        <section className="technical-section" id="architecture" aria-labelledby="architecture-title">
          <div className="technical-heading">
            <p className="landing-kicker">SYSTEM DESIGN</p>
            <h2 id="architecture-title">A retrieval pipeline with evidence at every step.</h2>
            <p>The browser sends a question and workspace identifier to FastAPI. The API retrieves relevant chunks from Chroma, applies a relevance threshold, and sends accepted evidence to Gemini when configured.</p>
          </div>
          <ol className="pipeline" aria-label="Document question answering pipeline">
            {pipeline.map(([number, title, detail, implementation]) => (
              <li className="pipeline-step" key={number}>
                <span className="pipeline-number">{number}</span><h3>{title}</h3><p>{detail}</p><small>{implementation}</small>
              </li>
            ))}
          </ol>
          <div className="design-notes">
            <article><h3>Grounding and abstention</h3><p>The answer prompt limits responses to retrieved context. A distance threshold rejects weak matches; unsupported questions should receive an abstention instead of a guess.</p></article>
            <article><h3>Traceable sources</h3><p>Each returned passage carries its document and page or passage location. Review the cited source because retrieval and generation can still miss context.</p></article>
            <article><h3>Request privacy</h3><p>Structured request logs omit question text, document contents, workspace tokens, and visitor IP addresses. Logs are operational signals, not visitor analytics.</p></article>
          </div>
        </section>

        <section className="technical-section codebase-section" id="codebase" aria-labelledby="codebase-title">
          <div className="technical-heading">
            <p className="landing-kicker">REPOSITORY MAP</p>
            <h2 id="codebase-title">Where the work lives in the code.</h2>
            <p>The folders follow the main responsibilities: interface, API behavior, retrieval, and quality checks.</p>
          </div>
          <div className="codebase-grid">
            <article className="codebase-card">
              <h3><span>01</span> Web application</h3>
              <pre aria-label="Web source tree"><code>{`web/src/
-- app/                  routes and page layout
|   +-- page.tsx         project overview
|   +-- workspace/       document workspace
-- features/workspace/   API, state, citations
-- styles/               overview page styles`}</code></pre>
              <p>Next.js renders the overview as a lightweight page. The workspace feature owns upload, search, session state, and source display.</p>
            </article>
            <article className="codebase-card">
              <h3><span>02</span> RAG API</h3>
              <pre aria-label="API source tree"><code>{`api/app/
-- routers/              HTTP endpoints
-- services/
|   +-- documents.py     parsing and chunking
|   +-- retrieval.py     ranking and routing
|   +-- vector_store.py  Chroma and embeddings
|   +-- answer_generation.py
|   +-- workspaces.py    temporary session lifecycle
-- settings.py           environment config
-- schemas.py             API data contracts`}</code></pre>
              <p>FastAPI routes validate requests and delegate document, workspace, retrieval, and answer work to separate services.</p>
            </article>
            <article className="codebase-card">
              <h3><span>03</span> Quality and operations</h3>
              <pre aria-label="Evaluation and deployment source tree"><code>{`api/evals/               retrieval and answer reviews
api/tests/               API and service checks
.github/workflows/       CI quality runs
start-api.ps1            local API startup
start-web.ps1            local web startup`}</code></pre>
              <p>Deterministic retrieval checks run without a model key. Answer review uses synthetic documents and needs a human to score meaning and faithfulness.</p>
            </article>
          </div>
        </section>

        <section className="technical-section stack-section" id="technology" aria-labelledby="technology-title">
          <div className="technical-heading"><p className="landing-kicker">IMPLEMENTATION</p><h2 id="technology-title">The stack, and why each part is here.</h2></div>
          <div className="stack-table" role="list">
            {stack.map(([layer, tools, purpose]) => (
              <article className="stack-row" role="listitem" key={layer}><h3>{layer}</h3><p><strong>{tools}</strong><span>{purpose}</span></p></article>
            ))}
          </div>
        </section>

        <section className="technical-section evaluation-section" id="evaluation" aria-labelledby="evaluation-title">
          <div className="technical-heading">
            <p className="landing-kicker">QUALITY &amp; LIMITS</p>
            <h2 id="evaluation-title">Measured on a small synthetic benchmark.</h2>
            <p>On 23 authored synthetic cases, the application route found the expected evidence in the top five for all answerable questions. These results describe this fixture set, not general production accuracy.</p>
          </div>
          <div className="evaluation-grid">
            <article><span>23</span><h3>Authored cases</h3><p>Paraphrases, multi-fact questions, policy versions, DOCX overviews, typos, injection, and unsupported questions.</p></article>
            <article><span>1.00</span><h3>Recall@5 · 18 answerable</h3><p>Expected evidence appeared in the top five for each answerable question. Five unsupported cases are excluded from ranking scores; a separate local eval checks abstention.</p></article>
            <article><span>0.979</span><h3>Application route nDCG@5</h3><p>Ranking score on this small fixture set. Answer correctness and faithfulness still require human review.</p></article>
          </div>
          <p className="limits-note"><strong>Current boundaries:</strong> local Chroma storage is not shared across server instances; in-memory limits reset on restart. Scanned PDFs need OCR (not included). Production use needs durable storage, shared rate limits, monitoring, and a privacy review.</p>
        </section>

        <section className="about-strip" id="about" aria-label="About Docwise">
          <div>
            <h2>Try the system with your own files.</h2>
            <p>Temporary uploads are cleared after ten minutes without activity. Use non-sensitive documents and check every cited source.</p>
          </div>
          <Link className="about-link" href="/workspace">Try Docwise <span aria-hidden="true">→</span></Link>
        </section>

        <footer className="landing-footer">
          <Link className="brand" href="/" aria-label="Docwise home">
            <BrandMark /><span className="brand-name">Docwise</span>
          </Link>
          <span>Source-grounded document Q&amp;A · synthetic evaluation data</span>
          <Link href="/workspace">Open workspace</Link>
        </footer>
      </div>
    </main>
  );
}
