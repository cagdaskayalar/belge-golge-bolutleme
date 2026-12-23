"""
Reproducible benchmark script measuring:
  1. Per-image runtime (ms) on all 30 cropped images (2820 x 2935) for all 6 methods (incl. 4b; 1 warm-up + median of 5 runs) -> data/runtime_stats.csv
  2. Sub-pixel alignment shift sensitivity (0.22 px, 0.64 px, 1.00 px) on S03-S10     -> data/alignment_sensitivity.csv
"""

import platform
import time
from pathlib import Path

import cv2
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
ALIGNED_DIR = ROOT / "data" / "aligned"
MASK_DIR = ROOT / "data" / "masks"
ROIS = pd.read_csv(ROOT / "data" / "roi_boxes.csv").set_index("page_id")
MORPH_SE = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (41, 41))


def sauvola_bw(gray):
    g = gray.astype(np.float32)
    mu = cv2.boxFilter(g, cv2.CV_32F, (51, 51), borderType=cv2.BORDER_REFLECT)
    mu2 = cv2.boxFilter(g * g, cv2.CV_32F, (51, 51), borderType=cv2.BORDER_REFLECT)
    sd = np.sqrt(np.maximum(mu2 - mu * mu, 0.0))
    return g <= mu * (1.0 + 0.20 * (sd / 128.0 - 1.0))


def run_method(gray, method):
    if method == "otsu":
        _, bw = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
        return bw > 0
    if method == "yerel":
        return cv2.adaptiveThreshold(
            gray, 255, cv2.ADAPTIVE_THRESH_MEAN_C, cv2.THRESH_BINARY_INV, 51, 14
        ) > 0
    if method == "sauvola":
        return sauvola_bw(gray)
    if method == "gauss_otsu":
        bg = cv2.GaussianBlur(gray, (0, 0), 100).astype(np.float32) + 1.0
        nm = cv2.normalize(gray.astype(np.float32) / bg, None, 0, 255, cv2.NORM_MINMAX).astype(np.uint8)
        _, bw = cv2.threshold(nm, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
        return bw > 0
    if method == "gauss_otsu_ds4":
        h, w = gray.shape
        sm = cv2.resize(gray, (w // 4, h // 4), interpolation=cv2.INTER_AREA)
        bg_sm = cv2.GaussianBlur(sm, (0, 0), 25.0)
        bg = cv2.resize(bg_sm, (w, h), interpolation=cv2.INTER_LINEAR).astype(np.float32) + 1.0
        nm = cv2.normalize(gray.astype(np.float32) / bg, None, 0, 255, cv2.NORM_MINMAX).astype(np.uint8)
        _, bw = cv2.threshold(nm, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
        return bw > 0
    if method == "morph_otsu":
        bg = cv2.morphologyEx(gray, cv2.MORPH_CLOSE, MORPH_SE).astype(np.float32) + 1.0
        nm = cv2.normalize(gray.astype(np.float32) / bg, None, 0, 255, cv2.NORM_MINMAX).astype(np.uint8)
        _, bw = cv2.threshold(nm, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
        return bw > 0
    raise ValueError(method)


def f1_of(pred, gt):
    tp = int((pred & gt).sum())
    fp = int((pred & ~gt).sum())
    fn = int((~pred & gt).sum())
    return 2 * tp / (2 * tp + fp + fn)


def main():
    methods = ("otsu", "yerel", "sauvola", "gauss_otsu", "gauss_otsu_ds4", "morph_otsu")
    imgs = [
        cv2.imread(str(ALIGNED_DIR / f"s{i:02d}_{c}.jpg"), cv2.IMREAD_GRAYSCALE)
        for i in range(1, 11)
        for c in ("dengeli", "hafif", "belirgin")
    ]
    for m in methods:
        _ = run_method(imgs[0], m)

    n_repeats = 5
    rt_rows = []
    for m in methods:
        ts = []
        for g in imgs:
            rep_ts = []
            for _ in range(n_repeats):
                t0 = time.perf_counter()
                _ = run_method(g, m)
                rep_ts.append((time.perf_counter() - t0) * 1000.0)
            ts.append(float(np.median(rep_ts)))
        rt_rows.append({
            "method": m,
            "mean_ms": round(float(np.mean(ts)), 1),
            "std_ms": round(float(np.std(ts, ddof=1)), 1),
            "median_ms": round(float(np.median(ts)), 1),
            "min_ms": round(float(np.min(ts)), 1),
            "max_ms": round(float(np.max(ts)), 1),
        })
    pd.DataFrame(rt_rows).to_csv(ROOT / "data" / "runtime_stats.csv", index=False)

    sens_rows = []
    for cond in ("dengeli", "belirgin"):
        for m in ("yerel", "gauss_otsu"):
            for shift in (0.22, 0.64, 1.00):
                drops = []
                for i in range(3, 11):
                    pid = f"S{i:02d}"
                    gt = cv2.imread(str(MASK_DIR / f"{pid.lower()}_mask.png"), cv2.IMREAD_GRAYSCALE) == 0
                    r = ROIS.loc[pid]
                    x1, y1, x2, y2 = int(r.x1), int(r.y1), int(r.x2), int(r.y2)
                    g = cv2.imread(str(ALIGNED_DIR / f"{pid.lower()}_{cond}.jpg"), cv2.IMREAD_GRAYSCALE)
                    f0 = f1_of(run_method(g, m)[y1:y2, x1:x2], gt)
                    h, w = g.shape
                    dir_drops = []
                    for dx, dy in ((shift, 0), (-shift, 0), (0, shift), (0, -shift)):
                        M = np.float32([[1, 0, dx], [0, 1, dy]])
                        gs = cv2.warpAffine(g, M, (w, h), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
                        dir_drops.append(f0 - f1_of(run_method(gs, m)[y1:y2, x1:x2], gt))
                    drops.append(float(np.mean(dir_drops)))
                sens_rows.append({
                    "condition": cond,
                    "method": m,
                    "shift_px": shift,
                    "mean_f1_drop": round(float(np.mean(drops)), 4),
                    "max_f1_drop": round(float(np.max(drops)), 4),
                })

    gt_drops = []
    for i in range(3, 11):
        pid = f"S{i:02d}"
        gtm = cv2.imread(str(MASK_DIR / f"{pid.lower()}_mask.png"), cv2.IMREAD_GRAYSCALE) == 0
        gt_drops.append(1.0 - float(np.mean([
            f1_of(np.roll(gtm, 1, axis=1), gtm),
            f1_of(np.roll(gtm, -1, axis=1), gtm),
            f1_of(np.roll(gtm, 1, axis=0), gtm),
            f1_of(np.roll(gtm, -1, axis=0), gtm),
        ])))
    sens_rows.append({
        "condition": "referans_maske",
        "method": "saf_maske_s03_s10",
        "shift_px": 1.00,
        "mean_f1_drop": round(float(np.mean(gt_drops)), 4),
        "max_f1_drop": round(float(np.max(gt_drops)), 4),
    })
    s02_m = cv2.imread(str(MASK_DIR / "s02_mask.png"), cv2.IMREAD_GRAYSCALE) == 0
    s02_drop = 1.0 - float(np.mean([
        f1_of(np.roll(s02_m, 1, axis=1), s02_m),
        f1_of(np.roll(s02_m, -1, axis=1), s02_m),
        f1_of(np.roll(s02_m, 1, axis=0), s02_m),
        f1_of(np.roll(s02_m, -1, axis=0), s02_m),
    ]))
    sens_rows.append({
        "condition": "referans_maske",
        "method": "saf_maske_s02_9pt",
        "shift_px": 1.00,
        "mean_f1_drop": round(s02_drop, 4),
        "max_f1_drop": round(s02_drop, 4),
    })

    pd.DataFrame(sens_rows).to_csv(ROOT / "data" / "alignment_sensitivity.csv", index=False)
    print("Saved runtime_stats.csv and alignment_sensitivity.csv")


if __name__ == "__main__":
    main()
