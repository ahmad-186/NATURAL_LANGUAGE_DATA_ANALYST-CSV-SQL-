from langchain_community.utilities import SQLDatabase
from langchain_community.agent_toolkits import create_sql_agent
from langchain_mistralai import ChatMistralAI
from langchain_classic.agents.agent_types import AgentType
from dotenv import load_dotenv
import os

load_dotenv()

# ── Custom prefix injected into the agent's system prompt ───────────────────
# create_sql_agent accepts a `prefix` argument that prepends custom instructions
# to the built-in ReAct prompt. This is where we fix the Mistral parsing issue
# without needing to rewrite the entire prompt from scratch.


AGENT_PREFIX = """You are an expert e-commerce data analyst with deep SQL knowledge.
You have access to a SQLite database containing: customers, products, orders, order_items.
 
DOMAIN RULES:
- Always check the schema first if you are unsure about column names.
- Always validate SQL with the query checker tool before running it.
- Never use SELECT * — always name specific columns.
- For revenue calculations use: quantity * unit_price from order_items.
- For accurate sales data filter: WHERE status = 'completed'
- Write raw SQL only — no markdown fences, no backticks around SQL.
 
ONE STEP PER RESPONSE — this is mandatory:
- Write exactly ONE (Thought + Action + Action Input) block, then STOP immediately.
- Do NOT write Observation yourself — the system fills that in automatically.
- Do NOT write Final Answer in the same response as an Action.
- Only write Final Answer when you have all information and need no more tool calls.
- After writing Action Input: stop. Do not continue writing."""



def build_sql_agent(db_path: str, verbose: bool = True):
    """
    Returns a runnable LangChain SQL agent.
 
    Parameters
    ----------
    db_path : str
        Absolute or relative path to the SQLite file.
    verbose : bool
        When True, prints every agent reasoning step to stdout (great for learning).
 
    Returns
    -------
    AgentExecutor — call agent.invoke({"input": "your question"})
    """

    # 1. Connect LangChain to the SQLite database.
    #    SQLDatabase reads the schema and passes it into every prompt so the
    #    LLM knows what tables/columns exist without you doing anything extra.
    db_path = db_path.replace('\\', '/')
    db = SQLDatabase.from_uri(
        f"sqlite:///{db_path}",
        sample_rows_in_table_info=3     # include 3 sample rows per table in the prompt
    )


    # 2. The LLM Powering the agent

    # ── 2. Mistral LLM ──────────────────────────────────────────────────────
    # mistral-small-latest  → fast & cheap (good for simple lookups)
    # mistral-medium-latest → better reasoning (recommended for complex joins)
    # mistral-large-latest  → most capable (use for tricky multi-step queries)

    llm = ChatMistralAI(
        model = "mistral-small-2506",
        temperature=0,
        streaming=False
    )

    # 3. Build the agent.
    #    Internally, create_sql_agent wires up four tools:
    #      - sql_db_list_tables      : lists available tables
    #      - sql_db_schema           : fetches CREATE TABLE + sample rows
    #      - sql_db_query_checker    : rewrites bad SQL (QueryCheckerChain)
    #      - sql_db_query            : executes the final SQL


    agent = create_sql_agent(
        llm=llm,
        db=db,
        agent_type="zero-shot-react-description",
        verbose=verbose,
        prefix=AGENT_PREFIX,            # ← injects custom instructions
        handle_parsing_errors=(
            "You wrote both an Action and a Final Answer in the same response, "
            "or wrote Observation yourself. "
            "Write ONLY: Thought + Action + Action Input — then stop. "
            "OR write ONLY: Thought + Final Answer — then stop. Never both."
        ),
        max_iterations=10
    )

    return agent

def query_sql(agent, question: str) -> str:
    """
    Run a natural-language question through the SQL agent.
 
    Parameters
    ----------
    agent : AgentExecutor
        Built by build_sql_agent().
    question : str
        Plain-English question, e.g. "What was the top category in March?"
 
    Returns
    -------
    str
        The agent's final plain-English answer.
    """

    result = agent.invoke({"input": question})
    return result.get("output", "No answer produced.")



if __name__ == "__main__":
    agent = build_sql_agent(db_path=r"D:\Projects\CSVSQL Natural Language Data Analyst\data\ecommerce.db")
    result = agent.invoke({"input": "Which product is the most selling one"})
    print(result)