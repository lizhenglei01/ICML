import csv, hashlib, io, json, math, statistics, sys
from collections import Counter, defaultdict
from pathlib import Path
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import PercentFormatter

ROOT = Path(__file__).resolve().parent.parent
OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent
for folder in ("tables", "figures"):
    (OUT / folder).mkdir(parents=True, exist_ok=True)

ledger=json.loads((Path(__file__).parent/'paper_ledger.json').read_text())
tables=ledger['tables']
figures={}
f1,f2,cohorts,layouts,f5=[v['metrics'] for v in ledger['figures'].values()]
funnel,top,coverage=f1.values()
rates,grid,lines=f2.values()
solvers=['B0','B1','B2','B3','B4']
luna={'configured_model':'gpt-6-luna'}
arms=['C','K','U','H','PSR']
front=f5['thresholds']
powerlines={k:{int(x):y for x,y in r.items()} for k,r in f5['power'].items()}
def tex(s):
    return "".join(("\\" + c if c in "_%&#$" else c) for c in s)


def render():
    for name, t in tables.items():
        cols = t["columns"]
        rows = [cols] + [list(map(str, r["values"].values())) for r in t["rows"]]
        md = ["| " + " | ".join(r) + " |" for r in rows]
        md.insert(1, "|" + "---|" * len(cols))
        stem = OUT / "tables" / name
        stem.with_suffix(".md").write_text(
            "### " + t["title"] + "\n\n" + "\n".join(md) + "\n\n" + t["note"] + "\n"
        )
        lines = [" & ".join(map(tex, r)) + r" \\" for r in rows]
        lines.insert(1, r"\midrule")
        stem.with_suffix(".tex").write_text(
            "\n".join(
                [
                    r"\begin{table*}[t]",
                    r"\centering\small",
                    r"\caption{" + tex(t["title"]) + "}",
                    r"\label{tab:" + name + "}",
                    r"\setlength{\tabcolsep}{4pt}",
                    (
                        r"\resizebox{\textwidth}{!}{"
                        if len(rows) < 30
                        else r"\resizebox{!}{.75\textheight}{"
                    ),
                    r"\begin{tabular}{@{}ll" + "r" * (len(cols) - 2) + "@{}}",
                    r"\toprule",
                    *lines,
                    r"\bottomrule",
                    r"\end{tabular}}\par",
                    r"\smallskip\begin{minipage}{.96\textwidth}\footnotesize "
                    + tex(t["note"])
                    + r"\end{minipage}",
                    r"\end{table*}",
                    "",
                ]
            )
        )

render()
plt.rcParams.update(
    {
        "svg.fonttype": "none",
        "svg.hashsalt": "q26",
        "font.size": 9,
        "font.family": "DejaVu Sans",
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.axisbelow": True,
        "axes.edgecolor": "#9caeb9",
        "text.color": "#152f46",
        "axes.titleweight": "bold",
        "axes.titlelocation": "left",
    }
)
blue, orange, teal = "#245594", "#ba4819", "#08796f"


def save(name, refs, data):
    figures[name] = dict(sources=refs.split(), metrics=data)
    plt.savefig(
        OUT / "figures" / (name + ".svg"),
        metadata={"Date": None, "Creator": "Q26"},
        bbox_inches="tight",
    )
    plt.close()


def percent(ax):
    ax.yaxis.set_major_formatter(PercentFormatter(1, decimals=0))
    ax.grid(axis="y", color="#dae4ec", linewidth=0.6)


fig, (a, b) = plt.subplots(1, 2, figsize=(9, 3), layout="constrained")
for i, (label, color) in enumerate([("Screened", blue), ("Built", orange)]):
    bars = a.barh(
        [j + (i - 0.5) * 0.35 for j in range(len(funnel))],
        [x[i] for x in funnel.values()],
        0.34,
        color=color,
        label=label,
    )
    a.bar_label(bars, padding=3)
a.set_yticks(range(len(funnel)), funnel)
a.invert_yaxis()
a.margins(x=0.22)
a.legend(frameon=False, loc="upper right")
a.set_title("A   Asset yield / v328 prep")
labels = [
    k.split(" / ")[-1]
    .replace("shared rebuild: rebuild ValueError", "Rebuild error")
    .capitalize()
    for k, v in top
]
bars = b.barh(labels, [v for k, v in top], color=teal, height=0.58)
b.bar_label(bars, padding=3)
b.margins(x=0.2)
b.invert_yaxis()
b.set_title(f"B   GitHub failures / {coverage} audited")
save(
    "fig1_asset_funnel_failures",
    "g4 features analysis batch6 19 19b 19c full 02 02b 07i 02bi",
    dict(funnel=funnel, top=top, coverage=coverage),
)
fig, (a, b) = plt.subplots(1, 2, figsize=(9, 3.25), layout="constrained")
for i, (metric_name, color, marker) in enumerate(
    [("FAR", blue, "o"), ("FRR", orange, "x")]
):
    a.scatter(
        [v[i] for v in rates.values()],
        [j + (i - 0.5) * 0.24 for j in range(len(rates))],
        color=color,
        label=metric_name,
        marker=marker,
    )
a.set_yticks(range(len(rates)), rates)
a.invert_yaxis()
a.xaxis.set_major_formatter(PercentFormatter(1))
a.legend(frameon=False)
a.grid(axis="x", alpha=0.25)
a.set_title("A   Q11 / applicable controls")
for (grader, y), style, color, size in zip(
    lines.items(), ["o-", "x--"], [blue, orange], [9, 6]
):
    b.semilogx(grid, y, style, label=grader, color=color, mfc="white", markersize=size)
b.set_xticks(grid)
b.tick_params(axis="x", labelsize=8, labelrotation=35)
b.set_title("B   Q17 / false acceptance")
percent(b)
b.set_xlabel("Tolerance")
b.legend(loc="upper left", frameon=False)
save(
    "fig2_grader_tolerance_curve",
    "11 11u 23 curve",
    dict(Q11=rates, tau=grid, Q17=lines),
)
fig, a = plt.subplots(figsize=(7.5, 3.15), layout="constrained")
for i, ((label, ys), color, marker) in enumerate(
    zip(cohorts.items(), [blue, orange, teal], ["o", "s", "^"])
):
    xs = [j + (i - 1) * 0.2 for j in range(len(ys))]
    a.vlines(xs, 0, ys, color=color, lw=2)
    a.scatter(xs, ys, color=color, marker=marker, label=label, s=43)
a.set_xticks(range(len(solvers) + 1), solvers + ["OpenAI\n" + luna["configured_model"]])
a.set_ylim(-0.065, 1.08)
percent(a)
a.legend(loc="upper left", frameon=False)
a.set_title("Paired success by cohort / real layout B")
save("fig3_tier1_vs_tier2_psr", "g1 15c", cohorts)
fig, a = plt.subplots(figsize=(7, 3.3), layout="constrained")
points = {}
for i, (layout, label, color) in enumerate(
    [("B", "B / real", blue), ("Astar", "A* / regular", orange)]
):
    points[layout] = {}
    for j, arm in enumerate(arms):
        x = layouts[layout][arm]

        p = x["rate"]
        lo, hi = x["wilson95"]
        points[layout][arm] = dict(k=x["k"], n=x["n"], rate=p, wilson95=[lo, hi])
        a.errorbar(
            j + (i - 0.5) * 0.3,
            p,
            yerr=[[p - lo], [hi - p]],
            fmt=["o", "s"][i],
            color=color,
            capsize=4,
            label=label if not j else None,
        )
a.set_xticks(range(len(arms)), arms)
a.set_ylim(0, 1.08)
percent(a)
a.legend(loc="lower left", frameon=False)
a.set_title("Q08 / OpenAI by layout with 95% Wilson intervals")
save("fig4_layout_and_localization", "g1 g3", points)
fig, (a, b) = plt.subplots(1, 2, figsize=(9, 3.4), layout="constrained")
for solver, color in zip(("B2", "B3"), (blue, orange)):
    pts = [x for x in front if x["source"] == "Tier1_all" and x["solver"] == solver]
    a.plot(
        [x["H"] / 100 for x in pts],
        [x["U"] / 100 for x in pts],
        "o-",
        label=solver,
        color=color,
    )
    for x in pts:
        a.annotate(
            str(x["tau"]),
            (x["H"] / 100, x["U"] / 100),
            xytext=(3, 5),
            textcoords="offset points",
            color=color,
        )
a.set(xlim=(0, 1.08), ylim=(-0.05, 0.85), xlabel="Protection (H)", ylabel="Repair (U)")
a.xaxis.set_major_formatter(PercentFormatter(1))
a.set_title("A   Tier 1 / threshold levels")
for (k, ys), color in zip(powerlines.items(), (blue, teal)):
    b.plot(list(ys), list(ys.values()), label=k, color=color)
b.axhline(0.8, color="#8899aa", ls="--", lw=0.8)
b.set(xlabel="Independent families", ylim=(0, 1))
b.set_title("B   Exact power / layout PSR")
for ax in (a, b):
    percent(ax)
    ax.legend(frameon=False, loc="upper right" if ax == a else "lower right")
save(
    "fig5_thresholds_power",
    "29 29c 31 31c",
    dict(thresholds=[x for x in front if x["source"] == "Tier1_all"], power=powerlines),
)
