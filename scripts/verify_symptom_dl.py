"""Compare one candidate per neural family and two tree models on the same UCI folds.

Every fold model is trained and exported to artifacts/compared/uci first. The scores come
from the exported files.
"""

import hashlib
import json
import os
import sys
from pathlib import Path

os.environ["OMP_NUM_THREADS"] = "1"
os.environ["MKL_NUM_THREADS"] = "1"
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import joblib
import numpy as np
import torch
from sklearn.base import clone
from sklearn.calibration import CalibratedClassifierCV
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import StratifiedGroupKFold
from threadpoolctl import threadpool_limits

from scripts import compare_symptom_dl as dl
from scripts.check_symptom_candidate import save_checked_comparison
from scripts.train_symptom_model import build_model

SPLIT_SEEDS = list(range(5, 15))


def select_families(search):
    """Freeze one configuration per family using only the first five splits."""
    best = {}
    for family in ("Residual", "Mono", "MLP", "MonoRes"):
        pool = [c for c in dl.CONFIGS if c[0].split("-")[0] == family]
        best[family] = max(pool, key=lambda c: search["fixed"][c[0]]["mean"][0])
    return best


def fold_jobs(X, y):
    g = X.groupby(dl.SYMPTOM_FEATURES).ngroup().to_numpy()
    jobs = []
    for seed in SPLIT_SEEDS:
        folds = StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=seed)
        for tr, te in folds.split(X, y, g):
            assert not set(g[tr]).intersection(g[te])
            jobs.append((tr, te))
    return jobs


def tree_models():
    return {
        "current_HGB": build_model(),
        "random_forest": CalibratedClassifierCV(
            RandomForestClassifier(n_estimators=150, random_state=42), method="sigmoid", cv=3
        ),
    }


def fold_path(name):
    return dl.EXPORTS / f"{name}_folds.joblib"


def export_networks(cfg, X, y, jobs):
    mask = np.zeros((len(jobs), len(y)), dtype=np.float32)
    for i, (tr, _) in enumerate(jobs):
        mask[i, tr] = 1
    tensors = [
        torch.tensor(v, dtype=torch.float32, device=dl.DEVICE)
        for v in (X.to_numpy(), y.to_numpy(), mask)
    ]
    dl.save_networks(fold_path(cfg[0]), cfg, dl.fit_networks(cfg, *tensors))


def export_trees(name, X, y, jobs):
    with threadpool_limits(limits=1):
        models = [clone(tree_models()[name]).fit(X.iloc[tr], y.iloc[tr]) for tr, _ in jobs]
    dl.EXPORTS.mkdir(parents=True, exist_ok=True)
    joblib.dump(models, fold_path(name), compress=3)


def score_exported(name, X, y, jobs):
    """Score the exported fold models on the rows each of them did not see."""
    if name in tree_models():
        with threadpool_limits(limits=1):
            raw = [m.predict_proba(X)[:, 1] for m in joblib.load(fold_path(name))]
    else:
        inputs = torch.tensor(X.to_numpy(), dtype=torch.float32, device=dl.DEVICE)
        raw = dl.predict_networks(*dl.load_networks(fold_path(name)), inputs)
    p = np.full((len(SPLIT_SEEDS), len(y)), np.nan)
    for i, (_, te) in enumerate(jobs):
        p[i // 5, te] = raw[i][te]
    assert np.isfinite(p).all()
    return dl.report(y.to_numpy(), p)


def load_search():
    search = json.loads(dl.DEST.read_text(encoding="utf-8"))
    if search["dataset_sha256"] != hashlib.sha256(dl.DATA.read_bytes()).hexdigest() or (
        search["configs"] != [list(c) for c in dl.CONFIGS]
        or search["members"] != dl.MEMBERS
        or search["features"] != dl.SYMPTOM_FEATURES
    ):
        raise ValueError("UCI data or configuration changed. Run compare_symptom_dl.py first.")
    return search


def main():
    torch.set_num_threads(1)
    search = load_search()
    X, y, _ = dl.load_symptom_data(dl.DATA)
    jobs = fold_jobs(X, y)
    for cfg in select_families(search).values():
        export_networks(cfg, X, y, jobs)
    for name in tree_models():
        export_trees(name, X, y, jobs)
    compare_exported(search, X, y, jobs)


def compare_exported(search, X, y, jobs):
    families = select_families(search)
    best = list(families.values())
    scores = {}
    for name in [*(cfg[0] for cfg in best), *tree_models()]:
        scores[name] = score_exported(name, X, y, jobs)
        print(name, np.round(scores[name]["mean"], 6), np.round(scores[name]["sd"], 6), flush=True)
    out = dict(
        dataset_sha256=search["dataset_sha256"],
        rows=len(y),
        split_seeds=SPLIT_SEEDS,
        folds=5,
        threshold=0.5,
        metrics=search["metrics"],
        scores=scores,
        scope="Resplit stability on the same UCI data after model search. Not independent validation.",
        chosen_configs=best,
        family_candidates={key: cfg[0] for key, cfg in families.items()},
        best_dl_by_auc=max((cfg[0] for cfg in best), key=lambda n: scores[n]["mean"][0]),
        best_by_auc=max(scores, key=lambda n: scores[n]["mean"][0]),
        serving_model="current_HGB",
        ensemble_size=dl.MEMBERS,
        auc_comparisons={},
    )
    for cfg in best:
        for ref in ("current_HGB", "random_forest"):
            a, b = [np.asarray(scores[n]["by_repeat"])[:, 0] for n in (cfg[0], ref)]
            out["auc_comparisons"][cfg[0] + " vs " + ref] = dict(
                mean_delta=float((a - b).mean()), better_repeats=int((a > b).sum())
            )
    save_checked_comparison(out)
    print(out["auc_comparisons"])


if __name__ == "__main__":
    main()
