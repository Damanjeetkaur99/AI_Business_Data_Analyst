import json
import logging
import re
import sqlite3
from pathlib import Path

import pandas as pd
import requests

# ==========================================================
# CONFIGURATION
# ==========================================================

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "data" / "sales.db"

OLLAMA_URL = "http://localhost:11434/api/generate"
MODEL = "llama3"

MAX_ROWS = 500
INSIGHT_SAMPLE_ROWS = 20

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s"
)

logger = logging.getLogger(__name__)

# ==========================================================
# DATABASE
# ==========================================================

def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

# ==========================================================
# LLM CALL
# ==========================================================

def ask_llm(prompt):
    try:
        response = requests.post(
            OLLAMA_URL,
            json={
                "model": MODEL,
                "prompt": prompt,
                "stream": False
            },
            timeout=120
        )
        response.raise_for_status()
        return response.json()["response"].strip()

    except Exception as e:
        logger.exception(e)
        return ""

# ==========================================================
# SQL HELPERS
# ==========================================================

def extract_sql(text):
    if not text:
        return ""

    text = text.replace("```sql", "").replace("```", "")

    match = re.search(r"(SELECT[\s\S]*?;)", text, re.IGNORECASE)
    if match:
        return match.group(1).strip()

    return ""

def validate_sql(sql):
    if not sql:
        return False

    sql = sql.lower().strip()

    if not sql.startswith("select"):
        return False

    banned = [
        "drop", "delete", "insert", "update", "alter",
        "truncate", "create", "pragma", "attach", "vacuum"
    ]

    return not any(re.search(rf"\b{w}\b", sql) for w in banned)

def execute_sql(sql):
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute(sql)
        rows = cursor.fetchmany(MAX_ROWS)
        return [dict(r) for r in rows]
    finally:
        conn.close()

# ==========================================================
# INTENT DETECTION
# ==========================================================

def detect_intent(question):
    q = question.lower()

    if "top" in q and "product" in q:
        return "top_products"
    if "top" in q and "customer" in q:
        return "top_customers"
    if "month" in q:
        return "monthly_sales"
    if "category" in q:
        return "category"
    if "city" in q:
        return "city"
    if "payment" in q:
        return "payment"
    if "stock" in q:
        return "stock"
    if "revenue" in q or "sales" in q:
        return "revenue"

    return "general"

def extract_limit(question):
    match = re.search(r"top\s+(\d+)", question.lower())
    return int(match.group(1)) if match else 10

# ==========================================================
# SQL GENERATOR
# ==========================================================

def generate_sql(question):
    intent = detect_intent(question)
    limit = extract_limit(question)

    if intent == "revenue":
        return """
SELECT ROUND(SUM(p.price * oi.quantity),2) AS total_revenue
FROM order_items oi
JOIN products p ON oi.product_id = p.product_id;
"""

    if intent == "top_products":
        return f"""
SELECT
p.product_name,
SUM(oi.quantity) AS units_sold,
ROUND(SUM(p.price * oi.quantity),2) AS revenue
FROM products p
JOIN order_items oi ON p.product_id = oi.product_id
GROUP BY p.product_id
ORDER BY revenue DESC
LIMIT {limit};
"""

    if intent == "top_customers":
        return f"""
SELECT
c.name,
ROUND(SUM(p.price * oi.quantity),2) AS total_spent
FROM customers c
JOIN orders o ON c.customer_id = o.customer_id
JOIN order_items oi ON o.order_id = oi.order_id
JOIN products p ON oi.product_id = p.product_id
GROUP BY c.customer_id
ORDER BY total_spent DESC
LIMIT {limit};
"""

    if intent == "monthly_sales":
        return """
SELECT
strftime('%Y-%m', o.order_date) AS month,
ROUND(SUM(p.price * oi.quantity),2) AS revenue
FROM orders o
JOIN order_items oi ON o.order_id = oi.order_id
JOIN products p ON oi.product_id = p.product_id
GROUP BY month
ORDER BY month;
"""

    if intent == "category":
        return """
SELECT
p.category,
ROUND(SUM(p.price * oi.quantity),2) AS revenue
FROM products p
JOIN order_items oi ON p.product_id = oi.product_id
GROUP BY p.category
ORDER BY revenue DESC;
"""

    if intent == "city":
        return """
SELECT
c.city,
ROUND(SUM(p.price * oi.quantity),2) AS revenue
FROM customers c
JOIN orders o ON c.customer_id = o.customer_id
JOIN order_items oi ON o.order_id = oi.order_id
JOIN products p ON oi.product_id = p.product_id
GROUP BY c.city
ORDER BY revenue DESC;
"""

    if intent == "payment":
        return """
SELECT
o.payment_method,
COUNT(*) AS total_orders,
ROUND(SUM(p.price * oi.quantity),2) AS revenue
FROM orders o
JOIN order_items oi ON o.order_id = oi.order_id
JOIN products p ON oi.product_id = p.product_id
GROUP BY o.payment_method
ORDER BY revenue DESC;
"""

    if intent == "stock":
        return """
SELECT product_name, category, stock
FROM products
WHERE stock <= 20
ORDER BY stock;
"""

    prompt = f"""
You are an expert SQLite analyst.

Generate ONLY a SQL SELECT query.

Schema:
customers(customer_id,name,email,city,age,gender,signup_date)
products(product_id,product_name,category,price,stock)
orders(order_id,customer_id,order_date,payment_method)
order_items(order_item_id,order_id,product_id,quantity)

Question:
{question}
"""

    sql = extract_sql(ask_llm(prompt))
    return sql if validate_sql(sql) else ""

# ==========================================================
# PANDAS ENGINE
# ==========================================================

def get_dataframe_schema(df):
    return "\n".join([f"{c} ({df[c].dtype})" for c in df.columns])

def generate_pandas_code(question, df):
    schema = get_dataframe_schema(df)

    prompt = f"""
You are a senior data analyst expert in pandas.

CRITICAL RULES:
- ONLY use columns from the schema below
- NEVER use "Index"
- NEVER assume column names
- ALWAYS inspect schema carefully
- If question involves time/trends:
    - find best date column
    - convert using pd.to_datetime()
    - group by month/year
- ALWAYS return a DataFrame or Series

DATAFRAME: df

COLUMNS:
{schema}

QUESTION:
{question}

OUTPUT RULES:
- ONLY pandas code
- NO explanations
- NO markdown
- NO imports
- LAST LINE must return DataFrame or Series
"""

    code = ask_llm(prompt)
    code = (
        code.replace("```python", "").replace("```", "").strip())

# Fix hallucinated Index column
    if "Index" in code:
        code = code.replace("Index", df.columns[0])

 # Fix common fake date columns
    date_cols = [
        c for c in df.columns
        if any(x in c.lower() for x in
               ["date", "signup", "created", "time"])]

    if date_cols:
        real = date_cols[0]
        wrong_names = [
            "date",
        "signup_date",
        "created_at",
        "created",
        "timestamp",
        "order_date"
    ]

    for w in wrong_names:
        code = code.replace(f'["{w}"]', f'["{real}"]')

    return code


def execute_dataframe_query(df, code):

    local = {
        "df": df.copy(),
        "pd": pd
    }

    try:

        lines = code.strip().split("\n")

        if not lines:
            raise Exception("No pandas code generated.")

        body = "\n".join(lines[:-1])
        last = lines[-1]

        if body.strip():
            exec(body, {}, local)

        result = eval(last, {}, local)

        if isinstance(result, pd.Series):
            result = result.reset_index()

        if not isinstance(result, pd.DataFrame):
            result = pd.DataFrame(result)

        result = result.reset_index(drop=True)

        return result

    except Exception as e:

        raise Exception(
            f"""
Pandas Execution Failed

Generated Code
------------------------
{code}

Actual Error
------------------------
{e}
"""
        )

# ==========================================================
# INSIGHT ENGINE
# ==========================================================

def generate_insight(question, result):
    if not result:
        return "No records found."

    sample = result[:INSIGHT_SAMPLE_ROWS]

    prompt = f"""
You are a senior business analyst.

Question: {question}

Data:
{json.dumps(sample, indent=2)}

Give:
- Executive Summary
- Insights
- Recommendation
"""

    out = ask_llm(prompt)
    return out if out.strip() else f"{len(result)} rows returned."

# ==========================================================
# CHART ENGINE
# ==========================================================

def choose_chart(result):

    if not result:
        return {"chart_type": "table", "x_axis": "", "y_axis": ""}

    cols = list(result[0].keys())

    # =========================
    # CASE 1: SINGLE VALUE → KPI (FIXED)
    # =========================
    if len(cols) == 1:
        col = cols[0]
        return {
            "chart_type": "kpi",
            "x_axis": col,
            "y_axis": col
        }

    # =========================
    # CASE 2: NORMAL DATA
    # =========================
    x = cols[0]
    y = cols[-1]

    # safety: avoid numeric x-axis bugs
    if x == y:
        if len(cols) > 1:
            x = cols[0]
            y = cols[1]

    if "date" in x.lower() or "month" in x.lower():
        chart = "line"
    elif len(result) <= 6:
        chart = "pie"
    else:
        chart = "bar"

    return {
        "chart_type": chart,
        "x_axis": x,
        "y_axis": y
    }

# ==========================================================
# MAIN ENGINE
# ==========================================================

def ask_data_analyst(question, dataframe=None):
    logger.info("=" * 50)
    logger.info(question)

    # ======================================================
    # PANDAS MODE
    # ======================================================
    if dataframe is not None:

        q = question.lower()

        # --------------------------------------------------
        # Built-in Signup Trend
        # --------------------------------------------------
        if "signup" in q and ("trend" in q or "over time" in q):

            date_col = next(
                (
                    c
                    for c in dataframe.columns
                    if "signup" in c.lower()
                    or "date" in c.lower()
                ),
                None,
            )

            if date_col:

                temp = dataframe.copy()

                temp[date_col] = pd.to_datetime(
                    temp[date_col],
                    errors="coerce"
                )

                temp = temp.dropna(subset=[date_col])

                temp["Month"] = (
                    temp[date_col]
                    .dt.to_period("M")
                    .astype(str)
                )

                result_df = (
                    temp.groupby("Month")
                    .size()
                    .reset_index(name="Customers")
                )

                result = result_df.to_dict("records")

                return {
                    "success": True,
                    "question": question,
                    "sql": "PANDAS",
                    "pandas_code": "Built-in Signup Trend",
                    "result": result,
                    "rows": len(result),
                    "insight": generate_insight(question, result),
                    "chart": {
                        "chart_type": "line",
                        "x_axis": "Month",
                        "y_axis": "Customers",
                    },
                }

        # --------------------------------------------------
        # Default Pandas Analysis
        # --------------------------------------------------
        try:

            code = generate_pandas_code(question, dataframe)

            result_df = execute_dataframe_query(
                dataframe,
                code
            )

            if result_df.empty:

                return {
                    "success": False,
                    "question": question,
                    "sql": "PANDAS",
                    "pandas_code": code,
                    "result": [],
                    "rows": 0,
                    "insight": "The generated pandas query returned no rows.",
                    "chart": {
                        "chart_type": "table"
                    },
                }

            if len(result_df) > MAX_ROWS:
                result_df = result_df.head(MAX_ROWS)

            result = result_df.to_dict(orient="records")

            return {
                "success": True,
                "question": question,
                "sql": "PANDAS",
                "pandas_code": code,
                "result": result,
                "rows": len(result),
                "insight": generate_insight(question, result),
                "chart": choose_chart(result),
            }

        except Exception as e:

            logger.exception(e)

            return {
                "success": False,
                "question": question,
                "sql": "",
                "pandas_code": code if "code" in locals() else "",
                "result": [],
                "rows": 0,
                "insight": str(e),
                "chart": {
                    "chart_type": "table"
                },
            }

    # ======================================================
    # SQL MODE
    # ======================================================

    sql = generate_sql(question)

    if not sql:
        return {
            "success": False,
            "question": question,
            "sql": "",
            "result": [],
            "rows": 0,
            "insight": "Unable to generate SQL.",
            "chart": {"chart_type": "table"},
        }

    if not validate_sql(sql):
        return {
            "success": False,
            "question": question,
            "sql": sql,
            "result": [],
            "rows": 0,
            "insight": "Unsafe SQL blocked.",
            "chart": {"chart_type": "table"},
        }

    try:
        result = execute_sql(sql)

    except Exception as e:

        logger.exception(e)

        return {
            "success": False,
            "question": question,
            "sql": sql,
            "result": [],
            "rows": 0,
            "insight": str(e),
            "chart": {"chart_type": "table"},
        }

    return {
        "success": True,
        "question": question,
        "sql": sql,
        "result": result,
        "rows": len(result),
        "insight": generate_insight(question, result),
        "chart": choose_chart(result),
    }


# ==========================================================
# TEST
# ==========================================================

if __name__ == "__main__":
    while True:
        q = input("Ask: ")

        if q.lower() == "exit":
            break

        r = ask_data_analyst(q)

        print(json.dumps(r, indent=2))