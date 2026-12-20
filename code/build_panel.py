"""Build the hospital-year panel from the extracted HCRIS cells.

One row per CCN and year, where year is the calendar year in which the cost
reporting period began (as in the 2025 Manhattan Institute report). Writes
out/hospital_year.csv covering psychiatric and general acute care hospitals.
"""
import duckdb
import numpy as np
import pandas as pd

from config import DATA_INT, OUT, FIRST_YEAR, LATEST_YEAR

OWNERSHIP = {
    "1": "Nonprofit", "2": "Nonprofit",
    "3": "For-profit", "4": "For-profit", "5": "For-profit", "6": "For-profit",
    "7": "Government", "8": "Government", "9": "Government", "10": "Government",
    "11": "Government", "12": "Government", "13": "Government",
}
GOVT_LEVEL = {"7": "Federal", "10": "State"}  # all other government codes are local


def load_reports(con):
    rpt = con.sql(f"SELECT * FROM '{DATA_INT}/rpt_*.parquet'").df()
    rpt = rpt.sort_values("fy_file").drop_duplicates("rpt_rec_num", keep="last")
    rpt["fy_bgn_dt"] = pd.to_datetime(rpt["fy_bgn_dt"], format="%m/%d/%Y")
    rpt["fy_end_dt"] = pd.to_datetime(rpt["fy_end_dt"], format="%m/%d/%Y")
    return rpt


def load_cells(con, kind):
    long = con.sql(f"SELECT * FROM '{DATA_INT}/{kind}_*.parquet'").df()
    long = long.drop_duplicates(["rpt_rec_num", "variable"], keep="last")
    wide = long.pivot(index="rpt_rec_num", columns="variable", values="value")
    if kind == "nmrc":
        wide = wide.apply(pd.to_numeric)
    return wide.reset_index()


def one_report_per_year(df):
    """Keep the longest reporting period per CCN-year; ties go to the latest report."""
    df = df.sort_values(["ccn", "year", "period_days", "rpt_rec_num"])
    return df.drop_duplicates(["ccn", "year"], keep="last")


def classify(df):
    suffix = df["ccn"].str[2:6]
    df["hospital_type"] = np.where(suffix.between("4000", "4499"), "Psychiatric", "General acute care")
    df["ownership"] = df["prvdr_ctrl_type_cd"].map(OWNERSHIP)
    df["government_level"] = np.where(
        df["ownership"] == "Government",
        df["prvdr_ctrl_type_cd"].map(GOVT_LEVEL).fillna("Local"),
        "",
    )
    df["ownership_detail"] = np.where(
        df["ownership"] == "Government", df["government_level"] + " government", df["ownership"]
    )
    df["urban_rural"] = df["urban_rural"].map({1: "Urban", 2: "Rural"})
    return df


def derive(df):
    df["occupancy"] = df["days_total"] / df["bed_days_available"]
    df["avg_length_of_stay"] = df["days_total"] / df["discharges_total"]
    df["medicaid_share_days"] = df["days_medicaid"].fillna(0) / df["days_total"]
    df["medicaid_share_discharges"] = df["discharges_medicaid"].fillna(0) / df["discharges_total"]
    df["any_medicaid_discharge"] = df["discharges_medicaid"].fillna(0) > 0
    df["operating_margin"] = (df["net_patient_revenue"] - df["operating_expense"]) / df["net_patient_revenue"]
    df["total_margin_proxy"] = df["net_income"] / df["net_patient_revenue"]
    df["expense_per_patient_day"] = df["operating_expense"] / df["days_total"]
    df["size_bin"] = pd.cut(
        df["beds"], [0, 16, 36, 72, 144, np.inf],
        labels=["16 or fewer", "17-36", "37-72", "73-144", "145 or more"],
    )
    df["imd_eligible_16"] = df["beds"] <= 16
    return df


def flag(df):
    """Flag, never drop, values that are implausible or not comparable."""
    flags = pd.DataFrame(index=df.index)
    flags["short_period"] = df["period_days"] < 300
    flags["occupancy_over_100"] = df["occupancy"] > 1.05
    flags["very_large"] = df["beds"] >= 1000
    flags["no_revenue"] = ~(df["net_patient_revenue"] > 0)
    flags["medicaid_discharges_99pct"] = df["medicaid_share_discharges"] >= 0.99
    df["quality_flags"] = flags.apply(lambda r: ";".join(flags.columns[r.values]), axis=1)
    return df


def main():
    con = duckdb.connect()
    rpt = load_reports(con)
    df = rpt.merge(load_cells(con, "nmrc"), on="rpt_rec_num", how="left")
    df = df.merge(load_cells(con, "alpha"), on="rpt_rec_num", how="left")
    df = df.rename(columns={"prvdr_num": "ccn"})
    df["year"] = df["fy_bgn_dt"].dt.year
    df["period_days"] = (df["fy_end_dt"] - df["fy_bgn_dt"]).dt.days + 1
    df = df[df["year"].between(FIRST_YEAR, LATEST_YEAR)]
    df = one_report_per_year(df)
    df = flag(derive(classify(df)))

    in_scope = (df["beds"] > 0) & (df["days_total"] > 0)
    df = df[in_scope]
    cols = [
        "ccn", "year", "name", "hospital_type", "ownership", "ownership_detail",
        "street", "city", "county", "state", "zip", "urban_rural",
        "fy_bgn_dt", "fy_end_dt", "period_days", "rpt_rec_num", "rpt_stus_cd",
        "beds", "size_bin", "imd_eligible_16", "beds_total_facility", "ipf_unit_beds",
        "bed_days_available", "days_total", "days_medicare", "days_medicaid",
        "discharges_total", "discharges_medicare", "discharges_medicaid",
        "occupancy", "avg_length_of_stay", "medicaid_share_days",
        "medicaid_share_discharges", "any_medicaid_discharge",
        "net_patient_revenue", "operating_expense", "net_income_patient_services",
        "net_income", "operating_margin", "total_margin_proxy",
        "expense_per_patient_day", "quality_flags",
    ]
    OUT.mkdir(exist_ok=True)
    df[cols].sort_values(["hospital_type", "state", "ccn", "year"]).to_csv(
        OUT / "hospital_year.csv", index=False
    )
    print(df.groupby(["year", "hospital_type"]).size().unstack())


if __name__ == "__main__":
    main()
