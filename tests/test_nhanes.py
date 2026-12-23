"""NHANES mapping, adjustment and the one-time final test, on small made-up data."""

import io
import json
import sys

import numpy as np
import pandas as pd
import pytest

from models import nhanes
from models.adjustment import adjust, fit_adjustment
from models.risk_model import RiskModel
from scripts import calibrate_with_nhanes as calibrate
from scripts import download_nhanes

PERSON = {
    "RIAGENDR": 1, "RIDAGEYR": 52, "RIDRETH3": 6, "DMDEDUC2": 5, "RIDEXPRG": np.nan,
    "SDMVSTRA": 90, "SDMVPSU": 2, "WTMEC2YR": 1000.0, "DIQ010": 2, "LBXGH": 5.4,
    "BMXBMI": 24.04, "BPXSY1": 128.0, "BPXSY2": 134.0, "BPQ080": 2, "MCQ160C": 2, "MCQ160E": 2,
    "MCQ160F": 2, "MCQ300C": 1, "SMQ020": 1, "ALQ110": np.nan, "ALQ120Q": 5, "ALQ120U": 1,
    "ALQ130": 3, "PAQ650": 2, "PAQ665": 1, "HUQ010": 3, "HIQ011": 1, "PFQ054": 2,
    "PFQ061B": np.nan, "PFQ061C": np.nan,
}  # fmt: skip


def raw(*changes):
    return pd.DataFrame([{**PERSON, **change} for change in changes or ({},)], dtype=float)


def inputs(**change):
    return nhanes.model_inputs(raw(change)).iloc[0]


def test_direct_answers_become_model_inputs():
    row = inputs()
    assert list(row.index) == RiskModel.BRFSS_FEATURE_NAMES
    expected = {
        "HighBP": 1, "HighChol": 0, "BMI": 24.0, "Smoker": 1, "Stroke": 0,
        "HeartDiseaseorAttack": 0, "PhysActivity": 1, "HvyAlcoholConsump": 1, "AnyHealthcare": 1,
        "GenHlth": 3, "DiffWalk": 0, "Sex": 1, "Age": 7, "Education": 6,
    }  # fmt: skip
    assert row.dropna().to_dict() == expected


def test_blood_pressure_uses_the_average_reading_and_the_app_cutoff():
    assert inputs(BPXSY1=129, BPXSY2=130)["HighBP"] == 0
    assert inputs(BPXSY1=130, BPXSY2=130)["HighBP"] == 1
    assert np.isnan(inputs(BPXSY1=np.nan, BPXSY2=np.nan)["HighBP"])


@pytest.mark.parametrize("code", [7, 9, np.nan])
def test_refused_or_unknown_is_not_a_no(code):
    row = inputs(BPQ080=code, SMQ020=code, MCQ160F=code, HUQ010=code, DMDEDUC2=code)
    assert row[["HighChol", "Smoker", "Stroke", "GenHlth", "Education"]].isna().all()


def test_heart_disease_needs_both_answers_to_be_a_no():
    assert inputs(MCQ160C=1, MCQ160E=9)["HeartDiseaseorAttack"] == 1
    assert np.isnan(inputs(MCQ160C=2, MCQ160E=9)["HeartDiseaseorAttack"])


@pytest.mark.parametrize(
    ("answers", "expected"),
    [
        ({"ALQ120Q": 7, "ALQ120U": 1, "ALQ130": 2}, 0),  # 14 a week, not more than 14
        ({"ALQ120Q": 7, "ALQ120U": 1, "ALQ130": 2, "RIAGENDR": 2}, 1),
        ({"ALQ120Q": 7, "ALQ120U": 2, "ALQ130": 2}, 0),  # 7 days a month
        ({"ALQ120Q": 0, "ALQ120U": np.nan, "ALQ130": np.nan}, 0),
        ({"ALQ110": 2, "ALQ120Q": np.nan, "ALQ130": np.nan}, 0),  # never drank
        ({"ALQ130": 999}, np.nan),
        ({"ALQ120Q": 777}, np.nan),
    ],
)
def test_heavy_alcohol_until_2016(answers, expected):
    assert inputs(**answers)["HvyAlcoholConsump"] == pytest.approx(expected, nan_ok=True)


@pytest.mark.parametrize(
    ("ever", "card", "drinks", "expected"),
    [(1, 1, 3, 1), (1, 5, 3, 0), (1, 0, np.nan, 0), (2, np.nan, np.nan, 0), (1, 77, 3, np.nan)],
)
def test_heavy_alcohol_from_2017(ever, card, drinks, expected):
    row = inputs(ALQ111=ever, ALQ121=card, ALQ130=drinks)
    assert row["HvyAlcoholConsump"] == pytest.approx(expected, nan_ok=True)


def test_difficulty_walking_means_serious_difficulty():
    assert inputs(PFQ061B=2)["DiffWalk"] == 0
    assert inputs(PFQ061B=3)["DiffWalk"] == 1
    assert inputs(PFQ061C=4)["DiffWalk"] == 1
    assert inputs(PFQ054=1)["DiffWalk"] == 1
    without = nhanes.model_inputs(raw().drop(columns=["PFQ054", "PFQ061B", "PFQ061C"]))
    assert without["DiffWalk"].isna().all()


def test_label_combines_diagnosis_and_hba1c():
    people = nhanes.build_cycle(
        raw(
            {},
            {"LBXGH": 6.5},
            {"DIQ010": 1},
            {"DIQ010": 3, "LBXGH": 6.4},  # borderline is not diabetes
        ),
        "WTMEC2YR",
    )
    assert people["diabetes"].tolist() == [0, 1, 1, 0]
    assert people["undiagnosed"].tolist() == [0, 1, 0, 0]


def test_unusable_people_are_left_out():
    people = nhanes.build_cycle(
        raw(
            {"RIDAGEYR": 19},
            {"RIDEXPRG": 1},
            {"LBXGH": np.nan},
            {"BMXBMI": np.nan},
            {"DIQ010": 9},
            {"BPXSY1": np.nan, "BPXSY2": np.nan},
            {"RIDAGEYR": 20},
        ),
        "WTMEC2YR",
    )
    assert people["age"].tolist() == [20]


def test_changed_counts_stop_the_run(monkeypatch):
    monkeypatch.setattr(nhanes, "read_cycle", lambda cycle: raw())
    with pytest.raises(ValueError, match="2011-2012.*expected counts"):
        nhanes.load_people(["2011-2012"])


def test_adjustment_recovers_known_effects_and_handles_no_answer():
    rng = np.random.default_rng(0)
    base = rng.uniform(0.02, 0.6, 40_000)
    family = rng.integers(0, 2, len(base)).astype(float)
    score = 0.3 + 0.8 * np.log(base / (1 - base)) + 0.9 * family
    y = rng.random(len(base)) < 1 / (1 + np.exp(-score))
    family[:2000] = np.nan
    formulas = fit_adjustment(base, family, y, np.ones(len(base)))
    assert formulas["family_known"] == pytest.approx(
        {"intercept": 0.3, "logit": 0.8, "family_history": 0.9}, abs=0.08
    )
    yes, no, blank = adjust([0.2, 0.2, 0.2], [1, 0, np.nan], formulas)
    assert no < blank < yes
    assert np.isfinite(adjust([0, 1], [1, np.nan], formulas)).all()


def test_batch_scores_equal_the_scores_the_app_shows():
    model = RiskModel().load_artifact(calibrate.MODEL)
    people = nhanes.model_inputs(
        raw({}, {"RIDAGEYR": 31, "BPQ080": 9}, {"RIDAGEYR": 80, "SMQ020": 7, "BMXBMI": 41})
    )
    batch = calibrate.base_probabilities(model, people)
    single = [model.probability(people.iloc[[i]]) for i in range(len(people))]
    assert batch == pytest.approx(single)


def test_bands_respect_survey_weights():
    y = np.array([1, 1, 0, 1, 0, 0])
    p = np.array([0.9, 0.7, 0.6, 0.3, 0.2, 0.1])
    assert calibrate.choose_bands(y, p, np.ones(6))["low_max"] == 0.3
    # The person at 0.3 stands for few people, so 80% is reached without them.
    assert calibrate.choose_bands(y, p, np.array([5, 5, 5, 1, 5, 5]))["low_max"] == 0.7


def test_final_test_runs_once(monkeypatch, tmp_path):
    metrics = tmp_path / "nhanes_metrics.json"
    metrics.write_text(json.dumps({"final_test": {}}), "utf-8")
    monkeypatch.setattr(calibrate, "METRICS", metrics)
    monkeypatch.setattr(calibrate, "load_people", lambda names: pytest.fail("data was read"))
    for extra in ([], ["--final-test"]):
        monkeypatch.setattr(sys, "argv", ["calibrate", *extra])
        with pytest.raises(SystemExit, match="already scored"):
            calibrate.main()


class Response(io.BytesIO):
    def __init__(self, body, length):
        super().__init__(body)
        self.headers = {"Content-Length": str(length)}


@pytest.mark.parametrize(
    ("body", "length", "problem"),
    [
        (download_nhanes.XPT_HEADER + b"data", 9999, "cut off"),
        (b"<html>Page not found</html>", 27, "SAS transport"),
    ],
)
def test_bad_download_names_the_file_and_leaves_nothing(
    monkeypatch, tmp_path, body, length, problem
):
    monkeypatch.setattr(download_nhanes, "urlopen", lambda url, timeout: Response(body, length))
    with pytest.raises(RuntimeError, match=rf"BMX_G\.xpt.*{problem}"):
        download_nhanes.download("https://example.test/BMX_G.xpt", tmp_path / "BMX_G.xpt")
    assert list(tmp_path.iterdir()) == []


def test_good_download_is_kept(monkeypatch, tmp_path):
    body = download_nhanes.XPT_HEADER + b"data"
    monkeypatch.setattr(download_nhanes, "urlopen", lambda url, timeout: Response(body, len(body)))
    download_nhanes.download("https://example.test/BMX_G.xpt", tmp_path / "BMX_G.xpt")
    assert (tmp_path / "BMX_G.xpt").read_bytes() == body
