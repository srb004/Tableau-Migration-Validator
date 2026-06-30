# Migration Validator (Local)

Local port of the Databricks BI -> AI/BI dashboard validator.
Two-stage Claude pipeline orchestrated with **LangGraph**, served via
Databricks Model Serving (PAT), persisted to **SQLite**, with a
**Streamlit** UI that supports both PDF uploads and live URL exports.

## Architecture

```
   Source dashboard          Target dashboard
        |                          |
        v                          v
 [Upload PDF or URL]       [Upload PDF or URL]
        \                        /
         v                      v
              encode_pdfs
                   |
                   v
            stage1_extract  --(POST /serving-endpoints/<opus>/invocations)
                   |
                   v
           stage2_summarize --(POST /serving-endpoints/<haiku>/invocations)
                   |
                   v
               finalize  --> SQLite history
```

## Setup

```bash
pip install -r requirements.txt
cp .env.example .env       # add DATABRICKS_TOKEN + endpoints
```

## Run the UI

```bash
streamlit run frontend/app.py
```

## Call from Python

```python
from backend import compare_dashboards
result = compare_dashboards(
    source_pdf_path="source.pdf",
    target_pdf_path="target.pdf",
    source_tool="PowerBI",
)
print(result.executive_summary)
```

## Layout

```
backend/
  config.py              env + endpoint settings (PAT-based)
  models.py              Pydantic + GraphState typed dict
  prompts.py             Stage 1 (extract) + Stage 2 (summarize) prompts
  pdf_utils.py           base64 encoding
  llm_client.py          Databricks REST calls (handles both response shapes)
  storage.py             SQLite store (mirrors Delta schema)
  graph.py               LangGraph workflow
  validator.py           compare_dashboards() entry point
  exporters/
    base.py              ExportResult dataclass + shared helpers
    tableau.py           Tableau Server REST -> PDF
    powerbi.py           Power BI service-principal -> PDF
frontend/
  app.py                 Streamlit app (Upload-vs-URL per side)
  styles.py              Custom CSS
  components.py          KPI cards, findings, history table
```

## Notes on PDF input

Power BI `.pbix` and Tableau `.twbx/.twb` files cannot be rendered locally —
the visuals only exist once Microsoft's or Tableau's engine paints them.
The two supported paths are therefore:

1. **Upload a PDF** the user has already exported (Power BI Desktop, Tableau, etc.).
2. **Export from a report URL** via the platform's REST API:
   - Tableau: username + password against Tableau Server / Online.
   - Power BI: service principal (tenant + client_id + client_secret).
     The SP must be a workspace member, and "Allow service principals to
     use Power BI APIs" must be enabled at the tenant level.
