"""
Generates 3 publication-grade 300-DPI figures for the short-version manuscript
in BOTH Turkish (figures_kisa/) and English (scratch/kisa_figs_en/).

Figures:
  1. S03 sample photos under 3 lighting setups + simplified 4-step reference-free pipeline
  2. Page-level paired CER plot (S03-S10, Soft & Sharp shadow, symlog y-axis, Okabe-Ito palette)
  3. Qualitative S03 sharp-shadow example: 1D intensity profiles (raw T=142 vs normalized T=109)
     + visual text-crop panels (Grayscale, Otsu, Gaussian IC + Otsu) with single-image CER
"""

from pathlib import Path

import cv2
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch
from matplotlib.ticker import FixedLocator, FuncFormatter
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "data" / "images"
DATA_DIR = ROOT / "data"
TR_DIR = ROOT / "figures_kisa"
EN_DIR = Path(
    r"C:\Users\Cagdas\.gemini\antigravity\brain\e5493fdb-9743-4f6f-8545-f0d9d8141a5a"
    r"\scratch\kisa_figs_en"
)
TR_DIR.mkdir(parents=True, exist_ok=True)
EN_DIR.mkdir(parents=True, exist_ok=True)

# Generic fixed crop used in single-image OCR pipeline (2820 x 2935)
Y1, Y2, X1, X2 = 280, 3215, 102, 2922
GAUSS_SIGMA = 100
MORPH_SE = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (41, 41))

plt.rcParams.update({
    "font.family": "DejaVu Serif",
    "axes.edgecolor": "#444444",
    "axes.linewidth": 0.75,
})


def fmt_num(val: float, dec: int, lang: str) -> str:
    s = f"{val:.{dec}f}"
    return s.replace(".", ",") if lang == "tr" else s


def make_fig1(out_path: Path, lang: str):
    fig = plt.figure(figsize=(6.9, 4.15), dpi=300)
    gs = fig.add_gridspec(2, 3, height_ratios=[3.3, 1.15], hspace=0.28, wspace=0.08)

    if lang == "tr":
        cond_titles = [
            ("(a) Dengeli Işık (S03)", "dengeli"),
            ("(b) Yumuşak Gölge (S03)", "hafif"),
            ("(c) Belirgin Yarı Sayfa Gölgesi (S03)", "belirgin"),
        ]
        steps = [
            ("1. Ham Görüntü", "Sabit kırpma\n2820 × 2935 px", "#EBF5FB", "#2E86AB"),
            ("2. Eğim & Aydınlatma", "Öz-eğim kestirimi;\nGauss veya Morf. AD", "#EAFAF1", "#009E73"),
            ("3. Küresel Otsu", "Tek eşikle\nikili maske", "#FEF5E7", "#D55E00"),
            ("4. Tesseract 5.4.0", "Sözlüksüz OCR\nve CER (%)", "#F4ECF7", "#6C3483"),
        ]
    else:
        cond_titles = [
            ("(a) Balanced Light (S03)", "dengeli"),
            ("(b) Soft Shadow (S03)", "hafif"),
            ("(c) Sharp Half-Page Shadow (S03)", "belirgin"),
        ]
        steps = [
            ("1. Raw Image", "Fixed crop\n2820 × 2935 px", "#EBF5FB", "#2E86AB"),
            ("2. Deskew & IC", "Self-estimated skew;\nGauss. or Morph. IC", "#EAFAF1", "#009E73"),
            ("3. Global Otsu", "Single-threshold\nbinary mask", "#FEF5E7", "#D55E00"),
            ("4. Tesseract 5.4.0", "Dictionary-disabled\nOCR & CER (%)", "#F4ECF7", "#6C3483"),
        ]

    for j, (title, cond) in enumerate(cond_titles):
        ax = fig.add_subplot(gs[0, j])
        img = cv2.imread(str(RAW_DIR / f"s03_{cond}.jpg"), cv2.IMREAD_GRAYSCALE)
        img_sm = cv2.resize(img, (0, 0), fx=0.25, fy=0.25, interpolation=cv2.INTER_AREA)
        ax.imshow(img_sm, cmap="gray", vmin=0, vmax=255)
        ax.set_title(title, fontsize=7.9, fontweight="bold", pad=4)
        ax.set_xticks([])
        ax.set_yticks([])
        for sp in ax.spines.values():
            sp.set_edgecolor("#555555")
            sp.set_linewidth(0.7)

    # Bottom simplified 4-step pipeline
    ax_p = fig.add_subplot(gs[1, :])
    ax_p.set_xlim(0, 10)
    ax_p.set_ylim(0, 1.5)
    ax_p.axis("off")

    box_w = 2.08
    gap = 0.42
    x0 = 0.21
    y0 = 0.18
    box_h = 1.02

    for idx, (head, sub, fc, ec) in enumerate(steps):
        xp = x0 + idx * (box_w + gap)
        rect = FancyBboxPatch(
            (xp, y0), box_w, box_h,
            boxstyle="round,pad=0.04,rounding_size=0.10",
            facecolor=fc, edgecolor=ec, linewidth=1.25,
        )
        ax_p.add_patch(rect)
        ax_p.text(xp + box_w / 2, y0 + 0.69, head, ha="center", va="center",
                  fontsize=8.0, fontweight="bold", color="#1A1A1A")
        ax_p.text(xp + box_w / 2, y0 + 0.30, sub, ha="center", va="center",
                  fontsize=6.9, color="#333333", linespacing=1.25)
        if idx < 3:
            ax_p.annotate(
                "", xy=(xp + box_w + gap - 0.05, y0 + box_h / 2),
                xytext=(xp + box_w + 0.05, y0 + box_h / 2),
                arrowprops=dict(arrowstyle="-|>,head_width=0.22,head_length=0.30", lw=1.2, color="#444444"),
            )

    fig.subplots_adjust(left=0.02, right=0.98, top=0.93, bottom=0.03)
    fig.savefig(out_path, dpi=300, facecolor="white")
    plt.close(fig)


def make_fig2(out_path: Path, lang: str):
    si = pd.read_csv(DATA_DIR / "ocr_single_image.csv")
    pages = [f"S{i:02d}" for i in range(3, 11)]
    x = np.arange(len(pages))

    # Colorblind-safe Okabe-Ito palette
    series = [
        ("grayscale", "#444444", "o", "-", "Doğrudan Gri Düzey" if lang == "tr" else "Direct Grayscale"),
        ("otsu", "#D55E00", "s", "--", "Küresel Otsu" if lang == "tr" else "Global Otsu"),
        ("gauss_otsu", "#0072B2", "^", "-", "Gauss AD + Otsu" if lang == "tr" else "Gaussian IC + Otsu"),
        ("morph_otsu", "#009E73", "D", ":", "Morfolojik AD + Otsu" if lang == "tr" else "Morphological IC + Otsu"),
    ]
    panels = [
        ("hafif", "(a) Yumuşak Gölge (Düşük Işık)" if lang == "tr" else "(a) Soft Shadow (Low Light)"),
        ("belirgin", "(b) Belirgin Yarı Sayfa Gölgesi" if lang == "tr" else "(b) Sharp Half-Page Shadow"),
    ]

    fig, axes = plt.subplots(1, 2, figsize=(7.0, 3.35), sharey=True, dpi=300)
    for ax, (cond, title) in zip(axes, panels):
        sub = si[si["condition"] == cond]
        # Vertical connector lines showing paired drop from Grayscale to Gaussian IC
        for xi, pid in zip(x, pages):
            yg = float(sub[(sub["page_id"] == pid) & (sub["method"] == "grayscale")]["cer_pct"].iloc[0])
            yc = float(sub[(sub["page_id"] == pid) & (sub["method"] == "gauss_otsu")]["cer_pct"].iloc[0])
            ax.plot([xi, xi], [yc, yg], color="#B8D4E8", linewidth=1.6, zorder=1)

        for mkod, color, marker, ls, lbl in series:
            vals = [float(sub[(sub["page_id"] == pid) & (sub["method"] == mkod)]["cer_pct"].iloc[0]) for pid in pages]
            ax.plot(x, vals, color=color, marker=marker, linestyle=ls, linewidth=1.3,
                    markersize=5.2, markeredgecolor="white", markeredgewidth=0.45, label=lbl, zorder=3)

        ax.set_yscale("symlog", linthresh=1.0, linscale=0.6)
        ax.set_ylim(-0.08, 130)
        ticks = [0, 1, 2, 5, 10, 25, 50, 100]
        ax.yaxis.set_major_locator(FixedLocator(ticks))
        ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{int(v)}"))
        ax.set_xticks(x)
        ax.set_xticklabels(pages, fontsize=8.0)
        ax.set_title(title, fontsize=9.0, fontweight="bold", pad=6)
        ax.grid(axis="y", linestyle=":", alpha=0.5, color="#888888")
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)

    axes[0].set_ylabel("Karakter Hata Oranı — CER (%)" if lang == "tr" else "Character Error Rate — CER (%)", fontsize=8.5)
    axes[0].set_xlabel("Değerlendirme Sayfası" if lang == "tr" else "Test Page", fontsize=8.5)
    axes[1].set_xlabel("Değerlendirme Sayfası" if lang == "tr" else "Test Page", fontsize=8.5)

    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="upper center", ncol=4, frameon=False, fontsize=7.6,
               bbox_to_anchor=(0.52, 0.995), handlelength=2.1, columnspacing=1.1)
    fig.subplots_adjust(left=0.09, right=0.985, top=0.82, bottom=0.16, wspace=0.08)
    fig.savefig(out_path, dpi=300, facecolor="white")
    plt.close(fig)


def make_fig3(out_path: Path, lang: str):
    raw = cv2.imread(str(RAW_DIR / "s03_belirgin.jpg"), cv2.IMREAD_GRAYSCALE)
    crop = raw[Y1:Y2, X1:X2]
    t_orig, bw_otsu = cv2.threshold(crop, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
    bg_g = cv2.GaussianBlur(crop, (0, 0), GAUSS_SIGMA).astype(np.float32) + 1.0
    norm_g = cv2.normalize(crop.astype(np.float32) / bg_g, None, 0, 255, cv2.NORM_MINMAX).astype(np.uint8)
    t_norm, bw_gauss = cv2.threshold(norm_g, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)

    # Extract 3 clean complete text lines across the sharp shadow boundary
    sy1, sy2, sx1, sx2 = 685, 1135, 480, 2360
    strip_gray = crop[sy1:sy2, sx1:sx2]
    strip_bg = bg_g[sy1:sy2, sx1:sx2]
    strip_norm = norm_g[sy1:sy2, sx1:sx2]
    strip_otsu = np.where(bw_otsu[sy1:sy2, sx1:sx2] > 0, 0, 255).astype(np.uint8)
    strip_gauss = np.where(bw_gauss[sy1:sy2, sx1:sx2] > 0, 0, 255).astype(np.uint8)

    mid_y = strip_gray.shape[0] // 2
    prof_orig = strip_gray[mid_y - 2 : mid_y + 3, :].mean(axis=0)
    prof_bg = strip_bg[mid_y - 2 : mid_y + 3, :].mean(axis=0)
    prof_norm = strip_norm[mid_y - 2 : mid_y + 3, :].mean(axis=0)
    xs = np.arange(len(prof_orig))

    si = pd.read_csv(DATA_DIR / "ocr_single_image.csv")
    s03 = si[(si["page_id"] == "S03") & (si["condition"] == "belirgin")].set_index("method")
    c_g = fmt_num(float(s03.loc["grayscale", "cer_pct"]), 2, lang)
    c_o = fmt_num(float(s03.loc["otsu", "cer_pct"]), 2, lang)
    c_ga = fmt_num(float(s03.loc["gauss_otsu", "cer_pct"]), 2, lang)

    fig = plt.figure(figsize=(6.9, 6.75), dpi=300)
    outer = fig.add_gridspec(2, 1, height_ratios=[2.55, 2.75], hspace=0.33,
                             left=0.085, right=0.985, top=0.955, bottom=0.025)
    gs_top = outer[0].subgridspec(2, 1, hspace=0.44)
    gs_bot = outer[1].subgridspec(3, 1, hspace=0.36)

    # (a) Original profile
    ax1 = fig.add_subplot(gs_top[0])
    ax1.plot(xs, prof_orig, color="#2C3E50", lw=0.7,
             label="Özgün gri profil $I(x)$" if lang == "tr" else "Raw grayscale profile $I(x)$")
    ax1.plot(xs, prof_bg, color="#D55E00", lw=1.4,
             label=r"Gauss arka plan $\hat{L}_G(x)$ ($\sigma=100$)" if lang == "tr" else r"Gaussian background $\hat{L}_G(x)$ ($\sigma=100$)")
    ax1.axhline(t_orig, color="#C0392B", ls="--", lw=1.15,
                label=(f"Ham gri ölçek eşiği ($T = {int(round(t_orig))}$)" if lang == "tr"
                       else f"Raw-scale Otsu threshold ($T = {int(round(t_orig))}$)"))
    ax1.set_ylim(0, 265)
    ax1.set_xlim(0, len(xs))
    ax1.set_ylabel("Gri Değer" if lang == "tr" else "Gray Level", fontsize=8.0)
    ax1.set_title("(a) Aydınlatma Düzeltmesi Öncesi 1B Parlaklık Profili (Ham Ölçek)" if lang == "tr"
                  else "(a) 1D Luminance Profile Before Correction (Raw Scale)",
                  fontsize=8.6, fontweight="bold", loc="left", pad=3)
    ax1.legend(loc="lower left", frameon=True, facecolor="white", framealpha=0.92, fontsize=6.9, ncol=3, borderpad=0.25)
    ax1.grid(ls=":", alpha=0.45)
    ax1.tick_params(labelsize=7.4)

    # (b) Corrected normalized profile
    ax2 = fig.add_subplot(gs_top[1], sharex=ax1)
    ax2.plot(xs, prof_norm, color="#0072B2", lw=0.7,
             label=r"Düzeltilmiş profil $I_{\mathrm{düz},G}(x)$" if lang == "tr" else r"Corrected profile $I_{\mathrm{corr},G}(x)$")
    ax2.axhline(t_norm, color="#009E73", ls="--", lw=1.15,
                label=(f"Normalize ölçek eşiği ($T = {int(round(t_norm))}$)" if lang == "tr"
                       else f"Normalized-scale Otsu threshold ($T = {int(round(t_norm))}$)"))
    ax2.set_ylim(0, 265)
    ax2.set_ylabel("Normalize" if lang == "tr" else "Normalized", fontsize=8.0)
    ax2.set_xlabel("Yatay Konum (piksel)" if lang == "tr" else "Horizontal Position (pixels)", fontsize=7.8)
    ax2.set_title("(b) Gauss Aydınlatma Düzeltmesi Sonrası 1B Profil (Normalize [0, 255] Ölçeği)" if lang == "tr"
                  else "(b) 1D Profile After Gaussian Correction (Normalized [0, 255] Scale)",
                  fontsize=8.6, fontweight="bold", loc="left", pad=3)
    ax2.legend(loc="lower left", frameon=True, facecolor="white", framealpha=0.92, fontsize=6.9, ncol=2, borderpad=0.25)
    ax2.grid(ls=":", alpha=0.45)
    ax2.tick_params(labelsize=7.4)

    # Visual strips
    strips = [
        (strip_gray, f"(c) Ham Gri Düzey Kesit (S03 tam sayfa tekil çekim CER: %{c_g})" if lang == "tr"
         else f"(c) Raw Grayscale Strip (S03 full-page single-image CER: {c_g}%)"),
        (strip_otsu, f"(d) Düzeltmesiz Küresel Otsu (CER: %{c_o})" if lang == "tr"
         else f"(d) Uncorrected Global Otsu (CER: {c_o}%)"),
        (strip_gauss, f"(e) Gauss AD + Otsu (CER: %{c_ga})" if lang == "tr"
         else f"(e) Gaussian IC + Otsu (CER: {c_ga}%)"),
    ]
    for idx, (arr, title) in enumerate(strips):
        ax = fig.add_subplot(gs_bot[idx])
        ax.imshow(arr, cmap="gray", vmin=0, vmax=255, interpolation="nearest", aspect="auto")
        ax.set_title(title, fontsize=8.4, fontweight="bold", loc="left", pad=3.0)
        ax.set_xticks([])
        ax.set_yticks([])
        for sp in ax.spines.values():
            sp.set_edgecolor("#555555")
            sp.set_linewidth(0.6)

    fig.savefig(out_path, dpi=300, facecolor="white")
    plt.close(fig)
    print(f"Fig 3 ({lang}): raw T={t_orig:.1f}, norm T={t_norm:.1f}")


def main():
    make_fig1(TR_DIR / "fig1_veri_akis_tr.png", "tr")
    make_fig2(TR_DIR / "fig2_cer_sayfalar_tr.png", "tr")
    make_fig3(TR_DIR / "fig3_nitel_s03_tr.png", "tr")
    make_fig1(EN_DIR / "fig1_dataset_pipeline_en.png", "en")
    make_fig2(EN_DIR / "fig2_cer_pages_en.png", "en")
    make_fig3(EN_DIR / "fig3_qualitative_en.png", "en")
    print("Generated all 6 short-version figures successfully.")


if __name__ == "__main__":
    main()
