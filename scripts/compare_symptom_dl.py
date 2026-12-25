"""Compare neural classifiers on UCI 529 without touching the application model.

Run from the project root with python scripts/compare_symptom_dl.py.
Each training job has its own weights and train-only loss. We batch independent
fits on the GPU and use fixed, label-free input transforms. No batch statistics.
"""

import hashlib
import json
import sys
from pathlib import Path

import joblib
import numpy as np
import sklearn
import torch
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import StratifiedGroupKFold
from torch import nn
from torch.nn import functional as F

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from models.symptoms import SYMPTOM_FEATURES, load_symptom_data

DATA = ROOT / "data/train/symptoms/diabetes_data_upload.csv"
DEST = ROOT / "artifacts/uci_dl_comparison.json"
EXPORTS = ROOT / "artifacts/compared/uci"
DEVICE = "cuda" if torch.cuda.is_available() else "cpu"
MEMBERS = 6
# name, age transform, activation, input dropout, hidden dropout, epochs
CONFIGS = [
    ("MLP", "linear", "relu", 0.0, 0.15, 100),
    ("MLP-RBF", "rbf", "relu", 0.0, 0.15, 100),
    ("MLP-RBF-drop", "rbf", "relu", 0.15, 0.2, 160),
    ("MLP-tanh", "linear", "tanh", 0.10, 0.15, 120),
    ("MLP-stairs", "stairs", "relu", 0.1, 0.15, 130),
    ("MLP-local", "local", "relu", 0.15, 0.1, 150),
    ("Residual", "rbf", "residual", 0.1, 0.2, 120),
    ("Residual-local", "local", "residual", 0.05, 0.15, 100),
    ("Mono-tanh", "linear", "tanh", 0.0, 0.1, 100),
    ("Mono-tanh-drop", "linear", "tanh", 0.1, 0.1, 120),
    ("Mono-tanh-stairs", "stairs", "tanh", 0.0, 0.1, 120),
    ("Mono-ReLU", "linear", "relu", 0.0, 0.1, 100),
    ("Mono-mixed", "linear", "mixed", 0.0, 0.1, 150),
    ("Mono-mixed-drop", "linear", "mixed", 0.08, 0.15, 100),
    ("Mono-mixed-stairs", "stairs", "mixed", 0.0, 0.1, 130),
    ("MLP-regular", "linear", "relu", 0.1, 0.15, 160),
    ("MLP-light", "linear", "relu", 0.05, 0.1, 100),
    ("MLP-wide-age", "wide", "relu", 0.1, 0.15, 140),
    ("MLP-smoothed", "soft", "relu", 0.08, 0.1, 120),
    ("MLP-stairs-light", "stairs", "relu", 0.04, 0.15, 110),
    ("MLP-stairs-long", "stairs", "relu", 0.1, 0.2, 240),
    ("Residual-linear", "linear", "residual", 0.1, 0.15, 110),
    ("Residual-stairs", "stairs", "residual", 0.1, 0.15, 110),
    ("Mono-mixed-early", "linear", "mixed", 0.08, 0.15, 55),
    ("Mono-mixed-regular", "linear", "mixed", 0.17, 0.15, 145),
    ("Mono-mixed-long", "linear", "mixed", 0.08, 0.15, 220),
    ("Mono-soft", "soft", "mixed", 0.08, 0.15, 110),
    ("Mono-soft-long", "soft", "mixed", 0.13, 0.15, 200),
    ("Mono-low-age", "low", "mixed", 0.09, 0.15, 120),
    ("Mono-tanh-low", "low", "tanh", 0.1, 0.15, 120),
    ("Mono-tanh-reg", "linear", "tanh", 0.18, 0.15, 140),
    ("MonoRes-plain", "linear", "residual", 0.1, 0.15, 110),
    ("MonoRes-mixed", "linear", "residual_mixed", 0.1, 0.15, 110),
    ("MonoRes-regular", "linear", "residual_mixed", 0.17, 0.15, 145),
    ("MonoRes-low", "low", "residual_mixed", 0.10, 0.15, 120),
    ("MonoRes-soft", "soft", "residual_mixed", 0.10, 0.15, 110),
    ("MonoRes-tanh", "linear", "residual_tanh", 0.10, 0.15, 110),
    ("MonoRes-tanh-low", "low", "residual_tanh", 0.10, 0.15, 120),
    ("MonoRes-tanh-reg", "linear", "residual_tanh", 0.18, 0.15, 140),
]


def plan(X, y, groups):
    def folds(indices, k, seed):
        cv = StratifiedGroupKFold(n_splits=k, shuffle=True, random_state=seed)
        for a, b in cv.split(X[indices], y[indices], groups[indices]):
            tr, te = indices[a], indices[b]
            assert not set(groups[tr]).intersection(groups[te])
            yield tr, te

    jobs = []
    for seed in range(5):
        for tr, te in folds(np.arange(len(y)), 5, seed):
            jobs.append((tr, te))
            jobs.extend(folds(tr, 3, 42))
    return jobs


def encode(x, age):
    a = x[:, :1]
    z = [2 * x[:, 1:] - 1, (a - 50) / (45 if age == "low" else 15)]
    if age == "soft":
        z.append(torch.tanh((a - torch.arange(30, 71, 10, device=x.device)) / 5) * 0.35)
    if age == "wide":
        z.append(torch.exp(-0.5 * ((a - torch.arange(20, 91, 7, device=x.device)) / 7) ** 2))
    if age == "stairs":
        z.append(torch.tanh((a - torch.arange(25, 81, 5, device=x.device)) / 2) * 0.4)
    if age in ("rbf", "local"):
        scale = 1.0 if age == "local" else 4.0
        grid = torch.arange(16, 91, scale, device=x.device)
        z.append(1.6 * torch.exp(-0.5 * ((a - grid) / scale) ** 2))
    return torch.cat(z, dim=-1)


class Networks(nn.Module):
    """Batched independent networks, each with two hidden layers or a residual block."""

    def __init__(self, count, dim, kind, mono):
        super().__init__()
        self.kind = kind
        self.mono = mono
        self.residual = kind.startswith("residual")
        dims = [dim, 32, 32, 32, 16, 1] if self.residual else [dim, 32, 16, 1]
        self.w = nn.ParameterList()
        self.b = nn.ParameterList()
        for i, j in zip(dims, dims[1:]):
            w = torch.randn(count, i, j, device=DEVICE) / np.sqrt(i)
            if mono:
                w = w.clamp(min=0) * 0.6
            self.w.append(nn.Parameter(w))
            self.b.append(nn.Parameter(torch.zeros(count, 1, j, device=DEVICE)))

    def forward(self, x, di, dh):
        def activation(u):
            if self.kind.endswith("tanh"):
                return torch.tanh(u)
            if self.kind.endswith("mixed"):
                a, b, c = torch.tensor_split(u, 3, dim=-1)
                return torch.cat((F.relu(a), -F.relu(-b), torch.tanh(c)), dim=-1)
            return F.relu(u)

        h = F.dropout(x, di, self.training)
        skip = None
        for k, (w, b) in enumerate(zip(self.w, self.b)):
            h = torch.baddbmm(b, h, w)
            if k == len(self.w) - 1:
                break
            if self.residual and k == 2:
                assert skip is not None
                h = h + skip
            h = activation(h)
            if self.residual and k == 0:
                skip = h
            h = F.dropout(h, dh, self.training)
        return h.squeeze(-1)


def fit_networks(cfg, X, y, train_mask):
    name, age, kind, di, dh, epochs = cfg
    mono = name.startswith("Mono")
    assert not mono or age in ("linear", "stairs", "soft", "low")
    torch.manual_seed(42)
    x = encode(X, age)
    count = len(train_mask) * MEMBERS
    model = Networks(count, x.shape[1], kind, mono)
    x = x.expand(count, -1, -1)
    mask = train_mask.repeat_interleave(MEMBERS, 0)
    optim = torch.optim.AdamW(model.parameters(), lr=0.01, weight_decay=0.01)
    for _ in range(epochs):
        optim.zero_grad(set_to_none=True)
        z = model(x, di, dh)
        loss = F.binary_cross_entropy_with_logits(z, y.expand_as(z), reduction="none")
        ((loss * mask).sum(dim=1) / mask.sum(dim=1)).sum().backward()
        optim.step()
        if mono:
            with torch.no_grad():
                for w in model.w:
                    w.clamp_(min=0)
    if mono:
        assert all(torch.all(w >= 0) for w in model.w)
    return model.eval()


def save_networks(path, cfg, model):
    path.parent.mkdir(parents=True, exist_ok=True)
    state = {name: value.cpu().numpy() for name, value in model.state_dict().items()}
    joblib.dump({"config": cfg, "state": state}, path, compress=3)


def load_networks(path):
    saved = joblib.load(path)
    cfg, state = saved["config"], saved["state"]
    count, dim, _ = state["w.0"].shape
    model = Networks(count, dim, cfg[2], cfg[0].startswith("Mono"))
    model.load_state_dict({name: torch.from_numpy(value) for name, value in state.items()})
    return cfg, model.eval()


def predict_networks(cfg, model, X):
    """One row per training job, averaged over its member networks."""
    with torch.no_grad():
        x = encode(X, cfg[1]).expand(len(model.w[0]), -1, -1)
        p = model(x, 0, 0).sigmoid().reshape(-1, MEMBERS, len(X)).mean(dim=1)
    return p.cpu().numpy()


def fit_predict(cfg, X, y, train_mask):
    return predict_networks(cfg, fit_networks(cfg, X, y, train_mask), X)


def report(y, p):
    rows = []
    for s in p:
        pred = s >= 0.5
        tp = ((y == 1) & pred).sum()
        rows.append(
            [roc_auc_score(y, s), tp / max(1, pred.sum()), tp / sum(y), 1 - pred[y == 0].mean()]
        )
    return dict(mean=np.mean(rows, 0).tolist(), sd=np.std(rows, 0).tolist(), by_repeat=rows)


def evaluate(jobs, y, results, allowed):
    preds = np.full((5, len(y)), np.nan)
    choices = []
    for outer in range(25):
        j = outer * 4
        tr, te = jobs[j]

        def inner_score(name):
            oof = np.full(len(y), np.nan)
            for k in range(j + 1, j + 4):
                val = jobs[k][1]
                oof[val] = results[name][k, val]
            assert np.isnan(oof[te]).all()
            return roc_auc_score(y[tr], oof[tr])

        chosen = max(allowed, key=inner_score) if len(allowed) > 1 else allowed[0]
        choices.append(chosen)
        preds[outer // 5, te] = results[chosen][j, te]
    assert np.isfinite(preds).all()
    return {**report(y, preds), "choices": choices} if len(allowed) > 1 else report(y, preds)


def main():
    frame, labels, _ = load_symptom_data(DATA)
    groups = frame.groupby(SYMPTOM_FEATURES).ngroup().to_numpy()
    X, y = frame.to_numpy(), labels.to_numpy()
    jobs = plan(X, y, groups)
    print(DEVICE, len(jobs), "jobs per configuration", flush=True)
    train = np.zeros((len(jobs), len(y)), dtype=np.float32)
    for i, (tr, _) in enumerate(jobs):
        train[i, tr] = 1
    tensors = [torch.tensor(v, dtype=torch.float32, device=DEVICE) for v in (X, y, train)]
    out = dict(
        dataset_sha256=hashlib.sha256(DATA.read_bytes()).hexdigest(),
        rows=len(y),
        groups=len(np.unique(groups)),
        features=SYMPTOM_FEATURES,
        torch=torch.__version__,
        sklearn=sklearn.__version__,
        device=DEVICE,
        outer_seeds=list(range(5)),
        outer_folds=5,
        inner_folds=3,
        inner_seed=42,
        members=MEMBERS,
        threshold=0.5,
        metrics=["roc_auc", "precision", "recall", "specificity"],
        scope="Internal grouped CV only. Fixed candidates are exploratory. Nested results select by inner OOF ROC-AUC.",
        configs=CONFIGS,
        fixed={},
        nested={},
    )
    results = {}
    for cfg in CONFIGS:
        name = cfg[0]
        results[name] = fit_predict(cfg, *tensors)
        scores = evaluate(jobs, y, results, [name])
        out["fixed"][name] = scores
        print(name, np.round(scores["mean"], 5), flush=True)
    for key, names in [
        ("all", list(results)),
        ("monotonic", [n for n in results if n.startswith("Mono")]),
        ("monotonic_residual", [n for n in results if n.startswith("MonoRes-")]),
    ]:
        out["nested"][key] = evaluate(jobs, y, results, names)
        print(key, np.round(out["nested"][key]["mean"], 5), flush=True)
    out["best_by_auc"] = max(results, key=lambda n: out["fixed"][n]["mean"][0])
    payload = json.dumps(out, indent=2, allow_nan=False) + "\n"
    DEST.with_suffix(".tmp").write_text(payload, encoding="utf-8")
    DEST.with_suffix(".tmp").replace(DEST)


if __name__ == "__main__":
    main()
