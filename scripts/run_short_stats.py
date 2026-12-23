"""
Short-version reproducible pipeline:
  1. Runs reference-free single-image OCR on balanced-light test photographs
     (data/images/s03..s10_dengeli.jpg) using the exact same fixed crop,
     self-estimated deskew angle, and dictionary-disabled Tesseract 5.4.0 config
     as scripts/run_single_image_ocr.py -> data/ocr_single_image_balanced.csv (32 rows).
  2. Computes exact two-sided Wilcoxon signed-rank tests, raw medians,
     Hodges-Lehmann estimates, and 10,000-resample 95% percentile bootstrap CIs
     (seed=42) on data/ocr_single_image.csv for the 8 shadow comparisons
     (2 primary + 6 secondary) -> data/short_statistical_tests.csv.
"""

import sys
import time
from pathlib import Path

import cv2
import numpy as np
import pandas as pd
import pytesseract

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import run_ocr_eval as roe

RAW_DIR = ROOT / "data" / "images"
SI_SHADOW_CSV = ROOT / "data" / "ocr_single_image.csv"
OUT_BAL_CSV = ROOT / "data" / "ocr_single_image_balanced.csv"
OUT_STATS_CSV = ROOT / "data" / "short_statistical_tests.csv"

# Exact same fixed generic crop as scripts/run_single_image_ocr.py (2820 x 2935)
Y1, Y2, X1, X2 = 280, 3215, 102, 2922
SHORT_METHODS = ("grayscale", "otsu", "gauss_otsu", "morph_otsu")


def kesin_wilcoxon(a, b):
    d = np.asarray(a, dtype=float) - np.asarray(b, dtype=float)
    d = d[d != 0]
    n = len(d)
    if n == 0:
        return 1.0, 0
    ranks = pd.Series(np.abs(d)).rank().to_numpy()
    w_stat = min(ranks[d > 0].sum(), ranks[d < 0].sum())
    tot = ranks.sum()
    cnt = 0
    for mask in range(1 << n):
        s = sum(ranks[j] for j in range(n) if (mask >> j) & 1)
        if min(s, tot - s) <= w_stat + 1e-12:
            cnt += 1
    return cnt / (1 << n), n


def bootstrap_ga(a, b, n_boot=10000, seed=42):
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


def run_balanced_single_image():
    t0 = time.time()
    gt_df = pd.read_csv(ROOT / "data" / "ocr_gt.csv").set_index("page_id")
    rows = []

    for i in range(3, 11):
        pid = f"S{i:02d}"
        gt_str = str(gt_df.loc[pid, "gt_text"])
        gt_words = gt_str.split(" ")

        raw = cv2.imread(str(RAW_DIR / f"{pid.lower()}_dengeli.jpg"), cv2.IMREAD_GRAYSCALE)
        if raw is None:
            raise FileNotFoundError(f"Missing image: {pid.lower()}_dengeli.jpg")
        crop = raw[Y1:Y2, X1:X2]
        self_deg = roe.estimate_deskew_angle(crop)

        all_out = {"grayscale": crop}
        all_out.update(roe.run_five_methods(crop))

        for method in SHORT_METHODS:
            img_in = all_out[method]
            img_rot = (
                roe.rotate_gray(img_in, self_deg)
                if method == "grayscale"
                else roe.rotate_binary(img_in, self_deg)
            )
            ocr_raw = pytesseract.image_to_string(img_rot, lang="eng", config=roe.TESS_CONFIG)
            ocr_str = roe.norm_text(ocr_raw)
            ocr_words = ocr_str.split(" ") if ocr_str else []

            c_ed = roe.levenshtein(ocr_str, gt_str)
            w_ed = roe.levenshtein(ocr_words, gt_words)
            rows.append({
                "page_id": pid,
                "condition": "dengeli",
                "method": method,
                "self_deskew_deg": self_deg,
                "gt_chars": len(gt_str),
                "gt_words": len(gt_words),
                "ocr_chars": len(ocr_str),
                "char_edits": c_ed,
                "word_edits": w_ed,
                "cer_pct": round(c_ed / len(gt_str) * 100.0, 4),
                "wer_pct": round(w_ed / len(gt_words) * 100.0, 4),
            })
        print(f"Balanced single-image OCR done: {pid} (elapsed={time.time() - t0:.1f}s)")

    df_bal = pd.DataFrame(rows)
    df_bal.to_csv(OUT_BAL_CSV, index=False, encoding="utf-8")
    print(f"\nSaved {OUT_BAL_CSV} ({len(df_bal)} rows)")
    return df_bal


def compute_short_stats():
    si = pd.read_csv(SI_SHADOW_CSV)
    pairs = [
        ("hafif", "gauss_otsu", "grayscale", "birincil", "Yumuşak: Gauss AD + Otsu − Gri Düzey"),
        ("belirgin", "gauss_otsu", "grayscale", "birincil", "Belirgin: Gauss AD + Otsu − Gri Düzey"),
        ("hafif", "gauss_otsu", "otsu", "ikincil", "Yumuşak: Gauss AD + Otsu − Otsu"),
        ("belirgin", "gauss_otsu", "otsu", "ikincil", "Belirgin: Gauss AD + Otsu − Otsu"),
        ("hafif", "morph_otsu", "grayscale", "ikincil", "Yumuşak: Morfolojik AD + Otsu − Gri Düzey"),
        ("belirgin", "morph_otsu", "grayscale", "ikincil", "Belirgin: Morfolojik AD + Otsu − Gri Düzey"),
        ("hafif", "morph_otsu", "otsu", "ikincil", "Yumuşak: Morfolojik AD + Otsu − Otsu"),
        ("belirgin", "morph_otsu", "otsu", "ikincil", "Belirgin: Morfolojik AD + Otsu − Otsu"),
    ]
    stat_rows = []
    for cond, m_a, m_b, role, label in pairs:
        a = si[(si["condition"] == cond) & (si["method"] == m_a)].sort_values("page_id")["cer_pct"].to_numpy()
        b = si[(si["condition"] == cond) & (si["method"] == m_b)].sort_values("page_id")["cer_pct"].to_numpy()
        md, lo, hi = bootstrap_ga(a, b, n_boot=10000, seed=42)
        med, hl = hodges_lehmann(a, b)
        pv, n_eff = kesin_wilcoxon(a, b)
        stat_rows.append({
            "role": role,
            "condition": cond,
            "comparison": label,
            "method_a": m_a,
            "method_b": m_b,
            "n_pairs": len(a),
            "n_eff": n_eff,
            "n_improved": int((a < b).sum()),
            "mean_diff": round(md, 4),
            "median_diff": round(med, 4),
            "hl_estimate": round(hl, 4),
            "boot_ci_low": round(lo, 4),
            "boot_ci_high": round(hi, 4),
            "exact_wilcoxon_p": round(pv, 4),
        })

    df_stats = pd.DataFrame(stat_rows)
    df_stats.to_csv(OUT_STATS_CSV, index=False, encoding="utf-8")
    print(f"Saved {OUT_STATS_CSV} ({len(df_stats)} rows)")
    return df_stats, si


def main():
    df_bal = run_balanced_single_image()
    df_stats, si = compute_short_stats()

    print("\n=== SUMMARY: SHADOW SINGLE-IMAGE CER (%) ===")
    for cond in ("hafif", "belirgin"):
        for m in SHORT_METHODS:
            s = si[(si["condition"] == cond) & (si["method"] == m)]["cer_pct"]
            print(f"  {cond:8s} {m:10s}: mean={s.mean():5.2f} +/- {s.std(ddof=1):5.2f} | med={s.median():5.2f} [{s.min():.2f}–{s.max():.2f}]")

    print("\n=== SUMMARY: BALANCED SINGLE-IMAGE CER (%) ===")
    for m in SHORT_METHODS:
        s = df_bal[df_bal["method"] == m]["cer_pct"]
        s_no5 = df_bal[(df_bal["method"] == m) & (df_bal["page_id"] != "S05")]["cer_pct"]
        v05 = df_bal[(df_bal["method"] == m) & (df_bal["page_id"] == "S05")]["cer_pct"].iloc[0]
        print(f"  dengeli  {m:10s}: mean={s.mean():5.2f} +/- {s.std(ddof=1):5.2f} | med={s.median():5.2f} [{s.min():.2f}–{s.max():.2f}] | S05={v05:5.2f} | noS05={s_no5.mean():5.2f}")

    print("\n=== PER-PAGE BALANCED SINGLE-IMAGE CER (%) ===")
    print(df_bal.pivot(index="page_id", columns="method", values="cer_pct")[list(SHORT_METHODS)].to_string())

    print("\n=== STATISTICAL TESTS ===")
    print(df_stats[["role", "condition", "method_a", "method_b", "n_improved", "mean_diff", "median_diff", "hl_estimate", "boot_ci_low", "boot_ci_high", "exact_wilcoxon_p"]].to_string(index=False))

    # Sanity assertions matching roadmap verification values
    assert abs(si[(si["condition"] == "hafif") & (si["method"] == "grayscale")]["cer_pct"].mean() - 57.93) < 0.02
    assert abs(si[(si["condition"] == "hafif") & (si["method"] == "otsu")]["cer_pct"].mean() - 64.29) < 0.02
    assert abs(si[(si["condition"] == "hafif") & (si["method"] == "gauss_otsu")]["cer_pct"].mean() - 1.96) < 0.02
    assert abs(si[(si["condition"] == "hafif") & (si["method"] == "morph_otsu")]["cer_pct"].mean() - 2.98) < 0.02
    assert abs(si[(si["condition"] == "belirgin") & (si["method"] == "grayscale")]["cer_pct"].mean() - 44.92) < 0.02
    assert abs(si[(si["condition"] == "belirgin") & (si["method"] == "otsu")]["cer_pct"].mean() - 46.35) < 0.02
    assert abs(si[(si["condition"] == "belirgin") & (si["method"] == "gauss_otsu")]["cer_pct"].mean() - 2.50) < 0.02
    assert abs(si[(si["condition"] == "belirgin") & (si["method"] == "morph_otsu")]["cer_pct"].mean() - 3.16) < 0.02
    assert (df_stats[df_stats["role"] == "birincil"]["exact_wilcoxon_p"] == 0.0078).all()
    print("\nALL SANITY CHECKS PASSED!")


if __name__ == "__main__":
    main()
