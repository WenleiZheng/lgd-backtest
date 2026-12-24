"""Writes a small synthetic file with the SBA column names, for CI. Not real data."""

import csv
import datetime as dt
import random
from pathlib import Path

COLUMNS = ["AsOfDate", "ApprovalDate", "ApprovalFY", "LoanStatus", "ChargeOffDate",
           "GrossApproval", "SBAGuaranteedApproval", "GrossChargeOffAmount", "TermInMonths",
           "NaicsCode", "BusinessType", "BusinessAge", "ProcessingMethod", "RevolverStatus",
           "CollateralInd", "ProjectState"]


def rows(n=12000, seed=0):
    rng = random.Random(seed)
    for _ in range(n):
        fy = rng.randint(2000, 2012)
        approved = dt.date(fy - 1, 10, 1) + dt.timedelta(days=rng.randrange(365))
        amount = rng.choice([10000, 25000, 50000, 150000, 500000])
        revolver = rng.random() < 0.3
        status = rng.choices(["P I F", "CHGOFF", "CANCLD", "EXEMPT"], [60, 28, 8, 4])[0]
        charged = status == "CHGOFF"
        severity = min(max(rng.gauss(0.85 if revolver else 0.65, 0.15), 0.02), 1.2)
        yield {
            "AsOfDate": "2026-09-30", "ApprovalDate": approved, "ApprovalFY": fy,
            "LoanStatus": status,
            "ChargeOffDate": approved + dt.timedelta(days=rng.randrange(200, 2500)) if charged else "",
            "GrossApproval": amount, "SBAGuaranteedApproval": amount * rng.choice([0.5, 0.75, 0.85]),
            "GrossChargeOffAmount": round(amount * severity, 2) if charged else 0,
            "TermInMonths": rng.choice([36, 60, 84, 120, 300]) + (rng.randrange(1, 12) if charged else 0),
            "NaicsCode": rng.choice(["722110", "445110", "541110", ""]),
            "BusinessType": rng.choice(["CORPORATION", "INDIVIDUAL", "PARTNERSHIP"]),
            "BusinessAge": rng.choice(["Existing, 5 or more years", "New, Less than 1 Year old"]),
            "ProcessingMethod": rng.choice(["7a General", "SBA Express Program"]),
            "RevolverStatus": "Y" if revolver else "N",
            "CollateralInd": rng.choice(["Y", "N"]), "ProjectState": rng.choice(["CA", "TX", "NY"]),
        }


def main(path="data/sample/FOIA_7a_sample.csv"):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="") as f:
        writer = csv.DictWriter(f, COLUMNS)
        writer.writeheader()
        writer.writerows(rows())


if __name__ == "__main__":
    main()
