"""Extract the cost report cells we use from each HCRIS file.

Keeps psychiatric hospitals (CCN suffix 4000-4499) and short-term general
acute care hospitals (CCN suffix 0001-0879). Writes one long table of numeric
cells, one of text cells, and the report index to data/intermediate.
"""
import zipfile

import duckdb

from config import DATA_RAW, DATA_INT, FIRST_FY_FILE, LAST_FY_FILE

# (worksheet, line, column) -> variable name. Lines/columns are HCRIS 5-digit codes.
NUMERIC_CELLS = {
    ("S300001", "01400", "00200"): "beds",
    ("S300001", "01400", "00300"): "bed_days_available",
    ("S300001", "01400", "00600"): "days_medicare",
    ("S300001", "01400", "00700"): "days_medicaid",
    ("S300001", "01400", "00800"): "days_total",
    ("S300001", "01400", "01300"): "discharges_medicare",
    ("S300001", "01400", "01400"): "discharges_medicaid",
    ("S300001", "01400", "01500"): "discharges_total",
    ("S300001", "01600", "00200"): "ipf_unit_beds",
    ("S300001", "01600", "00800"): "ipf_unit_days_total",
    ("S300001", "02700", "00200"): "beds_total_facility",
    ("S200001", "02700", "00100"): "urban_rural",
    ("G300000", "00300", "00100"): "net_patient_revenue",
    ("G300000", "00400", "00100"): "operating_expense",
    ("G300000", "00500", "00100"): "net_income_patient_services",
    ("G300000", "02900", "00100"): "net_income",
}

TEXT_CELLS = {
    ("S200001", "00100", "00100"): "street",
    ("S200001", "00200", "00100"): "city",
    ("S200001", "00200", "00200"): "state",
    ("S200001", "00200", "00300"): "zip",
    ("S200001", "00200", "00400"): "county",
    ("S200001", "00300", "00100"): "name",
}

RPT_COLS = [
    "rpt_rec_num", "prvdr_ctrl_type_cd", "prvdr_num", "npi", "rpt_stus_cd",
    "fy_bgn_dt", "fy_end_dt", "proc_dt", "initl_rpt_sw", "last_rpt_sw",
    "trnsmtl_num", "fi_num", "adr_vndr_cd", "fi_creat_dt", "util_cd",
    "npr_dt", "spec_ind", "fi_rcpt_dt",
]


def cell_filter(cells):
    return " OR ".join(
        f"(wksht_cd='{w}' AND line_num='{l}' AND clmn_num='{c}')" for w, l, c in cells
    )


def cell_case(cells):
    whens = " ".join(
        f"WHEN wksht_cd='{w}' AND line_num='{l}' AND clmn_num='{c}' THEN '{v}'"
        for (w, l, c), v in cells.items()
    )
    return f"CASE {whens} END"


def extract_year(con, year):
    zpath = DATA_RAW / f"HOSP10FY{year}.ZIP"
    tmp = DATA_INT / "tmp"
    tmp.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(zpath) as z:
        names = {n.split("_")[-1].lower(): n for n in z.namelist()}
        paths = {k: z.extract(names[k], tmp) for k in ("rpt.csv", "nmrc.csv", "alpha.csv")}

    cols = ", ".join(f"'{c}': 'VARCHAR'" for c in RPT_COLS)
    con.execute(f"""
        CREATE OR REPLACE TEMP TABLE rpt AS
        SELECT *, {year} AS fy_file FROM read_csv('{paths["rpt.csv"]}', header=false,
            columns={{{cols}}})
        WHERE (substr(prvdr_num, 3, 4) BETWEEN '4000' AND '4499')
           OR (substr(prvdr_num, 3, 4) BETWEEN '0001' AND '0879')
    """)
    long_cols = "{'rpt_rec_num':'VARCHAR','wksht_cd':'VARCHAR','line_num':'VARCHAR','clmn_num':'VARCHAR','value':'VARCHAR'}"
    for kind, cells in (("nmrc", NUMERIC_CELLS), ("alpha", TEXT_CELLS)):
        con.execute(f"""
            COPY (
                SELECT n.rpt_rec_num, {cell_case(cells)} AS variable, n.value
                FROM read_csv('{paths[kind + ".csv"]}', header=false, columns={long_cols}) n
                JOIN rpt USING (rpt_rec_num)
                WHERE {cell_filter(cells)}
            ) TO '{DATA_INT / f"{kind}_{year}.parquet"}' (FORMAT parquet)
        """)
    con.execute(f"COPY rpt TO '{DATA_INT / f'rpt_{year}.parquet'}' (FORMAT parquet)")
    for p in paths.values():
        __import__("os").remove(p)


def main():
    DATA_INT.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect()
    for year in range(FIRST_FY_FILE, LAST_FY_FILE + 1):
        print(f"Extracting FY{year}")
        extract_year(con, year)


if __name__ == "__main__":
    main()
