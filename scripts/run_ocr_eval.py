"""
Reproducible full-body OCR evaluation (CER & WER) across all 30 aligned images
for direct grayscale input plus all binarization methods (including 1/4-scale Gaussian)
using Tesseract OCR (dictionary disabled).

Outputs:
  - data/ocr_gt.csv       : Exact printed ground-truth text and fixed deskew angle per page (S01-S10)
  - data/ocr_results.csv  : 210-row OCR evaluation table (10 pages x 3 lighting x 7 inputs)
"""

import os
import re
import time
from pathlib import Path

import cv2
import numpy as np
import pandas as pd
import pytesseract

# Auto-locate Tesseract binary on Windows if not on PATH
DEFAULT_WIN_TESS = r"C:\Program Files\Tesseract-OCR\tesseract.exe"
if os.path.exists(DEFAULT_WIN_TESS):
    pytesseract.pytesseract.tesseract_cmd = DEFAULT_WIN_TESS

ROOT = Path(__file__).resolve().parent.parent
ALIGNED_DIR = ROOT / "data" / "aligned"
OUT_GT = ROOT / "data" / "ocr_gt.csv"
OUT_RES = ROOT / "data" / "ocr_results.csv"

TESS_CONFIG = "--oem 1 --psm 6 -c load_system_dawg=0 -c load_freq_dawg=0"

# Exact paragraph texts from test_sayfalari/deney_sayfalari.typ
P1 = "Lorem ipsum dolor sit amet, consectetur adipiscing elit. Sed do eiusmod tempor incididunt ut labore et dolore magna aliqua. Ut enim ad minim veniam, quis nostrud exercitation ullamco laboris nisi ut aliquip ex ea commodo consequat. Duis aute irure dolor in reprehenderit in voluptate velit esse cillum dolore eu fugiat nulla pariatur. Excepteur sint occaecat cupidatat non proident, sunt in culpa qui officia deserunt mollit anim id est laborum."
P2 = "Curabitur pretium tincidunt lacus. Nulla gravida orci a odio. Nullam varius, turpis et commodo pharetra, est eros bibendum elit, nec luctus magna felis sollicitudin mauris. Integer in mauris eu nibh euismod gravida. Duis ac tellus et risus vulputate vehicula. Donec lobortis risus a elit. Etiam tempor. Ut ullamcorper, ligula eu tempor congue, eros est euismod turpis, id tincidunt sapien risus a quam. Maecenas fermentum consequat mi."
P3 = "Donec fermentum. Pellentesque malesuada nulla a mi. Duis sapien sem, aliquet nec, commodo eget, consequat quis, neque. Aliquam faucibus, elit ut dictum aliquet, felis nisl adipiscing sapien, sed malesuada diam lacus eget erat. Cras mollis scelerisque nunc. Nullam arcu. Aliquam consequat. Curabitur augue lorem, dapibus quis, laoreet et, pretium ac, nisi. Aenean magna nisl, mollis quis, molestie eu, feugiat in, orci."
P4 = "Praesent dapibus, neque id cursus faucibus, tortor neque egestas augue, eu vulputate magna eros eu erat. Aliquam erat volutpat. Nam dui mi, tincidunt quis, accumsan porttitor, facilisis luctus, metus. Phasellus ultrices nulla quis nibh. Quisque a lectus. Donec consectetuer ligula vulputate sem tristique cursus. Nam nulla quam, gravida non, commodo a, sodales sit amet, nisi."
P5 = "Pellentesque fermentum dolor. Aliquam quam lectus, facilisis auctor, ultrices ut, elementum vulputate, nunc. Sed adipiscing ornare risus. Morbi est est, blandit sit amet, sagittis vel, euismod vel, velit. Pellentesque egestas sem. Suspendisse commodo ullamcorper magna. Fusce lacinia arcu et nulla. Nulla vitae mauris non felis mollis faucibus."
P6 = "Vestibulum volutpat, lacus a ultrices sagittis, mi neque euismod dui, eu pulvinar nunc sapien ornare nisl. Phasellus pede arcu, dapibus eu, fermentum et, dapibus sed, urna. Morbi interdum mollis sapien. Sed ac risus. Phasellus lacinia, magna a ullamcorper laoreet, lectus arcu pulvinar risus, vitae facilisis libero dolor a purus."

PAGE_GT = {
    "S01": " ".join([P1, P2, P3, P4, P5]),
    "S02": " ".join([P1, P2, P3, P4, P5, P6, P1, P2]),
    "S03": " ".join([P1, P2, P3]),
    "S04": " ".join([P1, P2, P3, P4, P5, P6, P1]),
    "S05": " ".join([P1, P2, P3]),
    "S06": " ".join([P1, P2, P3, P4, P5]),
    "S07": " ".join([P1, P2, P3, P4, P5, P6, P1, P2]),
    "S08": " ".join([P1, P2, P3, P4, P5]),
    "S09": " ".join([
        "1. Lorem Ipsum Dolor Sit Amet", P1, P2,
        "2. Curabitur Pretium Tincidunt Lacus", P3, P4,
        "3. Pellentesque Fermentum Dolor", P5, P6,
    ]),
    "S10": " ".join([P1, P2, P3, P4, P5]),
}

# Fixed binarization hyperparameters (identical to makale.qmd)
LOCAL_W = 51
LOCAL_C = 14
SAUVOLA_W = 51
SAUVOLA_K = 0.20
GAUSS_SIGMA = 100
MORPH_RAD = 20
MORPH_SE = cv2.getStructuringElement(
    cv2.MORPH_ELLIPSE, (2 * MORPH_RAD + 1, 2 * MORPH_RAD + 1)
)


def norm_text(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip()


def levenshtein(seq_a, seq_b) -> int:
    n, m = len(seq_a), len(seq_b)
    if n < m:
        seq_a, seq_b, n, m = seq_b, seq_a, m, n
    prev = list(range(m + 1))
    for i, a in enumerate(seq_a, 1):
        curr = [i] + [0] * m
        for j, b in enumerate(seq_b, 1):
            cost = 0 if a == b else 1
            curr[j] = min(prev[j] + 1, curr[j - 1] + 1, prev[j - 1] + cost)
        prev = curr
    return prev[m]


def estimate_deskew_angle(gray_ref: np.ndarray) -> float:
    """Estimate fixed page skew angle in [-3, +3] deg from balanced-light reference."""
    bg = cv2.GaussianBlur(gray_ref, (0, 0), GAUSS_SIGMA).astype(np.float32) + 1.0
    nm = cv2.normalize(
        gray_ref.astype(np.float32) / bg, None, 0, 255, cv2.NORM_MINMAX
    ).astype(np.uint8)
    _, inv = cv2.threshold(nm, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
    small = cv2.resize(
        (inv > 0).astype(np.uint8),
        (inv.shape[1] // 4, inv.shape[0] // 4),
        interpolation=cv2.INTER_AREA,
    )
    h, w = small.shape
    best_ang, best_var = 0.0, -1.0
    for ang in np.linspace(-3.0, 3.0, 61):
        M = cv2.getRotationMatrix2D((w / 2.0, h / 2.0), float(ang), 1.0)
        rot = cv2.warpAffine(small, M, (w, h), flags=cv2.INTER_NEAREST)
        v = float(np.var(rot.sum(axis=1)))
        if v > best_var:
            best_var, best_ang = v, float(ang)
    return round(best_ang, 2)


def rotate_binary(bw_text_black: np.ndarray, angle_deg: float) -> np.ndarray:
    if abs(angle_deg) < 1e-6:
        return bw_text_black
    h, w = bw_text_black.shape
    M = cv2.getRotationMatrix2D((w / 2.0, h / 2.0), angle_deg, 1.0)
    return cv2.warpAffine(
        bw_text_black, M, (w, h), flags=cv2.INTER_NEAREST, borderValue=255
    )


def rotate_gray(gray: np.ndarray, angle_deg: float) -> np.ndarray:
    if abs(angle_deg) < 1e-6:
        return gray
    h, w = gray.shape
    M = cv2.getRotationMatrix2D((w / 2.0, h / 2.0), angle_deg, 1.0)
    return cv2.warpAffine(
        gray, M, (w, h), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE
    )


def sauvola_text_mask(gray: np.ndarray) -> np.ndarray:
    g = gray.astype(np.float32)
    mu = cv2.boxFilter(g, cv2.CV_32F, (SAUVOLA_W, SAUVOLA_W), borderType=cv2.BORDER_REFLECT)
    mu2 = cv2.boxFilter(g * g, cv2.CV_32F, (SAUVOLA_W, SAUVOLA_W), borderType=cv2.BORDER_REFLECT)
    sd = np.sqrt(np.maximum(mu2 - mu * mu, 0.0))
    return g <= mu * (1.0 + SAUVOLA_K * (sd / 128.0 - 1.0))


def run_five_methods(gray: np.ndarray) -> dict:
    _, bw_otsu = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
    bw_yerel = cv2.adaptiveThreshold(
        gray, 255, cv2.ADAPTIVE_THRESH_MEAN_C, cv2.THRESH_BINARY_INV, LOCAL_W, LOCAL_C
    )
    bw_sauv = sauvola_text_mask(gray)

    bg_g = cv2.GaussianBlur(gray, (0, 0), GAUSS_SIGMA).astype(np.float32) + 1.0
    norm_g = cv2.normalize(
        gray.astype(np.float32) / bg_g, None, 0, 255, cv2.NORM_MINMAX
    ).astype(np.uint8)
    _, bw_gauss = cv2.threshold(norm_g, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)

    h, w = gray.shape
    sm = cv2.resize(gray, (w // 4, h // 4), interpolation=cv2.INTER_AREA)
    bg_ds = cv2.resize(
        cv2.GaussianBlur(sm, (0, 0), GAUSS_SIGMA / 4.0), (w, h), interpolation=cv2.INTER_LINEAR
    ).astype(np.float32) + 1.0
    norm_ds = cv2.normalize(
        gray.astype(np.float32) / bg_ds, None, 0, 255, cv2.NORM_MINMAX
    ).astype(np.uint8)
    _, bw_gauss_ds4 = cv2.threshold(norm_ds, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)

    bg_m = cv2.morphologyEx(gray, cv2.MORPH_CLOSE, MORPH_SE).astype(np.float32) + 1.0
    norm_m = cv2.normalize(
        gray.astype(np.float32) / bg_m, None, 0, 255, cv2.NORM_MINMAX
    ).astype(np.uint8)
    _, bw_morph = cv2.threshold(norm_m, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)

    return {
        "otsu": np.where(bw_otsu > 0, 0, 255).astype(np.uint8),
        "yerel": np.where(bw_yerel > 0, 0, 255).astype(np.uint8),
        "sauvola": np.where(bw_sauv, 0, 255).astype(np.uint8),
        "gauss_otsu": np.where(bw_gauss > 0, 0, 255).astype(np.uint8),
        "gauss_otsu_ds4": np.where(bw_gauss_ds4 > 0, 0, 255).astype(np.uint8),
        "morph_otsu": np.where(bw_morph > 0, 0, 255).astype(np.uint8),
    }


def main():
    t0 = time.time()
    gt_rows = []
    res_rows = []

    for i in range(1, 11):
        pid = f"S{i:02d}"
        split = "dev" if i <= 2 else "test"
        gt_str = norm_text(PAGE_GT[pid])
        gt_words = gt_str.split(" ")

        ref_gray = cv2.imread(str(ALIGNED_DIR / f"{pid.lower()}_dengeli.jpg"), cv2.IMREAD_GRAYSCALE)
        deskew_deg = estimate_deskew_angle(ref_gray)
        gt_rows.append({
            "page_id": pid,
            "split": split,
            "deskew_deg": deskew_deg,
            "gt_chars": len(gt_str),
            "gt_words": len(gt_words),
            "gt_text": gt_str,
        })

        for cond in ("dengeli", "hafif", "belirgin"):
            gray = cv2.imread(str(ALIGNED_DIR / f"{pid.lower()}_{cond}.jpg"), cv2.IMREAD_GRAYSCALE)
            outputs = {"grayscale": gray}
            outputs.update(run_five_methods(gray))
            for method, img_in in outputs.items():
                img_rot = rotate_gray(img_in, deskew_deg) if method == "grayscale" else rotate_binary(img_in, deskew_deg)
                ocr_raw = pytesseract.image_to_string(img_rot, lang="eng", config=TESS_CONFIG)
                ocr_str = norm_text(ocr_raw)
                ocr_words = ocr_str.split(" ") if ocr_str else []

                c_ed = levenshtein(ocr_str, gt_str)
                w_ed = levenshtein(ocr_words, gt_words)
                cer = c_ed / len(gt_str) * 100.0
                wer = w_ed / len(gt_words) * 100.0

                res_rows.append({
                    "page_id": pid,
                    "split": split,
                    "condition": cond,
                    "method": method,
                    "deskew_deg": deskew_deg,
                    "gt_chars": len(gt_str),
                    "gt_words": len(gt_words),
                    "ocr_chars": len(ocr_str),
                    "char_edits": c_ed,
                    "word_edits": w_ed,
                    "cer_pct": round(cer, 4),
                    "wer_pct": round(wer, 4),
                })
        print(f"Done {pid} (deskew={deskew_deg:+.1f} deg, elapsed={time.time()-t0:.1f}s)")

    pd.DataFrame(gt_rows).to_csv(OUT_GT, index=False, encoding="utf-8")
    df = pd.DataFrame(res_rows)
    df.to_csv(OUT_RES, index=False, encoding="utf-8")

    tdf = df[df["split"] == "test"]
    print("\n=== TEST SET OCR SUMMARY (S03-S10, n=8) ===")
    for c in ("dengeli", "hafif", "belirgin"):
        print(f"[{c.upper()}]")
        for m in ("grayscale", "otsu", "yerel", "sauvola", "gauss_otsu", "gauss_otsu_ds4", "morph_otsu"):
            s = tdf[(tdf["condition"] == c) & (tdf["method"] == m)]
            print(
                f"  {m:10s} | CER={s['cer_pct'].mean():5.2f}% ± {s['cer_pct'].std(ddof=1):5.2f}% "
                f"| WER={s['wer_pct'].mean():5.2f}% ± {s['wer_pct'].std(ddof=1):5.2f}%"
            )


if __name__ == "__main__":
    main()
