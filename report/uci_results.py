"""Build the UCI figure and LaTeX table from the same per-repeat predictions summary."""

import hashlib
import json

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.ticker import FuncFormatter

LABELS = {
    "Residual": "Residual MLP",
    "MonoRes": "Residual MLP đơn điệu",
    "MLP": "MLP",
    "Mono": "MLP đơn điệu",
    "current_HGB": "HistGradientBoosting",
    "random_forest": "Random Forest",
}


def read_results(root):
    def read(name):
        return json.loads((root / "artifacts" / name).read_text(encoding="utf-8"))

    search = read("uci_dl_comparison.json")
    comparison = read("uci_dl_resplits.json")
    csv = root / "data/train/symptoms/diabetes_data_upload.csv"
    digest = hashlib.sha256(csv.read_bytes()).hexdigest()
    if not search["dataset_sha256"] == comparison["dataset_sha256"] == digest:
        raise ValueError("UCI data do not match the experiment.")
    families = comparison["family_candidates"]
    labels = {families.get(k, k): v for k, v in LABELS.items()}
    scores = comparison["scores"]
    if set(labels) != set(scores) or comparison["metrics"] != [
        "roc_auc",
        "precision",
        "recall",
        "specificity",
    ]:
        raise ValueError("Missing comparison or unexpected metric order.")
    if set(search["outer_seeds"]) & set(comparison["split_seeds"]):
        raise ValueError("Overlapping split seeds.")
    rows = []
    for key, row in scores.items():
        repeats = np.asarray(row["by_repeat"])
        if repeats.shape != (10, 4) or not ((repeats >= 0) & (repeats <= 1)).all():
            raise ValueError("Expected ten complete UCI repeats.")
        np.testing.assert_allclose(repeats.mean(0), row["mean"])
        np.testing.assert_allclose(repeats.std(0), row["sd"])
        group = key.split("-")[0]
        if group in families:
            pool = [n for n in search["fixed"] if n.split("-")[0] == group]
            winner = max(pool, key=lambda n: search["fixed"][n]["mean"][0])
            if key != winner:
                raise ValueError("UCI family winner mismatch.")
        rows.append([labels[key], *row["mean"], row["sd"][0], key])
    frame = pd.DataFrame(
        rows, columns=["Mô hình", "AUC", "Precision", "Recall", "Specificity", "SD", "key"]
    )
    return frame.sort_values("AUC", ascending=False).reset_index(drop=True), search, comparison


def plot_comparison(table, comparison):
    fig, axes = plt.subplots(1, 2, figsize=(8.4, 3.15), sharey=True)
    for ax, metric, title, limits in zip(
        axes, [0, 2], ["ROC-AUC", "Recall ở ngưỡng 0,5"], [(0.9, 0.978), (0.82, 0.986)]
    ):
        ax.grid(False)
        ax.grid(axis="x", alpha=0.22)
        for i, k in enumerate(table.key):
            r = comparison["scores"][k]
            avg = r["mean"][metric]
            color = "#453593" if k in comparison["family_candidates"].values() else "#147668"
            ax.errorbar(avg, i, xerr=r["sd"][metric], fmt="o", color=color, capsize=3, lw=1.6, ms=5)
        ax.set_xlim(*limits)
        ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:.2f}".replace(".", ",")))
        ax.set_title(title, fontsize=11, fontweight="bold")
        ax.spines[["left", "bottom"]].set_visible(False)
        ax.tick_params(axis="both", length=0, labelsize=9)
        ax.set_ylim(len(table) - 0.5, -0.5)
    axes[0].set_yticks(range(len(table)), table["Mô hình"])
    fig.tight_layout()
    return fig


def latex_table(table):
    lines = [
        r"\begin{tabular}{@{}lcccc@{}}",
        r"\toprule",
        r"\textbf{Mô hình} & \textbf{ROC-AUC} & \textbf{Precision} & \textbf{Recall} & \textbf{Specificity} \\",
        r"\midrule",
    ]
    metrics = ["AUC", "Precision", "Recall", "Specificity"]
    for _, row in table.iterrows():
        cells = [row["Mô hình"]]
        for k in metrics:
            s = (f"{row[k]:.4f}" if k == "AUC" else f"{100 * row[k]:.2f}" + r"\%").replace(".", ",")
            if row[k] == table[k].max():
                s = r"\textbf{" + s + "}"
            cells.append(s)
        lines.append(" & ".join(cells) + r" \\")
    return "\n".join([*lines, r"\bottomrule", r"\end{tabular}", ""])
