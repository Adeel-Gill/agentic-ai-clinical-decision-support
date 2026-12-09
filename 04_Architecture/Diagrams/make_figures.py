"""Generate the Chapter 3 design figures from Diagram_Specs.md (sections 2-8).

Style matches Figure 3.1 (serif type, navy outlines on light fills, rounded
boxes). Each figure is written as SVG plus a 300-dpi PNG next to this script;
the methodology figure also replaces ``07_Thesis/Images/research_process.png``.
Files are named by content, not number: figure numbering follows placement in
the chapter, which is the author's decision.

Run:  python 04_Architecture/Diagrams/make_figures.py
"""

from __future__ import annotations

import shutil
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import Ellipse, FancyBboxPatch, Polygon, Rectangle  # noqa: E402

HERE = Path(__file__).resolve().parent
IMAGES = HERE.parents[1] / "07_Thesis" / "Images"
NAVY, LIGHT, PANEL, GREY, INK = "#2b4c7e", "#edf2f7", "#dbe3ee", "#5a6b80", "#1a1a1a"
plt.rcParams.update({"font.family": "serif",
                     "font.serif": ["Times New Roman", "DejaVu Serif"],
                     "svg.fonttype": "none"})


def canvas(w: float, h: float, title: str):
    fig = plt.figure(figsize=(w, h))
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, w)
    ax.set_ylim(0, h)
    ax.axis("off")
    ax.text(w / 2, h - 0.35, title, ha="center", va="center", fontsize=14,
            weight="bold", color=NAVY)
    return fig, ax


def box(ax, x, y, w, h, text, *, fill="white", edge=NAVY, size=10, bold=False,
        dashed=False, color=INK, lw=1.2, italic=False):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=0.08",
                                fc=fill, ec=edge, lw=lw, ls="--" if dashed else "-"))
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=size,
            weight="bold" if bold else "normal", style="italic" if italic else "normal",
            color=color, linespacing=1.3)
    return (x, y, w, h)


def panel(ax, x, y, w, h, label, note=""):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=0.1",
                                fc=LIGHT, ec=NAVY, lw=1.6))
    ax.text(x + 0.15, y + h - 0.22, label, ha="left", va="center", fontsize=11,
            weight="bold", color=NAVY)
    if note:
        ax.text(x + w - 0.15, y + h - 0.22, note, ha="right", va="center", fontsize=9,
                style="italic", color=GREY)


def cylinder(ax, x, y, w, h, text, size=9.5):
    e = 0.16
    ax.add_patch(Ellipse((x + w / 2, y + e / 2), w, e, fc="white", ec=NAVY, lw=1.2))
    ax.add_patch(Rectangle((x, y + e / 2), w, h - e, fc="white", ec="none"))
    for sx in (x, x + w):
        ax.plot([sx, sx], [y + e / 2, y + h - e / 2], color=NAVY, lw=1.2)
    ax.add_patch(Ellipse((x + w / 2, y + h - e / 2), w, e, fc=LIGHT, ec=NAVY, lw=1.2))
    ax.text(x + w / 2, y + h / 2 - 0.04, text, ha="center", va="center", fontsize=size,
            color=INK, linespacing=1.3)
    return (x, y, w, h)


def diamond(ax, cx, cy, w, h, text, size=9.5):
    ax.add_patch(Polygon([(cx, cy + h / 2), (cx + w / 2, cy), (cx, cy - h / 2),
                          (cx - w / 2, cy)], closed=True, fc=PANEL, ec=NAVY, lw=1.2))
    ax.text(cx, cy, text, ha="center", va="center", fontsize=size, color=INK,
            linespacing=1.2)


def arrow(ax, p, q, label="", *, dashed=False, color=NAVY, size=8.5, lpos=0.5,
          loff=(0, 0.13), conn="arc3"):
    ax.annotate("", xy=q, xytext=p, arrowprops=dict(
        arrowstyle="-|>", color=color, lw=1.2, ls="--" if dashed else "-",
        mutation_scale=12, shrinkA=0, shrinkB=0, connectionstyle=conn))
    if label:
        mx = p[0] + (q[0] - p[0]) * lpos + loff[0]
        my = p[1] + (q[1] - p[1]) * lpos + loff[1]
        ax.text(mx, my, label, ha="center", va="center", fontsize=size, color=INK,
                style="italic", bbox=dict(fc="white", ec="none", pad=0.6))


def poly(ax, pts, *, dashed=False, color=NAVY, label="", lxy=None):
    """Orthogonal connector through ``pts`` with an arrowhead on the last leg."""
    xs, ys = zip(*pts[:-1])
    ax.plot(xs, ys, color=color, lw=1.2, ls="--" if dashed else "-")
    arrow(ax, pts[-2], pts[-1], dashed=dashed, color=color)
    if label and lxy:
        ax.text(*lxy, label, ha="center", va="center", fontsize=8.5, style="italic",
                color=INK, bbox=dict(fc="white", ec="none", pad=0.6))


# box edge helpers: (x, y, w, h) -> point
def top(b): return (b[0] + b[2] / 2, b[1] + b[3])
def bot(b): return (b[0] + b[2] / 2, b[1])
def lft(b): return (b[0], b[1] + b[3] / 2)
def rgt(b): return (b[0] + b[2], b[1] + b[3] / 2)


def save(fig, stem: str) -> Path:
    fig.savefig(HERE / f"{stem}.svg")
    png = HERE / f"{stem}.png"
    fig.savefig(png, dpi=300)
    plt.close(fig)
    return png


# --------------------------------------------------------------------------
def fig_sequence() -> Path:
    names = ["Monitoring", "Coordinator", "Planner", "Data /\nRetrieval", "Diagnosis",
             "Risk", "Treatment", "Explanation", "Verification", "Clinician\n(HITL)"]
    W, H = 12.5, 9.4
    fig, ax = canvas(W, H, "Agent Collaboration Sequence for One Patient Case")
    xs = [0.75 + i * 1.22 for i in range(len(names))]
    y_head, y_end = H - 1.35, 0.35
    for i, (x, n) in enumerate(zip(xs, names)):
        hl = i in (1, 9)
        box(ax, x - 0.55, y_head - 0.28, 1.1, 0.56, n, size=9.5, bold=hl,
            fill=NAVY if i == 1 else (PANEL if i == 9 else "white"),
            color="white" if i == 1 else INK)
        ax.plot([x, x], [y_head - 0.28, y_end], color=GREY, lw=0.8, ls=(0, (3, 3)))
    M, C, P, D, DX, R, T, E, V, HT = range(10)
    msgs = [(M, C, "high-severity alert (fever, tachycardia, lactate)", False),
            (C, P, "decompose task", False),
            (P, C, "plan (Dx, Risk, Tx)", True),
            (C, D, "dual-grounded retrieval", False),
            (D, C, "patient slices + guideline passages", True),
            (C, DX, "diagnose", False),
            (C, R, "predict risk", False),
            (DX, C, "sepsis (source unconfirmed)", True),
            (R, C, "high deterioration risk", True),
            (C, T, "recommend (uses Dx + Risk)", False),
            (T, C, "sepsis bundle, renal-adjusted", True),
            (C, E, "assemble faithful explanation", False),
            (E, C, "cited narrative", True),
            (C, V, "verify", False),
            (V, C, "disposition: review (source unconfirmed)", True),
            (C, HT, "escalate for confirmation", False),
            (HT, C, "approve / modify / reject", True)]
    step = (y_head - 0.75 - y_end - 0.15) / len(msgs)
    for k, (a, b, label, ret) in enumerate(msgs):
        y = y_head - 0.75 - k * step
        arrow(ax, (xs[a], y), (xs[b], y), dashed=ret, color=GREY if ret else NAVY)
        lx = (xs[a] + xs[b]) / 2 if abs(b - a) > 1 else max(xs[a], xs[b]) + 0.1
        ax.text(lx, y + 0.11, label, ha="center" if abs(b - a) > 1 else "left",
                va="center", fontsize=8.5, color=INK,
                bbox=dict(fc="white", ec="none", pad=0.4))
        if k == 5:
            par_top = y + 0.27
        if k == 6:
            ax.add_patch(Rectangle((xs[C] - 0.5, y - 0.12), xs[R] - xs[C] + 0.85,
                                   par_top - y + 0.12, fc="none", ec=NAVY, lw=0.9, ls="--"))
            ax.text(xs[C] - 0.45, par_top - 0.12, "par", fontsize=8.5, weight="bold",
                    color=NAVY, va="center")
    ax.text(W - 0.3, 0.15, "solid: request    dashed: reply", ha="right", fontsize=8.5,
            style="italic", color=GREY)
    return save(fig, "fig_agent_sequence")


def fig_rag() -> Path:
    W, H = 13, 5.6
    fig, ax = canvas(W, H, "Dual-Grounded Retrieval-Augmented Generation Pipeline")
    ax.text(0.3, 4.55, "Indexing (offline)", fontsize=10, style="italic", color=GREY)
    ax.text(0.3, 2.15, "Query time", fontsize=10, style="italic", color=GREY)
    panel(ax, 0.3, 2.65, 2.7, 1.75, "Sources")
    p = box(ax, 0.45, 3.45, 2.4, 0.5, "Patient EHR timeline\n(MIMIC-IV)", size=9)
    e = box(ax, 0.45, 2.8, 2.4, 0.5, "Guidelines + literature", size=9)
    ing = box(ax, 3.5, 3.15, 1.5, 0.6, "Ingest")
    ch = box(ax, 5.5, 3.15, 1.9, 0.6, "Chunk\n(section-aware)", size=9.5)
    em = box(ax, 7.9, 3.15, 2.0, 0.6, "Embed\n(biomedical bi-encoder)", size=9.5)
    vdb = cylinder(ax, 10.4, 3.0, 2.2, 0.9, "Vector store\n(pgvector / Qdrant)")
    arrow(ax, rgt(p), (ing[0], ing[1] + 0.4))
    arrow(ax, rgt(e), (ing[0], ing[1] + 0.2))
    for a, b in ((ing, ch), (ch, em), (em, vdb)):
        arrow(ax, rgt(a), lft(b))
    q = box(ax, 0.3, 0.95, 2.0, 0.75, "Agent query +\npatient context", size=9.5)
    ret = box(ax, 2.8, 0.95, 1.9, 0.75, "Retrieve\n(ANN, both sources)", size=9.5)
    mrg = box(ax, 5.2, 0.95, 2.0, 0.75, "Merge patient +\nexternal (per-source\nquota)", size=9)
    rr = box(ax, 7.7, 0.95, 1.7, 0.75, "Rerank\n(cross-encoder)", size=9.5)
    diamond(ax, 10.55, 1.325, 1.6, 1.15, "Evidence\nsupports\nclaim?", size=9)
    gen = box(ax, 11.7, 0.95, 1.1, 0.75, "Generate\ngrounded\noutput", size=9, bold=True)
    for a, b in ((q, ret), (ret, mrg), (mrg, rr)):
        arrow(ax, rgt(a), lft(b))
    arrow(ax, rgt(rr), (9.75, 1.325))
    arrow(ax, (11.35, 1.325), lft(gen), "yes", loff=(0, 0.15))
    poly(ax, [bot(vdb), (bot(vdb)[0], 2.35), (top(ret)[0], 2.35), top(ret)],
         label="nearest neighbours", lxy=(7.6, 2.35))
    poly(ax, [(10.55, 0.75), (10.55, 0.45), (3.75, 0.45), bot(ret)], dashed=True,
         label="no: re-query or abstain", lxy=(7.2, 0.45))
    return save(fig, "fig_rag_pipeline")


def fig_memory() -> Path:
    W, H = 12, 6.8
    fig, ax = canvas(W, H, "Memory Architecture: Four Stores under a Memory-Manager")
    inp = box(ax, 3.2, 5.45, 5.6, 0.55,
              "Timeline events + agent outputs + clinician feedback", size=9.5)
    mm = box(ax, 3.7, 3.75, 4.6, 0.9, "Memory-Manager\nread · write · reflect   (fixed token budget)",
             fill=NAVY, color="white", bold=True, size=10)
    ctx = box(ax, 9.3, 3.85, 2.4, 0.7, "Context bundle\nto agent", size=9.5, bold=True)
    arrow(ax, bot(inp), top(mm))
    arrow(ax, rgt(mm), lft(ctx), "read: assemble\nbounded context", loff=(0, 0.32))
    stores = [("Short-term\nworking", "hold session working set;\nreflect: summarize + evict"),
              ("Episodic\nclinical context", "write: append\nwith provenance"),
              ("Long-term\npatient", "write: promote\ndurable facts"),
              ("Semantic\nvector", "embed notes +\nliterature")]
    for i, (name, label) in enumerate(stores):
        x = 0.5 + i * 2.85
        s = cylinder(ax, x, 0.35, 2.3, 1.05, name, size=10)
        sx = x + 1.15
        mx = mm[0] + 0.6 + i * (mm[2] - 1.2) / 3
        arrow(ax, (mx - 0.12, mm[1]), (sx - 0.12, s[1] + s[3]))
        arrow(ax, (sx + 0.12, s[1] + s[3]), (mx + 0.12, mm[1]), dashed=True, color=GREY)
        ax.text((mx + sx) / 2 - 0.05, 2.25, label, ha="center", va="center", fontsize=8.5,
                style="italic", color=INK, bbox=dict(fc="white", ec="none", pad=0.6))
    ax.text(W - 0.3, 0.12, "solid: write / reflect    dashed: read", ha="right",
            fontsize=8.5, style="italic", color=GREY)
    return save(fig, "fig_memory_architecture")


def fig_patient_journey() -> Path:
    W, H = 12.5, 6.4
    fig, ax = canvas(W, H, "Patient Journey Assembled from MIMIC-IV Tables")
    pat = box(ax, 0.3, 4.35, 2.1, 0.75, "hosp/patients\ndemographics", size=9.5)
    adm = box(ax, 0.3, 2.85, 2.1, 0.75, "hosp/admissions\n(hadm_id)", size=9.5)
    icu = box(ax, 0.3, 1.0, 2.1, 0.75, "icu/icustays\n(stay_id)", size=9.5)
    arrow(ax, bot(pat), top(adm))
    arrow(ax, bot(adm), top(icu))
    panel(ax, 3.1, 2.45, 5.2, 3.15, "Admission-level", "linked by hadm_id")
    adm_tabs = [("hosp/labevents", "lab results"), ("hosp/prescriptions", "medications"),
                ("hosp/diagnoses_icd", "diagnoses"), ("hosp/procedures_icd", "procedures"),
                ("note/discharge,\nnote/radiology", "clinical notes\n(MIMIC-IV-Note)")]
    for i, (t, d) in enumerate(adm_tabs):
        col, row = i % 2, i // 2
        box(ax, 3.3 + col * 2.5, 4.55 - row * 0.95, 2.3, 0.75, f"{t}\n{d}", size=8.5)
    panel(ax, 3.1, 0.35, 5.2, 1.75, "Stay-level", "linked by stay_id")
    box(ax, 3.3, 0.55, 2.3, 0.85, "icu/chartevents\nvital signs", size=9)
    box(ax, 5.8, 0.55, 2.3, 0.85, "icu/inputevents\ninfusions, vasopressors", size=9)
    arrow(ax, rgt(adm), (3.1, 4.0))
    arrow(ax, rgt(icu), (3.1, 1.375))
    tl = box(ax, 9.3, 2.0, 2.9, 1.6,
             "Normalized patient\ntimeline\n\nrelative time from admission;\nevery event keeps its\nsource table + row",
             fill=NAVY, color="white", size=9.5)
    poly(ax, [(8.3, 4.0), (8.8, 4.0), (8.8, 3.2), (tl[0], 3.2)])
    poly(ax, [(8.3, 1.2), (8.8, 1.2), (8.8, 2.4), (tl[0], 2.4)])
    return save(fig, "fig_patient_journey")


def fig_hitl() -> Path:
    W, H = 10.5, 10.2
    fig, ax = canvas(W, H, "Verification and Human-in-the-Loop Workflow")
    rec = box(ax, 3.75, 8.75, 3.0, 0.6, "Fused recommendation", bold=True)
    diamond(ax, 5.25, 7.55, 2.6, 1.3, "Verification\nchecks")
    fail = box(ax, 0.5, 5.75, 2.6, 0.65, "Disposition: fail", fill=PANEL)
    rev = box(ax, 3.95, 5.75, 2.6, 0.65, "Disposition: review", fill=PANEL)
    pas = box(ax, 7.4, 5.75, 2.6, 0.65, "Disposition: pass", fill=PANEL)
    dash = box(ax, 7.1, 4.3, 3.2, 0.8, "Dashboard: actionable +\nevidence + confidence", size=9.5)
    hitl = box(ax, 3.75, 3.1, 3.0, 0.65, "Clinician review", fill=NAVY, color="white", bold=True)
    arrow(ax, bot(rec), (5.25, 8.2))
    arrow(ax, (3.95, 7.55), top(fail), "hard violation", conn="angle,angleA=180,angleB=90",
          lpos=0.3, loff=(-0.3, 0.2))
    arrow(ax, (5.25, 6.9), top(rev), "borderline / conflict", loff=(0.8, 0.0))
    arrow(ax, (6.55, 7.55), top(pas), "clean pass", conn="angle,angleA=0,angleB=90",
          lpos=0.3, loff=(0.3, 0.2))
    arrow(ax, bot(pas), (8.7, dash[1] + dash[3]))
    poly(ax, [bot(fail), (1.8, 3.425), lft(hitl)])
    arrow(ax, bot(rev), top(hitl))
    poly(ax, [bot(dash), (8.7, 3.425), rgt(hitl)])
    diamond(ax, 5.25, 2.05, 2.4, 1.1, "Clinician\naction")
    arrow(ax, bot(hitl), (5.25, 2.6))
    acts = [("approve", "Record\nconcurrence"), ("modify", "Record original\n+ edit"),
            ("reject", "Record decline\n+ reason"), ("more info", "Re-trigger\nCoordinator")]
    for i, (lab, txt) in enumerate(acts):
        x = 0.35 + i * 2.55
        b = box(ax, x, 0.15, 2.25, 0.75, txt, size=9)
        poly(ax, [(5.25, 1.5), (5.25, 1.25), (x + 1.125, 1.25), top(b)])
        ax.text(x + 1.125, 1.07, lab, ha="center", fontsize=8.5, style="italic",
                color=INK, bbox=dict(fc="white", ec="none", pad=0.4))
    cylinder(ax, 0.2, 2.0, 2.6, 1.0, "Episodic memory +\ncalibration / bias\ndatasets", size=8.5)
    for i in range(3):
        x = 0.35 + i * 2.55 + 1.125
        ax.plot([x, x], [0.15, 0.05], color=GREY, lw=1.0, ls="--")
    ax.plot([1.475, 6.575], [0.05, 0.05], color=GREY, lw=1.0, ls="--")
    poly(ax, [(1.475, 0.05), (0.08, 0.05), (0.08, 2.5), (0.2, 2.5)], dashed=True,
         color=GREY)
    ax.text(0.25, 1.85, "approve, modify and reject are\nstored as provenance-tagged feedback",
            ha="left", va="top", fontsize=8, style="italic", color=GREY)
    return save(fig, "fig_hitl_workflow")


def fig_deployment() -> Path:
    W, H = 12.5, 5.6
    fig, ax = canvas(W, H, "Proposed Server-Side Deployment")
    br = box(ax, 0.3, 2.5, 1.9, 0.8, "Clinician\nbrowser")
    panel(ax, 2.9, 1.65, 4.5, 2.85, "Application container")
    api = box(ax, 3.15, 2.55, 1.7, 0.75, "FastAPI\ngateway", size=9.5)
    lg = box(ax, 5.35, 3.3, 1.85, 0.75, "Orchestrator\n(agent graph)", size=9.5,
             fill=NAVY, color="white", bold=True)
    mcp = box(ax, 5.35, 1.85, 1.85, 0.75, "MCP tool host", size=9.5)
    arrow(ax, rgt(br), lft(api), "HTTPS")
    poly(ax, [top(api), (top(api)[0], lft(lg)[1]), lft(lg)])
    arrow(ax, bot(lg), top(mcp))
    llm = box(ax, 8.3, 3.275, 3.6, 0.8, "LLM endpoint\nlocal, or a PhysioNet-approved provider",
              size=9)
    emb = box(ax, 8.3, 1.85, 2.3, 0.75, "Embedding +\nreranker service", size=9.5)
    pg = cylinder(ax, 8.8, 0.15, 3.1, 1.1, "PostgreSQL + pgvector\nMIMIC-IV + embeddings", size=9)
    log = cylinder(ax, 3.0, 0.15, 2.5, 1.0, "Append-only\naudit store", size=9.5)
    arrow(ax, rgt(lg), lft(llm), "inference", loff=(0, 0.14))
    arrow(ax, rgt(mcp), lft(emb))
    poly(ax, [(7.2, 1.95), (7.75, 1.95), (7.75, 0.7), (pg[0], 0.7)])
    arrow(ax, bot(emb), (9.45, pg[1] + pg[3]))
    arrow(ax, (top(log)[0], 1.65), top(log), "every agent hop", loff=(0.75, 0.0))
    return save(fig, "fig_deployment")


def fig_methodology() -> Path:
    W, H = 12.5, 3.0
    fig, ax = canvas(W, H, "Design-Science Research Process")
    steps = [("Problem", "gaps from\nChapter 2"), ("Design", "six-layer framework\n+ agents"),
             ("Demonstrate", "worked patient\ntrace (Section 3.7)"),
             ("Evaluate", "Chapter 4\nmetrics"), ("Contribution", "integrated\nagentic CDSS")]
    bxs = []
    for i, (name, sub) in enumerate(steps):
        x = 0.3 + i * 2.5
        hi = name == "Design"
        bxs.append(box(ax, x, 0.95, 2.0, 1.15, f"{name}\n\n{sub}", size=9.5,
                       fill=NAVY if hi else "white", color="white" if hi else INK))
    for a, b in zip(bxs, bxs[1:]):
        arrow(ax, rgt(a), lft(b))
    poly(ax, [bot(bxs[3]), (bxs[3][0] + 1.0, 0.4), (bxs[1][0] + 1.0, 0.4), bot(bxs[1])],
         dashed=True, label="refine", lxy=(5.55, 0.4))
    return save(fig, "fig_methodology")


if __name__ == "__main__":
    made = [fig_sequence(), fig_rag(), fig_memory(), fig_patient_journey(),
            fig_hitl(), fig_deployment(), fig_methodology()]
    shutil.copyfile(HERE / "fig_methodology.png", IMAGES / "research_process.png")
    for p in made:
        print("wrote", p.name)
    print("replaced", IMAGES / "research_process.png")
