# ==========================================================
# AI BUSINESS ANALYST
# Imports + Sidebar + Upload + Dataset Profile
# ==========================================================

import io
import streamlit as st
import pandas as pd
import plotly.express as px

from Ai_layer import ask_data_analyst

from azure_storage import AzureStorage

storage = AzureStorage()

# ==========================================================
# PAGE CONFIG
# ==========================================================

st.set_page_config(
    page_title="AI Business Analyst",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded"
)

# ==========================================================
# CUSTOM CSS
# ==========================================================

st.markdown("""
<style>

.main{
    background:#f5f7fb;
}

.stButton>button{
    width:100%;
    height:48px;
    border-radius:10px;
    font-weight:bold;
}

.kpi{
    background:white;
    padding:18px;
    border-radius:12px;
    text-align:center;
    box-shadow:0 2px 10px rgba(0,0,0,.08);
}

</style>
""", unsafe_allow_html=True)

# ==========================================================
# SESSION STATE
# ==========================================================

if "history" not in st.session_state:
    st.session_state.history = []

if "response" not in st.session_state:
    st.session_state.response = None

if "uploaded_df" not in st.session_state:
    st.session_state.uploaded_df = None

# ==========================================================
# SIDEBAR
# ==========================================================

with st.sidebar:

    st.title("🤖 AI Business Analyst")

    source = st.radio(

        "Choose Data Source",

        [

            "Demo Database",

            "Upload CSV / Excel"

        ]

    )

    # -----------------------------
    # Upload File
    # -----------------------------

    if source == "Upload CSV / Excel":

        uploaded_file = st.file_uploader(

            "Upload Dataset",

            type=["csv", "xlsx"]

        )

        if uploaded_file is not None:
            try:
                # Upload the file to Azure Blob Storage
                  blob_name = storage.upload_file(uploaded_file)
                  st.success(f"☁️ Uploaded to Azure: {blob_name}")
                  # Reset file pointer so pandas can read it
                  uploaded_file.seek(0)

                  if uploaded_file.name.endswith(".csv"):
                      st.session_state.uploaded_df = pd.read_csv(uploaded_file)
                  else:
                      st.session_state.uploaded_df = pd.read_excel(uploaded_file)

                  st.success("✅ Dataset Loaded")

            except Exception as e:
                st.error(f"Upload Failed: {e}")

        else:
            st.session_state.uploaded_df = None
            st.success("Connected to SQLite Database")

        st.markdown("---")
        st.markdown("### Example Questions")

    st.markdown("""

- Total Revenue

- Monthly Sales

- Top 10 Products

- Top 5 Customers

- Category Sales

- Revenue by City

- Payment Analysis

- Low Stock Products

""")

    st.markdown("---")

    st.caption("Powered by Ollama + Llama3")

# ==========================================================
# TITLE
# ==========================================================

st.title("📊 AI Powered Business Analyst")

st.write(
    "Ask business questions in natural language and let AI analyze your SQL database or your uploaded dataset."
)



# ==========================================================
# USER INPUT
# ==========================================================

question = st.text_input(

    "Ask a Business Question",

    placeholder="Example: Show top 10 selling products"

)

analyze = st.button("🚀 Analyze")

# ==========================================================
# HELPERS
# ==========================================================

def generate_dataset_summary(df):

    numeric_cols = df.select_dtypes(include="number").columns
    text_cols = df.select_dtypes(include="object").columns
    date_cols = df.select_dtypes(include=["datetime64", "datetime64[ns]"]).columns

    missing = int(df.isna().sum().sum())
    duplicates = int(df.duplicated().sum())

    entity = "General Dataset"

    if any("customer" in c.lower() for c in df.columns):
        entity = "Customer Dataset"
    elif any("product" in c.lower() for c in df.columns):
        entity = "Product Dataset"
    elif any("order" in c.lower() or "sales" in c.lower() for c in df.columns):
        entity = "Sales Dataset"

    possible_keys = [c for c in df.columns if "id" in c.lower()]
    primary_key = possible_keys[0] if possible_keys else "Not Detected"

    return {
        "Total Records": len(df),
        "Total Columns": len(df.columns),
        "Numeric Columns": len(numeric_cols),
        "Text Columns": len(text_cols),
        "Date Columns": len(date_cols),
        "Missing Values": missing,
        "Duplicate Rows": duplicates,
        "Detected Entity": entity,
        "Primary Identifier": primary_key,
    }


def generate_recommended_questions(df):

    cols = [c.lower() for c in df.columns]

    questions = []

    if any("age" in c for c in cols):
        questions.append("What is the average customer age?")

    if any("gender" in c for c in cols):
        questions.append("Gender distribution of customers")

    if any("city" in c or "region" in c for c in cols):
        questions.append("Customers by location")

    if any("date" in c or "signup" in c for c in cols):
        questions.append("Customer signup trends over time")

    if any("product" in c for c in cols):
        questions.append("Top selling products")

    if any("revenue" in c or "sales" in c for c in cols):
        questions.append("Revenue trends over time")

    return questions[:5]

# ==========================================================
# DATASET INTELLIGENCE
# ==========================================================

def detect_dataset_structure(df):

    detected = {}

    for col in df.columns:

        name = col.lower()

        if any(x in name for x in [
            "sale",
            "revenue",
            "amount",
            "price",
            "income"
        ]):

            detected["Revenue"] = col

        elif any(x in name for x in [
            "product",
            "item",
            "sku"
        ]):

            detected["Product"] = col

        elif any(x in name for x in [
            "customer",
            "client",
            "buyer",
            "name"
        ]):

            detected["Customer"] = col

        elif any(x in name for x in [
            "date",
            "order date",
            "invoice"
        ]):

            detected["Date"] = col

        elif any(x in name for x in [
            "region",
            "city",
            "state",
            "country"
        ]):

            detected["Location"] = col

        elif any(x in name for x in [
            "quantity",
            "qty",
            "units"
        ]):

            detected["Quantity"] = col

        elif "profit" in name:

            detected["Profit"] = col

        elif "discount" in name:

            detected["Discount"] = col

    return detected

def show_dataset_intelligence(df):

    st.header("🧠 Dataset Intelligence")

    # =========================
    # 📋 SUMMARY (TOP SECTION)
    # =========================
    st.subheader("📋 Dataset Summary")

    summary = generate_dataset_summary(df)
    st.json(summary)

    st.subheader("💡 Recommended Questions")

    questions = generate_recommended_questions(df)

    for q in questions:
        st.markdown(f"- {q}")

    st.divider()

    # =========================
    # BASIC METRICS
    # =========================
    memory = df.memory_usage(deep=True).sum()/1024/1024
    missing = int(df.isna().sum().sum())
    duplicates = int(df.duplicated().sum())

    numeric = len(df.select_dtypes(include="number").columns)
    text = len(df.select_dtypes(include="object").columns)
    date = len(df.select_dtypes(include=["datetime64","datetime64[ns]"]).columns)

    c1,c2,c3,c4 = st.columns(4)

    c1.metric("Rows", len(df))
    c2.metric("Columns", len(df.columns))
    c3.metric("Memory", f"{memory:.2f} MB")
    c4.metric("Missing", missing)

    c1,c2,c3,c4 = st.columns(4)

    c1.metric("Duplicates", duplicates)
    c2.metric("Numeric", numeric)
    c3.metric("Text", text)
    c4.metric("Date", date)

    st.divider()

    # =========================
    # DETECTED COLUMNS
    # =========================
    detected = detect_dataset_structure(df)

    st.subheader("🎯 AI Detected Columns")

    detect_df = pd.DataFrame({
        "Business Field": detected.keys(),
        "Detected Column": detected.values()
    })

    st.dataframe(detect_df, use_container_width=True, hide_index=True)

    # =========================
    # COLUMN INFO
    # =========================
    st.subheader("📋 Column Information")

    info = pd.DataFrame({
        "Column": df.columns,
        "Data Type": df.dtypes.astype(str),
        "Missing": df.isna().sum(),
        "Unique": df.nunique()
    })

    st.dataframe(info, use_container_width=True, hide_index=True)

    # =========================
    # NUMERIC STATS
    # =========================
    st.subheader("📈 Numeric Statistics")

    numeric_df = df.select_dtypes(include="number")

    if not numeric_df.empty:
        st.dataframe(numeric_df.describe().round(2), use_container_width=True)

    # =========================
    # PREVIEW
    # =========================
    st.subheader("👀 Dataset Preview")

    st.dataframe(df.head(50), use_container_width=True, height=350)


def format_number(value):

    try:

        value = float(value)

        if value >= 1_000_000_000:
            return f"{value/1_000_000_000:.2f}B"

        elif value >= 1_000_000:
            return f"{value/1_000_000:.2f}M"

        elif value >= 1_000:
            return f"{value/1_000:.2f}K"

        return f"{value:.2f}"

    except:
        return value


# ==========================================================
# KPI CARDS
# ==========================================================

def show_kpis(df):

    if df.empty:
        return

    numeric = df.select_dtypes(include="number")

    c1, c2, c3, c4 = st.columns(4)

    with c1:

        st.metric("Rows", len(df))

    with c2:

        st.metric("Columns", len(df.columns))

    with c3:

        st.metric(
            "Numeric Columns",
            len(numeric.columns)
        )

    with c4:

        memory = df.memory_usage(deep=True).sum()/1024/1024

        st.metric(
            "Memory",
            f"{memory:.2f} MB"
        )


# ==========================================================
# SQL VIEW
# ==========================================================

def show_sql(ai_result):

    if not ai_result:
        return

    with st.expander("📝 Generated Query", expanded=False):

        # Uploaded CSV / Excel
        if ai_result.get("sql") == "PANDAS ANALYSIS":

            st.subheader("Generated Pandas Code")

            st.code(

                ai_result.get("pandas_code", ""),

                language="python"

            )

        # SQLite Database
        else:

            st.subheader("Generated SQL")

            st.code(

                ai_result.get("sql", ""),

                language="sql"

            )


# ==========================================================
# RESULT TABLE
# ==========================================================

def show_table(df):

    st.subheader("📋 Result")

    st.dataframe(

        df,

        use_container_width=True,

        height=500

    )


# ==========================================================
# SMART CHARTS
# ==========================================================

def show_chart(ai_result):

    if not ai_result:
        return

    if not ai_result["success"]:
        return

    df = pd.DataFrame(ai_result["result"])

    if df.empty:
        return

    chart = ai_result.get("chart", {})
    chart_type = chart.get("chart_type", "table")
    x = chart.get("x_axis")
    y = chart.get("y_axis")

    st.subheader("📊 Visualization")

    try:

        # =========================
        # KPI FIX
        # =========================
        if chart_type == "kpi":
            if len(df.columns) == 1:
                col = df.columns[0]
                st.metric(col, df.iloc[0][col])
            else:
                st.metric("Value", df.iloc[0, 0])
            return

        # =========================
        # BAR
        # =========================
        if chart_type == "bar":
            if x and y:
                fig = px.bar(df, x=x, y=y, text_auto=True)
            else:
                st.dataframe(df)
                return

        # =========================
        # LINE
        # =========================
        elif chart_type == "line":
            if x and y:
                fig = px.line(df, x=x, y=y, markers=True)
            else:
                st.dataframe(df)
                return

        # =========================
        # PIE
        # =========================
        elif chart_type == "pie":
            if x and y:
                fig = px.pie(df, names=x, values=y, hole=0.35)
            else:
                st.dataframe(df)
                return

        # =========================
        # SCATTER
        # =========================
        elif chart_type == "scatter":
            if x and y:
                fig = px.scatter(df, x=x, y=y)
            else:
                st.dataframe(df)
                return

        # =========================
        # FALLBACK
        # =========================
        else:
            st.dataframe(df)
            return

        fig.update_layout(
            template="plotly_white",
            height=550
        )

        st.plotly_chart(
            fig,
            use_container_width=True
        )

    except Exception as e:
        st.warning(f"Unable to generate chart : {e}")

# ==========================================================
# AI INSIGHT
# ==========================================================

def show_ai_insight(ai_result):

    if not ai_result:

        return

    st.subheader("🧠 AI Business Insight")

    if ai_result["success"]:

        st.success(

            ai_result["insight"]

        )

    else:

        st.error(

            ai_result["insight"]

        )


# ==========================================================
# DOWNLOADS
# ==========================================================

def show_downloads(ai_result):

    if not ai_result:

        return

    if not ai_result["success"]:

        return

    st.subheader("⬇ Download Results")

    result_df = pd.DataFrame(

        ai_result["result"]

    )

    col1, col2 = st.columns(2)

    with col1:

        st.download_button(

            "📄 Download CSV",

            result_df.to_csv(index=False),

            "query_result.csv",

            "text/csv"

        )

    with col2:

        insight = ai_result.get(

            "insight",

            ""

        )

        st.download_button(

            "🤖 Download AI Insight",

            insight,

            "AI_Insight.txt",

            "text/plain"

        )


# ==========================================================
# CHAT HISTORY
# ==========================================================

def show_history():

    if not st.session_state.history:

        return

    st.subheader("🕒 Previous Questions")

    for item in reversed(

        st.session_state.history[-10:]

    ):

        with st.expander(item["question"]):

            st.write(item["insight"])


# ==========================================================
# COMPLETE RESULT
# ==========================================================

def show_result(ai_result):

    if not ai_result:

        return

    if not ai_result["success"]:

        st.error(ai_result["insight"])

        return

    df = pd.DataFrame(

        ai_result["result"]

    )

    show_kpis(df)

    st.divider()

    show_sql(ai_result)

    st.divider()

    show_table(df)

    st.divider()

    show_chart(ai_result)

    st.divider()

    show_ai_insight(ai_result)

    st.divider()

    show_downloads(ai_result)

# ==========================================================
# MAIN APPLICATION
# ==========================================================

if analyze:

    if not question.strip():

        st.warning("Please enter a business question.")

        st.stop()

    with st.spinner("🤖 AI is analyzing your data..."):

        try:

            # --------------------------------------------------
            # DEMO DATABASE MODE
            # --------------------------------------------------

            if source == "Demo Database":

                response = ask_data_analyst(
                    question=question
                )

            # --------------------------------------------------
            # UPLOADED FILE MODE
            # --------------------------------------------------

            else:

                if st.session_state.uploaded_df is None:

                    st.error("Please upload a CSV or Excel file first.")

                    st.stop()

                response = ask_data_analyst(

                    question=question,

                    dataframe=st.session_state.uploaded_df

                )

            st.session_state.response = response

            if response["success"]:

                st.session_state.history.append({

                    "question": question,

                    "insight": response["insight"]

                })

        except Exception as e:

            st.session_state.response = {

                "success": False,

                "insight": str(e)

            }



# ==========================================================
# DISPLAY AI RESULT
# ==========================================================

# Show Dataset Intelligence for uploaded files

if st.session_state.uploaded_df is not None:

    show_dataset_intelligence(
        st.session_state.uploaded_df
    )

    st.divider()

if st.session_state.response:

    response = st.session_state.response

    if response["success"]:

        st.success("✅ Analysis Completed")

        show_result(response)

        show_history()

    else:

        st.error(response["insight"])

# ==========================================================
# FOOTER
# ==========================================================

st.divider()

st.caption(
    "🚀 AI Business Analyst | SQLite • CSV • Excel • Plotly • Ollama • Llama 3"
)