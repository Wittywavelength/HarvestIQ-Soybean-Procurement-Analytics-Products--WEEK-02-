from pathlib import Path
import pandas as pd
import streamlit as st

st.set_page_config(page_title="Malwa Soya procurement", layout="centered")
st.title("Gate or mandi?")

@st.cache_data
def load(name): return pd.read_parquet(f"data/clean/{name}.parquet")

if not Path("data/clean/measures.parquet").exists():
    st.error("Run `python -m src.run` first."); st.stop()
m, w = load("measures"), load("weekly")
if load("public_prices").empty:
    st.warning("Agmarknet files not loaded: no Indore price comparison yet.")
t1, t2, t3 = st.tabs(["Landed cost", "Below MSP", "Deductions"])
with t1:
    st.caption("Rs per standard quintal, yellow soybean, by week")
    st.line_chart(w.pivot(index="week", columns="channel", values="landed_cost"))
with t2:
    y = m[m.below_msp.notna()].astype({"below_msp": float})
    st.metric("Purchases below MSP", int(y.below_msp.sum()))
    st.bar_chart(y.groupby("week").below_msp.mean() * 100)
    st.dataframe(y[y.below_msp == 1][["txn_date", "party_code", "market", "rate_qtl"]], hide_index=True)
with t3:
    d = m[(m.deduction_pct > 0) & ~m.amount_mismatch]
    st.metric("Deduction due but not applied", len(d))
    st.dataframe(d[["txn_date", "party_code", "market", "deduction_pct"]], hide_index=True)
    st.line_chart(w.pivot(index="week", columns="channel", values="moisture"))
