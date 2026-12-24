from report.uci_results import read_results, plot_comparison, latex_table
uci, search, comparison = read_results(ROOT)
for name in comparison["family_candidates"].values():
    print(name, "AUC vòng chọn", vn(search["fixed"][name]["mean"][0]))
print("AUC của quy trình chọn DL (CV lồng nhau)", vn(search["nested"]["all"]["mean"][0]))
print(uci.drop(columns="key").round(5).to_string(index=False))
fig = plot_comparison(uci, comparison)
fig.savefig(OUT / "fig_uci_compare.png", dpi=210)
(TAB / "tab_uci_models.tex").write_text(latex_table(uci), encoding="utf-8")
plt.show()
