"""Streamlit chat UI: the answer, the SQL that ran, the result table, and cost per question.

Run: streamlit run src/rx_analyst/app.py
"""
import pandas as pd
import streamlit as st

from rx_analyst.agent import ask

st.set_page_config(page_title="Rx AI Analyst", page_icon="💊", layout="wide")
st.title("Rx AI Analyst")
st.caption("Ask about Medicare Part D prescribing. Answers come from read-only SQL on the gold layer.")

EXAMPLES = [
    "Which 5 molecules had the highest estimated brand-to-generic savings in 2023?",
    "Which specialty had the lowest generic claim rate in 2023?",
    "How did total drug cost change from 2022 to 2023 by pharmacologic class?",
]

if "history" not in st.session_state:
    st.session_state.history = []

with st.sidebar:
    st.subheader("Try")
    for ex in EXAMPLES:
        if st.button(ex):
            st.session_state.pending = ex

question = st.chat_input("Ask a question…") or st.session_state.pop("pending", None)
if question:
    with st.spinner("Querying the warehouse…"):
        st.session_state.history.append(ask(question))

for r in reversed(st.session_state.history):
    st.chat_message("user").write(r.question)
    with st.chat_message("assistant"):
        st.markdown(r.answer)
        if r.final_sql:
            with st.expander("SQL that ran"):
                st.code(r.final_sql, language="sql")
            if r.rows:
                st.dataframe(pd.DataFrame(r.rows, columns=r.columns), use_container_width=True)
        st.caption(f"{len(r.tool_calls)} tool calls · {r.latency_s}s · ${r.cost_usd:.4f}")
