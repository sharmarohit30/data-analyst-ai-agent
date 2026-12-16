# Data Analyst AI Agent

A local-first full-stack app for exploring CSV and Excel datasets with natural-language questions. The web interface is served by FastAPI, so the project has no separate JavaScript build or Node.js requirement.

## Try the sales demo

Start the app with the setup instructions below, leave the API key blank and click **Explore sample data**. Ask **Which category had the most revenue?** The app groups 192 synthetic sales records by category and displays the SQL behind the answer.

| Category | Total revenue |
| --- | ---: |
| Electronics | 2,047,157 |
| Home | 512,526 |
| Outdoor | 367,438 |
| Accessories | 157,583 |

Try **Show the monthly revenue trend** next to see how the same records change over time.

The [Chromium walkthrough](https://github.com/sharmarohit30/data-analyst-ai-agent/actions/workflows/walkthrough.yml) checks the top category in demo mode. Open the [verified run](https://github.com/sharmarohit30/data-analyst-ai-agent/actions/runs/49743272149) and download `sample-walkthrough` for screenshots of the welcome screen and the answer.

## What it does

- Upload a CSV or `.xlsx` workbook and inspect its fields, missing values, duplicates, row count, and a small preview.
- Ask questions in ordinary language and get a result table, chart, and the SQL used to calculate the answer.
- Run in **Demo mode** with no API key, or set an OpenAI API key to use model-driven tool calling.
- Keep uploaded data and DuckDB database files in a local `data/` directory. Delete a dataset from the UI when you are done.

The local development version is designed for one trusted user and has no login. The hosted deployment uses one shared password and is intended for a small private demo, not separate accounts or team permissions. Supported input is CSV and XLSX (the first workbook sheet is imported). Current limits are 25 MB, 250,000 rows, and 100 columns.

## Requirements

- Python 3.9 or newer.
- Internet access during the first dependency installation.
- An OpenAI API key only if you want AI mode. Demo mode does not need credentials or send data to an AI provider.

There is no Node.js/npm requirement.

## Step-by-step setup (macOS / Linux)

Run these commands from the project directory:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
cp .env.example .env
```

Open `.env` in a text editor. To use the full AI workflow, set your key:

```dotenv
OPENAI_API_KEY=your_api_key_here
OPENAI_MODEL=gpt-6-luna
```

Keep `.env` private. It is excluded from Git. If you leave `OPENAI_API_KEY` blank, the app still works with its local demo analyst for basic totals, group comparisons, time trends, and row counts.

Start the app:

```bash
python -m uvicorn app.main:app --reload
```

Open [http://127.0.0.1:8000](http://127.0.0.1:8000). Click **Explore sample data** to try it immediately, or upload your own CSV/XLSX file.

The interactive backend API reference is at [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs).

## Step-by-step setup (Windows PowerShell)

From the project directory:

```powershell
py -3.9 -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Edit `.env` if you want AI mode, then start the backend:

```powershell
python -m uvicorn app.main:app --reload
```

Open [http://127.0.0.1:8000](http://127.0.0.1:8000) in your browser. If PowerShell prevents environment activation, use `cmd.exe` and run `.venv\Scripts\activate.bat`, then continue with the same `pip` and `uvicorn` commands.

## First use

1. Open the app in your browser.
2. Click **Explore sample data** or upload a CSV/XLSX file.
3. Review the detected row count, fields, missing values, and duplicates in the left panel.
4. Ask a question such as “Which category had the most revenue?” or “Show the monthly revenue trend.”
5. Review the answer, result table, chart, and **View SQL used** section.
6. Delete the dataset using the small trash icon when finished.

## How the AI mode works

The model receives the question, recent chat text, and column names/types. It requests the `run_readonly_query` tool when it needs a calculation. The app validates the SQL, executes it in a read-only DuckDB connection, and returns a bounded result to the model for explanation. The browser displays the SQL and result rows returned by the query engine.

When an API key is configured, the user's question, dataset schema, and query result rows are sent to the configured model provider. The raw uploaded file is stored locally and is not sent as a file. Avoid uploading sensitive data unless your organization's provider and data-handling policy allow this use.

Without a key, a small deterministic analyst handles common totals, averages, top groupings, monthly trends, and row counts locally. Demo mode is intended for trying the project; it does not provide the same flexible reasoning as the model-driven path.

## Project layout

```text
app/
  main.py              FastAPI routes and static UI serving
  settings.py          Environment settings and local storage paths
  datasets.py          CSV/XLSX import, profiling, sample data, metadata
  query.py             SQL validation and bounded read-only DuckDB execution
  agent.py             Demo analyst and OpenAI Responses API tool loop
  static/
    index.html         User interface
    styles.css         Responsive layout and visual design
    app.js             Browser state, API calls, tables, and charts
outputs/
  data-analyst-ai-agent-architecture.md
data/                  Created at runtime for local dataset databases
```

## Configuration

| Variable | Default | Purpose |
|---|---|---|
| `OPENAI_API_KEY` | blank | Enables model-driven analysis when set |
| `OPENAI_MODEL` | `gpt-6-luna` | Model name accepted by your configured API account |
| `APP_DATA_DIR` | `./data` | Local folder for dataset metadata and DuckDB databases |
| `MAX_UPLOAD_MB` | `25` | Maximum upload size in MB |
| `MAX_QUERY_SECONDS` | `20` | Query interruption limit |
| `APP_ENV` | `development` | Set to `production` to require a protected deployment password |
| `APP_PASSWORD` | blank | Shared HTTP Basic password; required in production and must be at least 16 characters |

Paths in `.env` are resolved from the folder where you start the server. Start the command from the project root for the defaults to work as shown.

## Stable hosted deployment

See [`DEPLOY.md`](DEPLOY.md) for deployment steps. The recommended Railway Free setup has a stable HTTPS URL, a 0.5 GB persistent volume, and a $1/month resource ceiling; it sleeps while idle. Railway Hobby and Render options are also documented. Keep the GitHub repository private and choose a strong `APP_PASSWORD`. The hosted app stores data on its attached volume. If you configure an OpenAI key, user questions, field names, and query results are sent to the OpenAI API.

## API routes

| Route | Method | Purpose |
|---|---|---|
| `/api/health` | GET | Server and AI-mode status |
| `/api/datasets` | GET | List local datasets |
| `/api/datasets` | POST | Upload a CSV/XLSX file |
| `/api/demo-dataset` | POST | Create the sample sales dataset |
| `/api/datasets/{dataset_id}` | GET | Read dataset profile and preview |
| `/api/datasets/{dataset_id}` | DELETE | Delete dataset metadata and its local database |
| `/api/chat` | POST | Analyze a question against the selected dataset |

## Troubleshooting

### `python3` or `py` is not found

Install Python 3.9+ from [python.org](https://www.python.org/downloads/) or use your operating system's package manager. Then reopen the terminal and retry the environment setup.

### `ModuleNotFoundError` when starting the server

Activate `.venv` in the same terminal and run `python -m pip install -r requirements.txt` again.

### AI request errors

Check that `.env` contains a valid API key and a model name enabled for that key. Restart the server after changing `.env`. The app can still run with the key blank using Demo mode.

### Upload is rejected

Only CSV and XLSX are supported. The upload is limited to 25 MB, 250,000 rows, and 100 columns. Excel workbooks use their first worksheet.

### Port 8000 is already in use

Start on another port with `python -m uvicorn app.main:app --reload --port 8001`, then open [http://127.0.0.1:8001](http://127.0.0.1:8001).

## Security and production note

The SQL path only accepts a single `SELECT` query referencing the current uploaded table (plus local CTEs), rejects unknown functions, caps returned rows, applies DuckDB external-access restrictions, and uses a read-only connection. These controls are defense in depth. This local MVP does not include authentication, multi-user isolation, production-grade container sandboxing, or enterprise retention controls. Do not expose the development server to the public internet or use it as a shared production service without adding those controls.

## Technical references

- [FastAPI file uploads](https://fastapi.tiangolo.com/tutorial/request-files/)
- [DuckDB Python API](https://duckdb.org/docs/stable/clients/python/overview)
- [DuckDB read-only database connections](https://duckdb.org/docs/current/clients/python/dbapi)
- [DuckDB security guidance](https://duckdb.org/docs/stable/operations_manual/securing_duckdb/overview)
- [OpenAI function calling](https://developers.openai.com/api/docs/guides/function-calling)
- [GPT-6 Luna model details](https://developers.openai.com/api/docs/models/gpt-6-luna)
- [SQLGlot](https://sqlglot.com/sqlglot)
