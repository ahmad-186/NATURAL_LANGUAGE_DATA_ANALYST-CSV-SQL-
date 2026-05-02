# Natural Language Data Analyst

A LangChain project that lets you query an e-commerce SQLite database
and CSV file using plain English — no SQL required.

## What you learn

| Concept | File |
|---|---|
| `SQLDatabase` — schema injection into prompts | `agents/sql_agent.py` |
| `create_sql_agent` — ReAct + function-calling | `agents/sql_agent.py` |
| `QueryCheckerTool` — automatic SQL correction | (used internally by the agent) |
| `create_pandas_dataframe_agent` | `agents/pandas_agent.py` |
| Query routing (SQL vs Pandas) | `utils/router.py` |
| Streamlit chat UI with session state | `app.py` |

## Project structure

```
nl_data_analyst/
├── app.py                    # Streamlit UI
├── requirements.txt
├── .env.example
├── Evaluations/
|   ├── evaluation.py            # CLI test runner
│
├── data/
│   ├── seed_database.py      # generates ecommerce.db
│   ├── generate_csv.py       # exports sales_data.csv from the DB
│   ├── ecommerce.db          # created by seed_database.py
│   └── sales_data.csv        # created by generate_csv.py
│
├── agents/
│   ├── sql_agent.py          # SQL Agent (LangChain)
│   └── pandas_agent.py       # Pandas Agent (LangChain Experimental)
│
└── utils/
    ├── router.py             # keyword-based query router
    └── schema_inspector.py   # reads DB schema for the sidebar
```

## Database schema

```
customers  → customer_id, name, email, region, joined_date
products   → product_id, name, category, price
orders     → order_id, customer_id, order_date, status, total_amount
order_items→ item_id, order_id, product_id, quantity, unit_price
```

## Setup

### 1. Clone / unzip the project

```bash
cd nl_data_analyst
```

### 2. Create a virtual environment

```bash
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Add your OpenAI API key

```bash
cp .env.example .env
# edit .env and paste your key
```

### 5. Seed the database and generate CSV

```bash
python data/seed_database.py
python data/generate_csv.py
```

### 6. (Optional) Run CLI tests

```bash
python test_agents.py
```

### 7. Launch the Streamlit app

```bash
streamlit run app.py
```

Open http://localhost:8501 in your browser.

## Example questions to try

- "What was the highest-selling category in March 2024?"
- "Show me the top 5 customers by total spend"
- "Which region generates the most revenue?"
- "How many orders were refunded in 2023?"
- "What is the best-selling product overall?"
- "What is the month-over-month revenue trend?"

## Key LangChain concepts explained

### SQLDatabase + schema injection
LangChain's `SQLDatabase.from_uri()` connects to SQLite and reads the full
schema (CREATE TABLE statements + sample rows). This schema is automatically
injected into every agent prompt — that's the "schema injection" technique.

### QueryCheckerTool (automatic SQL correction)
The SQL agent has a built-in `sql_db_query_checker` tool. Before running any
query, the agent passes the SQL through this tool which asks the LLM to
review and fix syntax errors. Enable `verbose=True` to see it in action.

### create_pandas_dataframe_agent
This agent writes Python/Pandas code and executes it in a restricted Python
REPL. The LLM sees `df.head()`, `df.dtypes`, and `df.describe()` in its
system prompt so it understands the data before writing any code.