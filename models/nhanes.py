"""NHANES survey rows expressed as the inputs of the lifestyle model.

NHANES measured HbA1c, so it also finds people who have diabetes and were never told.
An answer NHANES did not ask, or that was refused or unknown, is NaN: never a "No".
"""

from dataclasses import dataclass
from functools import reduce
from pathlib import Path

import numpy as np
import pandas as pd

from models.risk_model import HIGH_BP_SYSTOLIC_CUTOFF, RiskModel

DATA_DIR = Path(__file__).resolve().parents[1] / "data" / "train" / "nhanes"
DIABETES_HBA1C = 6.5
MINIMUM_AGE = 20  # younger people were not asked about family history or heart disease
HEAVY_DRINKS_PER_WEEK = {1: 14, 0: 7}  # BRFSS: more than 14 for men, more than 7 for women
WEEKS_PER_YEAR = 52

COMMON_TABLES = (
    "DEMO", "DIQ", "GHB", "BMX", "BPQ", "MCQ", "SMQ", "ALQ", "PAQ", "HUQ", "HIQ",
)  # fmt: skip


@dataclass(frozen=True)
class Cycle:
    first_year: int
    prefix: str
    suffix: str
    extra_tables: tuple
    weight: str
    # Usable adults, with diabetes, never diagnosed. Counted before any model was scored.
    expected: tuple


CYCLES = {
    "2011-2012": Cycle(2011, "", "_G", ("BPX", "PFQ"), "WTMEC2YR", (4714, 761, 158)),
    "2013-2014": Cycle(2013, "", "_H", ("BPX", "PFQ"), "WTMEC2YR", (5106, 779, 135)),
    "2015-2016": Cycle(2015, "", "_I", ("BPX", "PFQ"), "WTMEC2YR", (4958, 896, 148)),
    "2017-2020": Cycle(2017, "P_", "", ("BPXO",), "WTMECPRP", (7167, 1364, 247)),
}
DEVELOPMENT_CYCLES = ("2011-2012", "2013-2014", "2015-2016")
FINAL_TEST_CYCLES = ("2017-2020",)

# Drinking days per week for each answer on the 2017-2020 card (middle of the range).
DRINKING_DAYS_BY_CARD = {
    0: 0, 1: 7, 2: 6, 3: 3.5, 4: 2, 5: 1,
    6: 2.5 * 12 / WEEKS_PER_YEAR, 7: 12 / WEEKS_PER_YEAR, 8: 9 / WEEKS_PER_YEAR,
    9: 4.5 / WEEKS_PER_YEAR, 10: 1.5 / WEEKS_PER_YEAR,
}  # fmt: skip
WEEKLY_FACTOR_BY_UNIT = {1: 1, 2: 12 / WEEKS_PER_YEAR, 3: 1 / WEEKS_PER_YEAR}


def tables(cycle):
    return (*COMMON_TABLES, *cycle.extra_tables)


def file_name(table, cycle):
    return f"{cycle.prefix}{table}{cycle.suffix}.xpt"


def read_cycle(cycle):
    frames = (
        pd.read_sas(DATA_DIR / file_name(table, cycle), format="xport") for table in tables(cycle)
    )
    return reduce(lambda left, right: left.merge(right, on="SEQN", how="left"), frames)


def _codes(raw, column, valid):
    """Whole-number answers, with refused / don't know / not asked as NaN."""
    answers = raw[column].round()  # SAS stores 0 as 5e-79
    return answers.where(answers.isin(list(valid)))


def _yes_no(raw, column):
    return _codes(raw, column, (1, 2)).map({1: 1.0, 2: 0.0})


def _any_yes(*answers):
    """1 if any answer is yes, 0 if all are no, NaN when an unknown could change it."""
    frame = pd.concat(answers, axis=1)
    return frame.max(axis=1).where(frame.eq(1).any(axis=1) | frame.notna().all(axis=1))


def _heavy_alcohol(raw, male):
    if "ALQ121" in raw:
        never = _codes(raw, "ALQ111", (1, 2)).eq(2)
        days = _codes(raw, "ALQ121", DRINKING_DAYS_BY_CARD).map(DRINKING_DAYS_BY_CARD)
    else:
        never = _codes(raw, "ALQ110", (1, 2)).eq(2)
        quantity = _codes(raw, "ALQ120Q", range(367))
        unit = _codes(raw, "ALQ120U", WEEKLY_FACTOR_BY_UNIT).map(WEEKLY_FACTOR_BY_UNIT)
        days = (quantity * unit).where(quantity != 0, 0)
    drinks = days * _codes(raw, "ALQ130", range(1, 96))
    drinks = drinks.where(~(never | days.eq(0)), 0)
    limit = male.map(HEAVY_DRINKS_PER_WEEK)
    return (drinks > limit).astype(float).where(drinks.notna())


def _difficulty_walking(raw):
    """BRFSS asks about *serious* difficulty: needs equipment, "much difficulty" or "unable"."""
    if "PFQ054" not in raw:
        return pd.Series(np.nan, index=raw.index)
    needs_equipment = _yes_no(raw, "PFQ054")
    serious = pd.concat(
        [_codes(raw, name, range(1, 6)).isin((3, 4)) for name in ("PFQ061B", "PFQ061C")], axis=1
    ).any(axis=1)
    # The detailed questions are skipped for people who reported no limitation.
    return needs_equipment.where(~serious, 1.0)


def model_inputs(raw):
    """One row per person with the columns of `RiskModel.BRFSS_FEATURE_NAMES`."""
    male = _codes(raw, "RIAGENDR", (1, 2)).map({1: 1.0, 2: 0.0})
    systolic = raw.filter(regex="^BPXO?SY").mean(axis=1)
    inputs = pd.DataFrame(np.nan, index=raw.index, columns=RiskModel.BRFSS_FEATURE_NAMES)
    inputs["HighBP"] = (systolic >= HIGH_BP_SYSTOLIC_CUTOFF).astype(float).where(systolic.notna())
    inputs["HighChol"] = _yes_no(raw, "BPQ080")
    inputs["BMI"] = raw["BMXBMI"].round(1)
    inputs["Smoker"] = _yes_no(raw, "SMQ020")
    inputs["Stroke"] = _yes_no(raw, "MCQ160F")
    inputs["HeartDiseaseorAttack"] = _any_yes(_yes_no(raw, "MCQ160C"), _yes_no(raw, "MCQ160E"))
    inputs["PhysActivity"] = _any_yes(_yes_no(raw, "PAQ650"), _yes_no(raw, "PAQ665"))
    inputs["HvyAlcoholConsump"] = _heavy_alcohol(raw, male)
    inputs["AnyHealthcare"] = _yes_no(raw, "HIQ011")
    inputs["GenHlth"] = _codes(raw, "HUQ010", range(1, 6))
    inputs["DiffWalk"] = _difficulty_walking(raw)
    inputs["Sex"] = male
    inputs["Age"] = raw["RIDAGEYR"].round().map(RiskModel._age_to_brfss_bucket).astype(float)
    # NHANES has five levels starting at "less than 9th grade", which is BRFSS level 2.
    inputs["Education"] = _codes(raw, "DMDEDUC2", range(1, 6)) + 1
    return inputs


def build_cycle(raw, weight_column):
    """Model inputs, family history, the label and the columns needed to evaluate."""
    told = _codes(raw, "DIQ010", (1, 2, 3))
    hba1c = raw["LBXGH"]
    people = model_inputs(raw).assign(
        family_history=_yes_no(raw, "MCQ300C"),
        diabetes=((told == 1) | (hba1c >= DIABETES_HBA1C)).astype(int),
        undiagnosed=((told != 1) & (hba1c >= DIABETES_HBA1C)).astype(int),
        age=raw["RIDAGEYR"].round(),
        asian=raw["RIDRETH3"].round().eq(6),
        weight=raw[weight_column],
        cluster=(raw["SDMVSTRA"] * 10 + raw["SDMVPSU"]).round().astype(int),
    )
    usable = (
        people["age"].ge(MINIMUM_AGE)
        & ~raw["RIDEXPRG"].round().eq(1)
        & told.notna()
        & hba1c.notna()
        & people["BMI"].notna()
        & people["HighBP"].notna()
    )
    return people[usable].reset_index(drop=True)


def load_people(names):
    parts = []
    for name in names:
        cycle = CYCLES[name]
        people = build_cycle(read_cycle(cycle), cycle.weight)
        counts = (len(people), int(people["diabetes"].sum()), int(people["undiagnosed"].sum()))
        if counts != cycle.expected:
            raise ValueError(f"NHANES {name}: expected counts {cycle.expected}, found {counts}.")
        parts.append(people)
    return pd.concat(parts, ignore_index=True)
