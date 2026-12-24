"""The data contract: what a claim must look like before Claimdesk accepts it. Agreed with Deccan Shield's IT team, and
checked in code, so bad rows are rejected with a reason instead of reaching a model. Run it with: python contract.py"""
import csv
import re
from datetime import date
from typing import Literal

from pydantic import BaseModel, Field, ValidationError, field_validator

REG = re.compile(r"^[A-Z]{2}\d{2}[A-Z]{1,2}\d{4}$")  # MH12AB1234: state, district, series, number


def load_incoming(path="data/incoming_claims.csv"):
    with open(path, newline="") as f:
        return list(csv.DictReader(f))


class Claim(BaseModel):
    """One claim as Claimdesk accepts it."""
    # TODO (task claim_model): declare the six fields of the contract, each with its rule:
    #   claim_id     DS-26- and five digits          policy_no   DS-POL- and five digits
    #   vehicle      two-wheeler, car or commercial
    #   amount_rs    a whole number above 0          received    a real date
    #   vehicle_reg  tidied first (capitals, no spaces, no dashes), and then it must match REG. When it does not, the
    #                message is: not a vehicle registration like MH12AB1234
    claim_id: str


def contract_report(rows):
    """(valid, errors): valid is the list of Claim objects; errors a list of (row_no, field, message) for every
    problem in every rejected row. Rows are numbered from 1, like a spreadsheet without its header."""
    # TODO (task contract_report): try to make a Claim of every row. A good row goes to the first list. A bad one gives
    # one entry in the second list for each problem that pydantic found in it.
    return [], []


if __name__ == "__main__":
    valid, errors = contract_report(load_incoming())
    print(f"accepted: {len(valid)}")
    for c in valid:
        print("  ", c.claim_id, c.vehicle_reg, c.amount_rs)
    print(f"rejected rows: {len({row_no for row_no, _, _ in errors})}")
    for row_no, field, message in errors:
        print(f"   row {row_no}: {field}: {message}")
