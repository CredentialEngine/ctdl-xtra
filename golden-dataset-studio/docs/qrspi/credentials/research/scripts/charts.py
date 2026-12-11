"""Step C: the four charts for layout-variation.md (PNG + SVG in research/charts/).

Run from golden-dataset-studio/ after credentials_draft.py and layout_variation.py:

    uv run --with numpy --with matplotlib python docs/qrspi/credentials/research/scripts/charts.py

Colors follow the dataviz reference palette: one blue sequential ramp for magnitudes (counts, similarity,
agreement), categorical slots 1-3 (blue, orange, aqua; validated light-mode, adjacent CVD dE 12.6) for the three
comparison types, gray for the reference series. Values are printed on the marks, so color never carries a
number alone. Static light-mode images (they are embedded in Markdown).
"""

from __future__ import annotations

import csv
from collections import Counter, defaultdict
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.colors import LinearSegmentedColormap  # noqa: E402

HERE = Path(__file__).resolve().parent
R = HERE.parent
L = R / "layout"
OUT = R / "charts"
CATS = ["avc", "ccsf", "marshall", "ualr", "wvu", "uark"]
CAT_LABEL = {"avc": "AVC", "ccsf": "CCSF", "marshall": "Marshall", "ualr": "UALR", "wvu": "WVU", "uark": "UARK"}
INK, INK2, GRID = "#191919", "#666666", "#e7e7e7"
S1, S2, S3, GRAY = "#257de0", "#f47230", "#00b894", "#9c9c9c"
BLUES = LinearSegmentedColormap.from_list(
    "blues", ["#f4f8fe", "#cce3fd", "#9dc8f7", "#6aabf1", "#338ced", "#2370cd", "#1757ac", "#0e3d7e"])

plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9, "text.color": INK, "axes.labelcolor": INK2,
                     "xtick.color": INK2, "ytick.color": INK2, "axes.edgecolor": GRID, "figure.facecolor": "white",
                     "axes.facecolor": "white", "svg.fonttype": "none"})

SHORT = {
    "AssociateOfArtsDegree": "Associate of Arts", "AssociateOfScienceDegree": "Associate of Science",
    "AssociateOfAppliedScienceDegree": "Assoc. of Applied Science", "AssociateDegree": "Associate (other)",
    "BachelorOfArtsDegree": "Bachelor of Arts", "BachelorOfScienceDegree": "Bachelor of Science",
    "BachelorDegree": "Bachelor (other)", "MasterOfArtsDegree": "Master of Arts",
    "MasterOfScienceDegree": "Master of Science", "MasterDegree": "Master (other)",
    "ResearchDoctorate": "Research Doctorate", "ProfessionalDoctorate": "Professional Doctorate",
    "DoctoralDegree": "Doctoral (other)", "SpecialistDegree": "Specialist Degree", "Degree": "Degree (level unnamed)",
    "Certificate": "Certificate", "CertificateOfCompletion": "Certificate of Completion",
    "ProficiencyCertificate": "Proficiency Certificate", "PostBaccalaureateCertificate": "Post-Bacc. Certificate",
    "PostMasterCertificate": "Post-Master Certificate", "ApprenticeshipCertificate": "Apprenticeship Certificate",
    "Certification": "Certification", "License": "License", "Badge": "Badge", "Diploma": "Diploma",
    "SecondarySchoolDiploma": "Secondary School Diploma", "GeneralEducationDevelopment": "GED",
}


def short(st: str) -> str:
    if st.startswith("ceterms:"):
        st = st[8:]
    if st.startswith("not_credential:"):
        return "not a credential: " + st.split(":")[1]
    return SHORT.get(st, st)


def save(fig, name: str) -> None:
    OUT.mkdir(exist_ok=True)
    fig.savefig(OUT / f"{name}.png", dpi=200, bbox_inches="tight")
    fig.savefig(OUT / f"{name}.svg", bbox_inches="tight")
    plt.close(fig)


def clean(ax) -> None:
    for s in ax.spines.values():
        s.set_visible(False)
    ax.tick_params(length=0)


# 1. subtype x catalog counts ------------------------------------------------------------------------------------------
def chart_counts() -> None:
    rows = list(csv.DictReader(open(R / "credentials-draft.csv", newline="")))
    c = Counter((r["subtype"], r["catalog"]) for r in rows)
    total = Counter(r["subtype"] for r in rows)
    subs = sorted(total, key=lambda s: (s.startswith("not_credential") or s == "unclear", -total[s]))
    m = np.array([[c[(s, k)] for k in CATS] for s in subs], dtype=float)
    fig, ax = plt.subplots(figsize=(6.6, 0.26 * len(subs) + 1.4))
    ax.imshow(np.log1p(m), cmap=BLUES, aspect="auto", vmin=0, vmax=np.log1p(m.max()))
    for i in range(len(subs)):
        for j in range(len(CATS)):
            v = int(m[i, j])
            if v:
                ax.text(j, i, str(v), ha="center", va="center", fontsize=7.5,
                        color="white" if np.log1p(v) > 0.55 * np.log1p(m.max()) else INK)
    ax.set_xticks(range(len(CATS)), [CAT_LABEL[k] for k in CATS])
    ax.xaxis.tick_top()
    ax.set_yticks(range(len(subs)), [f"{short(s)}  ({total[s]})" for s in subs])
    sep = next(i for i, s in enumerate(subs) if s.startswith("not_credential") or s == "unclear")
    ax.axhline(sep - 0.5, color=INK2, lw=0.8)
    ax.set_xticks(np.arange(-0.5, len(CATS)), minor=True)
    ax.set_yticks(np.arange(-0.5, len(subs)), minor=True)
    ax.grid(which="minor", color="white", lw=1.5)
    clean(ax)
    ax.set_title("Draft credential subtypes per catalog (from the printed name only)\n"
                 "Rows below the line are counted but are not credentials", loc="left", fontsize=10, pad=24)
    save(fig, "1-subtype-by-catalog")


# 2. group similarity matrix -------------------------------------------------------------------------------------------
def chart_matrix() -> None:
    gm = list(csv.DictReader(open(L / "group_matrix.csv", newline="")))
    keys = list(dict.fromkeys((r["catalog_a"], r["subtype_a"], int(r["n_a"])) for r in gm))
    keys = [k for k in keys if k[2] >= 5]
    idx = {(k[0], k[1]): i for i, k in enumerate(keys)}
    m = np.full((len(keys), len(keys)), np.nan)
    for r in gm:
        a, b = (r["catalog_a"], r["subtype_a"]), (r["catalog_b"], r["subtype_b"])
        if a in idx and b in idx:
            m[idx[a], idx[b]] = float(r["mean_structure_jaccard"])
    labels = [f"{CAT_LABEL[c]}  {short(s) if s not in ('minor/emphasis', 'course (reference)') else '[' + s + ']'}"
              f"  n={n}" for c, s, n in keys]
    size = 0.19 * len(keys) + 2
    fig, ax = plt.subplots(figsize=(size + 1.8, size))
    im = ax.imshow(m, cmap=BLUES, vmin=0, vmax=1)
    ax.set_yticks(range(len(keys)), labels, fontsize=6.5)
    ax.set_xticks(range(len(keys)), labels, fontsize=6.5, rotation=90)
    bounds = [i for i in range(1, len(keys)) if keys[i][0] != keys[i - 1][0]]
    for b in bounds:
        ax.axhline(b - 0.5, color=INK, lw=0.9)
        ax.axvline(b - 0.5, color=INK, lw=0.9)
    clean(ax)
    cb = fig.colorbar(im, ax=ax, fraction=0.03, pad=0.02)
    cb.set_label("Mean page-structure similarity (Jaccard, 0 = nothing shared, 1 = identical)", color=INK2)
    cb.outline.set_visible(False)
    ax.set_title("Page structure similarity between groups of credential pages\n"
                 "Each block on the diagonal is one catalog; dark blocks = similar layouts. "
                 "Groups with 5+ pages; [brackets] = reference groups, not credentials",
                 loc="left", fontsize=10)
    save(fig, "2-similarity-matrix")


# 3. where does variation come from -------------------------------------------------------------------------------------
def chart_decomposition() -> None:
    rows = list(csv.DictReader(open(L / "by_catalog.csv", newline="")))
    summ = list(csv.DictReader(open(L / "pair_summary.csv", newline="")))
    allrow = {r["comparison"]: float(r["mean"]) for r in summ
              if r["scope"] == "all credential pages" and r["subtype_level"] == "subtype" and r["feature"] == "structure"}
    data = []
    for c in CATS:
        r = next(x for x in rows if x["catalog"] == c and x["feature"] == "structure")
        data.append((f"{CAT_LABEL[c]} ({r['credential_pages']} pages, {r['subtypes']} subtypes)",
                     float(r["same_subtype_mean"]), float(r["different_subtype_mean"]),
                     float(r["other_catalogs_mean"]), float(r["vs_course_mean"]) if r["vs_course_mean"] else None))
    data.append(("All six catalogs", allrow["same catalog, same subtype"], allrow["same catalog, different subtype"],
                 allrow["different catalog"], allrow["same catalog, credential vs course page"]))
    fig, ax = plt.subplots(figsize=(8.2, 4.6))
    ys = np.arange(len(data))[::-1]
    series = [(1, S1, "Same catalog, same subtype"), (2, S2, "Same catalog, different subtype"),
              (3, S3, "Different catalog"), (4, GRAY, "Same catalog, a Course page (reference)")]
    for y, d in zip(ys, data):
        vals = [d[i] for i, *_ in series if d[i] is not None]
        ax.plot([min(vals), max(vals)], [y, y], color=GRID, lw=2, zorder=1)
    for k, (i, col, lab) in enumerate(series):
        for y, d in zip(ys, data):
            if d[i] is None:
                continue
            ax.scatter(d[i], y, s=70 if i != 4 else 45, color=col, edgecolor="white", linewidth=1.5, zorder=3,
                       marker="o" if i != 4 else "D", label=lab if y == ys[0] else None)
            if i in (1, 2):
                ax.text(d[i], y + 0.28, f"{d[i]:.2f}", ha="center", va="bottom", fontsize=7.5, color=INK)
    ax.set_yticks(ys, [d[0] for d in data])
    ax.set_xlim(-0.02, 1.0)
    ax.set_xlabel("Mean page-structure similarity between two pages (Jaccard; 1 = identical structure)")
    ax.grid(axis="x", color=GRID, lw=0.6)
    ax.axhline(ys[-1] + 0.5, color=INK2, lw=0.6)
    clean(ax)
    ax.legend(loc="upper center", bbox_to_anchor=(0.45, -0.13), ncol=2, frameon=False, fontsize=8)
    ax.set_title("Where layout differences come from\n"
                 "Credential pages of another subtype in the same catalog (orange) sit far closer to blue\n"
                 "than pages from another catalog (aqua) do", loc="left", fontsize=10)
    save(fig, "3-variation-sources")


# 4. property location agreement ---------------------------------------------------------------------------------------
def chart_agreement() -> None:
    ag = [r for r in csv.DictReader(open(L / "agreement.csv", newline="")) if r["level"] == "loose"]
    props = ["Name", "Credential Type", "Description", "External Identifier", "Life Cycle Status", "Language",
             "Subject Webpage", "In Catalog"]
    prop_lab = ["Name", "Type", "Descr.", "Ident.", "Status", "Lang.", "Web-\npage", "In\nCatalog"]
    fig, axes = plt.subplots(2, 3, figsize=(15, 10.5))
    fig.subplots_adjust(wspace=0.95, hspace=0.32)
    cmap = BLUES
    for ax, c in zip(axes.ravel(), CATS):
        rc = [r for r in ag if r["catalog"] == c]
        subs = list(dict.fromkeys(r["subtype"] for r in rc if r["subtype"] == "(all)" or int(r["pages"]) >= 5))
        n_of = {r["subtype"]: int(r["pages"]) for r in rc}
        for yi, st in enumerate(subs):
            for xi, p in enumerate(props):
                r = next(x for x in rc if x["subtype"] == st and x["property"] == p)
                v = float(r["share_modal_or_absent"])
                ax.scatter(xi, yi, s=150, color=cmap(0.15 + 0.85 * v), edgecolor="white", linewidth=1.2, zorder=3)
                if v < 0.9:
                    ax.text(xi, yi, f"{round(v * 100)}", ha="center", va="center", fontsize=6.5,
                            color="white" if v > 0.45 else INK, zorder=4)
        ax.set_yticks(range(len(subs)), [("All credential pages" if s == "(all)" else short(s)) + f"  ({n_of[s]})"
                                         for s in subs], fontsize=7.5)
        ax.set_xticks(range(len(props)), prop_lab, fontsize=7)
        ax.xaxis.tick_top()
        ax.set_ylim(len(subs) - 0.5, -0.7)
        ax.set_xlim(-0.6, len(props) - 0.4)
        ax.axhline(0.5, color=GRID, lw=0.8)
        clean(ax)
        ax.set_title(CAT_LABEL[c], loc="left", fontsize=10, fontweight="bold", pad=26)
    sm = plt.cm.ScalarMappable(cmap=LinearSegmentedColormap.from_list("b2", [cmap(0.15), cmap(1.0)]),
                               norm=plt.Normalize(0, 1))
    cb = fig.colorbar(sm, ax=axes, orientation="horizontal", fraction=0.025, pad=0.04, aspect=50)
    cb.set_label("Share of pages where the property sits in the same place as on most of the catalog's "
                 "credential pages, or is not printed at all (dots under 90% show the percent)\n"
                 "Type = Credential Type, Descr. = Description, Ident. = External Identifier, "
                 "Status = Life Cycle Status, Lang. = Language", color=INK2)
    cb.outline.set_visible(False)
    fig.suptitle("Is each property printed in the same place for every subtype?  (subtypes with 5+ pages)",
                 x=0.06, ha="left", fontsize=11, y=0.995)
    save(fig, "4-property-location-agreement")


if __name__ == "__main__":
    chart_counts()
    chart_matrix()
    chart_decomposition()
    chart_agreement()
