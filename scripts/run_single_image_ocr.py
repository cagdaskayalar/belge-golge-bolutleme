"""
Reference-free single-image OCR validation on raw unaligned shadowed photographs
(data/images/s03..s10_{hafif,belirgin}.jpg) without using any balanced-light photo,
homography alignment, or reference-derived deskew angle.

Outputs:
  - data/ocr_single_image.csv : 112-row OCR table (8 test pages x 2 shadows x 7 inputs)
"""

import sys
import time
from pathlib import Path

import cv2
import pandas as pd
import pytesseract

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import run_ocr_eval as roe

RAW_DIR = ROOT / "data" / "images"
OUT_CSV = ROOT / "data" / "ocr_single_image.csv"

# Single fixed generic crop removing the top ID header strip and outer margin (2820 x 2935)
Y1, Y2, X1, X2 = 280, 3215, 102, 2922


def main():
    t0 = time.time()
    gt_df = pd.read_csv(ROOT / "data" / "ocr_gt.csv").set_index("page_id")
    rows = []

    for i in range(3, 11):
        pid = f"S{i:02d}"
        gt_str = str(gt_df.loc[pid, "gt_text"])
        gt_words = gt_str.split(" ")

        for cond in ("hafif", "belirgin"):
            raw = cv2.imread(str(RAW_DIR / f"{pid.lower()}_{cond}.jpg"), cv2.IMREAD_GRAYSCALE)
            crop = raw[Y1:Y2, X1:X2]
            # Self-estimated deskew angle directly from the shadowed image (zero balanced-light reference)
            self_deg = roe.estimate_deskew_angle(crop)

            outputs = {"grayscale": crop}
            outputs.update(roe.run_five_methods(crop))

            for method, img_in in outputs.items():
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
                    "condition": cond,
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
        print(f"Done {pid} (elapsed={time.time() - t0:.1f}s)")

    df = pd.DataFrame(rows)
    df.to_csv(OUT_CSV, index=False, encoding="utf-8")
    print(f"\nSaved {OUT_CSV} ({len(df)} rows)")
    for cond in ("hafif", "belirgin"):
        print(f"\n[{cond.upper()} - REFERENCE-FREE SINGLE IMAGE]")
        for m in ("grayscale", "otsu", "yerel", "sauvola", "gauss_otsu", "gauss_otsu_ds4", "morph_otsu"):
            s = df[(df["condition"] == cond) & (df["method"] == m)]
            print(
                f"  {m:15s} | CER={s['cer_pct'].mean():5.2f}% ± {s['cer_pct'].std(ddof=1):5.2f}% "
                f"| WER={s['wer_pct'].mean():5.2f}% ± {s['wer_pct'].std(ddof=1):5.2f}%"
            )


if __name__ == "__main__":
    main()
