"""Turn one CMS CSV into rows for the core tables.

Values are stored exactly as published (text), with a parsed number beside them.
Every normaliser returns {core_table: [rows]} plus the key columns for each table."""
from __future__ import annotations

import csv
import io
import re
from typing import Iterable

from rb.common.config import DatasetConfig
from rb.common.parse import parse_date, parse_number, slugify

# CMS spells the same measure differently in different files.
MEASURE_ALIASES = {"MSPB_1": "MSPB-1"}
_STATE_SUFFIX = re.compile(r"^(PC_\w+?)_[SN]_RATE$")

KEYS = {
    "hospital": ("facility_id",),
    "measure_result": ("facility_id", "source_dataset", "measure_id"),
    "hcahps_result": ("facility_id", "measure_id"),
    "benchmark": ("geo_level", "source_dataset", "measure_id"),
    "measure_dates": ("measure_id",),
    "footnote": ("footnote_code",),
    "hospital_finance": ("facility_id",),
    "inpatient_summary": ("facility_id",),
    "drg_result": ("facility_id", "drg_code"),
    "finance_history": ("facility_id", "source_dataset"),
    "county_context": ("geo_level", "geo_code", "year"),
    "hospital_enrollment": ("enrollment_id",),
    "hospital_owner": ("enrollment_id", "owner_associate_id", "role_code"),
    "ownership_change": ("buyer_enrollment_id", "seller_enrollment_id", "effective_date"),
    "service_area": ("facility_id", "zip"),
    "outpatient_result": ("facility_id", "apc_code"),
    "hospital_pos": ("facility_id",),
    "hpt_enforcement": ("case_id", "action", "action_date"),
    "inpatient_history": ("facility_id", "source_dataset"),
    "drg_history": ("facility_id", "drg_code", "source_dataset"),
    "outpatient_history": ("facility_id", "apc_code", "source_dataset"),
}

# Medicare CCNs carry the state in their first two characters (Texas: 45, and 67 for newer hospitals).
CCN_PREFIX = {"TX": ("45", "67")}


def _row_in_state(cfg, r, st):
    col = cfg.state_column or ""
    if col.startswith("ccn:"):
        cols = col[4:].split("|")
        return any((r.get(c) or "").strip().startswith(CCN_PREFIX.get(st, ("~",))) for c in cols)
    return (r.get(col) or "").strip().upper() == st


def mid(v: str) -> str:
    v = (v or "").strip()
    if v.startswith("OP-"):  # imaging file spells OP-10, benchmark files OP_10
        v = v.replace("-", "_")
    m = _STATE_SUFFIX.match(v)  # maternal state/national files: PC_02_S_RATE -> PC_02
    if m:
        v = m.group(1)
    return MEASURE_ALIASES.get(v, v)


def read_csv(data: bytes | str) -> tuple[list[str], list[dict]]:
    text = data.decode("utf-8-sig") if isinstance(data, bytes) else data.lstrip("\ufeff")
    reader = csv.DictReader(io.StringIO(text))
    rows = list(reader)
    return list(reader.fieldnames or []), rows


def read_csv_filtered(data: bytes, cfg: DatasetConfig, state: str) -> tuple[list[str], int, list[dict]]:
    """Streams the file and keeps only the state's rows, so a 500,000-row national
    file never sits in memory as dictionaries. Returns (header, rows_in_file, state_rows)."""
    try:
        data.decode("utf-8")
        enc = "utf-8-sig"
    except UnicodeDecodeError:  # some data.cms.gov files are Latin-1
        enc = "latin-1"
    text = io.TextIOWrapper(io.BytesIO(data), encoding=enc, newline="")
    reader = csv.DictReader(text)
    total = 0
    keep = []
    st = state.upper()
    for r in reader:
        total += 1
        if not cfg.state_filter or _row_in_state(cfg, r, st):
            keep.append(r)
    return list(reader.fieldnames or []), total, keep


def check_schema(cfg: DatasetConfig, header: list[str]) -> tuple[list[str], list[str]]:
    """Returns (missing, added) against expected columns."""
    exp = set(cfg.expected_columns)
    have = set(header)
    return sorted(exp - have), sorted(have - exp)


def _g(r: dict, *names: str) -> str | None:
    for n in names:
        if n in r and r[n] is not None:
            return r[n].strip()
    return None


def _hospital(cfg, rows):
    out = []
    for r in rows:
        name = _g(r, "Facility Name") or ""
        city = _g(r, "City/Town") or ""
        htype = _g(r, "Hospital Type") or ""
        rating = _g(r, "Hospital overall rating")
        fid = _g(r, "Facility ID")
        out.append({
            "facility_id": fid,
            "name": name,
            "address": _g(r, "Address"),
            "city": city,
            "state": _g(r, "State"),
            "zip": _g(r, "ZIP Code"),
            "county": _g(r, "County/Parish"),
            "phone": _g(r, "Telephone Number"),
            "hospital_type": htype,
            "ownership": _g(r, "Hospital Ownership"),
            "emergency_services": _g(r, "Emergency Services"),
            "birthing_friendly": _g(r, "Meets criteria for birthing friendly designation"),
            "overall_rating": rating,
            "overall_rating_num": parse_number(rating),
            "overall_rating_footnote": _g(r, "Hospital overall rating footnote"),
            "critical_access": htype == "Critical Access Hospitals",
            "rural_emergency": htype == "Rural Emergency Hospital",
            "mort_better": parse_number(_g(r, "Count of MORT Measures Better")),
            "mort_no_different": parse_number(_g(r, "Count of MORT Measures No Different")),
            "mort_worse": parse_number(_g(r, "Count of MORT Measures Worse")),
            "safety_better": parse_number(_g(r, "Count of Safety Measures Better")),
            "safety_no_different": parse_number(_g(r, "Count of Safety Measures No Different")),
            "safety_worse": parse_number(_g(r, "Count of Safety Measures Worse")),
            "readm_better": parse_number(_g(r, "Count of READM Measures Better")),
            "readm_no_different": parse_number(_g(r, "Count of READM Measures No Different")),
            "readm_worse": parse_number(_g(r, "Count of READM Measures Worse")),
            "slug": slugify(f"{name} {city}"),
            "source_dataset": cfg.dataset_id,
        })
    return {"hospital": out}


def _measure_hospital(cfg, rows):
    out = []
    for r in rows:
        score = _g(r, "Score")
        out.append({
            "facility_id": _g(r, "Facility ID"),
            "source_dataset": cfg.dataset_id,
            "subject": cfg.subject,
            "measure_id": mid(_g(r, "Measure ID")),
            "measure_name": _g(r, "Measure Name"),
            "condition": _g(r, "Condition"),
            "compared_to_national": _g(r, "Compared to National"),
            "score_text": score,
            "score_num": parse_number(score),
            "denominator": _g(r, "Denominator"),
            "sample": _g(r, "Sample"),
            "lower_estimate": parse_number(_g(r, "Lower Estimate")),
            "higher_estimate": parse_number(_g(r, "Higher Estimate")),
            "number_of_patients": _g(r, "Number of Patients"),
            "number_of_patients_returned": _g(r, "Number of Patients Returned"),
            "footnote": _g(r, "Footnote"),
            "start_date": parse_date(_g(r, "Start Date")),
            "end_date": parse_date(_g(r, "End Date")),
        })
    return {"measure_result": out}


def _hcahps_hospital(cfg, rows):
    out = []
    for r in rows:
        star = _g(r, "Patient Survey Star Rating")
        pct = _g(r, "HCAHPS Answer Percent")
        lin = _g(r, "HCAHPS Linear Mean Value")
        out.append({
            "facility_id": _g(r, "Facility ID"),
            "measure_id": mid(_g(r, "HCAHPS Measure ID")),
            "question": _g(r, "HCAHPS Question"),
            "answer_description": _g(r, "HCAHPS Answer Description"),
            "star_rating": star,
            "star_rating_num": parse_number(star),
            "star_rating_footnote": _g(r, "Patient Survey Star Rating Footnote"),
            "answer_percent": pct,
            "answer_percent_num": parse_number(pct),
            "answer_percent_footnote": _g(r, "HCAHPS Answer Percent Footnote"),
            "linear_mean": lin,
            "linear_mean_num": parse_number(lin),
            "completed_surveys": _g(r, "Number of Completed Surveys"),
            "completed_surveys_footnote": _g(r, "Number of Completed Surveys Footnote"),
            "response_rate": _g(r, "Survey Response Rate Percent"),
            "response_rate_footnote": _g(r, "Survey Response Rate Percent Footnote"),
            "start_date": parse_date(_g(r, "Start Date")),
            "end_date": parse_date(_g(r, "End Date")),
        })
    return {"hcahps_result": out}


def _geo(cfg, r, state):
    return state if cfg.level == "state" else "NATION"


def _benchmark(cfg, rows, state):
    out = []
    for r in rows:
        score = _g(r, "Score", "National Rate")
        if score is None:
            score = _g(r, "National Median")
        out.append({
            "geo_level": _geo(cfg, r, state),
            "source_dataset": cfg.dataset_id,
            "subject": cfg.subject,
            "measure_id": mid(_g(r, "Measure ID")),
            "measure_name": _g(r, "Measure Name"),
            "score_text": score,
            "score_num": parse_number(score),
            "national_median": _g(r, "National Median"),
            "hospitals_worse": _g(r, "Number of Hospitals Worse"),
            "hospitals_same": _g(r, "Number of Hospitals Same"),
            "hospitals_better": _g(r, "Number of Hospitals Better"),
            "hospitals_too_few": _g(r, "Number of Hospitals Too Few"),
            "footnote": _g(r, "Footnote", "Footnote - Score"),
            "start_date": parse_date(_g(r, "Start Date")),
            "end_date": parse_date(_g(r, "End Date")),
        })
    return {"benchmark": out}


def _hcahps_benchmark(cfg, rows, state):
    out = []
    for r in rows:
        pct = _g(r, "HCAHPS Answer Percent")
        out.append({
            "geo_level": _geo(cfg, r, state),
            "source_dataset": cfg.dataset_id,
            "subject": cfg.subject,
            "measure_id": mid(_g(r, "HCAHPS Measure ID")),
            "measure_name": _g(r, "HCAHPS Answer Description") or _g(r, "HCAHPS Question"),
            "score_text": pct,
            "score_num": parse_number(pct),
            "national_median": None,
            "hospitals_worse": None, "hospitals_same": None, "hospitals_better": None,
            "hospitals_too_few": None,
            "footnote": _g(r, "Footnote"),
            "start_date": parse_date(_g(r, "Start Date")),
            "end_date": parse_date(_g(r, "End Date")),
        })
    return {"benchmark": out}


def _measure_dates(cfg, rows):
    return {"measure_dates": [{
        "measure_id": mid(_g(r, "Measure ID")),
        "measure_name": _g(r, "Measure Name"),
        "start_quarter": _g(r, "Measure Start Quarter"),
        "start_date": parse_date(_g(r, "Start Date")),
        "end_quarter": _g(r, "Measure End Quarter"),
        "end_date": parse_date(_g(r, "End Date")),
    } for r in rows]}


def _footnote(cfg, rows):
    return {"footnote": [{"footnote_code": _g(r, "Footnote"), "footnote_text": _g(r, "Footnote Text")}
                         for r in rows]}


def _mr(cfg, fid, measure_id, name, text, *, compared=None, footnote=None, start=None, end=None,
        denominator=None):
    return {"facility_id": fid, "source_dataset": cfg.dataset_id, "subject": cfg.subject, "measure_id": measure_id,
            "measure_name": name, "condition": None, "compared_to_national": compared, "score_text": text,
            "score_num": parse_number(text), "denominator": denominator, "sample": None, "lower_estimate": None,
            "higher_estimate": None, "number_of_patients": None, "number_of_patients_returned": None,
            "footnote": footnote, "start_date": parse_date(start), "end_date": parse_date(end)}


def _hrrp(cfg, rows):
    out = []
    for r in rows:
        m = (_g(r, "Measure Name") or "").replace("-", "_")  # READM_30_AMI_HRRP
        out.append(_mr(cfg, _g(r, "Facility ID"), m, f"Excess readmission ratio ({m})",
                       _g(r, "Excess Readmission Ratio"), footnote=_g(r, "Footnote"),
                       start=_g(r, "Start Date"), end=_g(r, "End Date"), denominator=_g(r, "Number of Discharges")))
    return {"measure_result": out}


def _hac(cfg, rows):
    out = []
    for r in rows:
        fid = _g(r, "Facility ID")
        fy = _g(r, "Fiscal Year")
        s, e = _g(r, "PSI 90 Start Date"), _g(r, "HAI Measures End Date") or _g(r, "PSI 90 End Date")
        out.append(_mr(cfg, fid, "HAC_TOTAL", "Total HAC score", _g(r, "Total HAC Score"),
                       footnote=_g(r, "Total HAC Score Footnote"), start=s, end=e))
        out.append(_mr(cfg, fid, "HAC_PAYMENT_REDUCTION", f"HAC payment reduction, fiscal year {fy}",
                       _g(r, "Payment Reduction"), footnote=_g(r, "Payment Reduction Footnote"), start=s, end=e))
    return {"measure_result": out}


def _vbp(cfg, rows):
    out = []
    cols = [("VBP_TPS", "Total Performance Score"),
            ("VBP_CLINICAL", "Weighted Normalized Clinical Outcomes Domain Score"),
            ("VBP_ENGAGEMENT", "Weighted Person And Community Engagement Domain Score"),
            ("VBP_SAFETY", "Weighted Safety Domain Score"),
            ("VBP_EFFICIENCY", "Weighted Efficiency And Cost Reduction Domain Score")]
    for r in rows:
        fy = _g(r, "Fiscal Year")
        for mid_, col in cols:
            v = _g(r, col)
            n = parse_number(v)
            out.append(_mr(cfg, _g(r, "Facility ID"), mid_, f"{col} (FY {fy})",
                           f"{n:.1f}" if n is not None else v, start=f"10/01/{int(fy)-1}" if fy and fy.isdigit() else None,
                           end=f"09/30/{fy}" if fy and fy.isdigit() else None))
    return {"measure_result": out}


def _pi(cfg, rows):
    return {"measure_result": [
        _mr(cfg, _g(r, "Facility ID"), "PI_MEETS", "Meets criteria for promoting interoperability of EHRs",
            {"Y": "Yes", "N": "No"}.get(_g(r, "Meets criteria for promoting interoperability of EHRs") or "",
                                       _g(r, "Meets criteria for promoting interoperability of EHRs")),
            start=_g(r, "Start Date"), end=_g(r, "End Date")) for r in rows]}


def _money(v):
    return parse_number(v)


def _rural_urban(cbsa, flag):
    """Geographic status from the Medicare CBSA: 999xx codes are the state's rural areas. The cost report's own
    flag reflects payment reclassification (big-city hospitals can be 'R'), so it is only a fallback."""
    cbsa = (cbsa or "").strip()
    if cbsa.isdigit():
        return "Rural" if cbsa.startswith("999") or len(cbsa) <= 2 else "Urban"
    return {"R": "Rural", "U": "Urban"}.get(flag or "", None)


def _hcris(cfg, rows):
    """Cost report: one row per hospital; keep the latest fiscal year ending (some file twice)."""
    best: dict[str, dict] = {}
    for r in rows:
        fid = _g(r, "Provider CCN")
        end = parse_date(_g(r, "Fiscal Year End Date")) or ""
        if fid and (fid not in best or end > (parse_date(_g(best[fid], "Fiscal Year End Date")) or "")):
            best[fid] = r
    fields = {
        "beds": "Number of Beds", "fte_employees": "FTE - Employees on Payroll",
        "interns_residents_fte": "Number of Interns and Residents (FTE)", "total_days": "Total Days (V + XVIII + XIX + Unknown)",
        "medicare_days": "Total Days Title XVIII", "medicaid_days": "Total Days Title XIX",
        "bed_days_available": "Total Bed Days Available", "total_discharges": "Total Discharges (V + XVIII + XIX + Unknown)",
        "medicare_discharges": "Total Discharges Title XVIII", "charity_care_cost": "Cost of Charity Care",
        "bad_debt_expense": "Total Bad Debt Expense", "uncompensated_care_cost": "Cost of Uncompensated Care",
        "total_salaries": "Total Salaries From Worksheet A", "total_costs": "Total Costs",
        "inpatient_charges": "Inpatient Total Charges", "outpatient_charges": "Outpatient Total Charges",
        "total_charges": "Combined Outpatient + Inpatient Total Charges", "cash": "Cash on Hand and in Banks",
        "current_assets": "Total Current Assets", "total_assets": "Total Assets",
        "current_liabilities": "Total Current Liabilities", "total_liabilities": "Total Liabilities",
        "fund_balance": "Total Fund Balances", "depreciation": "Depreciation Cost",
        "total_patient_revenue": "Total Patient Revenue", "net_patient_revenue": "Net Patient Revenue",
        "operating_expense": "Less Total Operating Expense", "net_income_patients": "Net Income from Service to Patients",
        "other_income": "Total Other Income", "net_income": "Net Income", "cost_to_charge_ratio": "Cost To Charge Ratio",
        "medicaid_net_revenue": "Net Revenue from Medicaid", "dsh_adjustment": "Disproportionate Share Adjustment",
        "ime_payment": "Total IME Payment", "contract_labor": "Contract Labor: Direct Patient Care",
        "drg_amounts": "DRG Amounts Other Than Outlier Payments", "outlier_payments": "Outlier Payments For Discharges",
    }
    out = []
    for fid, r in best.items():
        row = {"facility_id": fid, "report_name": _g(r, "Hospital Name"),
               "fiscal_year_begin": parse_date(_g(r, "Fiscal Year Begin Date")),
               "fiscal_year_end": parse_date(_g(r, "Fiscal Year End Date")),
               "rural_urban": _rural_urban(_g(r, "Medicare CBSA Number"), _g(r, "Rural Versus Urban")),
               "type_of_control": _g(r, "Type of Control"), "provider_type": _g(r, "Provider Type"),
               "report_record": _g(r, "rpt_rec_num")}
        for k, col in fields.items():
            row[k] = _money(_g(r, col))
        out.append(row)
    return {"hospital_finance": out}


def _hcris_trend(cfg, rows):
    """Earlier cost report years, for trend charts: a few headline fields per hospital."""
    keep = ("beds", "net_patient_revenue", "operating_expense", "net_income_patients", "net_income", "other_income",
            "uncompensated_care_cost", "total_costs", "total_days", "bed_days_available", "current_assets",
            "current_liabilities")
    out = []
    for r in _hcris(cfg, rows)["hospital_finance"]:
        out.append({"facility_id": r["facility_id"], "source_dataset": cfg.dataset_id,
                    "fiscal_year_begin": r["fiscal_year_begin"], "fiscal_year_end": r["fiscal_year_end"],
                    **{k: r[k] for k in keep}})
    return {"finance_history": out}


def _county_context(cfg, rows, state):
    """Medicare population context by county (and state and nation), every year in the file."""
    out = []
    pre = f"{state}-"
    for r in rows:
        lvl, desc = _g(r, "BENE_GEO_LVL"), _g(r, "BENE_GEO_DESC") or ""
        if _g(r, "BENE_AGE_LVL") != "All":
            continue
        if lvl == "County" and desc.startswith(pre):
            geo, name = "county", desc[len(pre):]
        elif lvl == "State" and desc == state:
            geo, name = "state", state
        elif lvl == "National":
            geo, name = "nation", "National"
        else:
            continue
        n = lambda c: parse_number(_g(r, c))
        out.append({"geo_level": geo, "geo_code": _g(r, "BENE_GEO_CD") or name, "name": name,
                    "year": int(_g(r, "YEAR")), "benes_total": n("BENES_TOTAL_CNT"),
                    "ma_rate": n("MA_PRTCPTN_RATE"), "avg_age": n("BENE_AVG_AGE"), "dual_pct": n("BENE_DUAL_PCT"),
                    "hispanic_pct": n("BENE_RACE_HSPNC_PCT"), "black_pct": n("BENE_RACE_BLACK_PCT"),
                    "pymt_per_capita_std": n("TOT_MDCR_STDZD_PYMT_PC"), "ip_stays_per_1000": n("IP_CVRD_STAYS_PER_1000_BENES"),
                    "er_visits_per_1000": n("ER_VISITS_PER_1000_BENES"), "readmission_pct": n("ACUTE_HOSP_READMSN_PCT")})
    return {"county_context": out}


def _inp_provider(cfg, rows):
    out = []
    for r in rows:
        dis = parse_number(_g(r, "Tot_Dschrgs"))
        pay = parse_number(_g(r, "Tot_Mdcr_Pymt_Amt"))
        out.append({"facility_id": _g(r, "Rndrng_Prvdr_CCN"), "name": _g(r, "Rndrng_Prvdr_Org_Name"),
                    "ruca_desc": _g(r, "Rndrng_Prvdr_RUCA_Desc"), "beneficiaries": parse_number(_g(r, "Tot_Benes")),
                    "discharges": dis, "covered_days": parse_number(_g(r, "Tot_Cvrd_Days")),
                    "total_charges": parse_number(_g(r, "Tot_Submtd_Cvrd_Chrg")),
                    "total_payment": parse_number(_g(r, "Tot_Pymt_Amt")), "medicare_payment": pay,
                    "medicare_payment_per_discharge": round(pay / dis, 2) if pay is not None and dis else None,
                    "avg_beneficiary_age": parse_number(_g(r, "Bene_Avg_Age")),
                    "avg_risk_score": parse_number(_g(r, "Bene_Avg_Risk_Scre")),
                    "dual_eligible": parse_number(_g(r, "Bene_Dual_Cnt"))})
    return {"inpatient_summary": out}


def _inp_drg(cfg, rows):
    return {"drg_result": [{
        "facility_id": _g(r, "Rndrng_Prvdr_CCN"), "drg_code": _g(r, "DRG_Cd"), "drg_desc": _g(r, "DRG_Desc"),
        "discharges": parse_number(_g(r, "Tot_Dschrgs")), "avg_charges": parse_number(_g(r, "Avg_Submtd_Cvrd_Chrg")),
        "avg_total_payment": parse_number(_g(r, "Avg_Tot_Pymt_Amt")),
        "avg_medicare_payment": parse_number(_g(r, "Avg_Mdcr_Pymt_Amt"))} for r in rows]}


def _yn(v):
    return (v or "").strip().upper() == "Y"


def _enrollment(cfg, rows):
    out = []
    for r in rows:
        ccn = _g(r, "CCN")
        if not ccn:
            continue
        out.append({"enrollment_id": _g(r, "ENROLLMENT ID"), "facility_id": ccn, "npi": _g(r, "NPI"),
                    "associate_id": _g(r, "ASSOCIATE ID"), "legal_name": _g(r, "ORGANIZATION NAME"),
                    "dba_name": _g(r, "DOING BUSINESS AS NAME"), "incorporation_date": parse_date(_g(r, "INCORPORATION DATE")),
                    "incorporation_state": _g(r, "INCORPORATION STATE"), "structure": _g(r, "ORGANIZATION TYPE STRUCTURE"),
                    "proprietary_nonprofit": {"P": "For-profit", "N": "Nonprofit"}.get(_g(r, "PROPRIETARY NONPROFIT") or "", None),
                    "location_type": _g(r, "PRACTICE LOCATION TYPE"),
                    "reh_conversion_date": parse_date(_g(r, "REH CONVERSION DATE"))})
    return {"hospital_enrollment": out}


_OWNER_FLAGS = {"CORPORATION - OWNER": "Corporation", "LLC - OWNER": "LLC", "HOLDING COMPANY - OWNER": "Holding company",
                "INVESTMENT FIRM - OWNER": "Investment firm", "PRIVATE EQUITY COMPANY - OWNER": "Private equity",
                "REIT - OWNER": "REIT", "CHAIN HOME OFFICE - OWNER": "Chain home office",
                "NON PROFIT - OWNER": "Nonprofit", "FOR PROFIT - OWNER": "For-profit",
                "MANAGEMENT SERVICES COMPANY - OWNER": "Management company", "MEDICAL PROVIDER SUPPLIER - OWNER": "Medical provider"}


def _owners(cfg, rows):
    """Organisation owners only. Individual owners and officers are people; the site does not publish them."""
    out = []
    for r in rows:
        if _g(r, "TYPE - OWNER") != "O":
            continue
        out.append({"enrollment_id": _g(r, "ENROLLMENT ID"), "owner_associate_id": _g(r, "ASSOCIATE ID - OWNER"),
                    "role_code": _g(r, "ROLE CODE - OWNER"), "role": _g(r, "ROLE TEXT - OWNER"),
                    "owner_name": _g(r, "ORGANIZATION NAME - OWNER"), "owner_dba": _g(r, "DOING BUSINESS AS NAME - OWNER"),
                    "owner_city": _g(r, "CITY - OWNER"), "owner_state": _g(r, "STATE - OWNER"),
                    "pct": parse_number(_g(r, "PERCENTAGE OWNERSHIP")), "since": parse_date(_g(r, "ASSOCIATION DATE - OWNER")),
                    "owner_types": ", ".join(v for k, v in _OWNER_FLAGS.items() if _yn(r.get(k))) or None,
                    "owned_by_another": _yn(r.get("OWNED BY ANOTHER ORG OR IND - OWNER"))})
    return {"hospital_owner": out}


def _chow(cfg, rows):
    return {"ownership_change": [{
        "buyer_enrollment_id": _g(r, "ENROLLMENT ID - BUYER"), "seller_enrollment_id": _g(r, "ENROLLMENT ID - SELLER"),
        "effective_date": parse_date(_g(r, "EFFECTIVE DATE")), "chow_type": _g(r, "CHOW TYPE TEXT"),
        "buyer_ccn": _g(r, "CCN - BUYER"), "buyer_name": _g(r, "ORGANIZATION NAME - BUYER"),
        "buyer_dba": _g(r, "DOING BUSINESS AS NAME - BUYER"), "seller_ccn": _g(r, "CCN - SELLER"),
        "seller_name": _g(r, "ORGANIZATION NAME - SELLER"), "seller_dba": _g(r, "DOING BUSINESS AS NAME - SELLER")}
        for r in rows]}


def _service_area(cfg, rows):
    """Medicare discharges by the patient's home ZIP. CMS masks counts under 11 with '*'; those rows are skipped."""
    out = []
    for r in rows:
        if parse_number(_g(r, "TOTAL_CASES")) is None:
            continue  # masked (fewer than 11 cases); nothing to show
        out.append({"facility_id": _g(r, "MEDICARE_PROV_NUM"), "zip": (_g(r, "ZIP_CD_OF_RESIDENCE") or "")[:5],
                    "cases": parse_number(_g(r, "TOTAL_CASES")), "days": parse_number(_g(r, "TOTAL_DAYS_OF_CARE")),
                    "charges": parse_number(_g(r, "TOTAL_CHARGES"))})
    return {"service_area": out}


def _outpatient(cfg, rows):
    return {"outpatient_result": [{
        "facility_id": _g(r, "Rndrng_Prvdr_CCN"), "apc_code": _g(r, "APC_Cd"), "apc_desc": _g(r, "APC_Desc"),
        "beneficiaries": parse_number(_g(r, "Bene_Cnt")), "services": parse_number(_g(r, "CAPC_Srvcs")),
        "avg_charges": parse_number(_g(r, "Avg_Tot_Sbmtd_Chrgs")), "avg_allowed": parse_number(_g(r, "Avg_Mdcr_Alowd_Amt")),
        "avg_medicare_payment": parse_number(_g(r, "Avg_Mdcr_Pymt_Amt"))} for r in rows]}


POS_SERVICES = {
    "DCTD_ER_SRVC_CD": "Emergency department", "SHCK_TRMA_SRVC_CD": "Trauma care", "ICU_SRVC_CD": "Intensive care unit",
    "CRNRY_CARE_UNIT_SRVC_CD": "Coronary care unit", "SRGCL_ICU_SRVC_CD": "Surgical ICU", "NEONTL_ICU_SRVC_CD": "Neonatal ICU",
    "PED_ICU_SRVC_CD": "Pediatric ICU", "OB_SRVC_CD": "Obstetrics (labor and delivery)", "NEONTL_NRSRY_SRVC_CD": "Newborn nursery",
    "PED_SRVC_CD": "Pediatrics", "CRDC_CTHRTZTN_LAB_SRVC_CD": "Cardiac catheterization lab",
    "OPEN_HRT_SRGRY_SRVC_CD": "Open-heart surgery", "NRSRGCL_SRVC_CD": "Neurosurgery", "ORTHPDC_SRGY_SRVC_CD": "Orthopedic surgery",
    "ORGN_TRNSPLNT_SRVC_CD": "Organ transplant", "BURN_CARE_UNIT_SRVC_CD": "Burn unit", "CHMTHRPY_SRVC_CD": "Chemotherapy",
    "THRPTC_RDLGY_SRVC_CD": "Radiation therapy", "MGNTC_RSNC_IMG_SRVC_CD": "MRI", "CT_SCAN_SRVC_CD": "CT scan",
    "PET_SCAN_SRVC_CD": "PET scan", "NUCLR_MDCN_SRVC_CD": "Nuclear medicine", "ACUTE_RNL_DLYS_SRVC_CD": "Dialysis",
    "PSYCH_SRVC_CD": "Inpatient psychiatric care", "EMER_PSYCH_SRVC_CD": "Emergency psychiatric care",
    "ALCHL_DRUG_SRVC_CD": "Alcohol and drug treatment", "OP_SRGRY_UNIT_SRVC_CD": "Outpatient surgery",
    "URGNT_CARE_SRVC_CD": "Urgent care", "CARF_IP_REHAB_SRVC_CD": "Inpatient rehabilitation",
}
POS_STAFF = {"RN_CNT": "Registered nurses", "LPN_LVN_CNT": "Licensed vocational nurses", "NRS_PRCTNR_CNT": "Nurse practitioners",
             "PHYSN_ASTNT_CNT": "Physician assistants", "REG_PHRMCST_CNT": "Pharmacists", "PHYS_THRPST_CNT": "Physical therapists",
             "INHLTN_THRPST_CNT": "Respiratory therapists", "RDLGY_TCHNCN_CNT": "Radiology technicians"}


def _pos(cfg, rows):
    out = []
    for r in rows:
        if _g(r, "PRVDR_CTGRY_CD") != "01" or (_g(r, "PGM_TRMNTN_CD") or "00") != "00":
            continue
        svc = [label for col, label in POS_SERVICES.items() if (_g(r, col) or "0") not in ("0", "")]
        row = {"facility_id": _g(r, "PRVDR_NUM"), "pos_name": _g(r, "FAC_NAME"),
               "certified_beds": parse_number(_g(r, "CRTFD_BED_CNT")), "beds": parse_number(_g(r, "BED_CNT")),
               "operating_rooms": parse_number(_g(r, "OPRTG_ROOM_CNT")), "offsite_locations": parse_number(_g(r, "OFSITE_LCTN_CNT")),
               "psych_unit_beds": parse_number(_g(r, "PSYCH_UNIT_BED_CNT")), "rehab_unit_beds": parse_number(_g(r, "REHAB_UNIT_BED_CNT")),
               "medical_school_affiliation": _g(r, "MDCL_SCHL_AFLTN_CD") not in (None, "", "4"),
               "chow_count": parse_number(_g(r, "CHOW_CNT")), "last_chow_date": parse_date(_g(r, "CHOW_DT")),
               "certification_date": parse_date(_g(r, "CRTFCTN_DT")), "services": "|".join(svc), "service_count": len(svc)}
        for col, label in POS_STAFF.items():
            row["staff_" + col.lower().replace("_cnt", "")] = parse_number(_g(r, col))
        out.append(row)
    return {"hospital_pos": out}


def _hpt(cfg, rows):
    return {"hpt_enforcement": [{
        "case_id": _g(r, "Case_ID"), "hosp_name": _g(r, "Hosp_Name"), "address": _g(r, "Hosp_Address"),
        "city": _g(r, "City"), "action": _g(r, "Action"), "action_date": parse_date(_g(r, "Date_of_Action"))} for r in rows]}


def _hist(fn, src_table, dst_table):
    """Earlier data years go to their own table, tagged with the dataset id (which maps to the year)."""
    def run(cfg, rows):
        return {dst_table: [{**r, "source_dataset": cfg.dataset_id} for r in fn(cfg, rows)[src_table]]}
    return run


def filter_state(cfg: DatasetConfig, rows: Iterable[dict], state: str) -> list[dict]:
    if not cfg.state_filter:
        return list(rows)
    return [r for r in rows if _row_in_state(cfg, r, state.upper())]


def normalize(cfg: DatasetConfig, rows: list[dict], state: str) -> dict[str, list[dict]]:
    k = cfg.kind
    if k == "hospital_info":
        return _hospital(cfg, rows)
    if k == "measure_hospital":
        return _measure_hospital(cfg, rows)
    if k == "hcahps_hospital":
        return _hcahps_hospital(cfg, rows)
    if k == "benchmark":
        return _benchmark(cfg, rows, state)
    if k == "hcahps_benchmark":
        return _hcahps_benchmark(cfg, rows, state)
    if k == "measure_dates":
        return _measure_dates(cfg, rows)
    if k == "footnote":
        return _footnote(cfg, rows)
    extra = {"hrrp": _hrrp, "hac": _hac, "vbp": _vbp, "pi": _pi, "hcris": _hcris,
             "inpatient_provider": _inp_provider, "hcris_trend": _hcris_trend, "inpatient_drg": _inp_drg,
             "enrollment": _enrollment, "owners": _owners, "chow": _chow, "service_area": _service_area,
             "outpatient": _outpatient, "pos": _pos, "hpt_enforcement": _hpt,
             "inpatient_provider_hist": _hist(_inp_provider, "inpatient_summary", "inpatient_history"),
             "inpatient_drg_hist": _hist(_inp_drg, "drg_result", "drg_history"),
             "outpatient_hist": _hist(_outpatient, "outpatient_result", "outpatient_history")}
    if k == "county_context":
        return _county_context(cfg, rows, state)
    if k in extra:
        return extra[k](cfg, rows)
    raise ValueError(f"No normaliser for kind {k!r} ({cfg.dataset_id})")
