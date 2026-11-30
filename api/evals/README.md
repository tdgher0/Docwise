# Retrieval and answer evaluations

## Local retrieval checks

The default retrieval eval uses the fictional handbook in `sample_data/` and an in-memory Chroma index. It checks expected evidence, expected pages when provided, and abstention without calling a language-model API:

```powershell
.\.venv\Scripts\python.exe evals\run.py
```

## Retrieval strategy comparison

A separate 23-question evaluation set uses the committed fictional handbook and synthetic TXT and DOCX documents under `evals/fixtures/`. It compares Docwise's application route (including DOCX overview and typo correction), dense search, BM25 keyword search, and reciprocal-rank fusion (hybrid). The set includes paraphrased and multi-fact questions, policy versions, DOCX overview questions, a misspelled overview question, unsupported questions, and an injected instruction embedded in a document:

```powershell
.\.venv\Scripts\python.exe evals\compare_retrieval.py
.\.venv\Scripts\python.exe evals\compare_retrieval.py --json
```

The comparison reports macro evidence recall@k, hit rate, MRR@k, and nDCG@k for answerable questions. It does not select an abstention threshold or judge generated answers. The expected answers and evidence were written for this portfolio project and still need review by an independent person. Treat these metrics as engineering signals, not a claim of general RAG quality.

On the current 23-case fixture set at k=5, all four strategies reached 1.000 evidence recall and hit rate. Docwise's application route measured 0.972 MRR and 0.979 nDCG; dense search measured 0.935 and 0.947, BM25 0.972 and 0.973, and hybrid 0.944 and 0.958. The application route is evaluated separately because its overview handling is not the same ranking task as top-k passage search. This synthetic set does not establish production accuracy or independent answer quality. The command saves the full per-case report to `evals/reports/retrieval-comparison-latest.json`, which Git ignores.

## Optional local PDF retrieval check

A separate set for the `IP MSE.pdf` document remains local and is not included in Git. To run it, provide your local document path:

```powershell
.\.venv\Scripts\python.exe evals\run.py `
  --document "<path-to-your-IP-MSE-PDF>" `
  --source-name "IP MSE.pdf" `
  --dataset evals\datasets\ip_mse.json
```

## Answer quality review

The answer review uses the fictional public fixtures by default and requires `GEMINI_API_KEY` in `api/.env`. It sends retrieved passages to Gemini. The report stores the model, embedding model, prompt version, references, and outputs, and is ignored by Git:

```powershell
.\.venv\Scripts\python.exe evals\run_answer_review.py
```

To use other files, repeat `--document` for each file. `--source-name` may be used with one file only. The report verifies that proposed quotations are exact text from retrieved passages. This **does not prove** that every paraphrased claim is supported. Read each case and complete its manual correctness, faithfulness, relevance, and quote-support scores before accepting a prompt or model change. The generated answer is not a gold label, and no automatic LLM judge is treated as ground truth.

The answer review does not run in CI because it requires a secret and consumes provider quota. CI runs the deterministic retrieval comparisons and API tests.

## Evaluation limits

The public fixture set is small, synthetic, English-only, text-extractable, and authored alongside the implementation. It does not represent real-world distribution, scanned PDFs, complex tables, OCR, multilingual files, answer latency/cost, provider availability, or independently adjudicated answer correctness. Keep an untouched external holdout before claiming measured quality.
