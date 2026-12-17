"""Streamlit chat UI: shows the answer, the generated SQL and the tables used."""
import streamlit as st

from rx_analyst.agent import ask

st.title("Rx AI Analyst")
q = st.chat_input("Ask about Medicare Part D prescribing…")
if q:
    st.chat_message("user").write(q)
    with st.spinner("Thinking…"):
        st.chat_message("assistant").markdown(ask(q))
