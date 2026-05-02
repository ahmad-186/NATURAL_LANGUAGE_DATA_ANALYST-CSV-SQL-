"""
agents/pandas_agent.py
----------------------
Pandas DataFrame agent powered by Mistral AI.
Uses create_pandas_dataframe_agent with zero-shot-react-description.

Fixes applied (same as sql_agent.py):
  1. warnings.filterwarnings  → suppresses "Parameter `stop` not yet supported"
  2. streaming=False          → Mistral returns one complete block per step,
                                prevents "both Final Answer and Action" crash
  3. prefix=AGENT_PREFIX      → injects ONE-STEP-PER-RESPONSE instruction into
                                the built-in prompt without replacing it
  4. handle_parsing_errors    → correction message guides Mistral to self-fix
  5. Mistral replaces OpenAI  → no AgentType import, no OPENAI_API_KEY needed

.env requirement:
    MISTRAL_API_KEY=your-mistral-api-key-here
"""

import os
import warnings
from dotenv import load_dotenv

import pandas as pd
from langchain_experimental.agents import create_pandas_dataframe_agent
from langchain_mistralai            import ChatMistralAI

load_dotenv()

# Mistral does not support the `stop` parameter that LangChain's ReAct agent
# sends. Harmless — Mistral ignores it — but floods the terminal. Suppressed.
warnings.filterwarnings("ignore", message="Parameter `stop` not yet supported")


# ── Custom prefix ────────────────────────────────────────────────────────────
# Injected at the top of the built-in pandas agent prompt.
# Mirrors the SQL agent prefix so both agents behave consistently.

AGENT_PREFIX = """You are an expert e-commerce data analyst working with a pandas DataFrame.
The DataFrame is already loaded as `df` and contains e-commerce sales data with columns:
  order_id, order_date, year, month, month_name, status, customer_name,
  region, product_name, category, quantity, unit_price, line_total

DOMAIN RULES:
- Use df.dtypes and df.head() mentally — the schema is already in your context.
- For revenue always use the 'line_total' column (quantity * unit_price pre-computed).
- For accurate sales filter: df[df['status'] == 'completed']
- Write clean Python/pandas code — no markdown fences, no backticks around code.
- Never use print() — return the final value directly as the Action Input result.

ONE STEP PER RESPONSE — this is mandatory:
- Write exactly ONE (Thought + Action + Action Input) block, then STOP immediately.
- Do NOT write Observation yourself — the system fills that in automatically.
- Do NOT write Final Answer in the same response as an Action.
- Only write Final Answer when you have all the information needed.
- After writing Action Input: stop. Do not continue writing."""


def build_pandas_agent(csv_path: str, verbose: bool = True):
    """
    Loads the CSV into a DataFrame and returns a LangChain Pandas agent
    powered by Mistral AI.

    Parameters
    ----------
    csv_path : str
        Path to the CSV file. Windows backslashes handled automatically.
    verbose : bool
        When True prints every generated code snippet and result.

    Returns
    -------
    tuple[AgentExecutor, pd.DataFrame]
        The agent and the loaded DataFrame (useful for UI display).
    """

    # ── 1. Load CSV into DataFrame ───────────────────────────────────────────
    csv_path = csv_path.replace("\\", "/")
    df = pd.read_csv(csv_path, parse_dates=["order_date"])

    if verbose:
        print(f"\n── DataFrame loaded ──────────────────────────")
        print(f"  shape   : {df.shape}")
        print(f"  columns : {list(df.columns)}")
        print()

    # ── 2. Mistral LLM ───────────────────────────────────────────────────────
    # streaming=False → same fix as sql_agent — prevents the parser from seeing
    # two reasoning steps merged into one chunk.
    llm = ChatMistralAI(
        model="mistral-small-2506",     # swap to mistral-large-latest for harder queries
        temperature=0,
        streaming=False,                # ← critical fix for parsing errors
        mistral_api_key=os.getenv("MISTRAL_API_KEY"),
    )

    # ── 3. Build the agent ───────────────────────────────────────────────────
    # agent_type="zero-shot-react-description" → Mistral-compatible ReAct loop,
    # no function-calling protocol, no AgentType import needed.
    #
    # prefix=AGENT_PREFIX → prepends our custom instructions to the built-in
    # pandas agent prompt without replacing it.
    #
    # allow_dangerous_code=True → required by LangChain when executing pandas
    # code; safe here because we control the CSV source.
    agent = create_pandas_dataframe_agent(
        llm=llm,
        df=df,
        agent_type="zero-shot-react-description",
        verbose=verbose,
        prefix=AGENT_PREFIX,
        allow_dangerous_code=True,
        handle_parsing_errors=(
            "You wrote both an Action and a Final Answer in the same response, "
            "or wrote Observation yourself. "
            "Write ONLY: Thought + Action + Action Input — then stop. "
            "OR write ONLY: Thought + Final Answer — then stop. Never both."
        ),
        max_iterations=15,
    )

    return agent, df


def query_csv(agent, question: str) -> str:
    """
    Run a plain-English question through the Pandas agent.

    Parameters
    ----------
    agent : AgentExecutor
        Built by build_pandas_agent().
    question : str
        e.g. "What is the best-selling product category?"

    Returns
    -------
    str
        The agent's final plain-English answer.
    """
    result = agent.invoke({"input": question})
    return result.get("output", "No answer produced.")


# ── quick test ───────────────────────────────────────────────────────────────
if __name__ == "__main__":
    csv = r"D:\Projects\CSVSQL Natural Language Data Analyst\data\sales_data.csv"
    agent, df = build_pandas_agent(csv_path=csv, verbose=True)

    questions = [
        "What is the best-selling product category by total revenue?",
        "Which region has the highest number of completed orders?",
        "What is the average order value per month in 2024?",
        "Show the top 5 products by quantity sold.",
    ]

    for q in questions:
        print(f"\n{'='*60}\nQ: {q}")
        print(query_csv(agent, q))