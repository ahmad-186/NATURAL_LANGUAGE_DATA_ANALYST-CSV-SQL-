"""
app.py
------
Streamlit frontend that talks to the FastAPI backend via HTTP.
Does NOT import agents directly — all queries go through the API.

Start the FastAPI backend first:
    uvicorn api.main:app --reload --port 8000

Then run this frontend:
    streamlit run app.py
"""

import requests
import streamlit as st

# ── Config ───────────────────────────────────────────────────────────────────
API_BASE = "http://localhost:8000"

EXAMPLE_QUESTIONS = [
    "What was the highest-selling category in March?",
    "Show me the top 5 customers by total spend",
    "Which region has the most orders?",
    "What is the average order value by month?",
    "How many orders were refunded in 2023?",
    "What is the best-selling product overall?",
    "Show revenue breakdown by category",
    "Which product sold the most units?",
]

# ── Page setup ────────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="NL Data Analyst",
    page_icon="📊",
    layout="wide",
)


# ── API helpers ───────────────────────────────────────────────────────────────

def check_health() -> dict | None:
    """Returns health payload or None if the backend is down."""
    try:
        r = requests.get(f"{API_BASE}/health", timeout=3)
        if r.status_code == 200:
            return r.json()
    except requests.exceptions.ConnectionError:
        pass
    return None


def fetch_sql_schema() -> dict:
    try:
        r = requests.get(f"{API_BASE}/schema/sql", timeout=5)
        return r.json() if r.status_code == 200 else {}
    except Exception:
        return {}


def fetch_csv_schema() -> dict:
    try:
        r = requests.get(f"{API_BASE}/schema/csv", timeout=5)
        return r.json() if r.status_code == 200 else {}
    except Exception:
        return {}


def ask_agent(question: str, mode: str) -> dict:
    """
    POST to the correct endpoint based on mode.
    Returns the full JSON response dict.
    """
    endpoint_map = {
        "Auto (router)": "/query/auto",
        "Always SQL":    "/query/sql",
        "Always Pandas": "/query/csv",
    }
    url = API_BASE + endpoint_map[mode]
    r = requests.post(url, json={"question": question}, timeout=120)
    r.raise_for_status()
    return r.json()


# ── Backend health gate ───────────────────────────────────────────────────────
health = check_health()

if health is None:
    st.error(
        "Cannot reach the FastAPI backend at **http://localhost:8000**.\n\n"
        "Start it first with:\n```\nuvicorn api.main:app --reload --port 8000\n```",
        icon="🚨",
    )
    st.stop()

# ── Header ────────────────────────────────────────────────────────────────────
st.title("📊 Natural Language Data Analyst")
st.caption("Ask questions about the e-commerce database in plain English.")

# small green indicator that API is live
st.success("API connected — backend is ready.", icon="✅")

# ── Sidebar ───────────────────────────────────────────────────────────────────
with st.sidebar:

    # ── API status card ──────────────────────────────────────────────────────
    st.header("🔌 API Status")
    col1, col2 = st.columns(2)
    col1.metric("SQL Agent",    "✅ Ready" if health.get("sql_agent")    else "❌ Down")
    col2.metric("Pandas Agent", "✅ Ready" if health.get("pandas_agent") else "❌ Down")
    st.caption(f"Backend: `{API_BASE}`")

    st.divider()

    # ── Agent mode selector ──────────────────────────────────────────────────
    st.header("⚙️ Settings")
    agent_mode = st.selectbox(
        "Agent mode",
        ["Auto (router)", "Always SQL", "Always Pandas"],
        index=0,
        help=(
            "Auto: keyword router picks the best agent.\n"
            "SQL: always use the SQL agent (good for joins, filters).\n"
            "Pandas: always use the Pandas agent (good for trends, stats)."
        ),
    )
    show_meta = st.toggle("Show response metadata", value=True)

    st.divider()

    # ── Database schema explorer ─────────────────────────────────────────────
    st.header("🗄️ Database Schema")
    sql_schema_data = fetch_sql_schema()

    if sql_schema_data:
        tables    = sql_schema_data.get("tables", {})
        counts    = sql_schema_data.get("row_counts", {})
        relations = sql_schema_data.get("relationships", [])

        for table, cols in tables.items():
            label = f"**{table}** — {counts.get(table, 0):,} rows"
            with st.expander(label):
                for col in cols:
                    pk_badge = " 🔑" if col.get("pk") else ""
                    st.markdown(f"- `{col['column']}` *{col['type']}*{pk_badge}")

        if relations:
            st.caption("**Foreign keys**")
            for rel in relations:
                st.caption(
                    f"`{rel['table']}.{rel['column']}` → "
                    f"`{rel['references_table']}.{rel['references_column']}`"
                )
    else:
        st.warning("Could not load schema.")

    st.divider()

    # ── CSV schema summary ───────────────────────────────────────────────────
    st.header("📄 CSV Schema")
    csv_schema_data = fetch_csv_schema()

    if csv_schema_data:
        summary = csv_schema_data.get("summary", {})
        st.caption(
            f"{summary.get('rows', 0):,} rows · "
            f"{summary.get('columns', 0)} columns"
        )

        date_range = summary.get("date_range")
        if date_range:
            st.caption(f"Date range: `{date_range['min']}` → `{date_range['max']}`")

        schema = csv_schema_data.get("schema", {})
        with st.expander("All columns"):
            for col, info in schema.items():
                st.markdown(
                    f"- `{col}` — *{info['dtype']}* "
                    f"({info['null_pct']} null)"
                )
    else:
        st.warning("Could not load CSV schema.")

    st.divider()

    # ── Example questions ────────────────────────────────────────────────────
    st.header("💡 Try these")
    for q in EXAMPLE_QUESTIONS:
        if st.button(q, use_container_width=True):
            st.session_state.pending_question = q


# ── Chat history init ─────────────────────────────────────────────────────────
if "messages" not in st.session_state:
    st.session_state.messages = []

# ── Render previous messages ──────────────────────────────────────────────────
for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])
        if show_meta and msg["role"] == "assistant" and "meta" in msg:
            meta = msg["meta"]
            c1, c2 = st.columns(2)
            c1.caption(f"Agent: **{meta.get('agent_used', '—').upper()}**")
            c2.caption(f"Time: **{meta.get('duration_s', '—')}s**")

# ── Handle sidebar button clicks ──────────────────────────────────────────────
user_input = st.chat_input("Ask anything about the sales data…")
if "pending_question" in st.session_state:
    user_input = st.session_state.pop("pending_question")

# ── Main chat loop ────────────────────────────────────────────────────────────
if user_input:
    # Display user message
    with st.chat_message("user"):
        st.markdown(user_input)
    st.session_state.messages.append({"role": "user", "content": user_input})

    # Call the API
    with st.chat_message("assistant"):
        with st.spinner("Thinking…"):
            try:
                response = ask_agent(user_input, agent_mode)
                answer   = response.get("answer", "No answer produced.")
                meta     = {
                    "agent_used": response.get("agent_used", "—"),
                    "duration_s": response.get("duration_s", "—"),
                }
                error = None
            except requests.exceptions.HTTPError as e:
                answer = f"API error {e.response.status_code}: {e.response.text}"
                meta   = {}
                error  = answer
            except Exception as e:
                answer = f"Unexpected error: {e}"
                meta   = {}
                error  = answer

        st.markdown(answer)

        if show_meta and not error and meta:
            c1, c2 = st.columns(2)
            c1.caption(f"Agent: **{meta['agent_used'].upper()}**")
            c2.caption(f"Time: **{meta['duration_s']}s**")

    st.session_state.messages.append({
        "role":    "assistant",
        "content": answer,
        "meta":    meta,
    })