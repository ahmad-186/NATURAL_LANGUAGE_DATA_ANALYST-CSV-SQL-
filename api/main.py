"""
api/main.py
-----------
FastAPI server exposing the SQL and Pandas agents as HTTP endpoints.

Endpoints:
  POST /query/sql      → runs the SQL agent
  POST /query/csv      → runs the Pandas agent
  POST /query/auto     → auto-routes using the keyword router
  GET  /schema/sql     → returns DB tables + columns
  GET  /schema/csv     → returns CSV columns + summary
  GET  /health         → health check

Run with:
  uvicorn api.main:app --reload --port 8000

Docs auto-generated at:
  http://localhost:8000/docs      ← Swagger UI
  http://localhost:8000/redoc     ← ReDoc
"""

import os
import time
import warnings
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from dotenv import load_dotenv

from agents.sql_agent       import build_sql_agent, query_sql
from agents.pandas_agent    import build_pandas_agent, query_csv
from utils.router           import route_query
from utils.schema_inspector import (
    get_schema_info,
    get_row_counts,
    get_table_relationships,
    get_csv_schema,
    get_csv_summary,
)

load_dotenv()
warnings.filterwarnings("ignore", message="Parameter `stop` not yet supported")

# ── Paths ────────────────────────────────────────────────────────────────────
BASE_DIR = os.path.dirname(os.path.dirname(__file__))
DB_PATH  = os.path.join(BASE_DIR, "data", "ecommerce.db")
CSV_PATH = os.path.join(BASE_DIR, "data", "sales_data.csv")


# ── Agent state (loaded once at startup) ─────────────────────────────────────
# Agents are expensive to build — we build them once when the server starts
# and reuse them for every request. This is the standard production pattern.

class AgentState:
    sql_agent    = None
    pandas_agent = None
    dataframe    = None

state = AgentState()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Build agents on startup, clean up on shutdown."""
    print("Building SQL agent...")
    state.sql_agent = build_sql_agent(DB_PATH, verbose=False)

    print("Building Pandas agent...")
    state.pandas_agent, state.dataframe = build_pandas_agent(CSV_PATH, verbose=False)

    print("Both agents ready — server is live.")
    yield
    print("Shutting down...")


# ── App ───────────────────────────────────────────────────────────────────────
app = FastAPI(
    title="Natural Language Data Analyst API",
    description=(
        "Query an e-commerce SQLite database and CSV file using plain English. "
        "Powered by LangChain + Mistral AI."
    ),
    version="1.0.0",
    lifespan=lifespan,
)

# ── CORS ─────────────────────────────────────────────────────────────────────
# Allows Streamlit (localhost:8501) and any frontend to call this API.
# Replace '*' with your actual frontend domain in production.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


# ── Request / Response models ─────────────────────────────────────────────────

class QueryRequest(BaseModel):
    question: str = Field(
        ...,
        min_length=5,
        example="What was the highest-selling category in March?",
        description="Plain-English question about the e-commerce data.",
    )


class QueryResponse(BaseModel):
    question:    str
    answer:      str
    agent_used:  str
    duration_s:  float = Field(..., description="Time taken in seconds.")


class HealthResponse(BaseModel):
    status:       str
    sql_agent:    bool
    pandas_agent: bool
    db_path:      str
    csv_path:     str


# ── Endpoints ─────────────────────────────────────────────────────────────────

@app.get("/health", response_model=HealthResponse, tags=["System"])
def health_check():
    """Check if the server and both agents are ready."""
    return HealthResponse(
        status        = "ok",
        sql_agent     = state.sql_agent is not None,
        pandas_agent  = state.pandas_agent is not None,
        db_path       = DB_PATH,
        csv_path      = CSV_PATH,
    )


@app.post("/query/sql", response_model=QueryResponse, tags=["Query"])
def query_sql_endpoint(request: QueryRequest):
    """
    Run a question through the SQL agent (SQLDatabaseToolkit + Mistral).
    Best for: joins, aggregations, customer/order lookups, filtered counts.

    Example questions:
    - "What was the highest-selling category in March?"
    - "Show top 5 customers by total spend"
    - "How many orders were refunded in 2023?"
    """
    if state.sql_agent is None:
        raise HTTPException(status_code=503, detail="SQL agent not ready.")

    start = time.time()
    try:
        answer = query_sql(state.sql_agent, request.question)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

    return QueryResponse(
        question   = request.question,
        answer     = answer,
        agent_used = "sql",
        duration_s = round(time.time() - start, 2),
    )


@app.post("/query/csv", response_model=QueryResponse, tags=["Query"])
def query_csv_endpoint(request: QueryRequest):
    """
    Run a question through the Pandas agent (DataFrame + Mistral).
    Best for: trends, averages, distributions, month-over-month analysis.

    Example questions:
    - "What is the average order value per month?"
    - "Which region has the highest revenue?"
    - "Show the top 5 products by quantity sold"
    """
    if state.pandas_agent is None:
        raise HTTPException(status_code=503, detail="Pandas agent not ready.")

    start = time.time()
    try:
        answer = query_csv(state.pandas_agent, request.question)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

    return QueryResponse(
        question   = request.question,
        answer     = answer,
        agent_used = "pandas",
        duration_s = round(time.time() - start, 2),
    )


@app.post("/query/auto", response_model=QueryResponse, tags=["Query"])
def query_auto_endpoint(request: QueryRequest):
    """
    Auto-routes the question to the best agent using keyword routing.
    Use this when you are unsure which agent suits a given question.
    """
    if state.sql_agent is None or state.pandas_agent is None:
        raise HTTPException(status_code=503, detail="Agents not ready.")

    chosen = route_query(request.question)
    start  = time.time()

    try:
        if chosen == "sql":
            answer = query_sql(state.sql_agent, request.question)
        else:
            answer = query_csv(state.pandas_agent, request.question)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

    return QueryResponse(
        question   = request.question,
        answer     = answer,
        agent_used = chosen,
        duration_s = round(time.time() - start, 2),
    )


@app.get("/schema/sql", tags=["Schema"])
def sql_schema():
    """
    Returns the full SQLite schema:
    tables, columns, data types, primary keys, foreign keys, and row counts.
    """
    try:
        return {
            "tables":        get_schema_info(DB_PATH),
            "row_counts":    get_row_counts(DB_PATH),
            "relationships": get_table_relationships(DB_PATH),
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/schema/csv", tags=["Schema"])
def csv_schema():
    """
    Returns the CSV schema:
    column names, dtypes, null counts, sample values, and summary statistics.
    """
    try:
        return {
            "schema":  get_csv_schema(CSV_PATH),
            "summary": get_csv_summary(CSV_PATH),
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))