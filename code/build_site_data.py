"""Summarize the hospital-year panel into the files the website reads.

Writes docs/data/site.json (all figures shown on the site) and CSV downloads.
"""
import json
from datetime import date

import numpy as np
import pandas as pd

from config import OUT, ROOT, SITE_DATA, LATEST_YEAR

STATES_50_DC = None  # filled from the population file
SIZE_BINS = ["16 or fewer", "17-36", "37-72", "73-144", "145 or more"]


def rnd(x, n=1):
    return None if pd.isna(x) else round(float(x), n)


def size_summary(df):
    return {
        "hospitals": int(len(df)),
        "beds": int(df["beds"].sum()),
        "mean_beds": rnd(df["beds"].mean()),
        "median_beds": rnd(df["beds"].median()),
    }


def national(psych, gach, pop_us):
    by_owner = {k: size_summary(g) for k, g in psych.groupby("ownership_detail")}
    small = psych[psych["imd_eligible_16"]]
    units = gach[gach["ipf_unit_beds"] > 0]
    return {
        "psych": size_summary(psych),
        "psych_by_ownership": by_owner,
        "general": size_summary(gach),
        "units": {"hospitals": int(len(units)), "beds": int(units["ipf_unit_beds"].sum())},
        "imd_16": {"hospitals": int(len(small)), "beds": int(small["beds"].sum())},
        "any_medicaid_discharge": int(psych["any_medicaid_discharge"].sum()),
        "psych_beds_per_100k": rnd(psych[psych.state.isin(STATES_50_DC)]["beds"].sum() / pop_us * 1e5),
        "all_psych_beds_per_100k": rnd(
            (psych[psych.state.isin(STATES_50_DC)]["beds"].sum()
             + units[units.state.isin(STATES_50_DC)]["ipf_unit_beds"].sum()) / pop_us * 1e5
        ),
    }


def trend(panel):
    psych = panel[panel.hospital_type == "Psychiatric"]
    gach = panel[panel.hospital_type == "General acute care"]
    rows = []
    for year, g in psych.groupby("year"):
        row = {"year": int(year), "hospitals": int(len(g)), "beds": int(g["beds"].sum())}
        for owner, h in g.groupby("ownership"):
            row[f"hospitals_{owner}"] = int(len(h))
            row[f"beds_{owner}"] = int(h["beds"].sum())
        u = gach[(gach.year == year) & (gach.ipf_unit_beds > 0)]
        row["unit_hospitals"] = int(len(u))
        row["unit_beds"] = int(u["ipf_unit_beds"].sum())
        rows.append(row)
    return rows


def size_bins(psych):
    t = pd.crosstab(psych["size_bin"], psych["ownership"]).reindex(SIZE_BINS, fill_value=0)
    return {"bins": [str(b) for b in t.index], "by_ownership": {c: t[c].astype(int).tolist() for c in t.columns}}


def finances(psych):
    """Private hospitals only: public hospitals' state funding is not patient revenue."""
    private = psych[(psych.ownership != "Government") & (psych.net_patient_revenue > 0)]
    private = private.assign(net_margin=private["total_margin_proxy"])
    out = []
    private = private.assign(size_bin=pd.Categorical(private["size_bin"], SIZE_BINS, ordered=True))
    for (owner, size), g in private.groupby(["ownership", "size_bin"], observed=True):
        out.append({
            "ownership": owner, "size_bin": str(size), "hospitals": int(len(g)),
            "share_negative_net_income": rnd((g["net_income"] < 0).mean(), 3),
            "median_net_margin": rnd(g["net_margin"].median(), 3),
        })
    for owner, g in private.groupby("ownership"):
        out.append({
            "ownership": owner, "size_bin": "All", "hospitals": int(len(g)),
            "share_negative_net_income": rnd((g["net_income"] < 0).mean(), 3),
            "median_net_margin": rnd(g["net_margin"].median(), 3),
        })
    cost = psych.groupby("ownership_detail")["expense_per_patient_day"].median().round(0)
    return {"margins": out, "median_expense_per_patient_day": cost.astype(int).to_dict()}


def states(psych, gach, pop):
    rows = []
    for _, s in pop.iterrows():
        p = psych[psych.state == s.state]
        u = gach[(gach.state == s.state) & (gach.ipf_unit_beds > 0)]
        row = {
            "state": s.state, "name": s.state_name, "population": int(s.population_2024),
            "hospitals": int(len(p)), "beds": int(p["beds"].sum()),
            "beds_per_100k": rnd(p["beds"].sum() / s.population_2024 * 1e5),
            "unit_hospitals": int(len(u)), "unit_beds": int(u["ipf_unit_beds"].sum()),
            "imd_16_hospitals": int(p["imd_eligible_16"].sum()),
            "median_beds": rnd(p["beds"].median()),
        }
        row["all_beds_per_100k"] = rnd((row["beds"] + row["unit_beds"]) / s.population_2024 * 1e5)
        for owner in ("For-profit", "Nonprofit", "Government"):
            row[f"beds_{owner}"] = int(p.loc[p.ownership == owner, "beds"].sum())
        rows.append(row)
    return rows


def shown_flags(flags):
    """Flags worth showing a reader; missing revenue only matters for margins, which are hidden then."""
    if pd.isna(flags):
        return ""
    return ";".join(f for f in flags.split(";") if f != "no_revenue")


def hospitals(psych):
    h = psych.assign(
        net_margin=np.where(psych.ownership == "Government", np.nan, psych["total_margin_proxy"])
    )
    cols = ["ccn", "name", "city", "state", "ownership_detail", "beds", "occupancy",
            "avg_length_of_stay", "medicaid_share_discharges", "net_margin", "quality_flags"]
    h = h[cols].sort_values(["state", "beds"], ascending=[True, False])
    recs = []
    for r in h.itertuples(index=False):
        recs.append({
            "ccn": r.ccn, "name": r.name.title(), "city": str(r.city).title(), "state": r.state,
            "ownership": r.ownership_detail, "beds": int(r.beds),
            "occupancy": rnd(r.occupancy, 3), "alos": rnd(r.avg_length_of_stay),
            "medicaid_share": rnd(r.medicaid_share_discharges, 3),
            "net_margin": rnd(r.net_margin, 3),
            "flags": shown_flags(r.quality_flags),
        })
    return recs


def main():
    global STATES_50_DC
    pop = pd.read_csv(ROOT / "data" / "reference" / "state_population_2024.csv")
    STATES_50_DC = set(pop.state) - {"PR"}
    pop_us = pop.loc[pop.state != "PR", "population_2024"].sum()

    panel = pd.read_csv(OUT / "hospital_year.csv", dtype={"ccn": str, "zip": str})
    latest = panel[panel.year == LATEST_YEAR]
    psych = latest[latest.hospital_type == "Psychiatric"]
    gach = latest[latest.hospital_type == "General acute care"]

    site = {
        "meta": {"latest_year": LATEST_YEAR, "built": date.today().isoformat()},
        "national": national(psych, gach, pop_us),
        "trend": trend(panel),
        "size_bins": size_bins(psych),
        "finances": finances(psych),
        "states": states(psych, gach, pop),
        "hospitals": hospitals(psych),
    }
    SITE_DATA.mkdir(parents=True, exist_ok=True)
    (SITE_DATA / "site.json").write_text(json.dumps(site, separators=(",", ":")))
    panel[panel.hospital_type == "Psychiatric"].to_csv(SITE_DATA / "psychiatric_hospital_year.csv", index=False)
    panel.to_csv(SITE_DATA / "all_hospital_year.csv", index=False)
    print(json.dumps(site["national"], indent=1))


if __name__ == "__main__":
    main()
