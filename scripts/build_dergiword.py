"""
Builds dergiword.docx from the official Scientific Research Communications (SRC) Word template
with the complete, full-English manuscript derived live from data/*.csv, data/aligned/,
data/masks/, and references.bib — matching every single SRC formatting rule and every final
methodological/statistical revision (A1-A8) in makale.qmd.

Does NOT modify makale.qmd, makale.pdf, makale.docx, or any data/*.csv file.
"""

from __future__ import annotations

import copy
import os
import re
import shutil
import subprocess
import tempfile
import zipfile
from pathlib import Path

import cv2
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.patches import FancyBboxPatch, Rectangle
from matplotlib.ticker import FuncFormatter
import numpy as np
import pandas as pd
import docx
from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import qn
from docx.shared import Cm, Inches, Pt, RGBColor
from lxml import etree

# -----------------------------------------------------------------------------
# Paths & Constants
# -----------------------------------------------------------------------------
ROOT = Path(__file__).resolve().parent.parent
TEMPLATE_DOCX = Path(
    r"C:\Users\Cagdas\.gemini\antigravity\brain\e5493fdb-9743-4f6f-8545-f0d9d8141a5a"
    r"\.user_uploaded\media_1797981285417_b7ea163d.docx"
)
OUT_DOCX = ROOT / "dergiword.docx"
FIG_DIR = Path(
    r"C:\Users\Cagdas\.gemini\antigravity\brain\e5493fdb-9743-4f6f-8545-f0d9d8141a5a"
    r"\scratch\dergiword_figs"
)
FIG_DIR.mkdir(parents=True, exist_ok=True)

ALIGNED_DIR = ROOT / "data" / "aligned"
MASK_DIR = ROOT / "data" / "masks"
DATA_DIR = ROOT / "data"

LOCAL_W = 51
LOCAL_C = 14
SAUVOLA_W = 51
SAUVOLA_K = 0.20
GAUSS_SIGMA = 100
MORPH_RAD = 20
MORPH_SE = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * MORPH_RAD + 1, 2 * MORPH_RAD + 1))

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
M_NS = "http://schemas.openxmlformats.org/officeDocument/2006/math"
R_NS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"

BODY_FONT = "Book Antiqua"
HEAD_FONT = "Bahnschrift"

# -----------------------------------------------------------------------------
# Numerical & Diagnostic Engine (mirrors makale.qmd exactly)
# -----------------------------------------------------------------------------
_W_DRD = np.zeros((5, 5), dtype=np.float64)
for _wi in range(5):
    for _wj in range(5):
        if _wi != 2 or _wj != 2:
            _W_DRD[_wi, _wj] = 1.0 / np.hypot(_wi - 2, _wj - 2)
WN_DRD = (_W_DRD / _W_DRD.sum()).astype(np.float32)


def en_num(val: float, dec: int = 3) -> str:
    return f"{val:.{dec}f}"


def compute_metrics(pred_bool: np.ndarray, gt_bool: np.ndarray):
    tp = int((pred_bool & gt_bool).sum())
    fp = int((pred_bool & ~gt_bool).sum())
    fn = int((~pred_bool & gt_bool).sum())
    prec = tp / (tp + fp) if (tp + fp) > 0 else 0.0
    rec = tp / (tp + fn) if (tp + fn) > 0 else 0.0
    f1 = 2.0 * prec * rec / (prec + rec) if (prec + rec) > 0 else 0.0
    return prec, rec, f1


def compute_psnr_drd(pred_bool: np.ndarray, gt_bool: np.ndarray):
    mse = float(np.mean(pred_bool != gt_bool))
    psnr = 10.0 * np.log10(1.0 / mse) if mse > 0 else 99.0
    conv = cv2.filter2D(gt_bool.astype(np.float32), cv2.CV_32F, WN_DRD, borderType=cv2.BORDER_REFLECT)
    drd_sum = float((1.0 - conv[pred_bool & ~gt_bool]).sum() + conv[~pred_bool & gt_bool].sum())
    h, w = gt_bool.shape
    bh, bw = h // 8, w // 8
    blocks = gt_bool[: bh * 8, : bw * 8].reshape(bh, 8, bw, 8).sum(axis=(1, 3))
    nubn = int(((blocks > 0) & (blocks < 64)).sum())
    drd = drd_sum / nubn if nubn > 0 else 0.0
    return psnr, drd


def run_sauvola(gray: np.ndarray, w: int = SAUVOLA_W, k: float = SAUVOLA_K, r_val: float = 128.0):
    g = gray.astype(np.float32)
    mu = cv2.boxFilter(g, cv2.CV_32F, (w, w), borderType=cv2.BORDER_REFLECT)
    mu2 = cv2.boxFilter(g * g, cv2.CV_32F, (w, w), borderType=cv2.BORDER_REFLECT)
    sd = np.sqrt(np.maximum(mu2 - mu * mu, 0.0))
    return g <= mu * (1.0 + k * (sd / r_val - 1.0))


def run_methods(gray: np.ndarray):
    t_o, bw_otsu = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
    bw_local = cv2.adaptiveThreshold(
        gray, 255, cv2.ADAPTIVE_THRESH_MEAN_C, cv2.THRESH_BINARY_INV, LOCAL_W, LOCAL_C
    )
    bw_sauv = run_sauvola(gray)
    bg_g = cv2.GaussianBlur(gray, (0, 0), GAUSS_SIGMA).astype(np.float32) + 1.0
    norm_g = cv2.normalize(gray.astype(np.float32) / bg_g, None, 0, 255, cv2.NORM_MINMAX).astype(np.uint8)
    t_g, bw_gauss = cv2.threshold(norm_g, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
    bg_m = cv2.morphologyEx(gray, cv2.MORPH_CLOSE, MORPH_SE).astype(np.float32) + 1.0
    norm_m = cv2.normalize(gray.astype(np.float32) / bg_m, None, 0, 255, cv2.NORM_MINMAX).astype(np.uint8)
    _, bw_morph = cv2.threshold(norm_m, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
    return bw_otsu > 0, bw_local > 0, bw_sauv, bw_gauss > 0, bw_morph > 0, bg_g, norm_g, float(t_o), float(t_g)


def exact_wilcoxon(a, b) -> float:
    d = np.asarray(a, dtype=float) - np.asarray(b, dtype=float)
    d = d[d != 0]
    n = len(d)
    if n == 0:
        return 1.0
    ranks = pd.Series(np.abs(d)).rank().to_numpy()
    w_stat = min(ranks[d > 0].sum(), ranks[d < 0].sum())
    tot = ranks.sum()
    cnt = 0
    for mask in range(1 << n):
        s = sum(ranks[j] for j in range(n) if (mask >> j) & 1)
        if min(s, tot - s) <= w_stat + 1e-12:
            cnt += 1
    return cnt / (1 << n)


def bootstrap_ci(a, b, n_boot: int = 10000, seed: int = 42):
    rng = np.random.default_rng(seed)
    d = np.asarray(a, dtype=float) - np.asarray(b, dtype=float)
    idx = rng.integers(0, len(d), size=(n_boot, len(d)))
    means = d[idx].mean(axis=1)
    lo, hi = np.percentile(means, [2.5, 97.5])
    return float(d.mean()), float(lo), float(hi)


def hodges_lehmann(a, b):
    d = np.asarray(a, dtype=float) - np.asarray(b, dtype=float)
    walsh = [(d[i] + d[j]) / 2.0 for i in range(len(d)) for j in range(i, len(d))]
    return float(np.median(d)), float(np.median(walsh))


def run_all_experiments():
    print("[1/5] Running live pixel, DIBCO, and diagnostic computations...")
    rois_df = pd.read_csv(DATA_DIR / "roi_boxes.csv").set_index("page_id")
    rows = []
    sample_s03 = {}
    diag = {
        "fp_1px": [], "fp_2px": [],
        "g_br_r": [], "g_sh_r": [],
        "m_br_r": [], "m_sh_r": [],
        "y_br_r": [], "y_sh_r": [],
        "s_br_r": [], "s_sh_r": [],
        "otsu_cases": [],
    }
    k3 = np.ones((3, 3), np.uint8)
    k5 = np.ones((5, 5), np.uint8)
    aligned_cache = {}

    for i in range(1, 11):
        pid = f"S{i:02d}"
        split = "dev" if i <= 2 else "test"
        r = rois_df.loc[pid]
        x1, y1, x2, y2 = int(r["x1"]), int(r["y1"]), int(r["x2"]), int(r["y2"])
        gt = cv2.imread(str(MASK_DIR / f"{pid.lower()}_mask.png"), cv2.IMREAD_GRAYSCALE) == 0

        for cond in ("dengeli", "hafif", "belirgin"):
            gray = cv2.imread(str(ALIGNED_DIR / f"{pid.lower()}_{cond}.jpg"), cv2.IMREAD_GRAYSCALE)
            aligned_cache[(pid, cond)] = (gray, gt, (x1, y1, x2, y2), split)
            bw1, bw2, bw3, bw4, bw5, bg_g, norm_g, t_o, t_g = run_methods(gray)
            for method, bw in [
                ("otsu", bw1),
                ("yerel", bw2),
                ("sauvola", bw3),
                ("gauss_otsu", bw4),
                ("morph_otsu", bw5),
            ]:
                pr = bw[y1:y2, x1:x2]
                p, rc, f1 = compute_metrics(pr, gt)
                psnr_v, drd_v = compute_psnr_drd(pr, gt)
                rows.append({
                    "page_id": pid, "split": split, "condition": cond, "method": method,
                    "precision": p, "recall": rc, "f1": f1, "psnr": psnr_v, "drd": drd_v,
                })

            if split == "test" and cond == "dengeli":
                fp_m = bw2[y1:y2, x1:x2] & ~gt
                d1 = cv2.dilate(gt.astype(np.uint8), k3) > 0
                d2 = cv2.dilate(gt.astype(np.uint8), k5) > 0
                diag["fp_1px"].append((fp_m & d1).sum() / fp_m.sum() * 100.0)
                diag["fp_2px"].append((fp_m & d2).sum() / fp_m.sum() * 100.0)

            if split == "test" and cond == "belirgin":
                bg_roi = bg_g[y1:y2, x1:x2]
                br = bg_roi > 0.5 * (float(bg_roi.min()) + float(bg_roi.max()))
                sh = ~br
                for kb, ks, bw in [
                    ("g_br_r", "g_sh_r", bw4),
                    ("m_br_r", "m_sh_r", bw5),
                    ("y_br_r", "y_sh_r", bw2),
                    ("s_br_r", "s_sh_r", bw3),
                ]:
                    pr = bw[y1:y2, x1:x2]
                    diag[kb].append((pr & gt & br).sum() / (gt & br).sum())
                    diag[ks].append((pr & gt & sh).sum() / (gt & sh).sum())

            if (pid, cond) in (("S05", "dengeli"), ("S05", "hafif"), ("S06", "hafif"), ("S07", "hafif")):
                roi_g = gray[y1:y2, x1:x2]
                bg_roi_u8 = bg_g[y1:y2, x1:x2] - 1.0
                paper_err = (roi_g[~gt] <= t_o).mean() * 100.0
                diag["otsu_cases"].append({
                    "page_id": pid, "cond": cond, "T": t_o,
                    "roi_bg_min": int(round(bg_roi_u8.min())),
                    "roi_bg_max": int(round(bg_roi_u8.max())),
                    "paper_err_pct": paper_err,
                    "text_pct": gt.mean() * 100.0,
                })

            if pid == "S03" and cond == "belirgin":
                sample_s03 = {
                    "roi_gray": gray[y1:y2, x1:x2],
                    "roi_bg": bg_g[y1:y2, x1:x2],
                    "roi_norm": norm_g[y1:y2, x1:x2],
                    "gt": gt,
                    "bw_otsu": bw1[y1:y2, x1:x2],
                    "bw_local": bw2[y1:y2, x1:x2],
                    "bw_sauvola": bw3[y1:y2, x1:x2],
                    "bw_gauss": bw4[y1:y2, x1:x2],
                    "bw_morph": bw5[y1:y2, x1:x2],
                    "t_orig": t_o,
                    "t_corr": t_g,
                }

    res_df = pd.DataFrame(rows)
    test_df = res_df[res_df["split"] == "test"].copy()

    # Sigma sensitivity (reuse cached CSV if exact, otherwise compute live)
    sigma_csv = DATA_DIR / "sigma_sensitivity.csv"
    if sigma_csv.exists():
        sigma_df = pd.read_csv(sigma_csv)
    else:
        srows = []
        for sig in (25, 35, 45, 60, 80, 100, 130):
            dev_f, t_d, t_h, t_b, t_br = [], [], [], [], []
            for (pid, cond), (gray, gt, (x1, y1, x2, y2), split) in aligned_cache.items():
                bg = cv2.GaussianBlur(gray, (0, 0), sig).astype(np.float32) + 1.0
                nm = cv2.normalize(gray.astype(np.float32) / bg, None, 0, 255, cv2.NORM_MINMAX).astype(np.uint8)
                _, bw = cv2.threshold(nm, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
                _, rc, f1 = compute_metrics(bw[y1:y2, x1:x2] > 0, gt)
                if split == "dev":
                    dev_f.append(f1)
                elif cond == "dengeli":
                    t_d.append(f1)
                elif cond == "hafif":
                    t_h.append(f1)
                else:
                    t_b.append(f1)
                    t_br.append(rc)
            srows.append({
                "sigma": sig, "dev_f1": float(np.mean(dev_f)),
                "test_dengeli_f1": float(np.mean(t_d)),
                "test_hafif_f1": float(np.mean(t_h)),
                "test_belirgin_f1": float(np.mean(t_b)),
                "test_belirgin_recall": float(np.mean(t_br)),
            })
        sigma_df = pd.DataFrame(srows)

    # Full-body background histogram summary (S06 & S07 soft shadow)
    bg_hist = []
    for pid_h in ("S06", "S07"):
        g_h = aligned_cache[(pid_h, "hafif")][0]
        bg_h = cv2.GaussianBlur(g_h, (0, 0), 100)
        nm_h = cv2.normalize(g_h.astype(np.float32) / (bg_h.astype(np.float32) + 1.0), None, 0, 255, cv2.NORM_MINMAX).astype(np.uint8)
        _, fg_h = cv2.threshold(nm_h, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
        bg_v = g_h[fg_h == 0]
        p50_h, p75_h = np.percentile(g_h, [50, 75])
        bg_r = bg_h[:, bg_h.shape[1] // 2 :].mean()
        bg_hist.append((pid_h, float(bg_v.mean()), float(bg_v.std()), int(round(p50_h)), int(round(p75_h)), float(bg_r)))

    # ROI-only Otsu diagnostic on sharp shadow (S03-S10)
    g_roi_f1, g_roi_br, g_roi_sh, m_roi_f1 = [], [], [], []
    for i_r in range(3, 11):
        g_r, gt_r, (rx1, ry1, rx2, ry2), _ = aligned_cache[(f"S{i_r:02d}", "belirgin")]
        bg_gr = cv2.GaussianBlur(g_r, (0, 0), GAUSS_SIGMA).astype(np.float32) + 1.0
        nm_gr = cv2.normalize(g_r.astype(np.float32) / bg_gr, None, 0, 255, cv2.NORM_MINMAX).astype(np.uint8)
        _, bw_gr = cv2.threshold(nm_gr[ry1:ry2, rx1:rx2], 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
        pr_gr = bw_gr > 0
        g_roi_f1.append(compute_metrics(pr_gr, gt_r)[2])
        bg_rr = bg_gr[ry1:ry2, rx1:rx2]
        br_r = bg_rr > 0.5 * (float(bg_rr.min()) + float(bg_rr.max()))
        g_roi_br.append((pr_gr & gt_r & br_r).sum() / (gt_r & br_r).sum())
        g_roi_sh.append((pr_gr & gt_r & ~br_r).sum() / (gt_r & ~br_r).sum())
        bg_mr = cv2.morphologyEx(g_r, cv2.MORPH_CLOSE, MORPH_SE).astype(np.float32) + 1.0
        nm_mr = cv2.normalize(g_r.astype(np.float32) / bg_mr, None, 0, 255, cv2.NORM_MINMAX).astype(np.uint8)
        _, bw_mr = cv2.threshold(nm_mr[ry1:ry2, rx1:rx2], 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
        m_roi_f1.append(compute_metrics(bw_mr > 0, gt_r)[2])
    diag["roi_otsu"] = (float(np.mean(g_roi_f1)), float(np.mean(g_roi_br)), float(np.mean(g_roi_sh)), float(np.mean(m_roi_f1)))
    diag["bg_hist"] = bg_hist

    return {
        "rois_df": rois_df,
        "res_df": res_df,
        "test_df": test_df,
        "sample_s03": sample_s03,
        "diag": diag,
        "sigma_df": sigma_df,
        "manifest": pd.read_csv(DATA_DIR / "dataset_manifest.csv"),
        "ocr_df": pd.read_csv(DATA_DIR / "ocr_results.csv"),
        "si_ocr_df": pd.read_csv(DATA_DIR / "ocr_single_image.csv"),
        "rt_df": pd.read_csv(DATA_DIR / "runtime_stats.csv").set_index("method"),
        "sens_df": pd.read_csv(DATA_DIR / "alignment_sensitivity.csv"),
    }


def generate_english_figures(data: dict) -> dict[str, Path]:
    print("[2/5] Generating 6 high-resolution (300 DPI) English figures...")
    plt.rcParams.update({
        "font.family": "serif",
        "font.serif": ["Book Antiqua", "Palatino Linotype", "DejaVu Serif"],
        "font.size": 9.1,
        "axes.titlesize": 9.6,
        "axes.labelsize": 9.0,
        "xtick.labelsize": 8.2,
        "ytick.labelsize": 8.2,
        "legend.fontsize": 7.8,
        "figure.dpi": 300,
    })
    paths: dict[str, Path] = {}

    # Figure 1: S01 sample dataset & ROI mask overlay
    r1 = data["rois_df"].loc["S01"]
    x1, y1, x2, y2 = int(r1["x1"]), int(r1["y1"]), int(r1["x2"]), int(r1["y2"])
    g_den = cv2.imread(str(ALIGNED_DIR / "s01_dengeli.jpg"), cv2.IMREAD_GRAYSCALE)
    g_haf = cv2.imread(str(ALIGNED_DIR / "s01_hafif.jpg"), cv2.IMREAD_GRAYSCALE)
    g_bel = cv2.imread(str(ALIGNED_DIR / "s01_belirgin.jpg"), cv2.IMREAD_GRAYSCALE)
    m_s01 = cv2.imread(str(MASK_DIR / "s01_mask.png"), cv2.IMREAD_GRAYSCALE)
    ov_rgb = cv2.cvtColor(g_den[y1:y2, x1:x2], cv2.COLOR_GRAY2RGB)
    ink = m_s01 == 0
    ov_rgb[ink] = (0.30 * ov_rgb[ink] + 0.70 * np.array([220, 35, 35])).astype(np.uint8)

    fig = plt.figure(figsize=(6.7, 4.35))
    gs = fig.add_gridspec(2, 3, height_ratios=[2.3, 1.0], hspace=0.28, wspace=0.08)
    for idx, (im, title) in enumerate([
        (g_den, "(a) Balanced Light (S01)"),
        (g_haf, "(b) Soft Shadow (S01)"),
        (g_bel, "(c) Sharp Shadow (S01)"),
    ]):
        ax = fig.add_subplot(gs[0, idx])
        ax.imshow(im, cmap="gray", vmin=0, vmax=255)
        ax.add_patch(Rectangle((x1, y1), x2 - x1, y2 - y1, linewidth=1.25, edgecolor="#E74C3C", facecolor="none", linestyle="--"))
        ax.set_title(title, fontsize=9.0, fontweight="bold", pad=4)
        ax.set_xticks([]); ax.set_yticks([])
    ax_d = fig.add_subplot(gs[1, :])
    ax_d.imshow(ov_rgb)
    ax_d.set_title("(d) Reference Mask Overlay on Fixed ROI (Red = Reference Ink Pixels)", fontsize=8.8, fontweight="bold", pad=4)
    ax_d.set_xticks([]); ax_d.set_yticks([])
    for sp in ax_d.spines.values():
        sp.set_edgecolor("#666666"); sp.set_linewidth(0.7)
    fig.subplots_adjust(left=0.02, right=0.98, top=0.94, bottom=0.03)
    p1 = FIG_DIR / "fig1_dataset.png"
    fig.savefig(p1, dpi=300, facecolor="white")
    plt.close(fig)
    paths["fig1"] = p1

    # Figure 2: Method pipeline flowchart
    fig, ax = plt.subplots(figsize=(6.8, 4.25))
    ax.set_xlim(0, 10); ax.set_ylim(0, 6.2); ax.axis("off")

    def draw_box(x, y, w, h, text, fc, ec="#2C3E50", tc="#111111", fs=7.8, fw="normal"):
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.08,rounding_size=0.14",
                                    facecolor=fc, edgecolor=ec, linewidth=1.05))
        ax.text(x + w / 2, y + h / 2, text, ha="center", va="center",
                fontsize=fs, fontweight=fw, color=tc, linespacing=1.22)

    def draw_arrow(xa, ya, xb, yb):
        ax.annotate("", xy=(xb, yb), xytext=(xa, ya),
                    arrowprops=dict(arrowstyle="-|>,head_width=0.22,head_length=0.32",
                                    color="#34495E", lw=1.1, shrinkA=0, shrinkB=0))

    def ortho_branch(x_src, y_src, y_mid, targets):
        ax.plot([x_src, x_src], [y_src, y_mid], color="#34495E", lw=1.1, solid_capstyle="butt")
        xs = [x_src] + [xh for xh, _ in targets]
        ax.plot([min(xs), max(xs)], [y_mid, y_mid], color="#34495E", lw=1.1, solid_capstyle="projecting")
        for xh, yh in targets:
            draw_arrow(xh, y_mid, xh, yh)

    draw_box(0.2, 5.05, 4.2, 0.92,
             "1. Data Acquisition (iPhone 11, 12 MP)\n10 Printed A4 Pages × 3 Lighting Setups = 30 Images\n(Balanced, Soft Shadow, Sharp Shadow)",
             "#EBF5FB", "#2E86AB", fs=7.6, fw="bold")
    draw_box(5.3, 5.05, 4.5, 0.92,
             "2. Sub-Pixel Alignment & Cropping\nSIFT+RANSAC → ECC Homography (mean 0.22 px)\nSingle-Pass Bicubic Warp → 2820 × 2935 px",
             "#EBF5FB", "#2E86AB", fs=7.6, fw="bold")
    draw_arrow(4.48, 5.51, 5.22, 5.51)

    draw_box(0.2, 2.75, 3.35, 1.55,
             "3a. Reference Mask (Ground Truth)\n• Balanced-Light ROI Only\n• 2D Polynomial Flattening + Otsu\n• ≤ 4 px Speckle Removal\n• Visual Red-Overlay Inspection",
             "#FEF9E7", "#B7950B", fs=7.4)
    draw_box(4.05, 2.75, 5.75, 1.55,
             "3b. Five Binarization Methods (Dev S01–S02 → Test S03–S10)\n1. Global Otsu Thresholding\n2. Additive Local Mean (w = 51, C = 14)\n3. Sauvola Adaptive (w = 51, k = 0.20, R = 128)\n4. Gaussian IC + Otsu (σ = 100; 4b: 1/4-scale) | 5. Morph. IC + Otsu (41×41)",
             "#EAFAF1", "#1E8449", fs=7.1)
    ortho_branch(7.55, 4.97, 4.68, [(1.88, 4.38), (6.93, 4.38)])

    draw_box(0.2, 0.35, 4.55, 1.55,
             "4a. Pixel-Level Evaluation (Fixed ROI)\n• Precision, Recall, F1, PSNR & DRD (S03–S10)\n• Exploratory Wilcoxon + 95% Bootstrap CI\n• 6 Diagnostics: σ Grid, Half-Crop Recall,\n  Border FP, Shift Sensitivity & ROI-Only Otsu",
             "#FDEDEC", "#A93226", fs=7.3)
    draw_box(5.15, 0.35, 4.65, 1.55,
             "4b. Mask-Independent OCR & Runtime\n• Full Cropped Text Body (2820 × 2935 px)\n• Dictionary-Disabled Tesseract 5.4.0\n  (Grayscale + 5 Methods + 4b; CER / WER)\n• In-Memory Binarization Runtime (ms)",
             "#F4ECF7", "#7D3C98", fs=7.3)
    draw_arrow(1.88, 2.67, 1.88, 1.98)
    ortho_branch(6.93, 2.67, 2.33, [(3.55, 1.98), (7.48, 1.98)])

    fig.tight_layout(pad=0.2)
    p2 = FIG_DIR / "fig2_workflow.png"
    fig.savefig(p2, dpi=300, facecolor="white")
    plt.close(fig)
    paths["fig2"] = p2

    # Figure 3: Grouped bar chart (Precision, Recall, F1)
    test_df = data["test_df"]
    fig, axes = plt.subplots(1, 3, figsize=(6.8, 2.95), sharey=True)
    conds = ["dengeli", "hafif", "belirgin"]
    cond_lbls = ["Balanced\nLight", "Soft\nShadow", "Sharp\nShadow"]
    methods = [
        ("otsu", "1. Otsu", "#C0392B"),
        ("yerel", "2. Local Mean", "#2E86AB"),
        ("sauvola", "3. Sauvola", "#8E44AD"),
        ("gauss_otsu", "4. Gaussian IC+Otsu", "#1E8449"),
        ("morph_otsu", "5. Morph. IC+Otsu", "#D68910"),
    ]
    x = np.arange(len(conds))
    width = 0.16
    for ax, (mcol, title) in zip(axes, [("precision", "(a) Precision"), ("recall", "(b) Recall"), ("f1", "(c) F1 Score")]):
        for j, (mk, ml, clr) in enumerate(methods):
            pos = x + (j - 2) * width
            means, stds = [], []
            for ci, c in enumerate(conds):
                vals = test_df[(test_df["condition"] == c) & (test_df["method"] == mk)][mcol].to_numpy()
                means.append(vals.mean()); stds.append(vals.std(ddof=1))
                jitter = np.linspace(-width * 0.24, width * 0.24, len(vals))
                ax.scatter(np.full(len(vals), pos[ci]) + jitter, vals, s=6.5, color="#1B1B1B", alpha=0.55, zorder=4, linewidths=0)
            means, stds = np.array(means), np.array(stds)
            ax.bar(pos, means, width, yerr=[np.minimum(stds, means), np.minimum(stds, 1.0 - means)],
                   capsize=1.8, color=clr, edgecolor="black", linewidth=0.45,
                   error_kw={"elinewidth": 0.75, "ecolor": "#222222"}, label=ml, zorder=3)
        ax.set_title(title, fontweight="bold", pad=5)
        ax.set_xticks(x); ax.set_xticklabels(cond_lbls)
        ax.set_ylim(0, 1.06); ax.set_yticks([0.0, 0.2, 0.4, 0.6, 0.8, 1.0])
        ax.grid(axis="y", linestyle="--", alpha=0.4); ax.set_axisbelow(True)
        ax.spines["top"].set_visible(False); ax.spines["right"].set_visible(False)
    axes[0].set_ylabel("Score")
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="upper center", ncol=5, frameon=False, bbox_to_anchor=(0.5, 1.01), handlelength=1.15, columnspacing=0.85, fontsize=7.6)
    fig.tight_layout(rect=[0, 0, 1, 0.89])
    p3 = FIG_DIR / "fig3_f1_bars.png"
    fig.savefig(p3, dpi=300, facecolor="white")
    plt.close(fig)
    paths["fig3"] = p3

    # Figure 4: Dual-scale forest plot
    def get_f1(c, m):
        return test_df[(test_df["condition"] == c) & (test_df["method"] == m)].sort_values("page_id")["f1"].to_numpy()

    def build_panel(pairs):
        out = []
        for lbl, c, m1, m2 in pairs:
            a, b = get_f1(c, m1), get_f1(c, m2)
            md, lo, hi = bootstrap_ci(a, b)
            _, hl = hodges_lehmann(a, b)
            out.append((lbl, c, md, lo, hi, hl))
        return out

    pan_a = build_panel([
        ("Balanced: Gaussian IC+Otsu − Otsu", "dengeli", "gauss_otsu", "otsu"),
        ("Soft: Gaussian IC+Otsu − Otsu", "hafif", "gauss_otsu", "otsu"),
        ("Soft: Morph. IC+Otsu − Otsu", "hafif", "morph_otsu", "otsu"),
        ("Sharp: Gaussian IC+Otsu − Otsu", "belirgin", "gauss_otsu", "otsu"),
        ("Sharp: Morph. IC+Otsu − Otsu", "belirgin", "morph_otsu", "otsu"),
    ])
    pan_b = build_panel([
        ("Balanced: Gaussian IC+Otsu − Local", "dengeli", "gauss_otsu", "yerel"),
        ("Soft: Local − Gaussian IC+Otsu", "hafif", "yerel", "gauss_otsu"),
        ("Soft: Sauvola − Gaussian IC+Otsu", "hafif", "sauvola", "gauss_otsu"),
        ("Sharp: Local − Gaussian IC+Otsu", "belirgin", "yerel", "gauss_otsu"),
        ("Sharp: Sauvola − Gaussian IC+Otsu", "belirgin", "sauvola", "gauss_otsu"),
        ("Sharp: Morph. IC − Gaussian IC", "belirgin", "morph_otsu", "gauss_otsu"),
    ])
    c_map = {"dengeli": "#2E86AB", "hafif": "#D68910", "belirgin": "#C0392B"}
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(6.8, 4.15), gridspec_kw={"height_ratios": [5, 6], "hspace": 0.42})
    for ax, rows_p, ptitle, xmax, xticks, xpad, dec in [
        (ax1, pan_a, "(a) Illumination Correction Gains Over Global Otsu", 0.80, [0.0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8], 0.015, 3),
        (ax2, pan_b, "(b) Inter-Method F1 Differences Among Improved Methods", 0.064, [0.0, 0.01, 0.02, 0.03, 0.04, 0.05, 0.06], 0.0014, 3),
    ]:
        ys = np.arange(len(rows_p))[::-1]
        ax.axvline(0.0, color="#444444", linestyle="--", linewidth=0.9, zorder=1)
        for yv, (lbl, c, md, lo, hi, hl) in zip(ys, rows_p):
            clr = c_map[c]
            ax.errorbar(md, yv, xerr=[[md - lo], [hi - md]], fmt="o", color=clr, ecolor=clr,
                        elinewidth=1.7, capsize=3.5, markersize=5.3, markeredgecolor="#111111", markeredgewidth=0.55, zorder=3)
            ax.scatter(hl, yv, marker="D", s=26, facecolor="white", edgecolor="#111111", linewidth=0.95, zorder=4)
            ax.text(hi + xpad, yv, f"+{md:.{dec}f}  (HL +{hl:.{dec}f})", va="center", ha="left", fontsize=7.5, color="#222222")
        ax.set_yticks(ys); ax.set_yticklabels([r[0] for r in rows_p], fontsize=8.0)
        ax.set_xlim(-xmax * 0.03, xmax); ax.set_xticks(xticks)
        ax.set_title(ptitle, fontweight="bold", fontsize=9.1, pad=5)
        ax.grid(axis="x", linestyle=":", alpha=0.5)
        ax.spines["top"].set_visible(False); ax.spines["right"].set_visible(False)
    ax2.set_xlabel("Paired F1 Difference (ΔF1)")
    leg_h = [
        Line2D([0], [0], marker="o", color="w", markerfacecolor="#222222", markersize=5.6, label="Mean Diff."),
        Line2D([0], [0], marker="D", color="w", markerfacecolor="white", markeredgecolor="#111111", markersize=5.3, label="HL Estimate"),
        Line2D([0], [0], color="#2E86AB", lw=2.0, label="Balanced Light"),
        Line2D([0], [0], color="#D68910", lw=2.0, label="Soft Shadow"),
        Line2D([0], [0], color="#C0392B", lw=2.0, label="Sharp Shadow"),
    ]
    fig.legend(handles=leg_h, loc="upper center", ncol=5, frameon=False, fontsize=7.6, bbox_to_anchor=(0.54, 1.01), handlelength=1.4, columnspacing=0.95)
    fig.subplots_adjust(left=0.35, right=0.97, top=0.87, bottom=0.11)
    p4 = FIG_DIR / "fig4_forest.png"
    fig.savefig(p4, dpi=300, facecolor="white")
    plt.close(fig)
    paths["fig4"] = p4

    # Figure 5: S03 1D luminance profile
    ov = data["sample_s03"]
    ry = int(ov["roi_gray"].shape[0] * 0.50)
    xs = np.arange(ov["roi_gray"].shape[1])
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(6.7, 3.65), sharex=True)
    ax1.plot(xs, ov["roi_gray"][ry, :], color="#2C3E50", lw=0.75, label="Original Gray Profile I(x)")
    ax1.plot(xs, ov["roi_bg"][ry, :], color="#E67E22", lw=1.45, label="Gaussian Background Estimate (σ = 100)")
    ax1.axhline(ov["t_orig"], color="#C0392B", ls="--", lw=1.15, label=f"Global Otsu Threshold (T = {int(ov['t_orig'])})")
    ax1.set_title("(a) Before Illumination Correction", fontsize=9.0, fontweight="bold", loc="left", pad=3)
    ax1.set_ylabel("Gray Level"); ax1.set_ylim(0, 265); ax1.grid(alpha=0.25, ls="--")
    ax1.legend(loc="lower left", fontsize=7.3, frameon=True, framealpha=0.9)

    ax2.plot(xs, ov["roi_norm"][ry, :], color="#1E8449", lw=0.75, label=r"Corrected Profile $I_{\mathrm{corr},G}(x)$")
    ax2.axhline(ov["t_corr"], color="#2E86AB", ls="--", lw=1.15, label=f"Post-Correction Otsu Threshold (T = {int(ov['t_corr'])})")
    ax2.set_title("(b) After Gaussian Illumination Correction", fontsize=9.0, fontweight="bold", loc="left", pad=3)
    ax2.set_xlabel("Horizontal Position Along ROI Line (pixels)"); ax2.set_ylabel("Gray Level")
    ax2.set_ylim(0, 265); ax2.grid(alpha=0.25, ls="--")
    ax2.legend(loc="lower left", fontsize=7.3, frameon=True, framealpha=0.9)
    fig.tight_layout(h_pad=0.75)
    p5 = FIG_DIR / "fig5_profile.png"
    fig.savefig(p5, dpi=300, facecolor="white")
    plt.close(fig)
    paths["fig5"] = p5

    # Figure 6: S03 sharp-shadow visual comparison (7 stacked panels)
    gt_s03 = ov["gt"]
    def f1_str(bw):
        return f"{compute_metrics(bw, gt_s03)[2]:.3f}"

    panels = [
        (ov["roi_gray"], "(a) Original Sharp-Shadow ROI (S03)"),
        ((~gt_s03).astype(np.uint8) * 255, "(b) Reference Mask (Balanced Light)"),
        ((~ov["bw_otsu"]).astype(np.uint8) * 255, f"(c) Global Otsu  (F1 = {f1_str(ov['bw_otsu'])})"),
        ((~ov["bw_local"]).astype(np.uint8) * 255, f"(d) Additive Local Mean, w=51, C=14  (F1 = {f1_str(ov['bw_local'])})"),
        ((~ov["bw_sauvola"]).astype(np.uint8) * 255, f"(e) Sauvola, w=51, k=0.20, R=128  (F1 = {f1_str(ov['bw_sauvola'])})"),
        ((~ov["bw_gauss"]).astype(np.uint8) * 255, f"(f) Gaussian IC + Otsu, σ=100  (F1 = {f1_str(ov['bw_gauss'])})"),
        ((~ov["bw_morph"]).astype(np.uint8) * 255, f"(g) Morphological IC + Otsu, 41×41  (F1 = {f1_str(ov['bw_morph'])})"),
    ]
    fig, axes = plt.subplots(len(panels), 1, figsize=(6.5, 7.2))
    for ax, (im, title) in zip(axes, panels):
        ax.imshow(im, cmap="gray", vmin=0, vmax=255, aspect="auto")
        ax.set_title(title, fontsize=8.4, fontweight="bold", loc="left", pad=2)
        ax.set_xticks([]); ax.set_yticks([])
        for sp in ax.spines.values():
            sp.set_edgecolor("#888888"); sp.set_linewidth(0.55)
    fig.subplots_adjust(left=0.015, right=0.985, top=0.975, bottom=0.01, hspace=0.34)
    p6 = FIG_DIR / "fig6_s03_comparison.png"
    fig.savefig(p6, dpi=300, facecolor="white")
    plt.close(fig)
    paths["fig6"] = p6

    return paths


# -----------------------------------------------------------------------------
# Native Word OMML Equations via `quarto pandoc`
# -----------------------------------------------------------------------------
EQUATIONS_LATEX = [
    r"B_{\text{Otsu}}(x, y) = \begin{cases} 1, & I(x, y) \le T_{\text{Otsu}} \\ 0, & \text{otherwise} \end{cases}",
    r"B_{\text{Local}}(x, y) = \begin{cases} 1, & I(x, y) \le \mu_w(x, y) - C \\ 0, & \text{otherwise} \end{cases}",
    r"B_{\text{Sauvola}}(x, y) = \begin{cases} 1, & I(x, y) \le \mu_w(x, y)\left[1 + k\left(\dfrac{s_w(x, y)}{R} - 1\right)\right] \\ 0, & \text{otherwise} \end{cases}",
    r"R_G(x, y) = \frac{I(x, y)}{\hat{L}_G(x, y) + \varepsilon}, \qquad I_{\text{corr},G}(x, y) = 255 \cdot \frac{R_G(x, y) - \min(R_G)}{\max(R_G) - \min(R_G)}",
    r"R_M(x, y) = \frac{I(x, y)}{(I \bullet S_r)(x, y) + \varepsilon}, \qquad I_{\text{corr},M}(x, y) = 255 \cdot \frac{R_M(x, y) - \min(R_M)}{\max(R_M) - \min(R_M)}",
    r"\text{Precision} = \frac{TP}{TP + FP}, \qquad \text{Recall} = \frac{TP}{TP + FN}, \qquad F_1 = \frac{2 \cdot \text{Precision} \cdot \text{Recall}}{\text{Precision} + \text{Recall}}",
    r"\text{PSNR} = 10 \log_{10}\left(\frac{1}{\text{MSE}}\right), \qquad \text{DRD} = \frac{\sum_{k=1}^{S} \text{DRD}_k}{\text{NUBN}}",
    r"\text{CER (\%)} = \frac{S_c + D_c + I_c}{N_c} \times 100, \qquad \text{WER (\%)} = \frac{S_w + D_w + I_w}{N_w} \times 100",
]


def build_omml_equations() -> list[etree._Element]:
    print("[3/5] Converting 8 display equations to native Word OMML via quarto pandoc...")
    md = "\n\n".join(f"$${eq}$$" for eq in EQUATIONS_LATEX)
    with tempfile.TemporaryDirectory() as td:
        md_p = Path(td) / "eqs.md"
        dx_p = Path(td) / "eqs.docx"
        md_p.write_text(md, encoding="utf-8")
        subprocess.run(
            ["quarto", "pandoc", str(md_p), "-f", "markdown", "-t", "docx", "-o", str(dx_p)],
            check=True,
        )
        with zipfile.ZipFile(dx_p) as z:
            xml = etree.fromstring(z.read("word/document.xml"))
        omaths = xml.findall(f".//{{{M_NS}}}oMathPara")
        if len(omaths) != len(EQUATIONS_LATEX):
            raise RuntimeError(f"Expected {len(EQUATIONS_LATEX)} OMML equations, got {len(omaths)}")
        out = []
        for om in omaths:
            om_copy = copy.deepcopy(om)
            # Ensure left alignment inside equation table column 2 & 10.5pt Cambria Math
            om_pr = om_copy.find(f"{{{M_NS}}}oMathParaPr")
            if om_pr is None:
                om_pr = etree.Element(f"{{{M_NS}}}oMathParaPr")
                om_copy.insert(0, om_pr)
            jc = om_pr.find(f"{{{M_NS}}}jc")
            if jc is None:
                jc = etree.SubElement(om_pr, f"{{{M_NS}}}jc")
            jc.set(f"{{{M_NS}}}val", "left")
            for mr in om_copy.findall(f".//{{{M_NS}}}r"):
                rpr = mr.find(f"{{{W_NS}}}rPr")
                if rpr is None:
                    rpr = etree.Element(f"{{{W_NS}}}rPr")
                    mr.insert(0, rpr)
                rf = rpr.find(f"{{{W_NS}}}rFonts")
                if rf is None:
                    rf = etree.SubElement(rpr, f"{{{W_NS}}}rFonts")
                rf.set(f"{{{W_NS}}}ascii", "Cambria Math")
                rf.set(f"{{{W_NS}}}hAnsi", "Cambria Math")
                sz = rpr.find(f"{{{W_NS}}}sz")
                if sz is None:
                    sz = etree.SubElement(rpr, f"{{{W_NS}}}sz")
                sz.set(f"{{{W_NS}}}val", "21")  # 10.5 pt fits long equations cleanly on 1 line
                szcs = rpr.find(f"{{{W_NS}}}szCs")
                if szcs is None:
                    szcs = etree.SubElement(rpr, f"{{{W_NS}}}szCs")
                szcs.set(f"{{{W_NS}}}val", "21")
            out.append(om_copy)
        return out


# -----------------------------------------------------------------------------
# Header / Footer XML Patching
# -----------------------------------------------------------------------------
def patch_template_zip(src_zip: Path, dst_zip: Path):
    """Copy SRC template ZIP while updating headers/footer citations cleanly."""
    with zipfile.ZipFile(src_zip, "r") as zin, zipfile.ZipFile(dst_zip, "w", zipfile.ZIP_DEFLATED) as zout:
        for item in zin.infolist():
            buf = zin.read(item.filename)
            if item.filename == "word/header1.xml":
                xml2 = etree.fromstring(buf)
                # Update only innermost paragraphs (no nested w:p children) so wps:txbx and v:textbox match identically
                for p in xml2.findall(f".//{{{W_NS}}}p"):
                    if p.findall(f".//{{{W_NS}}}p"):
                        continue
                    ts = p.findall(f".//{{{W_NS}}}t")
                    if not ts:
                        continue
                    full = "".join(t.text or "" for t in ts)
                    if "Çetin" in full:
                        for t in ts:
                            if t.text and "Çetin & Naibi" in t.text:
                                t.text = "Kayalarlıoğulları & Akbaş              "
                            elif t.text == "       ":
                                t.text = "    "
                            elif t.text == "           ":
                                t.text = "     "
                            elif t.text == "(1)":
                                t.text = "(X)"
                        fives = [t for t in ts if t.text == "5"]
                        if len(fives) >= 2:
                            fives[0].text = "X"
                            fives[-1].text = "6"
                buf = etree.tostring(xml2, xml_declaration=True, encoding="UTF-8", standalone="yes")
            elif item.filename == "word/header2.xml":
                xml = etree.fromstring(buf)
                for t in xml.findall(f".//{{{W_NS}}}t"):
                    if t.text == "2025, ":
                        t.text = "2026, "
                    elif t.text == "5":
                        t.text = "X"
                    elif t.text == "1, 1":
                        t.text = "X, "
                    elif t.text == "01":
                        t.text = "XX"
                    elif t.text == "-":
                        t.text = "–"
                    elif t.text == "122":
                        t.text = "XX"
                buf = etree.tostring(xml, xml_declaration=True, encoding="UTF-8", standalone="yes")
            elif item.filename == "word/footer2.xml":
                xml = etree.fromstring(buf)
                for p in xml.findall(f".//{{{W_NS}}}p"):
                    txt = "".join(t.text or "" for t in p.findall(f".//{{{W_NS}}}t"))
                    if "How to cite this paper:" in txt:
                        # Keep paragraph properties and rebuild clean APA 7 runs
                        ppr = p.find(f"{{{W_NS}}}pPr")
                        for child in list(p):
                            if child is not ppr:
                                p.remove(child)
                        def add_r(text, bold=False, italic=False, color=None, underline=False):
                            r = etree.SubElement(p, f"{{{W_NS}}}r")
                            rpr = etree.SubElement(r, f"{{{W_NS}}}rPr")
                            rf = etree.SubElement(rpr, f"{{{W_NS}}}rFonts")
                            rf.set(f"{{{W_NS}}}ascii", BODY_FONT)
                            rf.set(f"{{{W_NS}}}hAnsi", BODY_FONT)
                            if bold:
                                etree.SubElement(rpr, f"{{{W_NS}}}b")
                            if italic:
                                etree.SubElement(rpr, f"{{{W_NS}}}i")
                            if color:
                                c = etree.SubElement(rpr, f"{{{W_NS}}}color")
                                c.set(f"{{{W_NS}}}val", color)
                            if underline:
                                u = etree.SubElement(rpr, f"{{{W_NS}}}u")
                                u.set(f"{{{W_NS}}}val", "single")
                            sz = etree.SubElement(rpr, f"{{{W_NS}}}sz")
                            sz.set(f"{{{W_NS}}}val", "16")  # 8 pt matching template
                            szc = etree.SubElement(rpr, f"{{{W_NS}}}szCs")
                            szc.set(f"{{{W_NS}}}val", "16")
                            t = etree.SubElement(r, f"{{{W_NS}}}t")
                            t.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
                            t.text = text
                        add_r("How to cite this paper:", bold=True)
                        add_r(" Kayalarlıoğulları, M. Ç., & Akbaş, F. (2026). Effect of lighting and shadow setups on Otsu thresholding and the role of illumination correction in smartphone-captured printed text images: A controlled comparison. ")
                        add_r("Scientific Research Communications, X", italic=True)
                        add_r("(X), XX–XX. ")
                        add_r("https://doi.org/10.52460/src.2026.xxx", color="0563C1", underline=True)
                buf = etree.tostring(xml, xml_declaration=True, encoding="UTF-8", standalone="yes")
            zout.writestr(item, buf)


# -----------------------------------------------------------------------------
# python-docx Formatting Helpers (exact SRC Template Rules)
# -----------------------------------------------------------------------------
def set_run_font(run, name=BODY_FONT, size_pt=11, bold=None, italic=None, color_hex=None):
    run.font.name = name
    rpr = run._r.get_or_add_rPr()
    rf = rpr.find(qn("w:rFonts"))
    if rf is None:
        rf = OxmlElement("w:rFonts")
        rpr.insert(0, rf)
    rf.set(qn("w:ascii"), name)
    rf.set(qn("w:hAnsi"), name)
    rf.set(qn("w:cs"), name)
    if size_pt is not None:
        run.font.size = Pt(size_pt)
    if bold is not None:
        run.bold = bold
    if italic is not None:
        run.italic = italic
    if color_hex is not None:
        run.font.color.rgb = RGBColor.from_string(color_hex)


def add_rich_runs(p, markup: str, font_name=BODY_FONT, size_pt=11, default_bold=False):
    """Lightweight inline parser supporting **bold**, *italic*, `code`, ^sup^, and ~sub~ (never ~num)."""
    token_re = re.compile(r"(\*\*[^*]+\*\*|\*[^*]+\*|`[^`]+`|\^[^^]+\^|~[A-Za-z\*][^~\s]{0,6}~)")
    pos = 0
    for m in token_re.finditer(markup):
        if m.start() > pos:
            r = p.add_run(markup[pos : m.start()])
            set_run_font(r, font_name, size_pt, bold=default_bold or None)
        tok = m.group(0)
        if tok.startswith("**"):
            r = p.add_run(tok[2:-2])
            set_run_font(r, font_name, size_pt, bold=True)
        elif tok.startswith("*"):
            r = p.add_run(tok[1:-1])
            set_run_font(r, font_name, size_pt, bold=default_bold or None, italic=True)
        elif tok.startswith("`"):
            r = p.add_run(tok[1:-1])
            set_run_font(r, "Consolas", max(size_pt - 1.0, 8.5), bold=default_bold or None)
        elif tok.startswith("^"):
            r = p.add_run(tok[1:-1])
            set_run_font(r, font_name, size_pt, bold=default_bold or None)
            r.font.superscript = True
        elif tok.startswith("~"):
            inner = tok[1:-1]
            is_it = inner.startswith("*") and inner.endswith("*") and len(inner) > 2
            if is_it:
                inner = inner[1:-1]
            r = p.add_run(inner)
            set_run_font(r, font_name, size_pt, bold=default_bold or None, italic=is_it or None)
            r.font.subscript = True
        pos = m.end()
    if pos < len(markup):
        r = p.add_run(markup[pos:])
        set_run_font(r, font_name, size_pt, bold=default_bold or None)


def add_hyperlink(p, text: str, url: str, font_name=BODY_FONT, size_pt=11):
    part = p.part
    r_id = part.relate_to(url, "http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink", is_external=True)
    hl = OxmlElement("w:hyperlink")
    hl.set(qn("r:id"), r_id)
    new_run = OxmlElement("w:r")
    rpr = OxmlElement("w:rPr")
    rf = OxmlElement("w:rFonts")
    rf.set(qn("w:ascii"), font_name)
    rf.set(qn("w:hAnsi"), font_name)
    rpr.append(rf)
    c = OxmlElement("w:color")
    c.set(qn("w:val"), "0563C1")
    rpr.append(c)
    u = OxmlElement("w:u")
    u.set(qn("w:val"), "single")
    rpr.append(u)
    sz = OxmlElement("w:sz")
    sz.set(qn("w:val"), str(int(size_pt * 2)))
    rpr.append(sz)
    new_run.append(rpr)
    t = OxmlElement("w:t")
    t.text = text
    new_run.append(t)
    hl.append(new_run)
    p._p.append(hl)


class DocBuilder:
    def __init__(self, doc: docx.Document, insert_before_el: etree._Element, ommls: list[etree._Element]):
        self.doc = doc
        self.body = doc.element.body
        self.anchor = insert_before_el
        self.ommls = ommls
        self.eq_idx = 0

    def _move_before_anchor(self, el):
        self.body.remove(el)
        self.anchor.addprevious(el)

    def _new_p(self):
        p = self.doc.add_paragraph()
        self._move_before_anchor(p._p)
        return p

    def h1(self, title: str, numbered: bool = True):
        p = self._new_p()
        pPr = p._p.get_or_add_pPr()
        ps = OxmlElement("w:pStyle")
        ps.set(qn("w:val"), "Balk1")
        pPr.append(ps)
        if not numbered:
            np_el = OxmlElement("w:numPr")
            il = OxmlElement("w:ilvl"); il.set(qn("w:val"), "0")
            ni = OxmlElement("w:numId"); ni.set(qn("w:val"), "0")
            np_el.append(il); np_el.append(ni)
            pPr.append(np_el)
            ind = OxmlElement("w:ind")
            ind.set(qn("w:left"), "0"); ind.set(qn("w:hanging"), "0")
            pPr.append(ind)
        else:
            ind = OxmlElement("w:ind")
            ind.set(qn("w:left"), "454"); ind.set(qn("w:hanging"), "454")
            pPr.append(ind)
        sp = OxmlElement("w:spacing")
        sp.set(qn("w:before"), "360")  # 18 pt
        sp.set(qn("w:after"), "120")   # 6 pt
        sp.set(qn("w:line"), "240"); sp.set(qn("w:lineRule"), "auto")
        pPr.append(sp)
        p.alignment = WD_ALIGN_PARAGRAPH.LEFT
        p.paragraph_format.keep_with_next = True
        r = p.add_run(title)
        set_run_font(r, HEAD_FONT, 12, bold=True)
        return p

    def h2(self, title: str):
        p = self._new_p()
        pPr = p._p.get_or_add_pPr()
        ps = OxmlElement("w:pStyle")
        ps.set(qn("w:val"), "ListeParagraf")
        pPr.append(ps)
        np_el = OxmlElement("w:numPr")
        il = OxmlElement("w:ilvl"); il.set(qn("w:val"), "1")
        ni = OxmlElement("w:numId"); ni.set(qn("w:val"), "2")
        np_el.append(il); np_el.append(ni)
        pPr.append(np_el)
        ind = OxmlElement("w:ind")
        ind.set(qn("w:left"), "567"); ind.set(qn("w:hanging"), "567")
        pPr.append(ind)
        sp = OxmlElement("w:spacing")
        sp.set(qn("w:before"), "240")  # 12 pt
        sp.set(qn("w:after"), "120")   # 6 pt
        sp.set(qn("w:line"), "240"); sp.set(qn("w:lineRule"), "auto")
        pPr.append(sp)
        cs = OxmlElement("w:contextualSpacing")
        cs.set(qn("w:val"), "0")
        pPr.append(cs)
        p.alignment = WD_ALIGN_PARAGRAPH.LEFT
        p.paragraph_format.keep_with_next = True
        r = p.add_run(title)
        set_run_font(r, HEAD_FONT, 12, bold=True)
        return p

    def h3(self, title: str):
        """Unnumbered minor sub-heading (e.g., Appendix Table groups or inline label)."""
        p = self._new_p()
        p.alignment = WD_ALIGN_PARAGRAPH.LEFT
        pf = p.paragraph_format
        pf.space_before = Pt(10)
        pf.space_after = Pt(4)
        pf.line_spacing = 1.0
        pf.keep_with_next = True
        r = p.add_run(title)
        set_run_font(r, HEAD_FONT, 10.5, bold=True)
        return p

    def body_p(self, text: str, align=WD_ALIGN_PARAGRAPH.JUSTIFY, space_after=6, space_before=0):
        p = self._new_p()
        p.alignment = align
        pf = p.paragraph_format
        pf.space_before = Pt(space_before)
        pf.space_after = Pt(space_after)
        pf.line_spacing = 1.0
        add_rich_runs(p, text, BODY_FONT, 11)
        return p

    def list_item(self, text: str, label: str = ""):
        p = self._new_p()
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        pf = p.paragraph_format
        pf.left_indent = Cm(0.75)
        pf.first_line_indent = Cm(-0.45)
        pf.space_before = Pt(0)
        pf.space_after = Pt(4)
        pf.line_spacing = 1.0
        if label:
            rl = p.add_run(label + " ")
            set_run_font(rl, BODY_FONT, 11, bold=True)
        add_rich_runs(p, text, BODY_FONT, 11)
        return p

    def equation(self):
        """Exact SRC template 1x3 borderless equation table (5% | 90% | 5%)."""
        om = self.ommls[self.eq_idx]
        self.eq_idx += 1
        eq_num = self.eq_idx
        tbl = self.doc.add_table(rows=1, cols=3)
        self._move_before_anchor(tbl._tbl)
        tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
        tbl.autofit = False

        tblPr = tbl._tbl.tblPr
        tblW = tblPr.find(qn("w:tblW"))
        if tblW is None:
            tblW = OxmlElement("w:tblW"); tblPr.append(tblW)
        tblW.set(qn("w:w"), "5000"); tblW.set(qn("w:type"), "pct")
        # Remove all borders
        old_b = tblPr.find(qn("w:tblBorders"))
        if old_b is not None:
            tblPr.remove(old_b)
        tblPr.append(parse_xml(
            f'<w:tblBorders xmlns:w="{W_NS}">'
            '<w:top w:val="none" w:sz="0" w:space="0" w:color="auto"/>'
            '<w:left w:val="none" w:sz="0" w:space="0" w:color="auto"/>'
            '<w:bottom w:val="none" w:sz="0" w:space="0" w:color="auto"/>'
            '<w:right w:val="none" w:sz="0" w:space="0" w:color="auto"/>'
            '<w:insideH w:val="none" w:sz="0" w:space="0" w:color="auto"/>'
            '<w:insideV w:val="none" w:sz="0" w:space="0" w:color="auto"/>'
            '</w:tblBorders>'
        ))
        # Exact grid widths from template (9070 twips = 16.0 cm)
        old_grid = tbl._tbl.find(qn("w:tblGrid"))
        if old_grid is not None:
            tbl._tbl.remove(old_grid)
        tbl._tbl.insert(1, parse_xml(
            f'<w:tblGrid xmlns:w="{W_NS}">'
            '<w:gridCol w:w="453"/><w:gridCol w:w="8163"/><w:gridCol w:w="454"/>'
            '</w:tblGrid>'
        ))
        widths_pct = ("250", "4500", "250")
        row = tbl.rows[0]
        for ci, cell in enumerate(row.cells):
            cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            tcPr = cell._tc.get_or_add_tcPr()
            old_w = tcPr.find(qn("w:tcW"))
            if old_w is not None:
                tcPr.remove(old_w)
            tw = OxmlElement("w:tcW"); tw.set(qn("w:w"), widths_pct[ci]); tw.set(qn("w:type"), "pct")
            tcPr.append(tw)
            tcMar = parse_xml(
                f'<w:tcMar xmlns:w="{W_NS}">'
                '<w:top w:w="40" w:type="dxa"/><w:bottom w:w="40" w:type="dxa"/>'
                '<w:left w:w="0" w:type="dxa"/><w:right w:w="0" w:type="dxa"/>'
                '</w:tcMar>'
            )
            tcPr.append(tcMar)
            p = cell.paragraphs[0]
            p.paragraph_format.space_before = Pt(2)
            p.paragraph_format.space_after = Pt(2)
            p.paragraph_format.line_spacing = 1.0
        row.cells[1].paragraphs[0]._p.append(copy.deepcopy(om))
        p_num = row.cells[2].paragraphs[0]
        p_num.alignment = WD_ALIGN_PARAGRAPH.CENTER
        rn = p_num.add_run(f"({eq_num})")
        set_run_font(rn, BODY_FONT, 10.5)

        # Compact vertical spacer matching template
        sp = self._new_p()
        sp.paragraph_format.space_before = Pt(0)
        sp.paragraph_format.space_after = Pt(4)
        sp.paragraph_format.line_spacing = 1.0

    def table_caption(self, label: str, text: str):
        p = self._new_p()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        pf = p.paragraph_format
        pf.space_before = Pt(8)
        pf.space_after = Pt(4)
        pf.line_spacing = 1.0
        pf.keep_with_next = True
        r1 = p.add_run(f"{label}. ")
        set_run_font(r1, BODY_FONT, 11, bold=True)
        add_rich_runs(p, text, BODY_FONT, 11)
        return p

    def add_src_table(
        self,
        headers: list[str],
        rows: list[list[str]],
        col_widths_pct: list[int] | None = None,
        col_aligns: list[str] | None = None,
        font_pt: float = 9.5,
        group_size: int | None = None,
        shade_hex: str = "F3F5F8",
        cell_pad_y: int = 42,
    ):
        """Classic SRC 3-horizontal-line academic table with Book Antiqua 9-10 pt."""
        ncols = len(headers)
        if col_widths_pct is None:
            w_each = 5000 // ncols
            col_widths_pct = [w_each] * ncols
            col_widths_pct[-1] += 5000 - sum(col_widths_pct)
        else:
            s = sum(col_widths_pct)
            col_widths_pct = [round(w * 5000 / s) for w in col_widths_pct]
            col_widths_pct[-1] += 5000 - sum(col_widths_pct)
        if col_aligns is None:
            col_aligns = ["left"] + ["center"] * (ncols - 1)

        tbl = self.doc.add_table(rows=1 + len(rows), cols=ncols)
        self._move_before_anchor(tbl._tbl)
        tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
        tbl.autofit = False

        tblPr = tbl._tbl.tblPr
        tblW = tblPr.find(qn("w:tblW"))
        if tblW is None:
            tblW = OxmlElement("w:tblW"); tblPr.append(tblW)
        tblW.set(qn("w:w"), "5000"); tblW.set(qn("w:type"), "pct")
        # Clear default table borders
        old_b = tblPr.find(qn("w:tblBorders"))
        if old_b is not None:
            tblPr.remove(old_b)
        tblPr.append(parse_xml(
            f'<w:tblBorders xmlns:w="{W_NS}">'
            '<w:top w:val="single" w:sz="8" w:space="0" w:color="000000"/>'
            '<w:left w:val="none" w:sz="0" w:space="0" w:color="auto"/>'
            '<w:bottom w:val="single" w:sz="8" w:space="0" w:color="000000"/>'
            '<w:right w:val="none" w:sz="0" w:space="0" w:color="auto"/>'
            '<w:insideH w:val="none" w:sz="0" w:space="0" w:color="auto"/>'
            '<w:insideV w:val="none" w:sz="0" w:space="0" w:color="auto"/>'
            '</w:tblBorders>'
        ))
        tbl_layout = OxmlElement("w:tblLayout")
        tbl_layout.set(qn("w:type"), "fixed")
        tblPr.append(tbl_layout)

        # Exact twip grid (total 9072 twips = 16.0 cm content width)
        old_grid = tbl._tbl.find(qn("w:tblGrid"))
        if old_grid is not None:
            tbl._tbl.remove(old_grid)
        grid = OxmlElement("w:tblGrid")
        for wp in col_widths_pct:
            gc = OxmlElement("w:gridCol")
            gc.set(qn("w:w"), str(round(9072 * wp / 5000)))
            grid.append(gc)
        tbl._tbl.insert(1, grid)

        align_map = {
            "left": WD_ALIGN_PARAGRAPH.LEFT,
            "center": WD_ALIGN_PARAGRAPH.CENTER,
            "right": WD_ALIGN_PARAGRAPH.RIGHT,
        }

        def style_cell(cell, text, is_hdr, row_idx, col_idx, shaded=False):
            cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            tcPr = cell._tc.get_or_add_tcPr()
            old_w = tcPr.find(qn("w:tcW"))
            if old_w is not None:
                tcPr.remove(old_w)
            tw = OxmlElement("w:tcW"); tw.set(qn("w:w"), str(col_widths_pct[col_idx])); tw.set(qn("w:type"), "pct")
            tcPr.append(tw)
            tcMar = parse_xml(
                f'<w:tcMar xmlns:w="{W_NS}">'
                f'<w:top w:w="{cell_pad_y}" w:type="dxa"/><w:bottom w:w="{cell_pad_y}" w:type="dxa"/>'
                '<w:left w:w="65" w:type="dxa"/><w:right w:w="65" w:type="dxa"/>'
                '</w:tcMar>'
            )
            tcPr.append(tcMar)
            if is_hdr:
                tcPr.append(parse_xml(
                    f'<w:tcBorders xmlns:w="{W_NS}">'
                    '<w:top w:val="single" w:sz="8" w:space="0" w:color="000000"/>'
                    '<w:bottom w:val="single" w:sz="6" w:space="0" w:color="000000"/>'
                    '</w:tcBorders>'
                ))
            elif row_idx == len(rows) - 1:
                tcPr.append(parse_xml(
                    f'<w:tcBorders xmlns:w="{W_NS}">'
                    '<w:bottom w:val="single" w:sz="8" w:space="0" w:color="000000"/>'
                    '</w:tcBorders>'
                ))
            if shaded:
                shd = OxmlElement("w:shd")
                shd.set(qn("w:val"), "clear"); shd.set(qn("w:color"), "auto"); shd.set(qn("w:fill"), shade_hex)
                tcPr.append(shd)
            p = cell.paragraphs[0]
            p.alignment = align_map[col_aligns[col_idx]]
            pf = p.paragraph_format
            pf.space_before = Pt(0)
            pf.space_after = Pt(0)
            pf.line_spacing = 1.0
            add_rich_runs(p, text, BODY_FONT, font_pt, default_bold=is_hdr)

        # Header row + repeat across pages
        hdr_row = tbl.rows[0]
        trPr = hdr_row._tr.get_or_add_trPr()
        trPr.append(OxmlElement("w:tblHeader"))
        trPr.append(OxmlElement("w:cantSplit"))
        for ci, htxt in enumerate(headers):
            style_cell(hdr_row.cells[ci], htxt, True, -1, ci, shaded=False)

        for ri, rvals in enumerate(rows):
            row = tbl.rows[ri + 1]
            rPr = row._tr.get_or_add_trPr()
            rPr.append(OxmlElement("w:cantSplit"))
            shaded = bool(group_size and ((ri // group_size) % 2 == 1))
            for ci, val in enumerate(rvals):
                style_cell(row.cells[ci], str(val), False, ri, ci, shaded=shaded)

        sp = self._new_p()
        sp.paragraph_format.space_before = Pt(0)
        sp.paragraph_format.space_after = Pt(4)
        sp.paragraph_format.line_spacing = 1.0
        return tbl

    def figure(self, img_path: Path, width_cm: float, label: str, caption: str):
        p_img = self._new_p()
        p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_img.paragraph_format.space_before = Pt(8)
        p_img.paragraph_format.space_after = Pt(3)
        p_img.paragraph_format.line_spacing = 1.0
        p_img.paragraph_format.keep_with_next = True
        r = p_img.add_run()
        r.add_picture(str(img_path), width=Cm(width_cm))

        p_cap = self._new_p()
        p_cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_cap.paragraph_format.space_before = Pt(0)
        p_cap.paragraph_format.space_after = Pt(8)
        p_cap.paragraph_format.line_spacing = 1.0
        r1 = p_cap.add_run(f"{label}. ")
        set_run_font(r1, BODY_FONT, 10.5, bold=True)
        add_rich_runs(p_cap, caption, BODY_FONT, 10.5)

    def page_break(self):
        p = self._new_p()
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(0)
        r = p.add_run()
        br = OxmlElement("w:br")
        br.set(qn("w:type"), "page")
        r._r.append(br)

    def reference_entry(self, parts: list[tuple[str, str]], doi_url: str | None = None):
        """APA 7th edition entry with 1.3 cm (737 twips) hanging indent."""
        p = self._new_p()
        p.alignment = WD_ALIGN_PARAGRAPH.LEFT
        pf = p.paragraph_format
        pf.left_indent = Cm(1.3)
        pf.first_line_indent = Cm(-1.3)
        pf.space_before = Pt(0)
        pf.space_after = Pt(4)
        pf.line_spacing = 1.0
        for kind, txt in parts:
            r = p.add_run(txt)
            set_run_font(r, BODY_FONT, 10.5, italic=(kind == "i"))
        if doi_url:
            add_hyperlink(p, doi_url, doi_url, BODY_FONT, 10.5)


# -----------------------------------------------------------------------------
# APA 7th Edition References (all 27 works from references.bib, alphabetized)
# -----------------------------------------------------------------------------
REFERENCES_APA7: list[tuple[list[tuple[str, str]], str | None]] = [
    ([("n", "Bako, S., Darabi, S., Shechtman, E., Wang, J., Sunkavalli, K., & Sen, P. (2017). Removing shadows from images of documents. In "), ("i", "Computer Vision – ACCV 2016"), ("n", " (Lecture Notes in Computer Science, Vol. 10113, pp. 173–183). Springer. ")], "https://doi.org/10.1007/978-3-319-54187-7_12"),
    ([("n", "Bloechle, J.-L., Hennebert, J., & Gisler, C. (2024). ZigZag: A robust adaptive approach to non-uniformly illuminated document image binarization. In "), ("i", "Proceedings of the ACM Symposium on Document Engineering 2024 (DocEng '24)"), ("n", " (pp. 1–10). ACM. ")], "https://doi.org/10.1145/3685650.3685661"),
    ([("n", "Bradley, D., & Roth, G. (2007). Adaptive thresholding using the integral image. "), ("i", "Journal of Graphics Tools, 12"), ("n", "(2), 13–21. ")], "https://doi.org/10.1080/2151237X.2007.10129236"),
    ([("n", "Calvo-Zaragoza, J., & Gallego, A.-J. (2019). A selectional auto-encoder approach for document image binarization. "), ("i", "Pattern Recognition, 86"), ("n", ", 37–47. ")], "https://doi.org/10.1016/j.patcog.2018.08.011"),
    ([("n", "Chaves, G. P., Vieira, T., de F. P. e Silva, G., Lins, R. D., & Simske, S. J. (2025). Binarizing photographed document images 2025: Quality, time and space assessment. In "), ("i", "Proceedings of the 2025 ACM Symposium on Document Engineering (DocEng '25)"), ("n", " (pp. 1–10). ACM. ")], "https://doi.org/10.1145/3704268.3758318"),
    ([("n", "Efron, B. (1979). Bootstrap methods: Another look at the jackknife. "), ("i", "The Annals of Statistics, 7"), ("n", "(1), 1–26. ")], "https://doi.org/10.1214/aos/1176344552"),
    ([("n", "Evangelidis, G. D., & Psarakis, E. Z. (2008). Parametric image alignment using enhanced correlation coefficient maximization. "), ("i", "IEEE Transactions on Pattern Analysis and Machine Intelligence, 30"), ("n", "(10), 1858–1865. ")], "https://doi.org/10.1109/TPAMI.2008.113"),
    ([("n", "Fischler, M. A., & Bolles, R. C. (1981). Random sample consensus: A paradigm for model fitting with applications to image analysis and automated cartography. "), ("i", "Communications of the ACM, 24"), ("n", "(6), 381–395. ")], "https://doi.org/10.1145/358669.358692"),
    ([("n", "Gao, D., Liu, W., Chen, S., Qiu, J., Mei, X., & Wang, B. (2025). Document image shadow removal based on illumination correction method. "), ("i", "Algorithms, 18"), ("n", "(8), 468. ")], "https://doi.org/10.3390/a18080468"),
    ([("n", "Gatos, B., Ntirogiannis, K., & Pratikakis, I. (2009). ICDAR 2009 document image binarization contest (DIBCO 2009). In "), ("i", "2009 10th International Conference on Document Analysis and Recognition (ICDAR)"), ("n", " (pp. 1375–1382). IEEE. ")], "https://doi.org/10.1109/ICDAR.2009.246"),
    ([("n", "Gatos, B., Pratikakis, I., & Perantonis, S. J. (2006). Adaptive degraded document image binarization. "), ("i", "Pattern Recognition, 39"), ("n", "(3), 317–327. ")], "https://doi.org/10.1016/j.patcog.2005.09.010"),
    ([("n", "Gonzalez, R. C., & Woods, R. E. (2018). "), ("i", "Digital image processing"), ("n", " (4th ed.). Pearson.")], None),
    ([("n", "Hodges, J. L., & Lehmann, E. L. (1963). Estimates of location based on rank tests. "), ("i", "The Annals of Mathematical Statistics, 34"), ("n", "(2), 598–611. ")], "https://doi.org/10.1214/aoms/1177704172"),
    ([("n", "Jung, S., Hasan, M. A., & Kim, C. (2019). Water-filling: An efficient algorithm for digitized document shadow removal. In "), ("i", "Computer Vision – ACCV 2018"), ("n", " (Lecture Notes in Computer Science, Vol. 11363, pp. 398–414). Springer. ")], "https://doi.org/10.1007/978-3-030-20887-5_25"),
    ([("n", "Kittler, J., & Illingworth, J. (1985). On threshold selection using clustering criteria. "), ("i", "IEEE Transactions on Systems, Man, and Cybernetics, SMC-15"), ("n", "(5), 652–655. ")], "https://doi.org/10.1109/TSMC.1985.6313443"),
    ([("n", "Lowe, D. G. (2004). Distinctive image features from scale-invariant keypoints. "), ("i", "International Journal of Computer Vision, 60"), ("n", "(2), 91–110. ")], "https://doi.org/10.1023/B:VISI.0000029664.99615.94"),
    ([("n", "Lu, H., Kot, A. C., & Shi, Y. Q. (2004). Distance-reciprocal distortion measure for binary document images. "), ("i", "IEEE Signal Processing Letters, 11"), ("n", "(2), 228–231. ")], "https://doi.org/10.1109/LSP.2003.821748"),
    ([("n", "Lu, S., Su, B., & Tan, C. L. (2010). Document image binarization using background estimation and stroke edges. "), ("i", "International Journal on Document Analysis and Recognition (IJDAR), 13"), ("n", "(4), 303–314. ")], "https://doi.org/10.1007/s10032-010-0130-8"),
    ([("n", "Niblack, W. (1986). "), ("i", "An introduction to digital image processing"), ("n", ". Prentice-Hall.")], None),
    ([("n", "Otsu, N. (1979). A threshold selection method from gray-level histograms. "), ("i", "IEEE Transactions on Systems, Man, and Cybernetics, 9"), ("n", "(1), 62–66. ")], "https://doi.org/10.1109/TSMC.1979.4310076"),
    ([("n", "Pratikakis, I., Zagoris, K., Karagiannis, X., Tsochatzidis, L., Mondal, T., & Marthot-Santaniello, I. (2019). ICDAR 2019 competition on document image binarization (DIBCO 2019). In "), ("i", "2019 International Conference on Document Analysis and Recognition (ICDAR)"), ("n", " (pp. 1547–1556). IEEE. ")], "https://doi.org/10.1109/ICDAR.2019.00249"),
    ([("n", "Sauvola, J., & Pietikäinen, M. (2000). Adaptive document image binarization. "), ("i", "Pattern Recognition, 33"), ("n", "(2), 225–236. ")], "https://doi.org/10.1016/S0031-3203(99)00055-2"),
    ([("n", "Sezgin, M., & Sankur, B. (2004). Survey over image thresholding techniques and quantitative performance evaluation. "), ("i", "Journal of Electronic Imaging, 13"), ("n", "(1), 146–165. ")], "https://doi.org/10.1117/1.1631315"),
    ([("n", "Smith, R. (2007). An overview of the Tesseract OCR engine. In "), ("i", "Ninth International Conference on Document Analysis and Recognition (ICDAR 2007)"), ("n", " (pp. 629–633). IEEE. ")], "https://doi.org/10.1109/ICDAR.2007.4376991"),
    ([("n", "Souibgui, M. A., & Kessentini, Y. (2022). DE-GAN: A conditional generative adversarial network for document enhancement. "), ("i", "IEEE Transactions on Pattern Analysis and Machine Intelligence, 44"), ("n", "(3), 1180–1191. ")], "https://doi.org/10.1109/TPAMI.2020.3022406"),
    ([("n", "Wilcoxon, F. (1945). Individual comparisons by ranking methods. "), ("i", "Biometrics Bulletin, 1"), ("n", "(6), 80–83. ")], "https://doi.org/10.2307/3001968"),
    ([("n", "Wolf, C., & Jolion, J.-M. (2004). Extraction and recognition of artificial text in multimedia documents. "), ("i", "Pattern Analysis and Applications, 6"), ("n", "(4), 309–326. ")], "https://doi.org/10.1007/s10044-003-0197-7"),
]


# -----------------------------------------------------------------------------
# Main Assembly
# -----------------------------------------------------------------------------
def assemble_docx(data: dict, fig_paths: dict[str, Path], ommls: list[etree._Element]):
    print("[4/5] Assembling dergiword.docx from official SRC template...")
    with tempfile.TemporaryDirectory() as td:
        patched_tpl = Path(td) / "tpl_patched.docx"
        patch_template_zip(TEMPLATE_DOCX, patched_tpl)
        doc = docx.Document(str(patched_tpl))
        body = doc.element.body

        # --- Page 1 Section 0: Title, Authors (keep ORCID drawings), Affiliation ---
        p_title = docx.text.paragraph.Paragraph(body[1], doc)
        for r in list(p_title._p.findall(qn("w:r"))):
            p_title._p.remove(r)
        rt = p_title.add_run(
            "Effect of Lighting and Shadow Setups on Otsu Thresholding and the Role of "
            "Illumination Correction in Smartphone-Captured Printed Text Images: A Controlled Comparison"
        )
        set_run_font(rt, HEAD_FONT, 16, bold=False)

        # Extract the two original inline ORCID icon runs from body[3]
        orig_author_runs = body[3].findall(qn("w:r"))
        orcid_draw_1 = copy.deepcopy(orig_author_runs[5])
        orcid_draw_2 = copy.deepcopy(orig_author_runs[14])
        p_auth = docx.text.paragraph.Paragraph(body[3], doc)
        for r in list(p_auth._p.findall(qn("w:r"))):
            p_auth._p.remove(r)
        for text, sup in [
            ("Mehmet Çağdaş Kayalarlıoğulları", False),
            ("1", True),
            ("*", False),
            (" ", False),
        ]:
            ra = p_auth.add_run(text)
            set_run_font(ra, HEAD_FONT, 11)
            if sup:
                ra.font.superscript = True
        p_auth._p.append(orcid_draw_1)
        for text, sup in [(", Furkan Akbaş", False), ("1", True), (" ", False)]:
            ra = p_auth.add_run(text)
            set_run_font(ra, HEAD_FONT, 11)
            if sup:
                ra.font.superscript = True
        p_auth._p.append(orcid_draw_2)

        p_aff = docx.text.paragraph.Paragraph(body[5], doc)
        for r in list(p_aff._p.findall(qn("w:r"))):
            p_aff._p.remove(r)
        r1 = p_aff.add_run("1")
        set_run_font(r1, HEAD_FONT, 9); r1.font.superscript = True
        r2 = p_aff.add_run(
            "İzmir Kâtip Çelebi University, Graduate School of Natural and Applied Sciences, "
            "Department of Software Engineering, 35620, İzmir, Türkiye"
        )
        set_run_font(r2, HEAD_FONT, 9)

        # Remove unused second Delft affiliation paragraph (body[6])
        body.remove(body[6])
        # Note: indices after 6 shift down by 1! Locate elements robustly by text instead.

        def find_p(substr: str):
            for el in body:
                if el.tag == qn("w:p"):
                    txt = "".join(t.text or "" for t in el.findall(f".//{{{W_NS}}}t"))
                    if substr in txt:
                        return el
            raise KeyError(f"Template paragraph not found: {substr}")

        def replace_p_text(el, new_text: str, font_name=HEAD_FONT, size_pt=8.0, bold=None, justify=False):
            p = docx.text.paragraph.Paragraph(el, doc)
            for r in list(el.findall(qn("w:r"))):
                el.remove(r)
            rn = p.add_run(new_text)
            set_run_font(rn, font_name, size_pt, bold=bold)
            if justify:
                p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY

        # --- Page 1 Section 1 Left Column ---
        replace_p_text(find_p("mehmet.cevik@ikcu.edu.tr"), "cagdaskaya@hotmail.com", HEAD_FONT, 8.0)
        replace_p_text(find_p("Received:"), "Received: [Day Month Year]", HEAD_FONT, 8.0)
        replace_p_text(find_p("Accepted:"), "Accepted: [Day Month Year]", HEAD_FONT, 8.0)
        replace_p_text(find_p("Published:"), "Published: [Day Month Year]", HEAD_FONT, 8.0)

        # 5 specific keywords (clone 4th keyword paragraph for the 5th)
        kw_els = [
            find_p("Engineering"),
            find_p("Technology"),
            find_p("Applied sciences"),
            find_p("Architecture"),
        ]
        kw_list = [
            "Document binarization",
            "Illumination correction",
            "Otsu thresholding",
            "Local thresholding",
            "Optical character recognition",
        ]
        for el, kw in zip(kw_els, kw_list[:4]):
            replace_p_text(el, kw, HEAD_FONT, 8.0)
        kw5_el = copy.deepcopy(kw_els[3])
        replace_p_text(kw5_el, kw_list[4], HEAD_FONT, 8.0)
        kw_els[3].addnext(kw5_el)

        # --- Page 1 Section 1 Right Column: Single-paragraph Abstract (150–300 words) ---
        abstract_text = (
            "This controlled study evaluates how lighting and shadow setups affect global Otsu thresholding "
            "in smartphone-captured printed text images and examines the contribution of illumination "
            "correction to pixel segmentation and mask-independent optical character recognition (OCR). "
            "Ten printed A4 pages were captured with a single smartphone (iPhone 11) in a fixed perpendicular "
            "setup under balanced light, low-light soft shadow, and sharp half-page shadow (30 images). "
            "Five methods (Otsu, additive local mean, Sauvola, and Gaussian- or morphological-closing-corrected "
            "Otsu) were tuned on two development pages and evaluated on eight test pages (24 images; n = 8, "
            "exploratory analysis) using fixed shadow-boundary region-of-interest (ROI) F1 against "
            "automatically generated reference masks (2D polynomial flattening + Otsu) and full-text-body "
            "dictionary-disabled Tesseract 5.4.0 Character Error Rate (CER), including a grayscale baseline "
            "and a reference-free single-image OCR check under the same fixed setup. Global Otsu mean F1 "
            "dropped from 0.918 (balanced) to 0.493 (soft) and 0.338 (sharp shadow). Full-resolution Gaussian "
            "correction raised F1 to 0.991, 0.932, and 0.905, outperforming Otsu on 8/8 pages under both "
            "shadows (balanced median gain +0.017 against the automatic reference; mean driven by one "
            "low-density page, S05). Under soft/sharp shadows, CER fell from 63.03%/44.93% (grayscale) and "
            "59.45%/46.00% (Otsu) to 2.18%/2.09% (Gaussian) and 2.26%/1.52% (local mean), with the same 8/8 "
            "reduction in the reference-free check (57.93%/44.92% to 1.96%/2.50%), while OCR differences "
            "among improved methods did not separate statistically in exploratory tests. In OpenCV 5.0 on a "
            "24-thread desktop CPU, in-memory runtimes averaged 7.6 ms (local mean), 58.4 ms (1/4-scale "
            "Gaussian, matching full-resolution F1 to three decimals), 60.9 ms (morphological closing), and "
            "544.3 ms (full-resolution Gaussian). Under sharp shadow, local mean (0.941) and Sauvola (0.929) "
            "surpassed illumination-corrected Otsu (0.905–0.907) on 8/8 pages, whereas improved-method OCR "
            "differences (including single-image spikes on tight/semi-tight layouts) varied across pages "
            "without overall superiority."
        )
        abs_wc = len(abstract_text.split())
        assert 150 <= abs_wc <= 300, f"Abstract word count {abs_wc} outside SRC 150–300 limit!"
        print(f"      Abstract word count: {abs_wc} (SRC limit: 150–300) OK")

        abs_el = find_p("The abstract must clearly emphasize")
        replace_p_text(abs_el, abstract_text, BODY_FONT, 10.0, justify=True)

        # --- Remove template body elements after the Abstract horizontal rule ---
        abs_idx = list(body).index(abs_el)
        # abs_idx + 1 is the horizontal rule under Abstract; delete from abs_idx + 2 to -2
        to_remove = list(body)[abs_idx + 2 : -1]
        for el in to_remove:
            body.remove(el)
        final_sectPr = body[-1]

        b = DocBuilder(doc, final_sectPr, ommls)

        # =====================================================================
        # 1. INTRODUCTION
        # =====================================================================
        b.h1("Introduction")
        b.body_p(
            "With the widespread availability of high-resolution smartphone cameras, book pages, lecture "
            "notes, receipts, and printed forms can be digitized with mobile devices alongside "
            "traditional desktop scanners. To produce searchable text, archive documents, or supply clean "
            "inputs to optical character recognition (OCR) systems, a common preprocessing step is text "
            "segmentation (*binarization*), which separates ink pixels (foreground) from paper (background; "
            "Gonzalez & Woods, 2018; Sezgin & Sankur, 2004)."
        )
        b.body_p(
            "Under uniform illumination and high contrast, a single global threshold can perform effectively; "
            "however, performance depends strongly on paper and imaging conditions (Otsu, 1979; Sezgin & "
            "Sankur, 2004). In smartphone-captured document photographs, lighting direction and occlusion by "
            "a hand or phone body frequently cause pronounced illumination non-uniformity across the page "
            "(Bako et al., 2017; Jung et al., 2019). When a shadow falls across half of a page, the gray "
            "level of shadowed white paper decreases toward—or even below—that of illuminated black ink. "
            "Applying a single global threshold to such an image either misclassifies large regions of "
            "shadowed paper as ink or, when lowered, erodes thin strokes in the illuminated region (Sezgin "
            "& Sankur, 2004; Gonzalez & Woods, 2018)."
        )
        b.body_p(
            "The objective of this study is to quantitatively measure how controlled lighting and shadow "
            "setups affect global Otsu thresholding in smartphone-captured printed text images and how "
            "pre-thresholding illumination correction mitigates degradation in both pixel-level segmentation "
            "and mask-independent full-text-body OCR accuracy across 10 original printed pages with diverse "
            "typographic layouts. Three research questions are addressed: *(1) On fixed shadow-boundary "
            "regions of interest (ROIs), does division normalization based on background estimation improve "
            "global Otsu pixel F1 over uncorrected Otsu? (2) Does this correction reduce full-text-body OCR "
            "Character Error Rate (CER) relative to both uncorrected Otsu and direct grayscale Tesseract "
            "input? (3) How does illumination-corrected Otsu compare with additive local mean and Sauvola "
            "adaptive thresholding in pixel F1 and CER?*"
        )
        b.body_p(
            "The contributions of this study are: (i) a controlled 30-image dataset comprising the same 10 "
            "original printed pages captured under three lighting setups, aligned to sub-pixel precision with "
            "pixel-level reference masks; (ii) an evaluation protocol separating development and "
            "test pages—excluding test pages from hyperparameter tuning—and supported by paired exploratory statistical analyses; and (iii) a quantitative "
            "comparison of Gaussian and morphological-closing illumination correction against global Otsu, "
            "direct grayscale OCR, and local thresholding (additive local mean and Sauvola) across "
            "pixel/DIBCO metrics, reference-mask-independent OCR (CER/WER), and runtime. Illumination "
            "correction is not claimed as a novel algorithm; rather, the core contribution is a controlled, "
            "reproducible comparative evaluation on matched captures of identical printed pages."
        )

        # =====================================================================
        # 2. LITERATURE REVIEW
        # =====================================================================
        b.h1("Literature Review")
        b.body_p(
            "Document image binarization is broadly grouped into global thresholding, local adaptive "
            "thresholding, and preprocessing-based illumination correction (Gonzalez & Woods, 2018). Among "
            "global approaches, Otsu thresholding selects a single threshold maximizing between-class "
            "variance (Otsu, 1979); however, when illumination varies across a page, a single threshold "
            "becomes inadequate."
        )
        b.body_p(
            "To address this limitation, local adaptive thresholding methods compute thresholds from "
            "neighborhood statistics. Niblack (1986) and Sauvola and Pietikäinen (2000) use local mean and "
            "standard deviation, while Wolf and Jolion (2004) normalize local contrast by the global minimum "
            "intensity for low-contrast text, and Bradley and Roth (2007) employ integral images for fast "
            "percentage-based local mean thresholding. Nevertheless, local methods depend on window size "
            "and sensitivity parameters, and some (e.g., Niblack) can amplify noise on uniform backgrounds "
            "(Sauvola & Pietikäinen, 2000; Sezgin & Sankur, 2004). Sezgin and Sankur (2004) surveyed "
            "thresholding methods comprehensively, highlighting how improper thresholds cause broken or "
            "merged characters depending on document degradation. For standardized evaluation using F1, "
            "PSNR, and Distance Reciprocal Distortion (DRD), the Document Image Binarization Contest "
            "(DIBCO) series provides the primary benchmark framework (Gatos et al., 2009; Lu et al., 2004; "
            "Pratikakis et al., 2019)."
        )
        b.body_p(
            "Rather than relying solely on thresholding, many methods explicitly model uneven illumination "
            "and shadows as a preprocessing stage. Gatos et al. (2006) combined Wiener filtering, coarse "
            "foreground separation, and background surface estimation for degraded documents. Lu et al. "
            "(2010) applied iterative polynomial smoothing to estimate background intensity before using "
            "stroke edges for segmentation. For sharp-edged shadows in camera-captured documents, Bako et "
            "al. (2017) derived shadow maps from local-to-global background ratios, noting occasional "
            "boundary artifacts. Jung et al. (2019) introduced an efficient diffusion-based water-filling "
            "algorithm for shadow removal. More recently, deep learning methods—including selectional "
            "auto-encoders (Calvo-Zaragoza & Gallego, 2019), conditional generative adversarial networks "
            "(DE-GAN; Souibgui & Kessentini, 2022), and attention-based dark illumination correction "
            "networks (DICNet; Gao et al., 2025)—have achieved strong performance. Recent work has also "
            "assessed photographed-document binarization across quality, time, and space (Chaves et al., "
            "2025) and introduced fast OCR-oriented adaptive approaches for unevenly illuminated captures "
            "(Bloechle et al., 2024)."
        )
        b.body_p(
            "Background estimation via Gaussian or morphological filtering followed by division "
            "normalization (flat-field correction) is a classical image-processing technique (Gonzalez & "
            "Woods, 2018). Deep learning models are excluded here because of their training requirements and "
            "our focus on training-free classical baselines. Rather than proposing a new algorithm, this "
            "study compares these training-free classical baselines across pixel/DIBCO metrics, "
            "mask-independent OCR, and runtime on matched smartphone captures of identical printed pages "
            "using a reproducible protocol."
        )

        # =====================================================================
        # 3. MATERIALS AND METHODS
        # =====================================================================
        b.h1("Materials and Methods")

        b.h2("Dataset and Capture Protocol")
        b.body_p(
            "Ten original A4 printed text pages (S01–S10) representing diverse typographic challenges were "
            "prepared. To standardize content across pages and suppress dictionary-based language bias, "
            "standard *Lorem ipsum* text was used, systematically varying typeface (Serif / Sans-Serif), "
            "font size (9–15 pt), line/character spacing (tight, semi-tight, normal, wide), and "
            "bold/italic emphasis (Table 1). Pages were printed single-sided at 100% scale in **Standard** "
            "quality, **Grayscale** mode (black ink only), on plain white A4 paper (210 × 297 mm) using an "
            "**Epson L3550** printer, backed by blank white A4 sheets during capture to prevent show-through."
        )

        b.table_caption("Table 1", "Structural specifications of the 10 printed test pages.")
        t1_rows = [
            ["S01", "Serif (Times New Roman)", "12 pt", "Normal", "Baseline reference (development set)"],
            ["S02", "Serif (Times New Roman)", "9 pt", "Normal", "Small font / thin strokes (development set)"],
            ["S03", "Serif (Times New Roman)", "15 pt", "Normal", "Large font test"],
            ["S04", "Serif (Times New Roman)", "11 pt", "Tight", "Narrow line and character spacing"],
            ["S05", "Serif (Times New Roman)", "12 pt", "Wide", "Low ink ratio (high background)"],
            ["S06", "Sans-Serif (Arial)", "11 pt", "Normal", "Uniform stroke width"],
            ["S07", "Sans-Serif (Arial)", "9.5 pt", "Tight", "Small, dense text"],
            ["S08", "Serif (Georgia, Italic)", "11 pt", "Normal", "Thin slanted strokes"],
            ["S09", "Serif (Cambria, Headings)", "11 pt", "Semi-tight", "Mixed bold/normal stroke widths"],
            ["S10", "Mixed (Serif / Sans-Serif)", "9, 11, 14 pt", "Mixed", "Multi-size blocks (9 pt Times New Roman, 11 pt Arial, 14 pt Georgia)"],
        ]
        b.add_src_table(
            ["Page ID", "Typeface", "Size", "Line/Char Spacing", "Feature / Experimental Role"],
            t1_rows,
            col_widths_pct=[10, 28, 12, 16, 34],
            col_aligns=["center", "left", "center", "center", "left"],
            font_pt=9.5,
        )

        b.body_p(
            "Images were captured using an **iPhone 11** smartphone camera (3024 × 4032 pixels, 12 MP, "
            "*f*/1.8, flash off) mounted in a fixed setup perpendicular to the page. The frame included the "
            "printed text body, a top page-ID header strip, and partial outer margins while keeping the "
            "shadow-casting object outside the frame; the header strip and outer margins were cropped after "
            "alignment (Section 3.2). To reflect realistic mobile capture, automatic exposure (EXIF "
            "`ExposureMode = 0`) and automatic white balance (EXIF `WhiteBalance = 0`) were left enabled. "
            "Each page was captured under three lighting setups (10 × 3 = 30 images):"
        )
        b.list_item(
            "Uniform high indoor illumination serving as the reference condition (EXIF: ISO 50–64, shutter 1/100 s).",
            "1. Balanced Light:",
        )
        b.list_item(
            "Reduced ambient light producing a smooth left-to-right gradient with a high relative intensity "
            "ratio (EXIF: ISO 800–1000, shutter 1/17–1/20 s; the 12.5–20× ISO increase and 5–6× longer "
            "exposure confirm genuinely low ambient illumination, meaning the soft gradient is confounded "
            "with high-ISO low-light noise).",
            "2. Soft / Gradient Shadow (Low Light):",
        )
        b.list_item(
            "High-contrast setup with approximately half the page directly illuminated and the other half "
            "under a dark, sharp-edged shadow (EXIF: ISO 80–125, shutter 1/50 s).",
            "3. Sharp Half-Page Shadow:",
        )
        b.body_p(
            "These setups represent three realistic lighting conditions in which overall brightness and "
            "shadow profile co-vary rather than isolating shadow-edge sharpness alone; therefore, "
            "differences between soft and sharp shadow results cannot be attributed solely to edge sharpness."
        )
        b.body_p(
            "To avoid extra recompression from messaging apps, images were transferred directly from the "
            "device as original HEIC files and converted at full resolution to high-quality Q95 JPEG to "
            "reflect standard mobile transfer workflows and balance compatibility with file size (instead "
            "of lossless PNG/TIFF); this re-encoding may introduce minor additional compression loss. "
            "Table 2 summarizes the central text-body background (BG) luminance statistics estimated with a "
            "large-scale Gaussian filter (individual measurements for all 30 images appear in Appendix A, "
            "Table 8). Figure 1 illustrates the cropped S01 captures, fixed ROI location, and reference "
            "mask overlay. Although balanced light and soft shadow have similar absolute BG ranges (74.6 "
            "and 76.0), the low overall brightness yields a much higher relative BG ratio in soft shadow "
            "(2.56 vs. 1.54), rising to 4.67 under sharp shadow."
        )

        # Live Table 2
        mf = data["manifest"]
        t2_rows = []
        for code, lbl in [
            ("dengeli", "Balanced Light"),
            ("hafif", "Soft Shadow (Low Light)"),
            ("belirgin", "Sharp Half-Page Shadow"),
        ]:
            sub = mf[mf["condition"] == code]
            rat = sub["bg_max"] / sub["bg_min"]
            t2_rows.append([
                lbl, str(len(sub)),
                f"{sub['mean_gray'].mean():.1f} ± {sub['mean_gray'].std(ddof=1):.1f}",
                f"{sub['bg_min'].mean():.1f} ± {sub['bg_min'].std(ddof=1):.1f}",
                f"{sub['bg_max'].mean():.1f} ± {sub['bg_max'].std(ddof=1):.1f}",
                f"{sub['bg_range'].mean():.1f} ± {sub['bg_range'].std(ddof=1):.1f}",
                f"{rat.mean():.2f} ± {rat.std(ddof=1):.2f}",
            ])
        b.table_caption(
            "Table 2",
            "Central text-body mean gray level and background (BG) luminance statistics across the "
            "30-image dataset (mean ± SD, n − 1; computed from unrounded raw values).",
        )
        b.add_src_table(
            ["Lighting Setup", "n", "Mean Gray", "Min BG", "Max BG", "BG Range", "BG Ratio"],
            t2_rows,
            col_widths_pct=[26, 5, 14, 14, 14, 13, 14],
            col_aligns=["left", "center", "center", "center", "center", "center", "center"],
            font_pt=9.5,
        )
        b.figure(
            fig_paths["fig1"], 15.6, "Figure 1",
            "Aligned and cropped captures of test sheet S01 under the three lighting setups (dashed red "
            "box denotes the fixed ROI), and (d) semi-transparent red reference mask overlay on the "
            "balanced-light ROI."
        )

        b.h2("Reference Mask Preparation and Alignment Control")
        b.body_p(
            "Evaluating all three lighting captures of a page against a single reference mask requires "
            "removing inter-capture misalignment, because even a few pixels of shift degrade thin-stroke "
            "overlap scores. Because conditions were captured sequentially, shadowed frames initially "
            "exhibited 1.5–33.2 pixels of translation (median 8.1 px) and −0.26° to +0.43° of rotation "
            "relative to the balanced-light reference."
        )
        b.body_p(
            "A two-stage registration pipeline eliminated these offsets to sub-pixel precision. First, an "
            "initial homography was estimated on illumination-normalized images using SIFT features (Lowe, "
            "2004) and RANSAC (Fischler & Bolles, 1981). Second, Enhanced Correlation Coefficient (ECC) "
            "homography refinement was performed on illumination-invariant text-edge maps (Evangelidis & "
            "Psarakis, 2008), combining all transforms into a single-pass bicubic warp. After alignment, "
            "all 20 shadowed captures achieved ECC correlations of 0.9826–0.9923 (mean 0.9886), and "
            "residual ROI shift measured by phase correlation dropped to 0.01–0.64 px (mean 0.22 px)."
        )
        b.body_p(
            "To prevent the top page-ID strip and outer margins from biasing global thresholds, all aligned "
            "images were cropped to a fixed text-body window (2820 × 2935 px), referred to hereafter as "
            "the *full cropped text body*. For each page, a fixed ROI (1880 px wide, 195–619 px high) "
            "straddling the sharp-shadow boundary (47.7%–50.6% illuminated, 49.4%–52.3% shadowed) and "
            "covering 3–4 full text lines was defined, with top and bottom borders aligned to ink-free "
            "inter-line whitespace. On multi-size page S10, the ROI spans the transition between 11 pt "
            "Sans-Serif and 14 pt Serif blocks (two full lines each). Table 3 summarizes all four spatial "
            "regions used throughout the manuscript."
        )
        b.table_caption("Table 3", "Four spatial image regions, dimensions, and evaluation scopes used in this study.")
        b.add_src_table(
            ["Region", "Size / Scope", "Stage and Metrics"],
            [
                ["Raw capture frame", "3024 × 4032 px (12 MP)", "Original HEIC → Q95 JPEG export and two-stage alignment input"],
                ["Central text body", "Interior excluding header strip and outer margins", "BG luminance and ratio statistics (Table 2, Table 8)"],
                ["Full cropped text body", "2820 × 2935 px (8.28 MP)", "Execution of all methods, OCR (CER/WER), and runtime timing"],
                ["Fixed ROI", "1880 × 195–619 px (3–4 lines)", "Reference mask generation, pixel/DIBCO metrics (F1, PSNR, DRD), and diagnostics"],
            ],
            col_widths_pct=[24, 30, 46],
            col_aligns=["left", "left", "left"],
            font_pt=9.5,
        )
        b.body_p(
            "Reference (*ground truth*) masks were generated exclusively from balanced-light ROIs by "
            "applying second-order 2D polynomial background flattening—independent of the Gaussian, "
            "morphological, and local-mean filters tested—followed by Otsu thresholding. Only isolated "
            "speckles of ≤ 4 pixels were removed via connected-component analysis while preserving all "
            "punctuation, and all 10 pages were individually inspected using semi-transparent red "
            "overlays. Across the 10 pages, ROIs span 7.29 million pixels (912,390 ink pixels, 12.52% "
            "pooled; 6.49%–23.43% per page, unweighted mean 13.31%). **Methodological note:** Because "
            "reference masks were not manually annotated pixel-by-pixel but produced via polynomial "
            "background flattening followed by Otsu thresholding, this procedure may introduce potential "
            "circularity bias favoring background-flattening-plus-Otsu pipelines (Methods 4–5) across all "
            "pixel-level comparisons—especially under balanced light. Balanced-light pixel scores should "
            "therefore be interpreted as consistency rather than independent accuracy, and automatic mask "
            "uncertainty applies across all lighting conditions."
        )

        b.h2("Compared Binarization Methods")
        b.body_p(
            "All cropped images (2820 × 2935 px) were converted to 8-bit (`uint8`) grayscale "
            "*I*(*x*, *y*) ∈ [0, 255] and evaluated under an identical protocol across five primary methods:"
        )
        b.body_p("**1. Global Otsu Thresholding (Baseline):** Computes a single threshold *T*~Otsu~ maximizing between-class variance over the full cropped text body (Otsu, 1979):")
        b.equation()
        b.body_p(
            "**2. Additive Local Mean Thresholding (Local Method 1):** Classifies each pixel relative to "
            "its *w* × *w* neighborhood mean *μ*~*w*~(*x*, *y*) minus a constant offset *C* (Gonzalez & "
            "Woods, 2018; OpenCV `ADAPTIVE_THRESH_MEAN_C`), the additive-offset counterpart of Bradley and "
            "Roth's (2007) multiplicative integral-image thresholding:"
        )
        b.equation()
        b.body_p(
            "**3. Sauvola Adaptive Thresholding (Local Method 2):** Computes an adaptive threshold from "
            "local mean *μ*~*w*~(*x*, *y*) and local standard deviation *s*~*w*~(*x*, *y*) using reflected "
            "borders and dynamic range *R* = 128 (Sauvola & Pietikäinen, 2000):"
        )
        b.equation()
        b.body_p(
            "**4. Gaussian Illumination Correction + Otsu (IC Approach 1):** Estimates slowly varying "
            "background illumination *L̂*~*G*~(*x*, *y*) using a large-scale Gaussian low-pass filter "
            "(standard deviation *σ*; on 8-bit `uint8` images with `ksize = (0, 0)`, OpenCV generates a "
            "601 × 601 px kernel for the selected *σ* = 100, with `BORDER_DEFAULT` "
            "reflection; Gonzalez & Woods, 2018; Lu et al., 2010). The image is divided pixel-wise by "
            "*L̂*~*G*~(*x*, *y*) + *ε* (*ε* = 1) in `float32`, min–max rescaled without percentile clipping "
            "to [0, 255], and globally thresholded with Otsu:"
        )
        b.equation()
        b.body_p(
            "In addition, a fast **1/4-scale downsampled Gaussian IC + Otsu variant (4b)** is defined "
            "by computing the background estimate at 1/4 resolution (`INTER_AREA`, *σ* = 25), upsampling "
            "bilinearly (`INTER_LINEAR`) to full resolution, and applying Eq. (4) with global Otsu "
            "(reported descriptively alongside the five primary methods for runtime and OCR)."
        )
        b.body_p(
            "**5. Morphological Closing + Otsu (IC Approach 2):** Replaces Gaussian smoothing with "
            "full-resolution grayscale morphological closing using an elliptical structuring element *S*~*r*~ "
            "of size (2*r* + 1) × (2*r* + 1) (Gonzalez & Woods, 2018), followed by the identical division, "
            "min–max rescaling, and global Otsu step as Eq. (4):"
        )
        b.equation()
        b.body_p(
            "**Hyperparameter selection and dev–test split.** To prevent data leakage, all "
            "hyperparameters were tuned strictly on the development set (S01–S02; 6 images) to maximize "
            "mean ROI F1 across all three lighting setups, then held fixed on the eight test pages "
            "(S03–S10; 24 images). Grid searches were wider for two-parameter local methods than for "
            "single-parameter background filters: additive local mean scanned *w* ∈ {21, 31, 41, 51, 75, "
            "101, 131, 161} and *C* ∈ {10, 14, 18, 22, 26} (40 combinations), selecting *w* = 51, *C* = 14 "
            "(interior peak); Sauvola scanned *w* ∈ {31, 51, 75, 101} and *k* ∈ {0.10, 0.15, 0.20, 0.25, "
            "0.30, 0.35} (24 combinations), selecting *w* = 51, *k* = 0.20; Gaussian IC scanned *σ* ∈ "
            "{25, 35, 45, 60, 80, 100, 130} (7 values; Table 10), selecting *σ* = 100 (*ε* = 1; 601 × 601 px); "
            "and morphological closing scanned *r* ∈ {15, 20, 25, 30, 40, 50} (6 values), selecting *r* = 20 "
            "(41 × 41 elliptical element)."
        )
        b.body_p(
            "**Implementation environment.** All algorithms operated on the cropped full text body "
            "(2820 × 2935 px). Experiments ran in Python 3.12.10 with `opencv-python-headless` 5.0.0.93 "
            "(OpenCV 5.0.0), NumPy 2.5.4, Pandas 3.1.0, Matplotlib 3.11.2, Pillow 13.0.0, Tesseract OCR "
            "5.4.0, and `pytesseract` 0.3.13 on an Intel Core Ultra 7 270K Plus (24 threads). All "
            "segmentation and OCR steps are deterministic (bootstrap intervals use fixed `seed = 42`). "
            "Figure 2 summarizes the complete pipeline."
        )
        b.figure(
            fig_paths["fig2"], 15.6, "Figure 2",
            "End-to-end experimental workflow covering data acquisition, sub-pixel alignment, reference "
            "mask generation, five binarization methods (plus variant 4b), and dual evaluation "
            "(pixel/DIBCO metrics and mask-independent full-body OCR)."
        )

        b.h2("Evaluation Metrics")
        b.body_p(
            "Ink pixels denote the positive class (1) and paper pixels the negative class (0). Because "
            "paper dominates page area, segmentation is evaluated with Precision, Recall, and F1 score:"
        )
        b.equation()
        b.body_p(
            "For comparability with the DIBCO binarization literature, Peak Signal-to-Noise Ratio (PSNR) "
            "and Distance Reciprocal Distortion (DRD) were also computed (Lu et al., 2004; Pratikakis et "
            "al., 2019):"
        )
        b.equation()
        b.body_p(
            "Here, MSE is mean squared binary pixel error, DRD~*k*~ measures local distortion around each "
            "erroneous pixel using the normalized 5 × 5 inverse Euclidean distance weight matrix, and NUBN "
            "is the number of non-uniform 8 × 8 blocks in the reference mask (higher PSNR and lower DRD "
            "indicate superior quality). Summary tables retain mean ± SD (*n* − 1) for DIBCO comparability, "
            "accompanied by non-parametric summaries (Table 5) and full per-page Appendix tables "
            "(Tables 9, 13, 14) for skewed or bounded distributions. All summary means, SDs, differences, "
            "and hypothesis tests are computed from unrounded full-precision values before display rounding; "
            "manual checks from rounded table entries may differ by ±1 in the last displayed digit."
        )
        b.body_p(
            "To measure real readability independently of reference masks, **Tesseract OCR 5.4.0** (Smith, "
            "2007) was evaluated over the entire cropped text body (2820 × 2935 px) using Character Error "
            "Rate (CER) and Word Error Rate (WER) via Levenshtein edit distance (*S*, *D*, *I*) between "
            "whitespace-normalized OCR output and original printed text:"
        )
        b.equation()
        b.body_p(
            "To avoid English dictionary bias on *Lorem ipsum*, Tesseract ran with LSTM engine and "
            "dictionaries disabled (`--oem 1 --psm 6 -c load_system_dawg=0 -c load_freq_dawg=0`, "
            "`lang=\"eng\"`). In addition to the five primary binary outputs and `4b`, aligned **direct "
            "grayscale** images were evaluated identically (3 lighting conditions × 7 inputs). A single "
            "deskew angle estimated from each page's balanced-light reference (−1.1° to −0.4°) was applied "
            "uniformly across all 7 inputs (`INTER_CUBIC` for grayscale, `INTER_NEAREST` for binary). "
            "Separately, to test dependence on the balanced-light reference and homography alignment, a "
            "**reference-free single-image OCR check** was run directly on the 16 raw shadowed test "
            "photographs (S03–S10) from the same fixed perpendicular rig using a generic border crop "
            "(2820 × 2935 px) and self-estimated skew angle (`scripts/run_single_image_ocr.py`; Tables 6 "
            "and 14)."
        )

        b.h2("Statistical, Diagnostic, and Runtime Protocols")
        b.body_p(
            "**Statistical analysis.** Paired F1 differences on the *n* = 8 test pages were examined using full-precision two-sided "
            "exact Wilcoxon signed-rank tests (Wilcoxon, 1945), raw median and Hodges–Lehmann (HL) location "
            "estimates over all 36 Walsh pair averages (Hodges & Lehmann, 1963), and page-level 10,000-resample "
            "95% percentile bootstrap confidence intervals (CIs) for mean paired differences (Efron, 1979). "
            "Exact Wilcoxon tests were also applied to full-body OCR CER comparisons; 95% bootstrap CIs "
            "are reported for all 11 F1 pairs and the two primary Gaussian-vs.-Otsu shadow OCR gains. "
            "Because bootstrap CIs estimate means whereas Wilcoxon tests ranks, boundary cases may differ; "
            "moreover, because percentile bootstrap coverage can deviate from the nominal level at *n* = 8, "
            "these intervals should be interpreted cautiously. Without zero-difference ties at *n* = 8, the smallest "
            "attainable two-sided exact Wilcoxon *p*-value is 2 / 2^8^ = 0.0078 (ties are dropped and "
            "computed over effective non-zero pairs). Under Bonferroni/Holm–Bonferroni correction—whether "
            "as separate families of 11 F1 tests (*α*/11 = 0.0045) and 12 aligned OCR tests (*α*/12 = "
            "0.0042; identical 6 pairs per shadow setup: Gaussian vs. grayscale/Otsu, Morphological vs. "
            "Otsu, and Local/Sauvola/Morphological vs. Gaussian; balanced-light OCR is descriptive only) "
            "or a single 23-test family (*α*/23 = 0.0022; `4b` and single-image OCR are descriptive and "
            "excluded)—no individual test can reach family-wise 0.05 at *n* = 8. All reported unadjusted "
            "*p*-values, effect sizes, and CIs are therefore **exploratory** paired summaries."
        )
        b.body_p(
            "**Diagnostic analyses.** Six diagnostic analyses supplemented the main comparison: (i) *σ* sensitivity across "
            "{25, 35, 45, 60, 80, 100, 130} (Table 10); (ii) bright- vs. shadowed-half recall splitting "
            "sharp-shadow ROIs at the midpoint of *L̂*~*G*~ (Table 11); (iii) proportion of balanced-light "
            "local-mean false positives within 1 px (3 × 3) and 2 px (5 × 5) dilations of the reference "
            "mask (Table 11); (iv) full-body Otsu threshold *T* and fraction of ROI paper pixels ≤ *T* on "
            "S05–S07 (Table 11); (v) sub-pixel shift sensitivity via ±*x*, ±*y* bicubic shifts of 0.22, "
            "0.64, and 1.00 px for local mean and Gaussian IC + Otsu, plus 1.00 px pure reference-mask "
            "upper bounds (S03–S10 mean and 9 pt S02; Table 12); and (vi) recomputing Otsu thresholds "
            "directly on normalized sharp-shadow ROIs instead of full text bodies (Table 11)."
        )
        b.body_p(
            "**Runtime protocol.** For reproducible runtime benchmarking, all 30 cropped grayscale images (2820 × 2935 px) were "
            "preloaded into memory; excluding disk I/O, alignment, and OCR, in-memory binarization times "
            "were recorded with Python `time.perf_counter()` under OpenCV's default multithreading (Intel "
            "Core Ultra 7 270K Plus, 24 threads). One warm-up run followed by the median of five timed "
            "passes per image was recorded (*n* = 30), suppressing single-run timing jitter so Table 7 "
            "SDs and ranges primarily reflect inter-image variation. Variant `4b` was timed under the "
            "identical protocol."
        )

        # =====================================================================
        # 4. RESULTS
        # =====================================================================
        b.h1("Results")
        b.body_p(
            "Results on the eight evaluation pages (S03–S10; 24 images) are presented in four "
            "subsections: fixed-ROI pixel/DIBCO metrics and paired comparisons (4.1), visual inspection "
            "and diagnostic analyses (4.2), mask-independent full-text-body OCR (4.3), and runtime (4.4)."
        )

        b.h2("Pixel Segmentation and Paired Comparisons")
        b.body_p(
            "**Balanced light.** Gaussian IC + Otsu (F1 = 0.991 ± 0.005; Precision = 0.999 ± 0.001) and "
            "Morphological IC + Otsu (F1 = 0.990 ± 0.001) achieved the highest F1 scores, followed by "
            "Sauvola (0.980 ± 0.003), additive local mean (0.966 ± 0.007), and global Otsu (0.918 ± 0.163; "
            "Figure 3 and Table 4). These high scores reflect consistency with the Otsu-derived reference "
            "masks rather than independent accuracy (Section 3.2). Global Otsu's large SD (0.163) stems "
            "from its collapse on wide-spaced page S05 (F1 = 0.514; Table 9); on the other seven test "
            "pages Otsu scored 0.969–0.979, so Gaussian IC's +0.073 mean gain is dominated by S05, "
            "whereas the median and HL gain is only +0.017 (Table 5)."
        )
        b.body_p(
            "**Soft shadow (low light).** Global Otsu Precision dropped to 0.371 ± 0.273 and F1 to "
            "0.493 ± 0.268 while Recall stayed at 0.995 ± 0.006. Adding Gaussian IC raised F1 by +0.439 "
            "to 0.932 ± 0.023 (8/8 pages; unadjusted Wilcoxon *p* = 0.0078, 95% CI [+0.267, +0.599]), "
            "increasing PSNR from 6.09 to 17.90 dB and cutting DRD from 94.47 to 2.01; morphological "
            "closing reached F1 = 0.935 ± 0.023 (PSNR = 17.98 dB, DRD = 1.98; *p* = 0.0078). Local mean "
            "(0.935 ± 0.023), Sauvola (0.936 ± 0.022), and both IC + Otsu methods clustered within 0.004 "
            "F1; the +0.003 local-mean vs. Gaussian difference was small (unadjusted *p* = 0.0781)."
        )
        b.body_p(
            "**Sharp half-page shadow.** Global Otsu failed on all eight test pages (Precision = 0.213 ± "
            "0.072, Recall = 0.873 ± 0.024, F1 = 0.338 ± 0.092). Gaussian IC + Otsu raised F1 by +0.567 "
            "to 0.905 ± 0.017 (8/8 pages; *p* = 0.0078, 95% CI [+0.507, +0.621]), achieving the highest "
            "Precision (0.975 ± 0.015), PSNR = 16.46 dB, and DRD = 2.83 (Otsu: 3.44 dB, DRD = 99.69). "
            "Morphological IC + Otsu (F1 = 0.907 ± 0.020, PSNR = 16.50 dB, DRD = 2.83) differed "
            "negligibly from Gaussian (+0.002; *p* = 0.1953). By contrast, additive local mean (F1 = "
            "0.941 ± 0.018, PSNR = 18.43 dB, DRD = 1.79) and Sauvola (F1 = 0.929 ± 0.018, PSNR = 17.69 "
            "dB, DRD = 2.11) exceeded both IC + Otsu methods on 8/8 test pages (Local − Gaussian = "
            "+0.036; Sauvola − Gaussian = +0.025; both unadjusted *p* = 0.0078). Table 5 and Figure 4 "
            "summarize all paired F1 comparisons."
        )
        b.figure(
            fig_paths["fig3"], 15.8, "Figure 3",
            "Mean Precision, Recall, and F1 scores of the five methods on the evaluation set (S03–S10, "
            "*n* = 8) across the three lighting setups. Bars show means, dots show individual pages, and "
            "error bars show ±1 sample SD clipped to [0, 1] (IC: Illumination Correction)."
        )

        # Live Table 4
        test_df = data["test_df"]
        cond_en = {"dengeli": "Balanced Light", "hafif": "Soft Shadow", "belirgin": "Sharp Shadow"}
        meth_en = {
            "otsu": "1. Global Otsu",
            "yerel": "2. Local Mean",
            "sauvola": "3. Sauvola",
            "gauss_otsu": "4. Gaussian IC + Otsu",
            "morph_otsu": "5. Morph. IC + Otsu",
        }
        t4_rows = []
        for cond in ("dengeli", "hafif", "belirgin"):
            sub_c = test_df[test_df["condition"] == cond]
            max_f1 = sub_c.groupby("method")["f1"].mean().max()
            for m in ("otsu", "yerel", "sauvola", "gauss_otsu", "morph_otsu"):
                g = sub_c[sub_c["method"] == m]
                fm = g["f1"].mean()
                fs = f"{fm:.3f} ± {g['f1'].std(ddof=1):.3f}"
                if abs(fm - max_f1) < 1e-12:
                    fs = f"**{fs}**"
                t4_rows.append([
                    cond_en[cond], meth_en[m],
                    f"{g['precision'].mean():.3f} ± {g['precision'].std(ddof=1):.3f}",
                    f"{g['recall'].mean():.3f} ± {g['recall'].std(ddof=1):.3f}",
                    fs,
                    f"{g['psnr'].mean():.2f} ± {g['psnr'].std(ddof=1):.2f}",
                    f"{g['drd'].mean():.2f} ± {g['drd'].std(ddof=1):.2f}",
                ])
        b.table_caption(
            "Table 4",
            "Pixel and DIBCO segmentation results on the evaluation set (S03–S10, *n* = 8) across three "
            "lighting setups (mean ± SD; IC: Illumination Correction; bold marks highest mean F1 per setup).",
        )
        b.add_src_table(
            ["Lighting Setup", "Method", "Precision", "Recall", "F1 Score", "PSNR (dB)", "DRD"],
            t4_rows,
            col_widths_pct=[14, 24, 12, 12, 13, 13, 12],
            col_aligns=["left", "left", "center", "center", "center", "center", "center"],
            font_pt=8.7,
            cell_pad_y=36,
        )

        # Live Table 5
        def f1_vec(c, m):
            return test_df[(test_df["condition"] == c) & (test_df["method"] == m)].sort_values("page_id")["f1"].to_numpy()

        t5_pairs = [
            ("Balanced: Gaussian IC − Otsu", "dengeli", "gauss_otsu", "otsu"),
            ("Balanced: Gaussian IC − Local", "dengeli", "gauss_otsu", "yerel"),
            ("Soft: Gaussian IC − Otsu", "hafif", "gauss_otsu", "otsu"),
            ("Soft: Morph. IC − Otsu", "hafif", "morph_otsu", "otsu"),
            ("Soft: Local − Gaussian IC", "hafif", "yerel", "gauss_otsu"),
            ("Soft: Sauvola − Gaussian IC", "hafif", "sauvola", "gauss_otsu"),
            ("Sharp: Gaussian IC − Otsu", "belirgin", "gauss_otsu", "otsu"),
            ("Sharp: Morph. IC − Otsu", "belirgin", "morph_otsu", "otsu"),
            ("Sharp: Local − Gaussian IC", "belirgin", "yerel", "gauss_otsu"),
            ("Sharp: Sauvola − Gaussian IC", "belirgin", "sauvola", "gauss_otsu"),
            ("Sharp: Morph. IC − Gaussian IC", "belirgin", "morph_otsu", "gauss_otsu"),
        ]
        t5_rows = []
        for lbl, c, m1, m2 in t5_pairs:
            v1, v2 = f1_vec(c, m1), f1_vec(c, m2)
            md, lo, hi = bootstrap_ci(v1, v2)
            med, hl = hodges_lehmann(v1, v2)
            pw = exact_wilcoxon(v1, v2)
            t5_rows.append([
                lbl,
                f"{md:+.3f}",
                f"{med:+.3f} / {hl:+.3f}",
                f"[{lo:+.3f}, {hi:+.3f}]",
                f"{pw:.4f}",
            ])
        b.table_caption(
            "Table 5",
            "Paired ROI F1 differences on the evaluation set (S03–S10, *n* = 8): mean difference, "
            "median / Hodges–Lehmann (HL) estimate, 95% bootstrap CI (10,000 resamples), and unadjusted "
            "exact Wilcoxon *p*-value (exploratory; Bonferroni *α*/11 = 0.0045; 23-test *α*/23 = 0.0022).",
        )
        b.add_src_table(
            ["Comparison (ΔF1)", "Mean Diff.", "Median / HL", "95% Bootstrap CI", "Unadj. p"],
            t5_rows,
            col_widths_pct=[36, 12, 18, 22, 12],
            col_aligns=["left", "center", "center", "center", "center"],
            font_pt=8.9,
            cell_pad_y=36,
        )
        b.figure(
            fig_paths["fig4"], 15.8, "Figure 4",
            "Dual-scale forest plot of paired F1 differences (S03–S10, *n* = 8) showing mean difference, "
            "95% percentile bootstrap CI, and Hodges–Lehmann (HL) estimate: (a) illumination correction "
            "gains over global Otsu, and (b) inter-method differences among improved methods."
        )

        b.h2("Visual Inspection and Diagnostic Analyses")
        b.body_p(
            "To illustrate how illumination correction modifies luminance profiles and binary outputs "
            "under sharp shadow, Figure 5 plots 1D profiles along the middle text line of test sheet S03 "
            "(before correction, raw-grayscale *T* = 142 lies above all shadowed paper; after correction, the "
            "background flattens with normalized-scale *T* = 109; the two scales are not directly comparable), "
            "and Figure 6 compares all five binary outputs side by side."
        )
        b.body_p(
            "**Diagnostic analyses and alignment sensitivity.** Numerical outputs of all six diagnostic "
            "analyses defined in Section 3.5 (*σ* grid sensitivity, bright/shadowed half-crop recall, "
            "balanced-light 1–2 px border false-positive ratio, S05–S07 full-body Otsu threshold checks, "
            "sub-pixel shift sensitivity, and normalized ROI-only Otsu thresholding) are reported in "
            "Appendix A (Tables 10, 11, and 12). Under sharp shadow, recall of both IC + Otsu methods "
            "was 0.777–0.783 in the bright half versus 0.917–0.948 in the shadowed half; an artificial "
            "0.22 px shift reduced F1 by 0.0027 for Gaussian IC + Otsu and 0.0049 for additive local mean. "
            "Mechanistic and reliability interpretations are detailed in Sections 5.1 and 5.3."
        )
        b.figure(
            fig_paths["fig5"], 15.4, "Figure 5",
            "1D luminance profiles along the middle text line of sharp-shadow sheet S03: (a) original "
            "grayscale profile, Gaussian background estimate, and full-body Otsu threshold (*T* = 142); "
            "(b) Gaussian-corrected normalized profile and updated Otsu threshold (*T* = 109)."
        )
        b.figure(
            fig_paths["fig6"], 15.0, "Figure 6",
            "Visual comparison of binarization outputs on the sharp-shadow ROI of test sheet S03 "
            "(*σ* = 100, 41 × 41 morphological closing, *w* = 51 for local methods; F1 scores live-computed)."
        )

        b.h2("Cropped Full-Text-Body OCR Performance and Single-Image Verification")
        b.body_p(
            "Table 6 summarizes dictionary-disabled Tesseract 5.4.0 CER/WER over the cropped full text "
            "body (2820 × 2935 px; per-page CER values appear in Appendix A, Table 13). Under balanced "
            "light, OCR differences were small and not subjected to hypothesis testing (Gaussian IC + Otsu "
            "scored lower than direct grayscale on 6/8 pages). Uncorrected Otsu's high mean CER (10.16%) "
            "stemmed solely from S05's collapse (70.69%, where Gaussian IC achieved 0.00%); excluding S05, "
            "uncorrected Otsu averaged 1.52% CER across the remaining seven pages—performing at least as "
            "well as Gaussian IC + Otsu (full-precision mean 2.58%; lower on 5/7 pages) and Morphological "
            "IC + Otsu (1.72%; lower on 3/7 pages). Under soft shadow, both direct grayscale (63.03% CER) "
            "and external Otsu (59.45%) failed, whereas Gaussian IC + Otsu lowered CER on 8/8 pages to "
            "2.18% (−60.85 pp vs. grayscale, −57.27 pp vs. Otsu; both exploratory unadjusted *p* = 0.0078; "
            "Otsu 95% CI [−73.99, −38.95]; 1/4-scale Gaussian `4b`: 1.41%), and Morphological IC + Otsu "
            "reduced CER by −57.22 pp to 2.23% (*p* = 0.0078). Under sharp half-page shadow, grayscale "
            "(44.93%) and Otsu (46.00%) lost the shadowed half on all eight pages; Gaussian IC + Otsu cut "
            "CER to 2.09% (−42.85 pp vs. grayscale, −43.92 pp vs. Otsu; both *p* = 0.0078; Otsu 95% CI "
            "[−45.30, −42.48]; `4b`: 3.15%), and Morphological IC + Otsu reduced CER by −42.68 pp to 3.32% "
            "(8/8 pages, *p* = 0.0078)."
        )
        b.body_p(
            "**Inter-method OCR comparisons and single-image verification.** Under soft shadow, additive "
            "local mean averaged 2.26 ± 2.10% CER (Gaussian IC was lower on 7/8 pages, local mean only on "
            "dense S07; unadjusted *p* = 0.1953), Sauvola averaged 3.79 ± 2.94% without separating "
            "statistically (*p* = 0.1953), and Morphological IC + Otsu (2.23 ± 2.99%) likewise did not "
            "separate statistically from Gaussian (unadjusted *p* = 0.8125; computed from full-precision "
            "data, dropping the exact S09 tie). Under sharp shadow, local mean achieved the lowest mean "
            "CER (1.52 ± 2.30%) and WER (3.96 ± 4.20%), though Gaussian was lower on 5/8 pages while local "
            "mean led strongly on tight S04 (local mean vs. Gaussian IC, unadjusted *p* = 0.9453); Sauvola (2.94 ± 2.02%) and Morphological IC "
            "(3.32 ± 3.63%) showed no consistent directional advantage over Gaussian (both *p* = 0.1484). "
            "In the **reference-free single-image OCR check** directly on raw shadowed photographs "
            "(Tables 6 and 14), the same 8/8 macro-level reduction over direct grayscale (57.93%/44.92%) "
            "and Otsu (64.29%/46.35%) held for every improved method: Gaussian IC (1.96%/2.50%), `4b` "
            "(1.59%/2.53%), local mean (2.85%/2.57%), Morphological IC (2.98%/3.16%), and Sauvola "
            "(3.69%/2.98%). However, per-page errors shifted substantially (e.g., sharp-shadow S04 jumped "
            "0.36% → 13.00% for local mean and 4.57% → 13.58% for Morphological IC; sharp S09 jumped "
            "0.86% → 8.44% for Gaussian; soft S07 shifted 7.08% → 12.30% for local mean vs. 11.38% → "
            "6.03% for Gaussian). Under sharp shadow, means were nearly tied (Gaussian 2.50%, `4b` 2.53%, "
            "local mean 2.57%; paired diff. SD = 3.73 pp; Gaussian lower on 5/8 pages in both pipelines), "
            "and page-level ordering was unstable across pipelines; the cause was not isolated, and a "
            "2 × 2 design (reference vs. self-estimated skew, aligned vs. raw frames) would separate "
            "these factors."
        )

        # Live Table 6
        ocr_test = data["ocr_df"][data["ocr_df"]["split"] == "test"].copy()
        si_df = data["si_ocr_df"]
        ocr_meth_en = {
            "grayscale": "Direct Grayscale (Tesseract)",
            "otsu": "1. Global Otsu",
            "yerel": "2. Local Mean",
            "sauvola": "3. Sauvola",
            "gauss_otsu": "4. Gaussian IC + Otsu",
            "gauss_otsu_ds4": "4b. Gaussian IC + Otsu (1/4-Scale)",
            "morph_otsu": "5. Morph. IC + Otsu",
        }
        t6_rows = []
        for cond in ("dengeli", "hafif", "belirgin"):
            sub_c = ocr_test[ocr_test["condition"] == cond]
            min_cer = sub_c.groupby("method")["cer_pct"].mean().min()
            sub_si = si_df[si_df["condition"] == cond]
            min_si = sub_si.groupby("method")["cer_pct"].mean().min() if len(sub_si) > 0 else None
            for m in ("grayscale", "otsu", "yerel", "sauvola", "gauss_otsu", "gauss_otsu_ds4", "morph_otsu"):
                g = sub_c[sub_c["method"] == m]
                cm = g["cer_pct"].mean()
                cs = f"{cm:.2f} ± {g['cer_pct'].std(ddof=1):.2f}"
                if abs(cm - min_cer) < 1e-9:
                    cs = f"**{cs}**"
                ws = f"{g['wer_pct'].mean():.2f} ± {g['wer_pct'].std(ddof=1):.2f}"
                if min_si is not None:
                    gs = sub_si[sub_si["method"] == m]
                    sm = gs["cer_pct"].mean()
                    ss = f"{sm:.2f} ± {gs['cer_pct'].std(ddof=1):.2f}"
                    if abs(sm - min_si) < 1e-9:
                        ss = f"**{ss}**"
                else:
                    ss = "—"
                t6_rows.append([cond_en[cond], ocr_meth_en[m], cs, ws, ss])
        b.table_caption(
            "Table 6",
            "Full-text-body dictionary-disabled Tesseract 5.4.0 aligned CER/WER and reference-free "
            "single-image CER on the evaluation set (S03–S10, *n* = 8; mean ± SD from unrounded raw "
            "values; lower is better; balanced light is the reference itself and marked —).",
        )
        b.add_src_table(
            ["Lighting Setup", "Input / Method", "Aligned CER (%)", "Aligned WER (%)", "Single-Image CER (%)"],
            t6_rows,
            col_widths_pct=[15, 34, 17, 17, 17],
            col_aligns=["left", "left", "center", "center", "center"],
            font_pt=8.7,
            group_size=7,
            cell_pad_y=32,
        )

        b.h2("Binarization Runtime Comparison")
        b.body_p(
            "Table 7 reports in-memory binarization runtimes across 30 cropped grayscale images "
            "(2820 × 2935 px, 8.28 MP) for all five primary methods plus `4b`. Global Otsu (4.1 ± 0.1 ms) "
            "and additive local mean (7.6 ± 0.2 ms) were fastest. Computing the Gaussian background at "
            "1/4 scale (`4b`, 58.4 ± 1.6 ms) accelerated full-resolution 601 × 601 Gaussian IC + Otsu "
            "(544.3 ± 7.3 ms) by 9.3×—matching Morphological IC + Otsu (60.9 ± 3.2 ms)—while preserving "
            "identical three-decimal mean ROI F1 (0.991, 0.932, 0.905; |ΔF1| ≤ 0.0002). Sauvola required "
            "114.4 ± 0.7 ms. All methods completed a single 8.28 MP page in under one second in memory "
            "(excluding I/O) on the tested 24-thread desktop CPU."
        )
        rt = data["rt_df"]
        t7_rows = []
        for m in ("otsu", "yerel", "sauvola", "gauss_otsu", "gauss_otsu_ds4", "morph_otsu"):
            r = rt.loc[m]
            t7_rows.append([
                ocr_meth_en[m],
                f"{r['mean_ms']:.1f} ± {r['std_ms']:.1f}",
                f"{r['median_ms']:.1f}",
                f"{r['min_ms']:.1f}–{r['max_ms']:.1f}",
            ])
        b.table_caption(
            "Table 7",
            "In-memory binarization runtimes on 2820 × 2935 px (8.28 MP) cropped images (1 warm-up + "
            "median of 5 timed runs per image, *n* = 30; "
            "Intel Core Ultra 7 270K Plus, 24 threads).",
        )
        b.add_src_table(
            ["Method", "Mean ± SD (ms)", "Median (ms)", "Min–Max (ms)"],
            t7_rows,
            col_widths_pct=[40, 22, 16, 22],
            col_aligns=["left", "center", "center", "center"],
            font_pt=9.5,
        )

        # =====================================================================
        # 5. DISCUSSION
        # =====================================================================
        b.h1("Discussion")

        b.h2("Illumination Correction Mechanism and Recall Asymmetry Under Sharp Shadow")
        b.body_p(
            "Global Otsu (Method 1) and both IC + Otsu pipelines (Methods 4 and 5) share the exact same "
            "final thresholding algorithm; they differ only in prepending background estimation, division, "
            "and full min–max rescaling (because these steps were not isolated via ablation, gains reflect "
            "the full normalization pipeline, not division alone). Adding this preprocessing lifted F1 on "
            "8/8 test pages under both shadows (+0.439–0.442 soft; +0.567–0.569 sharp) and cut mean DRD "
            "from 94–100 down to 2–3 (Tables 4–5). Intensity profiles (Figure 5) and paper-threshold "
            "diagnostics (Table 11) indicate that global Otsu's shadow collapse stems primarily from "
            "non-uniform illumination overlapping paper and ink intensities. Conversely, S05's balanced-light "
            "failure—despite sharing the same rounded min–max BG range and ratio as S03 (139–215; ratio "
            "1.55; mean gray 179.9 vs. 180.7; Table 8)—is consistent with Otsu's between-class variance "
            "sensitivity to severe class imbalance (6.49% ink; Kittler & Illingworth, 1985) interacting with mild background variation; "
            "however, this interpretation rests on one page and was not tested by controlled density "
            "manipulation. Under soft shadow, illumination gradient also co-varies with high-ISO low-light "
            "noise, so observed gains cannot be attributed solely to the gradient."
        )
        b.body_p(
            "Per-page Otsu results (Tables 9 and 11) show that text density affects threshold stability "
            "without fully explaining individual outcomes. On wide-spaced S05 (6.49% ink), Otsu collapsed "
            "even under balanced light (F1 = 0.514; 13.1% paper error) and soft shadow (F1 = 0.135; 89.0% "
            "paper error), whereas denser Sans-Serif S06 (14.80% ink) with a comparable ROI BG range "
            "(56–80 vs. 57–81) placed *T* = 56 below its right-half mean BG (68.2) and preserved F1 = 0.937. "
            "On the densest page S07 (23.43% ink), the full-body background was brighter and wider "
            "(mean 89.3, SD = 21.7, p75 = 104 vs. S06 mean 84.1, SD = 19.3, p75 = 97; Table 11); these "
            "distributions are consistent with Otsu exceeding the dark right-half mean BG on S07 "
            "(*T* = 72 > 70.5; F1 = 0.741) while remaining below it on S06 (*T* = 56 < 68.2; this "
            "two-page account was not experimentally tested). "
            "Illumination correction resolved S05's collapse (F1 = 0.876–0.994), and all improved methods "
            "remained stable (0.910–0.964) across dense or uniform-stroke pages S06, S07, and S10."
        )
        b.body_p(
            "Among improved methods, balanced-light local-mean false positives concentrated overwhelmingly "
            "at stroke borders (98.0% within 1 px, 98.2% within 2 px; Table 11), consistent with mild "
            "stroke thickening from *C* = 14. Under sharp half-page shadow, additive local mean and Sauvola "
            "outperformed both IC + Otsu methods on 8/8 pages in ROI F1, driven by Recall rather than "
            "Precision (Table 4); because this runs counter to the potential background-flattening-plus-Otsu "
            "circularity bias (Section 3.2), it constitutes the most robust pixel-level finding. Blur "
            "across the sharp boundary cannot explain IC + Otsu's loss alone: sharp-shadow F1 remained "
            "flat at 0.896–0.905 across the entire *σ* grid (Table 10), and nonlinear morphological "
            "closing (41 × 41) yielded nearly identical F1 (0.907). Half-crop diagnostics (Table 11) show "
            "bright-half Recall dropping to 0.777–0.783 versus 0.917–0.948 in the shadowed half. On "
            "representative sheet S03 (Figure 5b), deeper shadowed-side ink troughs after linear division "
            "align with the normalized-scale threshold (*T* = 109) and partial bright-half thinning (Figure 6f–g), "
            "though trough depth was not quantified across all eight pages."
        )
        b.body_p(
            "A remaining physical hypothesis—untested here by gamma correction—is nonlinear smartphone "
            "tone mapping/gamma compressing ink-to-paper ratios differently across bright and shadowed "
            "halves. Local mean nearly eliminated the half-crop Recall gap (0.922 vs. 0.912; Δ = 0.010), "
            "whereas Sauvola more than halved IC + Otsu's gap (0.862 vs. 0.923; Δ = 0.061) while retaining "
            "lower bright-half Recall. Testing threshold scope directly (Table 11), recomputing Otsu "
            "inside normalized sharp-shadow ROIs raised F1 from 0.905 to 0.916 for Gaussian IC (8/8 pages) "
            "and from 0.907 to 0.912 for Morphological IC; however, bright-half Recall rose only from "
            "0.777 to 0.809, leaving the asymmetry (0.809/0.933) largely intact. Thus, threshold scope "
            "explains roughly one-third of the +0.036 gap, while local mean (0.941) still outperformed "
            "ROI-only Otsu on 8/8 pages across the remaining +0.025 (any sharp-shadow contribution from "
            "*C* = 14 stroke thickening was not separately isolated). More broadly, differing sensitivity "
            "of global versus local thresholds across sharp contrast transitions aligns with Bako et al. "
            "(2017) and Sezgin and Sankur (2004)."
        )

        b.h2("Mask-Independent OCR Agreement and Metric Divergence")
        b.body_p(
            "Full-text-body OCR evaluation (Tables 6 and 13) yields two core findings. First, direct "
            "grayscale input failed severely inside Tesseract 5.4.0 under both soft (63.03% CER) and sharp "
            "(44.93%) shadows, confirming that pre-thresholding illumination correction (2.09%–2.18% CER; "
            "`4b`: 1.41%–3.15%; 8/8 pages) dramatically lowers CER relative to both external Otsu and "
            "internal grayscale thresholding. Because the reference-free single-image check (Tables 6 and "
            "14) preserved the same 8/8 reduction, the OCR improvement in this fixed setup does not depend "
            "on the balanced-light reference or reference-derived deskewing. Note that OCR evaluates "
            "source text without reference masks; it neither validates mask accuracy nor quantifies mask "
            "effects on small inter-method F1 differences."
        )
        b.body_p(
            "Second, pixel F1 rankings diverged slightly from descriptive mean OCR rankings among improved "
            "methods. Under sharp shadow, Gaussian IC + Otsu had lower ROI F1 than Sauvola and "
            "Morphological IC yet lower mean CER (2.09% vs. 2.94% and 3.32%); under soft shadow, Sauvola "
            "had the highest ROI F1 yet highest mean CER (3.79% vs. 1.41%–2.26%). Descriptive-only "
            "1/4-scale Gaussian (`4b`) matched full-resolution Gaussian to three decimals in mean ROI F1 "
            "(0.991, 0.932, 0.905) and yielded lower mean aligned soft-shadow CER (1.41% vs. 2.18%); "
            "however, this −0.78 pp gap was driven entirely by S07 (−9.34 pp), with `4b` tying on 3/8 "
            "pages (S05, S06, S08) and worsening on 2/8 (S04 +3.75 pp; the single-image 1.59% vs. 1.96% "
            "gap was likewise driven by one page, S04 −3.47 pp). Under aligned sharp shadow, `4b` tied on "
            "3/8 pages, improved on 1/8 (S05 −0.07 pp), and worsened on 4/8 (S10 +5.29 pp, S04 +2.39 pp, "
            "S09 +0.81 pp, S08 +0.09 pp; ~90% of the increase from S10 and S04; mean 3.15% vs. 2.09%), "
            "while single-image sharp-shadow CER was nearly identical (2.53% vs. 2.50%). The pixel-level "
            "mechanism causing full-body OCR divergence despite three-decimal ROI F1 parity on S10 and "
            "S04 was not examined here."
        )
        b.body_p(
            "Because ROI F1 spans 3–4 shadow-boundary lines while "
            "CER covers the full text body, part of this divergence may reflect spatial-scope differences "
            "rather than purely pixel-vs.-OCR dissociation. In addition, all hyperparameters were tuned "
            "exclusively for ROI F1 on S01–S02 (Section 3.3), so selected settings (*k* = 0.20, *C* = 14) "
            "are not guaranteed OCR-optimal on tight pages S04 and S07. Exploratory Wilcoxon tests showed "
            "neither overall superiority (all primary pairs unadjusted *p* ≥ 0.1484) nor equivalence."
        )
        b.body_p(
            "In the aligned evaluation, residual errors concentrated on tight S04 and S07, while normal, "
            "semi-tight, and wide layouts (S03, S05, S06, S08, S09) remained below 1.1% CER for both Gaussian "
            "IC (0.40%–0.92%) and local mean (0.54%–1.02%; S10 separately: Gaussian 1.68%, local mean 0.74%; "
            "across all 8 test pages, Gaussian IC was lower on 5/8 pages [S03, S06, S07, S08, S09] and local "
            "mean on S04, S05, and S10; Table 13; note S09 "
            "single-image sharp-shadow spike of 8.44% for Gaussian in Table 14)."
        )

        b.h2("Alignment Sensitivity and Computational Cost")
        b.body_p(
            "**Alignment sensitivity.** Sub-pixel shift analysis (Table 12) bounds pixel-level "
            "reliability. While a 1.00 px shift on pure binary reference masks drops F1 by 0.1023 (0.1376 "
            "on 9 pt S02), incremental sharp-shadow F1 noise at the mean residual shift (0.22 px) is "
            "0.0027–0.0049 (inter-method noise difference 0.0022)—two orders of magnitude smaller than IC "
            "gains (+0.439 to +0.569) and ~7× smaller than the sharp-shadow local-mean–Gaussian gap "
            "(+0.036). However, shifting already aligned images measures local incremental sensitivity "
            "rather than error from true zero alignment; at the maximum residual shift (0.64 px), "
            "sharp-shadow noise reaches 0.0178–0.0285 (approaching +0.025 gaps), and unprofiled "
            "soft-shadow gaps (+0.003–0.004) are of the same order of magnitude as 0.22 px noise measured "
            "under balanced light and sharp shadow. Under balanced light, a 0.22 px shift hurts Gaussian "
            "IC 3× more than local mean (0.0180 vs. 0.0060)."
        )
        b.body_p(
            "**Runtime and practical method selection.** Within the tested OpenCV 5.0 24-thread desktop "
            "CPU implementation (8.28 MP; Table 7), 1/4-scale Gaussian (`4b`, 58.4 ms) runs 9.3× faster "
            "than full-resolution 601 × 601 Gaussian (544.3 ms) with identical three-decimal mean ROI F1, "
            "offering a comparable-speed global-threshold option alongside Morphological IC + Otsu "
            "(60.9 ms; descriptively higher mean CER under aligned soft shadow, driven by S07). Additive "
            "local mean (7.6 ms) is ~7.7× faster than `4b` and ~72× faster than full-resolution Gaussian "
            "while matching or exceeding their shadow ROI F1; however, these ratios reflect this specific "
            "OpenCV implementation and may shift under box/FFT Gaussian approximations or mobile ARM/GPU "
            "hardware. Moreover, because OCR runtime was not measured, the impact of binarization timing "
            "differences on end-to-end latency was not determined. When a single global threshold is "
            "unnecessary, local mean "
            "is attractive in shadow setups, subject to on-device profiling, mild balanced-light stroke "
            "thickening (0.966 vs. 0.991 F1), and tight-text single-image OCR spikes (e.g., S04 sharp "
            "13.00%, S07 soft 12.30%)."
        )

        b.h2("Methodological Limitations")
        b.body_p(
            "Seven limitations frame these findings: **(i)** Data come from one smartphone (iPhone 11), "
            "a fixed perpendicular rig, one printer, plain white A4 paper, and *Lorem ipsum* text; "
            "curved pages, bleed-through, colored backgrounds, multiple shadows, and diacritic-rich "
            "real-world documents are excluded. **(ii)** Auto-exposure and auto-white-balance remained "
            "enabled; overall brightness, shadow coverage, and edge sharpness co-varied across setups, "
            "and soft-shadow ISO 800–1000 / 1/17–1/20 s exposures introduced sensor-noise and blur risk. "
            "**(iii)** With *n* = 8 test pages, statistical power is limited; under Bonferroni correction "
            "(11 F1 + 12 aligned OCR = 23 tests; `4b` and single-image OCR are descriptive only), no "
            "individual test reaches 0.05, rendering all *p*-values exploratory. **(iv)** Reference masks "
            "were automatically generated rather than manually annotated (Section 3.2), introducing mask "
            "uncertainty and potential circularity bias favoring background-flattening-plus-Otsu "
            "pipelines (Methods 4–5) across pixel-level comparisons. **(v)** Hyperparameters were tuned "
            "only on two normal-spaced Serif pages (S01–S02) with unequal grid budgets (40, 24, 7, 6 "
            "combinations), and pixel metrics covered only 3–4 line boundary ROIs; generalization to "
            "tight/Sans-Serif pages and full-body masks requires further testing. **(vi)** Niblack, "
            "Wolf–Jolion, and deep-learning binarization networks were not benchmarked. **(vii)** OCR "
            "used a single dictionary-disabled engine (Tesseract 5.4.0); hand-held free-angle photos with "
            "perspective distortion, automatic page detection, Turkish diacritics, and alternative OCR "
            "engines remain to be evaluated."
        )

        # =====================================================================
        # 6. CONCLUSIONS
        # =====================================================================
        b.h1("Conclusions")
        b.body_p(
            "Across eight matched evaluation pages (24 images) from this controlled 10-page smartphone "
            "dataset, applying Gaussian or morphological-closing illumination correction before global "
            "Otsu substantially improved both fixed-ROI pixel/DIBCO segmentation against automatically "
            "generated reference masks (Tables 4–5) and mask-independent full-body OCR accuracy against "
            "external Otsu and direct grayscale Tesseract input (Table 6) on 8/8 test pages under both "
            "shadow setups (under balanced light, marked improvement occurred on one low-density page, "
            "S05). A separate reference-free single-image check under the same fixed perpendicular rig "
            "confirmed the same 8/8 macro-level OCR reduction (Tables 6 and 14)."
        )
        b.body_p(
            "Among improved methods, practical selection depends on lighting, metric, and runtime "
            "priorities. Under sharp half-page shadow, additive local mean and Sauvola surpassed IC + Otsu "
            "in ROI F1 on 8/8 pages (Table 4), consistent with smaller bright-half Recall loss (Table 11) "
            "and running counter to potential background-flattening-plus-Otsu circularity bias. Given "
            "ROI-F1-only hyperparameter tuning, OCR differences varied across pages, and exploratory tests "
            "showed neither overall superiority nor equivalence (Table 6). When a single global threshold "
            "is required, 1/4-scale Gaussian (`4b`, 58.4 ms) and Morphological IC + Otsu (60.9 ms) offer "
            "comparable-speed options on the tested desktop CPU; Morphological IC gave descriptively higher "
            "aligned soft-shadow mean CER than `4b` (driven by S07), while `4b` gave lower soft-shadow "
            "mean CER than full-resolution Gaussian (driven by S07; 1.41% vs. 2.18%), higher aligned "
            "sharp-shadow mean CER driven primarily by two pages (3.15% vs. 2.09%), and nearly identical "
            "single-image sharp-shadow CER (2.53% vs. 2.50%). When a global threshold is unnecessary, "
            "additive local mean achieved comparable or higher shadow ROI F1 at markedly lower tested "
            "OpenCV desktop-CPU runtime (Table 7), subject to mobile profiling, mild balanced-light stroke "
            "thickening, and tight-page single-image OCR spikes (e.g., S04, S07)."
        )
        b.body_p(
            "These conclusions apply strictly to the tested device, fixed perpendicular setup, and eight "
            "evaluation pages. Future work should test free-angle hand-held photos, gamma-aware "
            "illumination models, additional cameras, diacritic-rich real documents, Niblack/Wolf–Jolion, "
            "alternative OCR engines, and manually verified reference masks."
        )

        # =====================================================================
        # UNNUMBERED BACK-MATTER SECTIONS (SRC Template Page 5)
        # =====================================================================
        b.h1("Authorship Contribution Statement", numbered=False)
        b.body_p(
            "Each author contributed significantly to the study. Mehmet Çağdaş Kayalarlıoğulları led "
            "conceptualization, data acquisition, algorithm implementation, statistical analysis, and "
            "manuscript drafting. Furkan Akbaş contributed to methodology design, experimental validation, "
            "and critical manuscript review. Both authors read and approved the final manuscript."
        )

        b.h1("Conflict of Interest", numbered=False)
        b.body_p("The authors declare no conflict of interest.")

        b.h1("Acknowledgments", numbered=False)
        b.body_p("This study received no external funding from any public, commercial, or non-profit institution.")

        b.h1("Data Availability", numbered=False)
        p_da = b.body_p(
            "The controlled 30-image dataset (GPS-scrubbed HEIC originals, Q95 JPEG captures, aligned "
            "crops, reference masks, and CSV result tables), reproducible scripts, and manuscript source "
            "are openly available on GitHub: "
        )
        add_hyperlink(
            p_da,
            "https://github.com/cagdaskayalar/belge-golge-bolutleme",
            "https://github.com/cagdaskayalar/belge-golge-bolutleme",
            BODY_FONT, 11,
        )
        r_dot = p_da.add_run(".")
        set_run_font(r_dot, BODY_FONT, 11)

        b.h1("References", numbered=False)
        for parts, doi in REFERENCES_APA7:
            b.reference_entry(parts, doi)

        # =====================================================================
        # APPENDIX A — SUPPLEMENTARY TABLES 8–14 (live computed)
        # =====================================================================
        b.page_break()
        b.h1("Appendix A. Supplementary Data and Diagnostic Tables", numbered=False)

        cond_short = {"dengeli": "Balanced Light", "hafif": "Soft Shadow", "belirgin": "Sharp Shadow"}
        cond_ord = {"dengeli": 0, "hafif": 1, "belirgin": 2}

        # Table 8
        mf_s = mf.copy()
        mf_s["_o"] = mf_s["condition"].map(cond_ord)
        mf_s = mf_s.sort_values(["page_id", "_o"])
        t8_rows = [
            [
                r["page_id"], cond_short[r["condition"]],
                f"{int(r['width'])}×{int(r['height'])}",
                f"{r['mean_gray']:.1f}",
                str(int(r["bg_min"])), str(int(r["bg_max"])),
                str(int(r["bg_range"])),
                f"{r['bg_max'] / r['bg_min']:.2f}",
            ]
            for _, r in mf_s.iterrows()
        ]
        b.table_caption(
            "Table 8",
            "Resolution and central text-body background (BG) luminance measurements for all 30 images "
            "(BG Ratio = Max BG / Min BG).",
        )
        b.add_src_table(
            ["Page", "Lighting Setup", "Resolution", "Mean Gray", "Min BG", "Max BG", "BG Range", "BG Ratio"],
            t8_rows,
            col_widths_pct=[9, 21, 15, 11, 11, 11, 11, 11],
            col_aligns=["center", "left", "center", "center", "center", "center", "center", "center"],
            font_pt=8.7,
            group_size=3,
            cell_pad_y=28,
        )

        # Table 9
        res_df = data["res_df"]
        t9_rows = []
        for i in range(1, 11):
            pid = f"S{i:02d}"
            lbl = f"{pid}*" if i <= 2 else pid
            for cond in ("dengeli", "hafif", "belirgin"):
                vals = [
                    f"{res_df[(res_df['page_id'] == pid) & (res_df['condition'] == cond) & (res_df['method'] == m)]['f1'].iloc[0]:.3f}"
                    for m in ("otsu", "yerel", "sauvola", "gauss_otsu", "morph_otsu")
                ]
                t9_rows.append([lbl, cond_short[cond]] + vals)
        b.table_caption(
            "Table 9",
            "Per-page ROI F1 scores across all 10 pages (* development set: S01–S02), three lighting "
            "setups, and five primary methods (IC: Illumination Correction).",
        )
        b.add_src_table(
            ["Page", "Lighting Setup", "Otsu", "Local Mean", "Sauvola", "Gaussian IC", "Morph. IC"],
            t9_rows,
            col_widths_pct=[9, 19, 13, 14, 14, 15, 16],
            col_aligns=["center", "left", "center", "center", "center", "center", "center"],
            font_pt=8.7,
            group_size=3,
            cell_pad_y=28,
        )

        # Table 10
        sig_df = data["sigma_df"]
        t10_rows = []
        for _, r in sig_df.iterrows():
            s_val = int(r["sigma"])
            s_lbl = f"**{s_val}**" if s_val == 100 else str(s_val)
            t10_rows.append([
                s_lbl,
                f"{r['dev_f1']:.3f}",
                f"{r['test_dengeli_f1']:.3f}",
                f"{r['test_hafif_f1']:.3f}",
                f"{r['test_belirgin_f1']:.3f}",
                f"{r['test_belirgin_recall']:.3f}",
            ])
        b.table_caption(
            "Table 10",
            "Gaussian illumination correction sensitivity across the *σ* grid on development (S01–S02) "
            "and evaluation (S03–S10) sets.",
        )
        b.add_src_table(
            ["σ (px)", "Dev F1", "Test Balanced F1", "Test Soft F1", "Test Sharp F1", "Test Sharp Recall"],
            t10_rows,
            col_widths_pct=[11, 16, 18, 17, 18, 20],
            col_aligns=["center"] * 6,
            font_pt=9.0,
            cell_pad_y=32,
        )

        # Table 11 (includes live ROI-only Otsu rows!)
        dg = data["diag"]
        t11_rows = [
            ["Sharp shadow — Gaussian IC + Otsu Recall (Bright / Shadowed half)", f"{np.mean(dg['g_br_r']):.3f} / {np.mean(dg['g_sh_r']):.3f}"],
            ["Sharp shadow — Morph. IC + Otsu Recall (Bright / Shadowed half)", f"{np.mean(dg['m_br_r']):.3f} / {np.mean(dg['m_sh_r']):.3f}"],
            ["Sharp shadow — Local Mean Recall (Bright / Shadowed half)", f"{np.mean(dg['y_br_r']):.3f} / {np.mean(dg['y_sh_r']):.3f}"],
            ["Sharp shadow — Sauvola Recall (Bright / Shadowed half)", f"{np.mean(dg['s_br_r']):.3f} / {np.mean(dg['s_sh_r']):.3f}"],
            ["Balanced light — Local Mean FPs within 1 px / 2 px of stroke border", f"{np.mean(dg['fp_1px']):.1f}% / {np.mean(dg['fp_2px']):.1f}%"],
        ]
        cond_d = {"dengeli": "Balanced", "hafif": "Soft"}
        for rec in dg["otsu_cases"]:
            t11_rows.append([
                f"Global Otsu — {rec['page_id']} ({cond_d[rec['cond']]}; {rec['text_pct']:.2f}% ink)",
                f"T = {int(rec['T'])}; ROI BG [{rec['roi_bg_min']}, {rec['roi_bg_max']}]; paper ≤ T: {rec['paper_err_pct']:.1f}%",
            ])
        for pid_h, bmean, bsd, p50, p75, bgr in dg["bg_hist"]:
            t11_rows.append([
                f"Full-body background distribution — {pid_h} (Soft shadow)",
                f"Mean = {bmean:.1f}, SD = {bsd:.1f}, p50/p75 = {p50}/{p75}, right BG = {bgr:.1f}",
            ])
        gf1_r, gbr_r, gsh_r, mf1_r = dg["roi_otsu"]
        t11_rows.append([
            "Sharp shadow — ROI-only Otsu: Gaussian IC (F1; Bright / Shadowed Recall)",
            f"F1 = {gf1_r:.3f}; {gbr_r:.3f} / {gsh_r:.3f}",
        ])
        t11_rows.append([
            "Sharp shadow — ROI-only Otsu: Morph. IC (F1)",
            f"F1 = {mf1_r:.3f}",
        ])
        b.table_caption(
            "Table 11",
            "Error anatomy, half-crop Recall, Otsu threshold/background diagnostics, and normalized "
            "ROI-only Otsu analysis on the evaluation set (S03–S10, *n* = 8).",
        )
        b.add_src_table(
            ["Diagnostic Metric", "Value"],
            t11_rows,
            col_widths_pct=[58, 42],
            col_aligns=["left", "left"],
            font_pt=8.7,
            cell_pad_y=30,
        )

        # Table 12
        sens = data["sens_df"]
        t12_rows = []
        for ck, cl in (("dengeli", "Balanced"), ("belirgin", "Sharp")):
            for sh in (0.22, 0.64, 1.00):
                gy = sens[(sens["condition"] == ck) & (sens["method"] == "yerel") & (sens["shift_px"] == sh)].iloc[0]
                gg = sens[(sens["condition"] == ck) & (sens["method"] == "gauss_otsu") & (sens["shift_px"] == sh)].iloc[0]
                t12_rows.append([
                    f"Alignment shift ({cl}, {sh:.2f} px; Local Mean / Gaussian IC)",
                    f"ΔF1 = −{gy['mean_f1_drop']:.4f} / −{gg['mean_f1_drop']:.4f}",
                ])
        sm1 = sens[(sens["condition"] == "referans_maske") & (sens["method"] == "saf_maske_s03_s10")].iloc[0]
        sm2 = sens[(sens["condition"] == "referans_maske") & (sens["method"] == "saf_maske_s02_9pt")].iloc[0]
        t12_rows.append([
            "Pure reference-mask 1.00 px shift upper bound (S03–S10 mean / S02 dev, 9 pt)",
            f"ΔF1 = −{sm1['mean_f1_drop']:.4f} / −{sm2['mean_f1_drop']:.4f}",
        ])
        b.table_caption(
            "Table 12",
            "Sub-pixel alignment shift sensitivity on the evaluation set (S03–S10, *n* = 8; last row "
            "includes the thinnest 9 pt development page, S02).",
        )
        b.add_src_table(
            ["Shift Sensitivity Metric", "Value"],
            t12_rows,
            col_widths_pct=[60, 40],
            col_aligns=["left", "left"],
            font_pt=8.8,
            cell_pad_y=32,
        )

        # Table 13
        ocr_all = data["ocr_df"]
        t13_rows = []
        for i in range(1, 11):
            pid = f"S{i:02d}"
            lbl = f"{pid}*" if i <= 2 else pid
            for cond in ("dengeli", "hafif", "belirgin"):
                vals = [
                    f"{ocr_all[(ocr_all['page_id'] == pid) & (ocr_all['condition'] == cond) & (ocr_all['method'] == m)]['cer_pct'].iloc[0]:.2f}"
                    for m in ("grayscale", "otsu", "yerel", "sauvola", "gauss_otsu", "gauss_otsu_ds4", "morph_otsu")
                ]
                t13_rows.append([lbl, cond_short[cond]] + vals)
        b.table_caption(
            "Table 13",
            "Per-page aligned full-text-body dictionary-disabled Tesseract 5.4.0 CER (%) across all 10 "
            "pages (* development set: S01–S02; `4b`: 1/4-scale Gaussian IC + Otsu).",
        )
        b.add_src_table(
            ["Page", "Lighting", "Grayscale", "Otsu", "Local", "Sauvola", "Gauss IC", "4b", "Morph. IC"],
            t13_rows,
            col_widths_pct=[8, 16, 12, 10, 10, 11, 12, 9, 12],
            col_aligns=["center", "left", "center", "center", "center", "center", "center", "center", "center"],
            font_pt=8.4,
            group_size=3,
            cell_pad_y=28,
        )

        # Table 14
        t14_rows = []
        for i in range(3, 11):
            pid = f"S{i:02d}"
            for cond in ("hafif", "belirgin"):
                vals = [
                    f"{si_df[(si_df['page_id'] == pid) & (si_df['condition'] == cond) & (si_df['method'] == m)]['cer_pct'].iloc[0]:.2f}"
                    for m in ("grayscale", "otsu", "yerel", "sauvola", "gauss_otsu", "gauss_otsu_ds4", "morph_otsu")
                ]
                t14_rows.append([pid, cond_short[cond]] + vals)
        b.table_caption(
            "Table 14",
            "Per-page reference-free single-image dictionary-disabled Tesseract 5.4.0 CER (%) on the "
            "16 raw shadowed test photographs (S03–S10, same fixed perpendicular setup; `4b`: 1/4-scale "
            "Gaussian IC + Otsu).",
        )
        b.add_src_table(
            ["Page", "Lighting", "Grayscale", "Otsu", "Local", "Sauvola", "Gauss IC", "4b", "Morph. IC"],
            t14_rows,
            col_widths_pct=[8, 16, 12, 10, 10, 11, 12, 9, 12],
            col_aligns=["center", "left", "center", "center", "center", "center", "center", "center", "center"],
            font_pt=8.4,
            group_size=2,
            cell_pad_y=30,
        )

        # Core document metadata
        cp = doc.core_properties
        cp.title = (
            "Effect of Lighting and Shadow Setups on Otsu Thresholding and the Role of "
            "Illumination Correction in Smartphone-Captured Printed Text Images: A Controlled Comparison"
        )
        cp.author = "Mehmet Çağdaş Kayalarlıoğulları; Furkan Akbaş"
        cp.subject = "Scientific Research Communications Submission"
        cp.keywords = ", ".join(kw_list)

        doc.save(str(OUT_DOCX))
    print(f"[5/5] Saved {OUT_DOCX} ({OUT_DOCX.stat().st_size:,} bytes)")


def main():
    data = run_all_experiments()
    fig_paths = generate_english_figures(data)
    ommls = build_omml_equations()
    assemble_docx(data, fig_paths, ommls)


if __name__ == "__main__":
    main()
