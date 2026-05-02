"""
utils/router.py
---------------
Lightweight keyword router: decides whether a user question should go to the
SQL agent (structured joins, aggregations, cross-table queries) or the Pandas
agent (flat CSV analysis, date filtering, quick stats).
 
For a production system you could replace this with a small LLM call that
classifies the intent — but keyword routing is fast, free, and easy to debug.
"""

SQL_KEYWORDS = {
    "join", "table", "schema", "database", "sql",
    "customer", "customers", "order", "orders",
    "who", "which customer", "how many customers",
    "top customer", "list all",
}
 
PANDAS_KEYWORDS = {
    "csv", "dataframe", "column", "row", "trend",
    "plot", "chart", "average", "mean", "median",
    "correlation", "describe", "distribution",
}

def route_query(question: str) -> str:
    """
    Returns 'sql' or 'pandas' based on question keywords.
    Defaults to 'sql' when ambiguous.
    """
    q = question.lower()

    pandas_score = sum(1 for kw in PANDAS_KEYWORDS if kw in q)
    sql_score    = sum(1 for kw in SQL_KEYWORDS    if kw in q)

    if pandas_score > sql_score:
        return "pandas"
    
    return "sql"                # SQL agent is the default (more powerful for cross-table queries)