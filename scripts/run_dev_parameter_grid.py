"""Generate development-page ROI F1 scores for the sigma and r parameter grids."""

from pathlib import Path

import cv2
import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
ALIGNED_DIR = DATA_DIR / "aligned"
MASK_DIR = DATA_DIR / "masks"
OUT_CSV = DATA_DIR / "dev_parameter_grid.csv"

SIGMA_GRID = (25, 35, 45, 60, 80, 100, 130)
R_GRID = (15, 20, 25, 30, 40, 50)
PAGES = ("S01", "S02")
CONDITIONS = ("dengeli", "hafif", "belirgin")


def roi_pixel_f1(pred: np.ndarray, gt: np.ndarray) -> float:
    tp = int((pred & gt).sum())
    fp = int((pred & ~gt).sum())
    fn = int((~pred & gt).sum())
    denominator = 2 * tp + fp + fn
    return 2 * tp / denominator if denominator else 0.0


def gaussian_otsu(gray: np.ndarray, sigma: int) -> np.ndarray:
    bg = cv2.GaussianBlur(gray, (0, 0), sigma).astype(np.float32) + 1.0
    normalized = cv2.normalize(
        gray.astype(np.float32) / bg,
        None,
        0,
        255,
        cv2.NORM_MINMAX,
    ).astype(np.uint8)
    _, binary = cv2.threshold(
        normalized,
        0,
        255,
        cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU,
    )
    return binary > 0


def morph_otsu(gray: np.ndarray, radius: int) -> np.ndarray:
    kernel = cv2.getStructuringElement(
        cv2.MORPH_ELLIPSE,
        (2 * radius + 1, 2 * radius + 1),
    )
    bg = cv2.morphologyEx(gray, cv2.MORPH_CLOSE, kernel).astype(np.float32) + 1.0
    normalized = cv2.normalize(
        gray.astype(np.float32) / bg,
        None,
        0,
        255,
        cv2.NORM_MINMAX,
    ).astype(np.uint8)
    _, binary = cv2.threshold(
        normalized,
        0,
        255,
        cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU,
    )
    return binary > 0


def main() -> None:
    rois = pd.read_csv(DATA_DIR / "roi_boxes.csv").set_index("page_id")
    rows = []

    for page in PAGES:
        roi = rois.loc[page]
        x1, y1, x2, y2 = (
            int(roi["x1"]),
            int(roi["y1"]),
            int(roi["x2"]),
            int(roi["y2"]),
        )
        mask = cv2.imread(
            str(MASK_DIR / f"{page.lower()}_mask.png"),
            cv2.IMREAD_GRAYSCALE,
        )
        if mask is None:
            raise FileNotFoundError(f"Missing mask: {page.lower()}_mask.png")
        gt = mask == 0

        for param, values, method in (
            ("sigma", SIGMA_GRID, gaussian_otsu),
            ("r", R_GRID, morph_otsu),
        ):
            for value in values:
                page_f1 = []
                for condition in CONDITIONS:
                    gray = cv2.imread(
                        str(ALIGNED_DIR / f"{page.lower()}_{condition}.jpg"),
                        cv2.IMREAD_GRAYSCALE,
                    )
                    if gray is None:
                        raise FileNotFoundError(
                            f"Missing aligned image: {page.lower()}_{condition}.jpg"
                        )
                    pred = method(gray, value)
                    page_f1.append(
                        roi_pixel_f1(
                            pred[y1:y2, x1:x2],
                            gt,
                        )
                    )
                rows.append(
                    {
                        "param": param,
                        "value": value,
                        "page": page,
                        "roi_pixel_f1": float(np.mean(page_f1)),
                    }
                )

    grid_df = pd.DataFrame(rows)
    grid_df.to_csv(OUT_CSV, index=False, encoding="utf-8")
    print(f"Saved {OUT_CSV} ({len(grid_df)} rows)")


if __name__ == "__main__":
    main()
