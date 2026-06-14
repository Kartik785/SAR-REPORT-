# SAR System

Production-style AI-powered Suspicious Activity Report system built with:

- Python
- FastAPI
- Streamlit
- SQLite
- ChromaDB
- LangGraph

## Project Layout

- `app/` - backend, agents, database, and workflows
- `streamlit_app/` - analyst dashboard UI
- `data/` - SQLite database and customer profile PDFs
- `chroma_db/` - ChromaDB vector store
- `main.py` - FastAPI entrypoint
- `requirements.txt` - Python dependencies

## Setup

1. Create and activate a virtual environment.
2. Install dependencies:

```bash
pip install -r requirements.txt
```

3. Generate the synthetic dataset and PDF profiles:

```bash
python scripts/generate_synthetic_banking_data.py
```

4. Build the ChromaDB index from the customer PDFs:

```bash
python scripts/ingest_customer_profiles.py
```

## Run the Application

Start the FastAPI backend:

```bash
python main.py
```

Start the Streamlit dashboard in a second terminal:

```bash
streamlit run streamlit_app/app.py
```

## FastAPI Endpoints

- `GET /customer/{customer_id}`
- `GET /transactions/{customer_id}`
- `POST /analyze/{customer_id}`
- `POST /generate-sar/{customer_id}`
- `GET /stats`

## Streamlit Dashboard

The dashboard connects to FastAPI through the `SAR_API_BASE_URL` environment variable.

Default:

```bash
http://127.0.0.1:8000
```

If the backend runs elsewhere, set:

```bash
set SAR_API_BASE_URL=http://your-host:8000
```

## Notes

- The analysis and SAR generation flow runs through LangGraph.
- Retrieval uses SQLite for structured data and ChromaDB for PDF context.
- If no OpenAI key is configured, the analysis and SAR agents fall back to deterministic heuristics.

Open:
- https://kartik785-sar-report--streamlit-appapp-yg0xai.streamlit.app/ 
