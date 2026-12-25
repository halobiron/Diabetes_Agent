"""Evaluate the locked monotonic residual candidate against the UCI application split."""

import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import torch
from sklearn.metrics import confusion_matrix

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from models.training_pipeline import high_risk_cutoff
from scripts import compare_symptom_dl as dl
from scripts.train_symptom_model import PRECISION_MIN, RECALL_MIN, THRESHOLD


def fit_predictor(cfg, inputs, labels, trained_on):
    """Train, export, then predict with the exported file."""
    mask = torch.ones((1, len(inputs)), device=dl.DEVICE)
    path = dl.EXPORTS / f"{cfg[0]}_{trained_on}.joblib"
    dl.save_networks(path, cfg, dl.fit_networks(cfg, inputs, labels, mask))
    _, net = dl.load_networks(path)

    @torch.no_grad()
    def predict(x):
        encoded = dl.encode(x.to(dl.DEVICE), cfg[1]).expand(dl.MEMBERS, -1, -1)
        return net(encoded, 0, 0).sigmoid().mean(dim=0)

    return predict


def check(predict):
    # Each adjacent pair differs in one symptom or one year of age.
    idx = torch.arange(2**14, device=dl.DEVICE)
    bits = ((idx[:, None] >> torch.arange(14, device=dl.DEVICE)) & 1).float()
    p = torch.stack(
        [
            predict(torch.cat((torch.full_like(bits[:, :1], age), bits), dim=1))
            for age in range(16, 91)
        ]
    )
    assert p.isfinite().all()
    tol = 1e-6
    violations = 0
    for i in range(14):
        absent = idx[(idx & (1 << i)) == 0]
        violations += int((p[:, absent + (1 << i)] + tol < p[:, absent]).sum())
    return dict(
        symptom_decreases=violations,
        age_decreases=int((p[1:] + tol < p[:-1]).sum()),
        symptom_pairs=75 * 14 * 8192,
        age_pairs=74 * 16384,
        tolerance=tol,
    )


def check_candidate(comparison, current, X, y, inputs, labels):
    name = comparison["family_candidates"]["MonoRes"]
    cfg = next(c for c in comparison["chosen_configs"] if c[0] == name)
    train, val, test = [
        np.asarray(current[k + "_indices"]) for k in ("train", "validation", "test")
    ]
    groups = X.groupby(dl.SYMPTOM_FEATURES).ngroup().to_numpy()
    assert sorted(np.concatenate([train, val, test])) == list(range(len(y)))
    assert sum(len(set(groups[t])) for t in (train, val, test)) == len(set(groups))
    predict = fit_predictor(cfg, inputs[train], labels[train], "app_split")
    scores = predict(inputs).cpu().numpy()
    checks = check(predict)
    blank = torch.zeros((75, 15))
    blank[:, 0] = torch.arange(16, 91)
    max_blank = float(predict(blank).max())
    high = high_risk_cutoff(y.iloc[val], scores[val], THRESHOLD, min_precision=0.9)

    def metrics(idx):
        yt = y.to_numpy()[idx]
        row = dl.report(yt, scores[None, idx])["mean"]
        return {
            **dict(zip(comparison["metrics"], row)),
            "confusion_matrix": confusion_matrix(yt, scores[idx] >= THRESHOLD).tolist(),
        }

    validation, holdout = metrics(val), metrics(test)
    a, b = [comparison["scores"][key]["mean"] for key in (name, "current_HGB")]
    gates = dict(
        higher_grouped_auc=a[0] > b[0],
        grouped_recall_preserved=a[2] >= b[2],
        precision_recall_minimum=all(
            row["precision"] >= PRECISION_MIN and row["recall"] >= RECALL_MIN
            for row in (validation, holdout)
        ),
        monotonic=checks["age_decreases"] == checks["symptom_decreases"] == 0,
        low_without_symptoms=max_blank < THRESHOLD / 2,
        high_band_defined=high is not None,
    )
    return dict(
        candidate=name,
        config=cfg,
        baseline=current["model_version"],
        threshold=THRESHOLD,
        rows=[len(train), len(val), len(test)],
        validation=validation,
        reused_holdout=holdout,
        scope="Train-only checkpoint. Previously used UCI splits, not independent validation.",
        high_min=high,
        checks=checks,
        max_without_symptoms=max_blank,
        criteria=gates,
        eligible_for_integration_tests=all(gates.values()),
    )


def save_checked_comparison(comparison):
    """Run both checks before replacing the complete results file."""
    folder = dl.DEST.parent
    current = json.loads((folder / "symptom_metrics.json").read_text(encoding="utf-8"))
    if not (
        comparison["dataset_sha256"]
        == current["dataset_sha256"]
        == hashlib.sha256(dl.DATA.read_bytes()).hexdigest()
    ):
        raise ValueError("The trained model and experiment require the same UCI source.")
    X, y, _ = dl.load_symptom_data(dl.DATA)
    inputs = torch.tensor(X.to_numpy(), device=dl.DEVICE, dtype=torch.float32)
    labels = torch.tensor(y.to_numpy(), device=dl.DEVICE, dtype=torch.float32)
    checks = {}
    for cfg in comparison["chosen_configs"]:
        name = cfg[0]
        result = check(fit_predictor(cfg, inputs, labels, "all_rows"))
        if name.startswith("Mono") and (result["symptom_decreases"] or result["age_decreases"]):
            raise ValueError(f"Monotonicity check failed for {name}")
        checks[name] = result
        print(name, result, flush=True)
    candidate = check_candidate(comparison, current, X, y, inputs, labels)
    merged = dict(comparison, monotonicity_checks=checks, candidate_check=candidate)
    dest = folder / "uci_dl_resplits.json"
    payload = json.dumps(merged, indent=2, allow_nan=False) + "\n"
    dest.with_suffix(".tmp").write_text(payload, encoding="utf-8")
    dest.with_suffix(".tmp").replace(dest)
    print(json.dumps(candidate, indent=2))


if __name__ == "__main__":
    comparison_path = dl.DEST.with_name("uci_dl_resplits.json")
    save_checked_comparison(json.loads(comparison_path.read_text(encoding="utf-8")))
