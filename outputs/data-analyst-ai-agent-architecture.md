# Data Analyst AI Agent

## Product brief and technical architecture

**Purpose:** Turn a user's question about a dataset into a verifiable analysis, with the query, result, and chart available alongside the explanation.

**Recommended first release:** A web app where a user uploads a CSV or Excel file, reviews the detected columns and data quality, and asks questions in natural language. The agent uses a language model to plan and explain work; deterministic application tools profile and query the data.

**Recommended implementation path:** Build a small local MVP first, then add managed storage, background workers, accounts, and database connectors when the workflow is proven.

---

## 1. What the product is

A data analyst AI agent is an interactive analysis assistant connected to a defined dataset. It translates a question into a sequence of bounded actions: inspect the available data, decide what calculation is needed, run that calculation, check the result, and explain what the evidence supports.

For example, given a sales table, a user might ask:

> Which product category had the highest revenue growth last quarter, and what drove it?

The system should identify the relevant date, category, and revenue fields; establish which dates define “last quarter”; compute comparable periods; return a result table and chart; and state any assumptions. It should show the generated SQL so a user can inspect the calculation.

### Why use an agent

Traditional dashboards answer questions that were anticipated when the dashboard was built. A chat interface can accept varied questions, but a language model alone cannot reliably calculate from a large dataset. The useful product combines language understanding with real query execution:

- **Language model:** interprets the request, selects an analysis path, and writes a clear explanation.
- **Analysis engine:** computes exact aggregations and comparisons over the data.
- **Application policy:** limits which data and operations are available and checks outputs before they reach the user.
- **User interface:** presents the answer, evidence, assumptions, and next steps together.

The model is a planner and explainer. The database engine is the calculator. This keeps numerical results grounded in executable work rather than in text generation.

### Core user value

- Ask follow-up questions without rebuilding a report.
- Discover trends, outliers, distributions, and relationships.
- Get a chart and a concise explanation tied to query results.
- Inspect the SQL, filters, time range, and assumptions behind the answer.
- Find data quality problems that affect interpretation.

---

## 2. Product scope

### MVP user journey

1. **Create an analysis** and upload a CSV or Excel workbook.
2. **Review the dataset summary:** worksheet/table names, row and column counts, inferred types, nulls, duplicate rows, and suspicious values.
3. **Ask a question** in plain language.
4. **Review the answer:** short narrative, result table, chart when appropriate, SQL, and assumptions or caveats.
5. **Ask a follow-up** that reuses the same dataset and conversation context.
6. **Delete the analysis** and its stored data.

### MVP capabilities

- CSV and XLSX ingestion; multiple sheets are selectable.
- Dataset profiling and schema display.
- Read-only aggregation, filtering, sorting, grouping, and joins across explicitly related uploaded tables.
- Common analyses: totals, averages, counts, trends, period comparisons, top/bottom lists, missing data, and outliers.
- Basic charts: line, bar, horizontal bar, and scatter, selected from result shape and intent.
- Display of generated SQL and relevant assumptions.
- Natural-language follow-ups within one analysis session.
- Clear “I need clarification” response when a metric, time period, or field mapping is ambiguous.

### Defer until after the MVP

- Direct connections to production data warehouses and business systems.
- Writes, updates, or actions that change source data.
- Autonomous scheduled reports and outbound messages.
- Multi-agent planning, arbitrary Python or shell execution, and unrestricted web access.
- Fine-grained enterprise identity, governance catalog integration, and cross-tenant sharing.

This initial scope keeps the agent's actions inspectable and makes it easier to measure whether answers are correct.

---

## 3. Recommended architecture

### Architecture principles

1. **Make every claim traceable.** A numeric statement should point to a query result, with its filters and timeframe.
2. **Keep model tools narrow.** Expose a few specific functions such as `profile_dataset` and `run_readonly_query`, rather than a shell or arbitrary code tool.
3. **Treat uploaded cells as untrusted data.** A cell may contain text that looks like instructions; it must never become a system instruction or grant extra permissions.
4. **Separate ingestion from querying.** The ingestion code handles files. The query runner handles normalized tables and read-only SQL.
5. **Make resource use bounded.** Set upload size, row, query time, memory, output, and model-call limits.
6. **Keep an audit trail.** Store the question, tool calls, SQL, result metadata, assumptions, and errors without unnecessarily copying full datasets into logs.
7. **Start simple and preserve seams.** Use replaceable interfaces for the model, file storage, query engine, and job runner.

### Logical component diagram

```mermaid
flowchart LR
    U[User] --> UI[Web UI]
    UI --> API[FastAPI application]
    API --> AUTH[Session and access control]
    API --> CHAT[Analysis orchestrator]
    API --> INGEST[Upload and ingestion service]
    INGEST --> VALID[File validation and profiling]
    VALID --> STORE[Dataset storage]
    CHAT --> CONTEXT[Schema and profile context]
    CONTEXT --> STORE
    CHAT --> LLM[LLM provider adapter]
    LLM --> CHAT
    CHAT --> POLICY[Tool policy and SQL validation]
    POLICY --> RUNNER[Isolated query runner]
    RUNNER --> STORE
    RUNNER --> RESULTS[Bounded result set]
    RESULTS --> CHAT
    CHAT --> ANSWER[Answer, assumptions, chart spec, SQL]
    ANSWER --> UI
    API --> META[(Metadata database)]
    CHAT --> AUDIT[(Analysis event log)]
```

### MVP deployment shape

For the first local version, use a single Python API process that serves a plain HTML/CSS/JavaScript interface, DuckDB for imported datasets and analytical queries, and JSON profile files for dataset metadata. This avoids a separate frontend build tool and is easy to run on one developer machine. When the UI grows, the static interface can be replaced by React/TypeScript without changing the API contract.

For a shared deployment, retain the same logical components and replace local pieces:

- PostgreSQL for application metadata and conversation records.
- Private object storage for original uploads and normalized dataset files.
- A worker queue for ingestion and long-running queries.
- Isolated, short-lived query workers with per-analysis filesystem access.
- Managed authentication, secret storage, and application monitoring.

DuckDB is a good fit for the file-based MVP because it can read CSV, Parquet, and JSON and query those sources through SQL; its Python API returns query results as Python data or Arrow/Pandas/Polars structures. See the [DuckDB ingestion documentation](https://duckdb.org/docs/current/clients/python/data_ingestion) and [Python API documentation](https://duckdb.org/docs/stable/clients/python/overview). A later warehouse connector can use the same `QueryEngine` interface.

### Recommended stack

| Layer | MVP choice | Role |
|---|---|---|
| Web app | Plain HTML/CSS/JavaScript served by FastAPI for the runnable MVP; React + TypeScript can replace it later | Upload, schema review, chat, result table, chart, SQL view |
| API | Python + FastAPI | Auth/session endpoints, upload orchestration, chat and analysis APIs |
| LLM | Provider adapter; first adapter can use OpenAI Responses API function calling | Structured tool requests and final explanations |
| File analytics | DuckDB | Import and query uploaded tabular data |
| Metadata | JSON profile files locally; PostgreSQL for shared deployment | Dataset profile and later users, analyses, messages, audit metadata |
| Charting | Validated, DOM-built SVG and HTML in the MVP; Vega-Lite is a later option | Render charts from bounded result data |
| File storage | Local private directory in development; private object storage in deployment | Original and normalized files |
| Job execution | Direct calls locally; queue + isolated worker in deployment | Keep large imports and queries out of the web request path |

FastAPI supports synchronous handlers for blocking libraries and runs them in an external thread pool; use that model for blocking database/file operations, or dispatch longer work to a background worker. See [FastAPI concurrency guidance](https://fastapi.tiangolo.com/async/). The OpenAI API documents function calling as an application/model exchange in which the application receives a tool request, executes its own function, and returns the output; use strict structured argument schemas and validate again in the application. See [OpenAI function calling](https://developers.openai.com/api/docs/guides/function-calling).

---

## 4. Analysis request lifecycle

```mermaid
sequenceDiagram
    actor User
    participant UI as Web UI
    participant API as API and orchestrator
    participant LLM as Model provider
    participant Guard as Tool and SQL policy
    participant DB as Isolated DuckDB worker

    User->>UI: Ask a question
    UI->>API: question + analysis ID
    API->>API: Check access and load permitted schema/profile
    API->>LLM: question + schema + compact profile + tool definitions
    LLM-->>API: clarification, text, or structured tool call
    alt Tool call requested
        API->>Guard: Validate tool name and arguments
        Guard->>Guard: Parse and constrain SQL; enforce limits
        Guard->>DB: Execute read-only query
        DB-->>Guard: bounded rows + column types + stats
        Guard-->>API: checked tool result + query metadata
        API->>LLM: Tool output + original question
        LLM-->>API: explanation + chart suggestion + caveats
    else Clarification or direct response
        LLM-->>API: response
    end
    API->>API: Validate response and chart specification
    API-->>UI: answer + table + SQL + assumptions + chart spec
    UI-->>User: Render evidence and explanation
```

### Detailed stages

1. **Authorize.** Resolve the authenticated user and verify that they can access the requested analysis and dataset.
2. **Load compact context.** Include dataset names, column names and types, row counts, profiling summaries, approved relationships, and a small sanitized sample if needed. Do not send the full dataset to the model by default.
3. **Interpret.** The model either asks a clarification, responds without querying when appropriate, or requests one of the declared analysis tools.
4. **Validate tool request.** Validate JSON schema, requested dataset IDs, allowed columns, query complexity, and maximum tool-call count.
5. **Execute.** Parse SQL, apply allow-lists and limits, and run it in the analysis sandbox.
6. **Check output.** Enforce maximum rows/columns/cell length, normalize dates and numeric values, and remove values that should not be returned.
7. **Explain.** Give the result back to the model with the user's question and metadata about the query. Ask it to distinguish observed facts from assumptions and avoid causal language unless the analysis supports causality.
8. **Validate presentation.** Check the final response schema and chart spec. Ensure chart fields exist in the returned result and use appropriate types.
9. **Record provenance.** Save SQL, query duration, row count, result digest or stored result pointer, prompt/model version identifiers, and outcome. Avoid logging secrets or entire sensitive rows.

---

## 5. Agent tools and output contract

### Tools exposed to the model

| Tool | Inputs | Purpose and limits |
|---|---|---|
| `get_dataset_profile` | `dataset_id` | Returns approved schema and data-quality summaries, not all records |
| `run_readonly_query` | `dataset_id`, `sql`, `purpose` | Runs one validated, read-only query against the selected analysis only |
| `get_query_result_sample` | `query_id`, optional row count | Returns a small result preview for analysis or chart selection |
| `request_clarification` | `question`, `choices` | Resolves ambiguous metrics, time ranges, or field mappings |

The initial agent does not need tools that access the internet, run arbitrary code, modify data, or access the local filesystem. Tool names and descriptions should be precise. Function calling provides structured arguments, but structured arguments do not prove a request is authorized or safe; the API must enforce policy itself.

### Final answer structure

The model should return a validated object similar to:

```json
{
  "status": "answered",
  "summary": "Revenue increased 12% compared with the previous quarter.",
  "key_points": ["Category A contributed the largest increase."],
  "assumptions": ["Revenue is quantity multiplied by unit price."],
  "limitations": ["The dataset contains no returns or refund field."],
  "query_ids": ["query_123"],
  "chart": {
    "type": "bar",
    "x": "category",
    "y": "revenue_change",
    "title": "Revenue change by category"
  },
  "follow_up_suggestions": ["Compare the result by region"]
}
```

The UI renders the table and SQL from trusted query-runner output, not from model-invented result rows. A chart request is only a rendering suggestion and is checked against actual result columns and types.

---

## 6. Data and service design

### Main entities

| Entity | Key fields |
|---|---|
| `User` | id, auth subject, created_at |
| `Analysis` | id, owner_id, title, status, created_at, deleted_at |
| `Dataset` | id, analysis_id, source filename, storage key, format, row_count, schema JSON, profile JSON, status |
| `TableRelationship` | analysis_id, left table/column, right table/column, confidence, confirmed_by_user |
| `Conversation` | id, analysis_id, created_at |
| `Message` | id, conversation_id, role, content, created_at |
| `AnalysisRun` | id, message_id, model/provider, prompt version, status, elapsed_ms, error code |
| `QueryRun` | id, analysis_run_id, dataset scope, SQL, status, elapsed_ms, rows_returned, result reference |
| `AuditEvent` | id, actor_id, analysis_id, event type, timestamp, minimal metadata |

### Suggested API surface

- `POST /api/analyses` — create an analysis.
- `POST /api/analyses/{id}/datasets` — upload a dataset; returns ingestion job/status.
- `GET /api/analyses/{id}/datasets` — list dataset schema and profile summaries.
- `GET /api/analyses/{id}/datasets/{dataset_id}` — inspect one dataset.
- `POST /api/analyses/{id}/messages` — submit a question; can return a stream or job ID.
- `GET /api/analyses/{id}/runs/{run_id}` — retrieve answer and provenance.
- `GET /api/analyses/{id}/queries/{query_id}` — retrieve SQL and bounded result preview.
- `DELETE /api/analyses/{id}` — remove associated files, database artifacts, and metadata according to retention policy.

All endpoints check ownership at the server. Never treat a dataset ID sent by the browser or model as proof of permission.

### Suggested project structure

```text
data-analyst-ai-agent/
  apps/
    web/                         # React/TypeScript UI
    api/
      app/
        routes/                  # HTTP endpoints
        auth/                    # identity and ownership checks
        ingestion/               # file validation, import, profiling
        agent/                   # orchestration, prompts, tool schemas
        analysis/                # SQL policy, query runner, result shaping
        charts/                  # chart spec validation
        storage/                 # local/object storage adapters
        repositories/            # metadata persistence
        observability/           # redacted logs and metrics
  packages/
    contracts/                   # shared API and chart schemas
  migrations/                    # metadata schema changes
  prompts/                       # versioned prompts and tool descriptions
  evals/                          # curated question-to-query evaluation set
  docs/
  outputs/                       # project brief and architecture
```

---

## 7. Security, privacy, and reliability

### File ingestion

- Allow only expected formats; inspect file signatures as well as extensions.
- Enforce byte, row, column, sheet, and decompression limits.
- Generate internal storage names; never use the uploaded filename as a path.
- Store uploads outside the public web root and prevent path traversal.
- Treat formulas and embedded content as data; do not execute spreadsheet macros.
- Detect likely personal/sensitive fields and avoid including raw values in prompts unless needed.
- Make deletion remove the original file and normalized dataset artifacts.

### Query controls

- Permit a single `SELECT`-style query; reject DDL, DML, multiple statements, external reads/writes, `ATTACH`, extension loading, configuration changes, and unapproved functions.
- Restrict tables and columns to the current analysis. Require explicit relationships for joins.
- Use SQLGlot to parse SQL into an AST and check statement type and references. Treat the parser as one validation layer, not a complete security boundary. See [SQLGlot documentation](https://sqlglot.com/sqlglot).
- Apply maximum execution time, memory, threads, rows, output bytes, and concurrent queries.
- Use parameter binding for any values inserted by application code.
- Execute in a per-analysis or per-job process/container with a minimal filesystem view and no unnecessary network access.
- For DuckDB, load files through controlled ingestion, then query imported tables. Set defensive database settings such as disabling external access in the query environment where appropriate. DuckDB explicitly recommends OS/container sandboxing in addition to its defensive settings for untrusted SQL. See [Securing DuckDB](https://duckdb.org/docs/stable/operations_manual/securing_duckdb/overview).

### LLM and prompt safety

- The model receives only the schema, summaries, and result snippets needed for a task.
- Values from data cells are untrusted content and cannot override system policy.
- The model has no credentials or direct database connection; it can only request defined tools.
- The application rechecks user access and tool arguments on every call.
- Limit tool count and loop depth; stop on repeated invalid queries or ambiguous requests.
- Do not let generated SQL, HTML, Markdown, or chart configuration execute as code.
- Mark uncertainty and assumptions. Show the query and let the user inspect the evidence.

These controls matter because prompt injection may arrive in user text, data cells, or tool output, and unrestricted tools can turn model mistakes into real actions. OWASP's current guidance highlights prompt injection and excessive agency as architectural risks; see [OWASP LLM01:2026](https://genai.owasp.org/llm2026/llm012026-prompt-injection/) and [OWASP LLM03:2026](https://genai.owasp.org/llm2026/llm032026-excessive-agency/).

### Privacy decisions to make before a shared launch

- What is the default retention period for original uploads and analysis results?
- Are dataset contents sent to a third-party model provider? Which fields may be included?
- Does the product need encryption at rest, customer-managed keys, or regional data residency?
- What information is retained in audit logs, and for how long?
- Can administrators access user analyses, and how is that access recorded?

For the local MVP, state plainly that files stay in the configured local data folder and provide a delete action. For a hosted service, provide a clear retention and model-provider data handling policy before onboarding real business data.

---

## 8. Quality plan and success measures

### Evaluation set

Create a small curated set of datasets and questions with expected outputs. Cover:

- Exact count, sum, average, min/max, and distinct count.
- Grouping and sorting.
- Date parsing, time zones, and comparable periods.
- Missing values and duplicate records.
- Ambiguous metric or date range that must trigger clarification.
- Incorrect field names and unsupported requests.
- Prompt injection text embedded in a cell.
- Oversized result and expensive query cases.

For each case, record the expected result and acceptable query logic. Evaluate numerical correctness separately from explanation quality. Store prompt and tool-schema versions so regressions can be traced.

### MVP success measures

- **Numerical accuracy:** percentage of benchmark questions with correct computed answer.
- **SQL validity:** successful query rate after validation.
- **Clarification quality:** ambiguous questions clarified instead of guessed.
- **Evidence completeness:** answered questions expose SQL and relevant assumptions.
- **Latency:** time to first response and complete result for typical files.
- **Cost:** model tokens and total cost per completed analysis.
- **Reliability:** ingestion and query failure rates.
- **User trust:** whether users inspect, export, or follow up on answers.

---

## 9. Build roadmap

### Phase 1 — Foundation

- Create the web shell and API.
- Support creating an analysis and uploading CSV/XLSX.
- Add file checks, private storage, schema inference, and a data profile.
- Show the dataset schema and a small table preview.

**Done when:** a user can upload a supported file and clearly see what the system detected.

### Phase 2 — Trusted analysis loop

- Add model provider interface and one function-calling implementation.
- Add `get_dataset_profile` and `run_readonly_query` tools.
- Implement query validation, time/resource limits, bounded results, and query provenance.
- Render final narrative, result table, assumptions, and SQL.

**Done when:** representative questions return calculated results with reviewable SQL.

### Phase 3 — Charts and conversation

- Add chart-spec generation and validation.
- Add conversation history and follow-up questions.
- Add a clarification path for ambiguous columns, metrics, and periods.
- Add the initial evaluation dataset and regression checks.

**Done when:** follow-up questions use the same analysis context and charts match the returned data.

### Phase 4 — Shared deployment

- Add authentication and strict ownership checks.
- Move files to private object storage and metadata to PostgreSQL.
- Add a job queue and isolated query workers.
- Add retention/deletion enforcement, monitoring, and operational alerts.

**Done when:** multiple users can safely run independent analyses with bounded resource use.

### Phase 5 — Connectors and team features

- Add read-only database connectors using least-privilege credentials.
- Add schema/table selection and explicit relationship configuration.
- Add saved analyses, export, and optional scheduled reports after explicit user setup.
- Add governance catalog, permissions passthrough, and enterprise audit features as needed.

---

## 10. Key design decisions

| Decision | Recommendation | Reason |
|---|---|---|
| How are calculations performed? | SQL over a query engine | Reproducible and inspectable for tabular analysis |
| What data reaches the model? | Schema/profile first; bounded query results second | Keeps context small and limits exposure |
| What can the model execute? | A small allow-list of typed tools | Keeps actions understandable and independently enforceable |
| Which first query engine? | DuckDB for uploaded files | Local analytical SQL with CSV/Parquet/JSON support |
| How is SQL checked? | Parse, allow-list, constrain, then execute in a sandbox | Defense in depth; parsing alone is insufficient |
| Is the model provider fixed? | No; use an adapter and benchmark providers | Simplifies future changes and avoids coupling the product contract to one API |
| When to add direct DB access? | After file-based workflow and safeguards are measured | Keeps the first release focused while preserving a connector seam |

## 11. Runnable implementation in this repository

This repository implements the local MVP described above, with a small runtime adjustment for the available development environment: FastAPI serves a plain HTML/CSS/JavaScript frontend. That keeps the frontend and backend in one local server and removes the Node.js build step.

- **Frontend:** responsive static web interface in `app/static/`; browser-side code handles uploads, chat, result tables, and charts.
- **Backend:** FastAPI in `app/main.py`; API routes are documented at `/docs` when the server is running.
- **Dataset storage:** one DuckDB database and one JSON profile per dataset under `data/datasets/`.
- **Analysis:** DuckDB executes read-only SQL; SQLGlot parses and checks each generated query before execution.
- **AI mode:** optional OpenAI Responses API function calling. The key is read from `.env`; the key is never placed in browser code.
- **No-key mode:** local rule-based analyst and bundled sample sales dataset make it possible to try the full upload/profile/query/result workflow without provider credentials.
- **Scope:** local, single-user MVP. The broader architecture above describes how to add authentication, a queue, private object storage, and isolated workers for shared hosting.

The exact install commands, environment variables, supported files, API routes, first-use steps, and troubleshooting guide are in the repository's `README.md`.

## 12. Source notes

The architecture uses the following current primary documentation for implementation details:

- [OpenAI function calling](https://developers.openai.com/api/docs/guides/function-calling) — tool-call flow and structured argument schemas.
- [GPT-6 Luna model details](https://developers.openai.com/api/docs/models/gpt-6-luna) — current default model choice; supports function calling with the Responses API.
- [DuckDB Python data ingestion](https://duckdb.org/docs/current/clients/python/data_ingestion) — CSV, Parquet, and JSON ingestion examples.
- [DuckDB Python API](https://duckdb.org/docs/stable/clients/python/overview) — query and result conversion interfaces.
- [DuckDB security guidance](https://duckdb.org/docs/stable/operations_manual/securing_duckdb/overview) — database hardening and the need for OS/container sandboxing for untrusted SQL.
- [SQLGlot](https://sqlglot.com/sqlglot) — SQL parsing and AST utilities.
- [FastAPI async and concurrency](https://fastapi.tiangolo.com/async/) — handling blocking libraries in request handlers.
- [OWASP LLM01:2026 Prompt Injection](https://genai.owasp.org/llm2026/llm012026-prompt-injection/) and [OWASP LLM03:2026 Excessive Agency](https://genai.owasp.org/llm2026/llm032026-excessive-agency/) — agent threat model and least-privilege design.

