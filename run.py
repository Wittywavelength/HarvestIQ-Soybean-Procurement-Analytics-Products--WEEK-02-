"""One command: python -m src.run. Logs counts only, never row contents."""
from pathlib import Path
import duckdb
from .load import read_raw, clean
from .public import load_public
from .rules import MSP, MANDI_FEE, TRANSPORT, msp_on
from .privacy import scan

def main():
    raw = read_raw()
    purchases_clean, rejected = clean(raw)
    public_prices = load_public()
    costs = purchases_clean[["source_file", "source_row"]].copy()
    costs["msp"] = purchases_clean.txn_date.map(msp_on)
    costs["fee"] = MANDI_FEE
    costs["transport"] = purchases_clean.market.map(TRANSPORT).fillna(0)
    db = duckdb.connect()
    for n, t in dict(purchases_clean=purchases_clean, costs=costs, public_prices=public_prices).items():
        db.register(n, t)
    db.execute(Path("sql/tables.sql").read_text())
    for d in ("data/clean", "outputs"): Path(d).mkdir(parents=True, exist_ok=True)
    for n in ["purchases_clean", "public_prices", "farmers", "buy_points", "calendar", "measures", "weekly"]:
        db.execute(f"COPY {n} TO 'data/clean/{n}.parquet' (FORMAT parquet)")
    rejected.to_csv("outputs/set_aside.csv", index=False)
    db.execute("COPY (SELECT txn_no,txn_date,party_code,market,rate_qtl FROM measures WHERE below_msp ORDER BY ALL) TO 'outputs/below_msp.csv' (HEADER)")
    db.execute("COPY (SELECT txn_no,txn_date,party_code,market,deduction_pct,amount FROM measures WHERE deduction_pct>0 AND NOT amount_mismatch ORDER BY ALL) TO 'outputs/deduction_not_applied.csv' (HEADER)")
    if len(public_prices):
        days = purchases_clean.txn_date
        gaps = [f"{m},{d.date()}" for m in ("Indore", "Dewas")
                for d in sorted(set(__import__('pandas').date_range(days.min(), days.max())) - set(public_prices[public_prices.market == m].day))]
        Path("outputs/missing_public_days.csv").write_text("market,day\n" + "\n".join(gaps))
    c = purchases_clean
    p = c[c.kind == "Purchase"]
    q = lambda s: db.execute(s).fetchone()[0]
    stats = {"rows read": len(raw), **rejected.reason.value_counts().to_dict(), "rows loaded": len(c),
             "purchases": len(p), "sales (context only)": len(c) - len(p),
             "purchases: moisture missing or text": int(p.moisture_pct.isna().sum()),
             "purchases: foreign matter missing or text": int(p.fm_pct.isna().sum()),
             "purchases: buy point blank": int((p.market == "Unknown").sum()),
             "reused TXN_NO (kept, flagged)": int(c.txn_no_reused.sum()),
             "amount differs from qty x rate": int(c.amount_mismatch.sum()),
             "deduction due but not applied": q("SELECT count(*) FROM measures WHERE deduction_pct>0 AND NOT amount_mismatch"),
             "yellow purchases below MSP": q("SELECT count(*) FROM measures WHERE below_msp"),
             "public price rows": len(public_prices)}
    Path("outputs/data_quality.md").write_text(
        "# Data quality note\n\nQuantity unit: **quintal** (1 bag = 60 kg).\n\n| Item | Rows |\n|---|---|\n"
        + "".join(f"| {k} | {v} |\n" for k, v in stats.items()))
    for k, v in stats.items(): print(f"{k}: {v}")
    hits = scan(raw)
    if hits: raise SystemExit(f"PRIVACY CHECK FAILED in: {hits}")
    print("privacy check: passed")

if __name__ == "__main__": main()
