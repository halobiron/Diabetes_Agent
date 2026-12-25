# Healthcare AI Risk Console

Local healthcare AI prototype: **model training**, **multi-agent orchestration**, **FastAPI inference**, and a **Next.js dashboard**.

> **Educational prototype only — not medical advice.** Not a medical device. Not clinically validated.

**Repository:** [github.com/adit24dhaya/healthcare-agent-system](https://github.com/adit24dhaya/healthcare-agent-system)

## Local services

| | URL |
|---|-----|
| **Web app (Next.js)** | http://localhost:3000 |
| **API docs (FastAPI)** | http://localhost:8000/docs |
| **API health** | http://localhost:8000/health |

## What this demonstrates

| Layer | What you built |
|-------|----------------|
| **Data & ML** | CDC BRFSS diabetes dataset (253k rows), local training, CV + tuning + calibration |
| **Inference** | FastAPI service with persisted `joblib` artifact and BRFSS feature mapping |
| **AI agents** | Risk scoring, sensitivity explainability, RAG retrieval, memory, safety guardrails; optional LLM text |
| **UI** | Next.js clinical risk console (risk assessment + RAG Q&A) |
| **Runtime** | Local Python and Node.js; Docker Compose for local services |

## Product demo

| Intake | Result |
|--------|--------|
| ![Intake form with a 3D figure that follows the answers](report/images/ui_1.png) | ![Risk level shown as people out of 100, next step, and actions with their published risk reduction](report/images/ui_2a.png) |

| Q&A with citations | Knowledge graph |
|--------------------|-----------------|
| ![Chat answer with numbered sources](report/images/ui_chat.png) | ![Neo4j graph with the evidence used for this profile](report/images/ui_kb.png) |

## Current model metrics

The lifestyle model blends a calibrated MLP (75%) with LightGBM (25%), both trained on BRFSS.
A small logistic step fitted on NHANES 2011–2016 then corrects the estimate using measured
HbA1c and family history.

| Test set | ROC AUC | Recall | Precision |
|----------|---------|--------|-----------|
| BRFSS holdout, before the correction | 0.827 | 80.0% | 30.4% |
| NHANES 2017–March 2020, before the correction | 0.826 | 74% | 35% |
| NHANES 2017–March 2020, after the correction | **0.847** | 83% | 32% |

Full numbers and limits: [`docs/anh_xa_dac_trung_va_nguong_rui_ro.md`](docs/anh_xa_dac_trung_va_nguong_rui_ro.md),
[`artifacts/nhanes_metrics.json`](artifacts/nhanes_metrics.json).

Metrics live in [`artifacts/metrics.json`](artifacts/metrics.json). Local training writes
`artifacts/risk_model.joblib`, `metrics.json`, and `model_card.md`.

### UCI symptom model comparison

Run `python scripts/train_symptom_model.py --compare-only` with PyTorch installed to
evaluate 39 configurations, compare four neural families with two tree models on
shared grouped folds, and check the monotonic residual candidate. This mode
writes experimental results separately and preserves `artifacts/symptom_model.joblib`.

Residual MLP led the initial search (ROC-AUC 0.9632). Across ten further splits
of the same data, MLP and Residual MLP scored 0.9617 and 0.9612 respectively.
The application keeps monotonic HistGradientBoosting. Monotonic Residual MLP
detected 31 of 41 positives on the reused holdout, below the 80% recall threshold.
The [search results](artifacts/uci_dl_comparison.json) include all configurations
and nested cross-validation. The [comparison results](artifacts/uci_dl_resplits.json)
include scores for six models, `monotonicity_checks` for the four neural
ensembles fitted on 251 profiles and `candidate_check` for the model trained
on 150 profiles. The fold models are exported to `artifacts/compared/uci/` first and
scored from those files. See [notebook section 2.2](report/training.ipynb) for the comparison.

### Training notebooks

Every trained model in the comparisons comes from one of these notebooks. Each one exports
its models, reloads the files and only then scores them, shown as charts
(style in `notebooks/charts.py`).

| Notebook | Exports to `artifacts/compared/` |
|---|---|
| [`train_brfss.ipynb`](notebooks/train_brfss.ipynb) | `brfss/`: five baselines, six LightGBM configurations, the selected blend, `scores.json` |
| [`train_uci.ipynb`](notebooks/train_uci.ipynb) | `uci/`: 50 fold models for each of the six compared models, plus the constraint checks |
| [`train_policy.ipynb`](notebooks/train_policy.ipynb) | `policy/`: the Q-learning policy |

`brfss/random_forest.joblib` (84 MB) is not in Git; run `train_brfss.ipynb` once before the
report notebook. The notebooks need PyTorch and the downloaded data, and leave the application models unchanged. Each
notebook asserts that retraining reproduces the model the application uses.

```powershell
.\.venv\Scripts\python.exe -m pip install -r report/requirements-report.txt
.\.venv\Scripts\python.exe -m nbconvert --to notebook --execute --inplace notebooks/train_brfss.ipynb
```

## Architecture

```text
Patient input (Next.js / API)
        │
        ▼
FastAPI  ──►  BRFSS risk model (local artifact)
        │
        ▼
Orchestrator
   ├── MLP feature explainability (sensitivity)
   ├── Safety guardrails + escalation
   ├── KB/RAG (required Neo4j + bge-m3 embeddings, in-memory vector index)
   ├── ChromaDB memory (patient-scoped assessment history and measurement changes)
   ├── Explanation (Gemini optional → rule-based fallback)
   ├── Recommendation (Gemini optional → rule-based fallback)
   └── Q-learning support policy (simulated training; safety rules take precedence)
        │
        ▼
Structured response → UI tabs (Assessment / Evidence / History)
```

The **local demo runs without paid API keys**. Risk scoring, feature drivers, RAG, memory, and safety layers work out of the box; explanation, recommendation and chat answers use built-in fallbacks when no LLM key is set. Set `GEMINI_API_KEY` to have Gemini write them (chat answers are checked against the retrieved passages; the question is sent to Gemini); `LLM_MODEL` overrides the default `gemini-3.5-flash-lite`.

Details: [`docs/architecture.md`](docs/architecture.md)

The result page also shows source-backed BMI and blood-pressure scales, and groups the
questions left unanswered so they can be completed in one go. Answering reruns the
assessment; skipped questions are not asked again for that profile.
See [`docs/hoi_bo_sung_va_thang_do.md`](docs/hoi_bo_sung_va_thang_do.md).

## Tech stack

- **ML:** scikit-learn, LightGBM, pandas, joblib — local training
- **GPU environment:** PyTorch CUDA, verified on the local RTX 5060 Ti; trains the MLP candidate (optional, inference runs on NumPy without torch)
- **Agents:** ChromaDB, local medical knowledge base; optional Gemini for richer text (not required)
- **Backend:** FastAPI, Uvicorn, Docker
- **Frontend:** Next.js 15, TypeScript, Tailwind, TanStack Query
- **Deploy:** Vercel, Heroku, Docker; optional AWS App Runner + Terraform

## Local setup (PowerShell)

### 1. Install dependencies

Use Python 3.11 in `.venv` and Node.js 22 or later. The existing environment from Step 2 can be reused.

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip install -r requirements-cuda.txt
```

### 2. Prepare local data and train

```powershell
.\.venv\Scripts\python.exe scripts/download_training_data.py
.\.venv\Scripts\python.exe scripts/train_diabetes_model.py
```

The dataset is downloaded from the [UCI BRFSS mirror](https://archive.ics.uci.edu/dataset/891/cdc+diabetes+health+indicators)
to `data/train/diabetes_binary_health_indicators_BRFSS2015.csv`. Model outputs go to `artifacts/`.
Both default paths are based on the project directory.
`train_production_model()` trains and calibrates the single-model candidates, then
compares MLP + LightGBM probability blends with MLP weights 0.75, 0.5 and 0.25 when
both dependencies are available. Validation selects the model, blend weight and
threshold before test scoring. If a blend wins, `joblib.dump()` saves the actual
`ProbabilityEnsemble`, including both fitted members, in `risk_model.joblib`.
`metrics.json` records every blend's weights and scores; the model card includes
the selected blend. This is a new training search. The six-configuration LightGBM
experiment behind the checked-in artifact is in `notebooks/train_brfss.ipynb`.
The default acceptance targets remain recall >= 0.8 and precision >= 0.5. If no
candidate meets both, training raises and leaves existing artifacts unchanged;
these targets are configurable with `--minimum-recall` and `--minimum-precision`.

Application startup requires a trained model at `MODEL_ARTIFACT_PATH` (default:
`artifacts/risk_model.joblib`). A missing model produces an initialization error;
the application does not train a replacement from demo data.

The lifestyle estimate is then corrected with `artifacts/nhanes_adjustment.json`, fitted on people
with a measured HbA1c (NHANES 2011-2016) and tested once on NHANES 2017-March 2020:

```powershell
.\.venv\Scripts\python.exe scripts/download_nhanes.py
.\.venv\Scripts\python.exe scripts/calibrate_with_nhanes.py
.\.venv\Scripts\python.exe scripts/calibrate_with_nhanes.py --final-test
```

The correction belongs to one model version, and the application does not start without it. After
retraining, delete `artifacts/nhanes_metrics.json` (while it holds a final test the script refuses to
run) and run the last two commands again. The 2017-2020 sample is then no longer an unseen test.

### 3. Configure environment

```powershell
Copy-Item .env.example .env
Copy-Item web/.env.example web/.env.local
```

Neo4j is required at application startup. Set `NEO4J_PASSWORD` in `.env`, start
`docker compose up -d neo4j`, and load the knowledge base following
[the Neo4j setup guide](docs/neo4j_kb.md). Startup errors do not fall back to JSON;
Load the versioned seed `artifacts/kb_diabet.cypher`; Neo4j is the source of truth for entities,
relations and evidence. `python scripts/collect_corpus.py` refreshes sources and evidence passages from
web/PDF while keeping the curated entities and relations already in Neo4j. Application requests,
RAG evaluation, integration tests and the report notebook all read the processed knowledge from Neo4j.

### 4. Run API + Next.js UI

**Terminal 1 — API:**

```powershell
.\.venv\Scripts\python.exe -m uvicorn api.app:app --reload --env-file .env
```

**Terminal 2 — Web UI:**

```powershell
cd web
npm ci
npm run dev
```

Open **http://localhost:3000**.

### Docker (all services)

```bash
docker compose up --build
```

| Service | URL |
|---------|-----|
| Next.js console | http://localhost:3000 |
| FastAPI | http://localhost:8000 |
| API docs | http://localhost:8000/docs |

## API

| Endpoint | Description |
|----------|-------------|
| `GET /health`, `GET /v1/health` | Health check |
| `POST /v1/predict` | Full multi-agent analysis |
| `POST /v1/predict/summary` | Condensed triage output |
| `GET /v1/history` | Assessment history; filter by `patient_id`, `limit` (1–100) |
| `GET /v1/patients/{patient_id}` | Latest editable input snapshot for the profile; 404 if absent, 503 if storage is unavailable |

Example:

```bash
curl -s http://127.0.0.1:8000/health
```

Optional auth: `REQUIRE_API_TOKEN=true` and `Authorization: Bearer <API_TOKEN>`.

### Patient memory (ChromaDB)

`POST /v1/predict` accepts an optional `patient_id` (1–64 ASCII letters, digits, dots,
underscores or hyphens, starting with a letter or digit). Omit it or leave it blank to
create a new profile with a short code such as `HS-7K3P9W2M6Q`. Existing IDs are unchanged
and still accepted. New codes use random characters without `0`, `1`, `I`, or `O` and
are checked against stored IDs before use. The response returns `patient_id`, `assessment_id`, `memory_saved`
and structured `memory_context`. Reuse that exact profile ID for later assessments:

```json
{"patient_id": "demo-001", "age": 50, "bmi": 30, "bp": 130}
```

Submit again with the same ID and changed measurements, e.g. BMI 28 and BP 125.
MemoryAgent filters Chroma metadata by `patient_id`, counts prior assessments and returns
the five most recent, with measurement changes against the latest. The **Lịch sử** tab
shows the profile ID, measurement comparison, probability difference and previous records.
Probabilities are compared only for the same known model version; differences do not
confirm clinical improvement or disease progression. Both advice agents receive the same
history through a shared formatter, including their built-in fallbacks. Save the profile
ID to reuse it after reloading; clear the ID
field or enter another ID when assessing someone else. Existing records remain intact; records
without a profile ID are never automatically linked to a new patient. The existing
Chroma collection and embedding format are retained; history lookup uses metadata.

On the intake form, enter an ID and press Enter or leave the field to load the latest
saved inputs. The form opens directly for editing; change only what needs updating,
then submit from any step. Switching IDs clears the previous patient's values.
A late lookup response cannot replace a newer selection. Leave the ID empty for a new profile.
Loading a profile does not run the model or save another assessment.

New assessments preserve the original request alongside the prepared model input.
Existing `patient_json` records are converted to editable request fields on read:
numeric booleans and sex are normalized, legacy field aliases are mapped, and imputed
optional values remain unknown. BMI-only profiles keep their BMI without inventing a
height or weight. The profile endpoints use the same optional token auth as prediction/history.

`GET /v1/history?patient_id=demo-001&limit=25` returns only that profile's assessments.
Profile IDs identify records; they are not authentication credentials or per-patient
access controls. A failed history read returns `memory_context.status: unavailable`;
a failed write returns `memory_saved: false`. The decision audit log includes
`patient_id`, `assessment_id` and `memory_saved` for tracing each assessment.

## Local paths

| Path | Contents |
|------|----------|
| `data/train/diabetes_binary_health_indicators_BRFSS2015.csv` | Full training dataset |
| `models/training_pipeline.py` | Training pipeline |
| `artifacts/` | Model, metrics and model card |
| `data/chroma/` | ChromaDB patient assessment history (KB evidence is indexed separately) |
| `data/corpus/sources.json` | Source manifest for refreshing evidence passages in Neo4j |
| `data/eval/rag_retrieval_questions.json` | Labeled RAG evaluation questions |
| Neo4j (`NEO4J_URI`, `NEO4J_DATABASE`) | Processed knowledge for the application, evaluation, integration tests and reports |
| `artifacts/kb_diabet.cypher` | Cypher script to populate or restore the Neo4j knowledge base |
| `logs/` | Decision logs and runtime checks |

See [data/README.md](data/README.md) for the data lifecycle and commands.

## Project structure

```text
healthcare-agent-system/
├── agents/           # Orchestrator, explainer, recommender, retriever
├── api/              # FastAPI app
├── artifacts/        # Local model, metrics.json, model_card.md
├── data/             # corpus/, train/, eval/, ChromaDB
├── models/           # RiskModel + local training pipeline
├── notebooks/        # Train and export every compared model
├── web/              # Next.js production UI
├── infra/aws/        # Terraform (App Runner + ECR)
├── scripts/          # Download data, train, evaluate locally
└── tests/            # Automated tests
```

## Development

```bash
.venv/bin/ruff format .
.venv/bin/ruff check .
.venv/bin/pytest -q

cd web && npm run lint && npm run typecheck && npm run build
```

## Security & disclaimer

- See [`docs/security.md`](docs/security.md) for PII and hardening notes.
- Decision audit log: `logs/decisions.jsonl`
- This system must not be used as the sole basis for clinical decisions.

## License

MIT or Apache-2.0 — choose before public release.
