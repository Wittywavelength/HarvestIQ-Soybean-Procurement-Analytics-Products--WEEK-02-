import glob
import pandas as pd
import pandera.pandas as pa
from .rules import *

COLS = "TXN_NO TXN_DATE TYPE PARTY_CODE PARTY_NAME MOBILE VILLAGE VARIETY GRADE QTY UNIT RATE AMOUNT MARKET PAY_DATE REMARKS MOISTURE FOREIGN_MATTER".split()
TYPES = {"Kharidi": "Purchase", "PUR": "Purchase", "Purchase": "Purchase",
         "Sale": "Sale", "Oil Sale": "Sale", "Meal Sale": "Sale"}

def read_raw(folder="data/raw"):
    files = sorted(glob.glob(f"{folder}/*.csv"))
    if len(files) != 12: raise SystemExit(f"Expected 12 monthly files, found {len(files)}")
    out = []
    for f in files:
        d = pd.read_csv(f, dtype=str, keep_default_na=False, encoding="utf-8-sig")
        if list(d.columns) != COLS: raise SystemExit(f"Columns differ in {f}")
        out.append(d.assign(source_file=f.split("/")[-1], source_row=range(2, len(d) + 2)))
    return pd.concat(out, ignore_index=True)

def party_codes(d):
    """Keep ledger codes; fill blanks by mobile, then name; else issue a new code."""
    d = d.copy()
    d["_name"] = d.PARTY_NAME.str.strip().str.casefold()
    for key in ["MOBILE", "_name"]:
        known = d[(d.PARTY_CODE != "") & (d[key] != "")].groupby(key).PARTY_CODE.agg(set)
        lookup = {k: next(iter(v)) for k, v in known.items() if len(v) == 1}
        blank = d.PARTY_CODE == ""
        d.loc[blank, "PARTY_CODE"] = d.loc[blank, key].map(lookup).fillna("")
    blank = d.PARTY_CODE == ""
    k = d.loc[blank, "MOBILE"].where(d.loc[blank, "MOBILE"] != "", d.loc[blank, "_name"])
    new = {v: f"FN{i:03d}" for i, v in enumerate(sorted(set(k)), 1)}
    d.loc[blank, "PARTY_CODE"] = k.map(new)
    return d.PARTY_CODE

def clean(raw):
    d = raw.copy()
    test = d.PARTY_NAME.str.contains(r"\btest\b", case=False)
    dup = ~test & d.duplicated(COLS)
    date = d.TXN_DATE.map(parse_date)
    d["reason"] = ""
    d.loc[date.isna(), "reason"] = "unreadable date"
    d.loc[dup, "reason"] = "exact duplicate"
    d.loc[test, "reason"] = "test row"
    rejected = d.loc[d.reason != "", ["source_file", "source_row", "TXN_NO", "reason"]]
    reused = d.TXN_NO.isin(d[d.reason == ""].TXN_NO[lambda s: s.duplicated()])
    code = party_codes(d)
    k = d.reason == ""
    r, date = d[k], date[k]
    c = r[["source_file", "source_row"]].copy()
    c["txn_no"] = r.TXN_NO
    c["txn_date"] = date
    c["pay_date"] = pd.to_datetime(r.PAY_DATE.map(parse_date))
    c["kind"] = r.TYPE.map(TYPES)
    c["party_code"] = code[k]
    c["is_black"] = r.VARIETY.isin(["Black", "Kali soya"])
    c["market"] = r.MARKET.replace("", "Unknown")
    c["qty_qtl"] = [to_qtl(q, u) for q, u in zip(r.QTY, r.UNIT)]
    c["rate_qtl"] = r.RATE.map(rate_per_qtl)
    c["amount"] = pd.to_numeric(r.AMOUNT, errors="coerce")
    c["moisture_pct"] = r.MOISTURE.map(percent).astype(float)
    c["fm_pct"] = r.FOREIGN_MATTER.map(percent).astype(float)
    c["deduction_pct"] = [deduction_pct(m, f) for m, f in zip(c.moisture_pct, c.fm_pct)]
    c["txn_no_reused"] = reused[k]
    c["amount_mismatch"] = ~((c.amount - c.qty_qtl * c.rate_qtl).abs() <= 0.01 * c.qty_qtl * c.rate_qtl)
    assert len(c) + len(rejected) == len(raw), "row counts do not reconcile"
    return validate(c), rejected

def validate(c):
    num = lambda lo, hi, null=False: pa.Column(float, pa.Check.in_range(lo, hi), nullable=null)
    return pa.DataFrameSchema({
        "kind": pa.Column(str, pa.Check.isin(["Purchase", "Sale"])),
        "party_code": pa.Column(str, pa.Check.str_matches(r"^(F|FN|E|O)\d+$")),
        "qty_qtl": num(0.01, 2000), "rate_qtl": num(2000, 8000),
        "moisture_pct": num(0, 30, True), "fm_pct": num(0, 20, True),
    }).validate(c)
