"""Compare one candidate per neural family and two tree models on the same UCI folds."""

import hashlib
import json
import os
import sys
from pathlib import Path

os.environ["OMP_NUM_THREADS"] = "1"
os.environ["MKL_NUM_THREADS"] = "1"
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np
import torch
from sklearn.calibration import CalibratedClassifierCV
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import StratifiedGroupKFold
from threadpoolctl import threadpool_limits

from scripts import compare_symptom_dl as dl
from scripts.check_symptom_candidate import save_checked_comparison
from scripts.train_symptom_model import build_model


def select_families(search):
    """Freeze one configuration per family using only the first five splits."""
    best = {}
    for family in ("Residual", "Mono", "MLP", "MonoRes"):
        pool = [c for c in dl.CONFIGS if c[0].split("-")[0] == family]
        best[family] = max(pool, key=lambda c: search["fixed"][c[0]]["mean"][0])
    return best


def main():
    torch.set_num_threads(1)
    search = json.loads(dl.DEST.read_text(encoding="utf-8"))
    if search["dataset_sha256"] != hashlib.sha256(dl.DATA.read_bytes()).hexdigest() or (
        search["configs"] != [list(c) for c in dl.CONFIGS]
        or search["members"] != dl.MEMBERS
        or search["features"] != dl.SYMPTOM_FEATURES
    ):
        raise ValueError("UCI data or configuration changed. Run compare_symptom_dl.py first.")
    X, y, _ = dl.load_symptom_data(dl.DATA)
    g = X.groupby(dl.SYMPTOM_FEATURES).ngroup().to_numpy()
    seeds = list(range(5, 15))
    jobs = []
    for seed in seeds:
        folds = StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=seed)
        for tr, te in folds.split(X, y, g):
            assert not set(g[tr]).intersection(g[te])
            jobs.append((tr, te))
    families = select_families(search)
    best = list(families.values())
    mask = np.zeros((len(jobs), len(y)), dtype=np.float32)
    for i, (tr, _) in enumerate(jobs):
        mask[i, tr] = 1
    scores = {}

    def record(name, p):
        assert np.isfinite(p).all()
        scores[name] = dl.report(y.to_numpy(), p)
        print(name, np.round(scores[name]["mean"], 6), np.round(scores[name]["sd"], 6), flush=True)

    for cfg in best:
        raw = dl.fit_predict(
            cfg,
            *[
                torch.tensor(v, dtype=torch.float32, device=dl.DEVICE)
                for v in (X.to_numpy(), y.to_numpy(), mask)
            ],
        )
        p = np.full((len(seeds), len(y)), np.nan)
        for i, (_, te) in enumerate(jobs):
            p[i // 5, te] = raw[i, te]
        record(cfg[0], p)
    with threadpool_limits(limits=1):
        for name in ["current_HGB", "random_forest"]:
            p = np.full((len(seeds), len(y)), np.nan)
            for i, (tr, te) in enumerate(jobs):
                if name == "current_HGB":
                    model = build_model()
                else:
                    model = CalibratedClassifierCV(
                        RandomForestClassifier(n_estimators=150, random_state=42),
                        method="sigmoid",
                        cv=3,
                    )
                model.fit(X.iloc[tr], y.iloc[tr])
                p[i // 5, te] = model.predict_proba(X.iloc[te])[:, 1]
            record(name, p)
    out = dict(
        dataset_sha256=search["dataset_sha256"],
        rows=len(y),
        split_seeds=seeds,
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
