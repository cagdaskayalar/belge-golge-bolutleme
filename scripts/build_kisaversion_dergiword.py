"""
Builds kısaversiondergiword.docx from the official Scientific Research Communications (SRC)
Word template with the concise, single-claim English short-version manuscript matching
makale_kisa.qmd / kısaversion.pdf / kısaversion.md 1:1.

Outputs:
  - kısaversiondergiword.docx (uses 300-DPI English figures from scratch/kisa_figs_en/)
Does NOT modify makale.qmd, makale_kisa.qmd, dergiword.docx, or any data/*.csv file.
"""

from __future__ import annotations

import copy
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

import docx
import pandas as pd
from lxml import etree
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import build_dergiword as bd

OUT_DOCX = ROOT / "kısaversiondergiword.docx"
FIG_DIR = ROOT / "figures_kisa_en"
DATA_DIR = ROOT / "data"

SHORT_TITLE = (
    "Effect of Illumination Correction on OCR Accuracy in Shadowed "
    "Smartphone Photographs: An Exploratory Experiment"
)

EQUATIONS_LATEX = [
    r"B_{\text{Otsu}}(x, y) = \begin{cases} 1, & I(x, y) \le T_{\text{Otsu}} \\ 0, & \text{otherwise} \end{cases}",
    r"R_G(x, y) = \frac{I(x, y)}{\hat{L}_G(x, y) + \varepsilon}, \qquad I_{\text{corr},G}(x, y) = 255 \cdot \frac{R_G(x, y) - \min(R_G)}{\max(R_G) - \min(R_G)}",
    r"R_M(x, y) = \frac{I(x, y)}{(I \bullet S_r)(x, y) + \varepsilon}, \qquad I_{\text{corr},M}(x, y) = 255 \cdot \frac{R_M(x, y) - \min(R_M)}{\max(R_M) - \min(R_M)}",
    r"\text{CER (\%)} = \frac{S_c + D_c + I_c}{N_c} \times 100",
]

REFERENCES_SHORT_APA7: list[tuple[list[tuple[str, str]], str | None]] = [
    ([("n", "Bako, S., Darabi, S., Shechtman, E., Wang, J., Sunkavalli, K., & Sen, P. (2017). Removing shadows from images of documents. In "), ("i", "Computer Vision – ACCV 2016"), ("n", " (Lecture Notes in Computer Science, Vol. 10113, pp. 173–183). Springer. ")], "https://doi.org/10.1007/978-3-319-54187-7_12"),
    ([("n", "Bloechle, J.-L., Hennebert, J., & Gisler, C. (2024). ZigZag: A robust adaptive approach to non-uniformly illuminated document image binarization. In "), ("i", "Proceedings of the ACM Symposium on Document Engineering 2024 (DocEng '24)"), ("n", " (pp. 1–10). ACM. ")], "https://doi.org/10.1145/3685650.3685661"),
    ([("n", "Burie, J.-C., Chazalon, J., Coustaty, M., Eskenazi, S., Luqman, M. M., Mehri, M., Nayef, N., Ogier, J.-M., Prum, S., & Rusiñol, M. (2015). ICDAR2015 competition on smartphone document capture and OCR (SmartDoc). In "), ("i", "2015 13th International Conference on Document Analysis and Recognition (ICDAR)"), ("n", " (pp. 1161–1165). IEEE. ")], "https://doi.org/10.1109/ICDAR.2015.7333943"),
    ([("n", "Calvo-Zaragoza, J., & Gallego, A.-J. (2019). A selectional auto-encoder approach for document image binarization. "), ("i", "Pattern Recognition, 86"), ("n", ", 37–47. ")], "https://doi.org/10.1016/j.patcog.2018.08.011"),
    ([("n", "Chaves, G. P., Vieira, T., de F. P. e Silva, G., Lins, R. D., & Simske, S. J. (2025). Binarizing photographed document images 2025: Quality, time and space assessment. In "), ("i", "Proceedings of the 2025 ACM Symposium on Document Engineering (DocEng '25)"), ("n", " (pp. 1–10). ACM. ")], "https://doi.org/10.1145/3704268.3758318"),
    ([("n", "Efron, B. (1979). Bootstrap methods: Another look at the jackknife. "), ("i", "The Annals of Statistics, 7"), ("n", "(1), 1–26. ")], "https://doi.org/10.1214/aos/1176344552"),
    ([("n", "Gonzalez, R. C., & Woods, R. E. (2018). "), ("i", "Digital image processing"), ("n", " (4th ed.). Pearson.")], None),
    ([("n", "Harris, C. R., Millman, K. J., van der Walt, S. J., Gommers, R., Virtanen, P., Cournapeau, D., Wieser, E., Taylor, J., Berg, S., Smith, N. J., Kern, R., Picus, M., Hoyer, S., van Kerkwijk, M. H., Brett, M., Haldane, A., Fernández del Río, J., Wiebe, M., Peterson, P., . . . Oliphant, T. E. (2020). Array programming with NumPy. "), ("i", "Nature, 585"), ("n", "(7825), 357–362. ")], "https://doi.org/10.1038/s41586-020-2649-2"),
    ([("n", "Hesterberg, T. C. (2015). What teachers should know about the bootstrap: Resampling in the undergraduate statistics curriculum. "), ("i", "The American Statistician, 69"), ("n", "(4), 371–386. ")], "https://doi.org/10.1080/00031305.2015.1089789"),
    ([("n", "Hodges, J. L., & Lehmann, E. L. (1963). Estimates of location based on rank tests. "), ("i", "The Annals of Mathematical Statistics, 34"), ("n", "(2), 598–611. ")], "https://doi.org/10.1214/aoms/1177704172"),
    ([("n", "Hunter, J. D. (2007). Matplotlib: A 2D graphics environment. "), ("i", "Computing in Science & Engineering, 9"), ("n", "(3), 90–95. ")], "https://doi.org/10.1109/MCSE.2007.55"),
    ([("n", "Jung, S., Hasan, M. A., & Kim, C. (2019). Water-filling: An efficient algorithm for digitized document shadow removal. In "), ("i", "Computer Vision – ACCV 2018"), ("n", " (Lecture Notes in Computer Science, Vol. 11363, pp. 398–414). Springer. ")], "https://doi.org/10.1007/978-3-030-20887-5_25"),
    ([("n", "Kittler, J., & Illingworth, J. (1985). On threshold selection using clustering criteria. "), ("i", "IEEE Transactions on Systems, Man, and Cybernetics, SMC-15"), ("n", "(5), 652–655. ")], "https://doi.org/10.1109/TSMC.1985.6313443"),
    ([("n", "Lu, S., Su, B., & Tan, C. L. (2010). Document image binarization using background estimation and stroke edges. "), ("i", "International Journal on Document Analysis and Recognition (IJDAR), 13"), ("n", "(4), 303–314. ")], "https://doi.org/10.1007/s10032-010-0130-8"),
    ([("n", "McKinney, W. (2010). Data structures for statistical computing in Python. In "), ("i", "Proceedings of the 9th Python in Science Conference (SciPy 2010)"), ("n", " (pp. 56–61). ")], "https://doi.org/10.25080/Majora-92bf1922-00a"),
    ([("n", "Navarro, G. (2001). A guided tour to approximate string matching. "), ("i", "ACM Computing Surveys, 33"), ("n", "(1), 31–88. ")], "https://doi.org/10.1145/375360.375365"),
    ([("n", "Niblack, W. (1986). "), ("i", "An introduction to digital image processing"), ("n", ". Prentice-Hall.")], None),
    ([("n", "Otsu, N. (1979). A threshold selection method from gray-level histograms. "), ("i", "IEEE Transactions on Systems, Man, and Cybernetics, 9"), ("n", "(1), 62–66. ")], "https://doi.org/10.1109/TSMC.1979.4310076"),
    ([("n", "Sauvola, J., & Pietikäinen, M. (2000). Adaptive document image binarization. "), ("i", "Pattern Recognition, 33"), ("n", "(2), 225–236. ")], "https://doi.org/10.1016/S0031-3203(99)00055-2"),
    ([("n", "Sezgin, M., & Sankur, B. (2004). Survey over image thresholding techniques and quantitative performance evaluation. "), ("i", "Journal of Electronic Imaging, 13"), ("n", "(1), 146–165. ")], "https://doi.org/10.1117/1.1631315"),
    ([("n", "Smith, R. (2007). An overview of the Tesseract OCR engine. In "), ("i", "Ninth International Conference on Document Analysis and Recognition (ICDAR 2007)"), ("n", " (pp. 629–633). IEEE. ")], "https://doi.org/10.1109/ICDAR.2007.4376991"),
    ([("n", "Souibgui, M. A., & Kessentini, Y. (2022). DE-GAN: A conditional generative adversarial network for document enhancement. "), ("i", "IEEE Transactions on Pattern Analysis and Machine Intelligence, 44"), ("n", "(3), 1180–1191. ")], "https://doi.org/10.1109/TPAMI.2020.3022406"),
    ([("n", "Tesseract OCR Contributors. (n.d.). "), ("i", "Improving the quality of the output"), ("n", ". Tesseract User Manual. Retrieved December 23, 2026, from ")], "https://tesseract-ocr.github.io/tessdoc/ImproveQuality.html"),
    ([("n", "Wilcoxon, F. (1945). Individual comparisons by ranking methods. "), ("i", "Biometrics Bulletin, 1"), ("n", "(6), 80–83. ")], "https://doi.org/10.2307/3001968"),
]


def fmt_signed(val: float, dec: int = 2) -> str:
    sgn = "+" if val >= 0 else "−"
    return f"{sgn}{abs(val):.{dec}f}"


def build_omml_equations_short() -> list[etree._Element]:
    print("[1/3] Converting 4 display equations to native Word OMML via quarto pandoc...")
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
        omaths = xml.findall(f".//{{{bd.M_NS}}}oMathPara")
        if len(omaths) != len(EQUATIONS_LATEX):
            raise RuntimeError(f"Expected {len(EQUATIONS_LATEX)} OMML equations, got {len(omaths)}")
        out = []
        for om in omaths:
            om_copy = copy.deepcopy(om)
            om_pr = om_copy.find(f"{{{bd.M_NS}}}oMathParaPr")
            if om_pr is None:
                om_pr = etree.Element(f"{{{bd.M_NS}}}oMathParaPr")
                om_copy.insert(0, om_pr)
            jc = om_pr.find(f"{{{bd.M_NS}}}jc")
            if jc is None:
                jc = etree.SubElement(om_pr, f"{{{bd.M_NS}}}jc")
            jc.set(f"{{{bd.M_NS}}}val", "left")
            for mr in om_copy.findall(f".//{{{bd.M_NS}}}r"):
                rpr = mr.find(f"{{{bd.W_NS}}}rPr")
                if rpr is None:
                    rpr = etree.Element(f"{{{bd.W_NS}}}rPr")
                    mr.insert(0, rpr)
                rf = rpr.find(f"{{{bd.W_NS}}}rFonts")
                if rf is None:
                    rf = etree.SubElement(rpr, f"{{{bd.W_NS}}}rFonts")
                rf.set(f"{{{bd.W_NS}}}ascii", "Cambria Math")
                rf.set(f"{{{bd.W_NS}}}hAnsi", "Cambria Math")
                sz = rpr.find(f"{{{bd.W_NS}}}sz")
                if sz is None:
                    sz = etree.SubElement(rpr, f"{{{bd.W_NS}}}sz")
                sz.set(f"{{{bd.W_NS}}}val", "21")
                szcs = rpr.find(f"{{{bd.W_NS}}}szCs")
                if szcs is None:
                    szcs = etree.SubElement(rpr, f"{{{bd.W_NS}}}szCs")
                szcs.set(f"{{{bd.W_NS}}}val", "21")
            out.append(om_copy)
        return out


def patch_short_template_zip(src_zip: Path, dst_zip: Path):
    """Reuse bd.patch_template_zip, then update the short-version title in footer2.xml."""
    with tempfile.TemporaryDirectory() as td:
        mid_zip = Path(td) / "mid.docx"
        bd.patch_template_zip(src_zip, mid_zip)
        old_title = (
            "Effect of lighting and shadow setups on Otsu thresholding and the role of "
            "illumination correction in smartphone-captured printed text images: A controlled comparison."
        )
        new_title = (
            "Effect of illumination correction on OCR accuracy in shadowed "
            "smartphone photographs: An exploratory experiment."
        )
        with zipfile.ZipFile(mid_zip, "r") as zin, zipfile.ZipFile(dst_zip, "w", zipfile.ZIP_DEFLATED) as zout:
            for item in zin.infolist():
                buf = zin.read(item.filename)
                if item.filename == "word/footer2.xml":
                    txt = buf.decode("utf-8")
                    assert old_title in txt, "Expected long title in footer2.xml"
                    buf = txt.replace(old_title, new_title).encode("utf-8")
                zout.writestr(item, buf)


def build_docx():
    ommls = build_omml_equations_short()

    manifest_df = pd.read_csv(DATA_DIR / "dataset_manifest.csv")
    si_shadow = pd.read_csv(DATA_DIR / "ocr_single_image.csv")
    si_bal = pd.read_csv(DATA_DIR / "ocr_single_image_balanced.csv")
    stats_df = pd.read_csv(DATA_DIR / "short_statistical_tests.csv")
    all_si = pd.concat([si_shadow, si_bal], ignore_index=True)

    print("[2/3] Assembling kısaversiondergiword.docx from official SRC template...")
    with tempfile.TemporaryDirectory() as td:
        patched_tpl = Path(td) / "tpl_short.docx"
        patch_short_template_zip(bd.TEMPLATE_DOCX, patched_tpl)
        doc = docx.Document(str(patched_tpl))
        body = doc.element.body

        # --- Page 1 Section 0: Title, Authors (keep ORCID drawings), Affiliation ---
        p_title = docx.text.paragraph.Paragraph(body[1], doc)
        for r in list(p_title._p.findall(qn("w:r"))):
            p_title._p.remove(r)
        rt = p_title.add_run(SHORT_TITLE)
        bd.set_run_font(rt, bd.HEAD_FONT, 16, bold=False)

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
            bd.set_run_font(ra, bd.HEAD_FONT, 11)
            if sup:
                ra.font.superscript = True
        p_auth._p.append(orcid_draw_1)
        for text, sup in [(", Furkan Akbaş", False), ("1", True), (" ", False)]:
            ra = p_auth.add_run(text)
            bd.set_run_font(ra, bd.HEAD_FONT, 11)
            if sup:
                ra.font.superscript = True
        p_auth._p.append(orcid_draw_2)

        p_aff = docx.text.paragraph.Paragraph(body[5], doc)
        for r in list(p_aff._p.findall(qn("w:r"))):
            p_aff._p.remove(r)
        r1 = p_aff.add_run("1")
        bd.set_run_font(r1, bd.HEAD_FONT, 9); r1.font.superscript = True
        r2 = p_aff.add_run(
            "İzmir Kâtip Çelebi University, Graduate School of Natural and Applied Sciences, "
            "Department of Software Engineering, 35620, İzmir, Türkiye"
        )
        bd.set_run_font(r2, bd.HEAD_FONT, 9)

        # Remove unused second Delft affiliation paragraph
        body.remove(body[6])

        def find_p(substr: str, start_idx: int = 0):
            for el in list(body)[start_idx:]:
                if el.tag == qn("w:p"):
                    txt = "".join(t.text or "" for t in el.findall(f".//{{{bd.W_NS}}}t"))
                    if substr in txt:
                        return el
            raise KeyError(f"Template paragraph not found: {substr}")

        def replace_p_text(el, new_text: str, font_name=bd.HEAD_FONT, size_pt=8.0, bold=None, justify=False):
            p = docx.text.paragraph.Paragraph(el, doc)
            for r in list(el.findall(qn("w:r"))):
                el.remove(r)
            rn = p.add_run(new_text)
            bd.set_run_font(rn, font_name, size_pt, bold=bold)
            if justify:
                p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY

        # --- Page 1 Section 1 Left Column ---
        replace_p_text(find_p("mehmet.cevik@ikcu.edu.tr"), "cagdaskaya@hotmail.com", bd.HEAD_FONT, 8.0)
        replace_p_text(find_p("Received:"), "Received: [Day Month Year]", bd.HEAD_FONT, 8.0)
        replace_p_text(find_p("Accepted:"), "Accepted: [Day Month Year]", bd.HEAD_FONT, 8.0)
        replace_p_text(find_p("Published:"), "Published: [Day Month Year]", bd.HEAD_FONT, 8.0)

        kw_hdr_idx = list(body).index(find_p("Keywords"))
        kw_els = [
            find_p("Engineering", kw_hdr_idx + 1),
            find_p("Technology", kw_hdr_idx + 1),
            find_p("Applied sciences", kw_hdr_idx + 1),
            find_p("Architecture", kw_hdr_idx + 1),
        ]
        kw_list = [
            "Document binarization",
            "Shadow",
            "Illumination correction",
            "Otsu thresholding",
            "Smartphone",
            "OCR",
            "Character error rate",
        ]
        for el, kw in zip(kw_els, kw_list[:4]):
            replace_p_text(el, kw, bd.HEAD_FONT, 8.0)
        prev = kw_els[3]
        for kw in kw_list[4:]:
            extra = copy.deepcopy(kw_els[3])
            replace_p_text(extra, kw, bd.HEAD_FONT, 8.0)
            prev.addnext(extra)
            prev = extra

        # --- Page 1 Section 1 Right Column: Single-paragraph Abstract (150–200 words) ---
        abstract_text = (
            "This study examines whether division-based illumination correction applied before global "
            "Otsu thresholding reduces optical character recognition (OCR) Character Error Rate (CER) "
            "in shadowed smartphone photographs of printed text. Ten printed A4 pages were captured with "
            "a single smartphone (iPhone 11) in a fixed perpendicular setup under balanced light, soft "
            "shadow, and sharp half-page shadow (30 images). Parameters were fixed using two development "
            "pages (S01–S02), and eight test pages (S03–S10, n = 8) were evaluated with a reference-free "
            "single-image pipeline. Using dictionary-disabled Tesseract 5.4.0, CER differences between "
            "Gaussian illumination correction + Otsu and direct grayscale input were tested via two-sided "
            "exact Wilcoxon signed-rank tests (Bonferroni α = 0.025), Hodges–Lehmann (HL) estimates, and "
            "95% percentile bootstrap confidence intervals (CIs); morphological closing + Otsu, "
            "uncorrected Otsu, and balanced-light controls were reported as secondary checks. Under "
            "soft/sharp shadows, mean CER fell from 57.93%/44.92% (grayscale) and 64.29%/46.35% (Otsu) "
            "to 1.96%/2.50% (Gaussian; 8/8 pages, unadjusted p = 0.0078) and 2.98%/3.16% "
            "(morphological). Under balanced light, uncorrected Otsu failures occurred mainly on S05 "
            "(22.77%) and S04 (15.68%). In this single-device, fixed-setup, eight-page exploratory "
            "study, illumination correction substantially reduced shadowed-document Tesseract CER."
        )
        abs_wc = len(abstract_text.split())
        assert 150 <= abs_wc <= 200, f"Abstract word count {abs_wc} outside 150–200 target!"
        print(f"      Abstract word count: {abs_wc} (target: 150–200) OK")

        abs_el = find_p("The abstract must clearly emphasize")
        replace_p_text(abs_el, abstract_text, bd.BODY_FONT, 10.0, justify=True)

        abs_idx = list(body).index(abs_el)
        for el in list(body)[abs_idx + 2 : -1]:
            body.remove(el)
        final_sectPr = body[-1]

        b = bd.DocBuilder(doc, final_sectPr, ommls)

        # =====================================================================
        # 1. INTRODUCTION
        # =====================================================================
        b.h1("Introduction")
        b.body_p(
            "With the widespread availability of smartphone cameras, printed documents can be digitized "
            "with mobile devices alongside traditional desktop scanners (Burie et al., 2015). Optical "
            "character recognition (OCR) systems are commonly used to convert these photographs into "
            "searchable and editable text (Smith, 2007). Before recognition, binarization—separating "
            "ink pixels from paper background—plays a direct role in OCR accuracy, particularly when "
            "page illumination is degraded (Gonzalez & Woods, 2018; Sezgin & Sankur, 2004)."
        )
        b.body_p(
            "On uniformly illuminated, high-contrast pages, global thresholding methods often perform "
            "adequately (Otsu, 1979; Sezgin & Sankur, 2004). In smartphone photographs, however, "
            "directional lighting or occlusion by a hand or phone body frequently casts soft or "
            "sharp-edged shadows across the page (Bako et al., 2017; Jung et al., 2019). Under shadow, "
            "darkened paper gray levels approach or fall below illuminated ink levels (Gonzalez & "
            "Woods, 2018). Consequently, a "
            "single global threshold either labels large shadowed-paper areas as ink or, when lowered, "
            "erodes thin illuminated strokes (Gonzalez & Woods, 2018)."
        )
        b.body_p(
            "This study addresses a single research question: *Does division-based illumination "
            "correction reduce dictionary-disabled Tesseract 5.4.0 OCR Character Error Rate (CER) in "
            "shadowed smartphone photographs relative to direct grayscale input and uncorrected global "
            "Otsu?* To answer it without relying on pixel-level reference masks or image registration, "
            "we use a **reference-free single-image** evaluation pipeline directly on raw shadowed "
            "photographs. By anchoring measurement directly to the original printed source text, "
            "this design eliminates dependence on reference-mask quality during evaluation; "
            "reference masks were used solely for parameter selection on development pages."
        )
        b.body_p(
            "No novel algorithm is claimed here. The core contribution is a transparent, open-data, "
            "reproducible exploratory experiment quantifying the OCR impact of classical "
            "illumination-corrected Otsu across matched smartphone captures of identical printed pages "
            "under balanced light and two shadow setups. All data and scripts are openly "
            "archived in the accompanying repository."
        )

        # =====================================================================
        # 2. LITERATURE REVIEW
        # =====================================================================
        b.h1("Literature Review")
        b.body_p(
            "Document binarization methods are commonly grouped into global thresholding, local "
            "adaptive thresholding, and preprocessing-based illumination correction (Gonzalez & Woods, "
            "2018). Global Otsu thresholding selects a single intensity maximizing between-class "
            "variance (Otsu, 1979), but its threshold becomes fragile under uneven illumination and "
            "severe class imbalance (Kittler & Illingworth, 1985; Sezgin & Sankur, 2004)."
        )
        b.body_p(
            "Local adaptive methods compute pixel-specific thresholds from neighborhood statistics. "
            "Classical examples include Niblack (1986), based on local mean and standard deviation, and "
            "Sauvola and Pietikäinen (2000), which suppresses background noise on uniform regions. "
            "Although local thresholding handles shadows more flexibly than global Otsu, performance "
            "remains dependent on window size and sensitivity parameters (Sezgin & Sankur, 2004)."
        )
        b.body_p(
            "Preprocessing-based approaches explicitly model uneven illumination before thresholding. "
            "Lu et al. (2010) used iterative polynomial surface fitting to balance page backgrounds, "
            "while Bako et al. (2017) derived shadow maps from local-to-global background ratios for "
            "camera-captured documents. Jung et al. (2019) introduced a fast diffusion-based "
            "water-filling algorithm for shadow removal. Deep learning approaches—such as selectional "
            "auto-encoders (Calvo-Zaragoza & Gallego, 2019) and conditional generative adversarial "
            "networks (Souibgui & Kessentini, 2022)—achieve strong results, but are excluded here "
            "because of training-data requirements and our focus on training-free classical baselines."
        )
        b.body_p(
            "Recent smartphone-document and OCR studies continue to highlight illumination degradation "
            "as a major obstacle (Burie et al., 2015). Bloechle et al. (2024) proposed a training-free "
            "adaptive binarization method based on integral images for non-uniformly illuminated "
            "document images, and Chaves et al. (2025) "
            "evaluated binarization algorithms for photographed documents across quality, time, and "
            "memory. Here, we evaluate classical Gaussian and morphological-closing illumination "
            "correction directly through OCR CER in a reference-free matched-capture setup."
        )

        # =====================================================================
        # 3. MATERIALS AND METHODS
        # =====================================================================
        b.h1("Materials and Methods")

        b.h2("Dataset and Capture Protocol")
        b.body_p(
            "Ten original A4 printed text pages (S01–S10) representing diverse typographic layouts were "
            "prepared. Standard *Lorem ipsum* text was used to keep content uniform across pages while "
            "disabling dictionary correction during OCR. Pages varied in typeface (Serif / Sans-Serif), "
            "font size (9–15 pt), and line/character spacing (tight, semi-tight, normal, wide). Pages "
            "were printed on plain white A4 paper using an Epson L3550 printer in grayscale at 100% "
            "scale, backed by blank white A4 sheets to prevent show-through."
        )
        b.body_p(
            "Photographs were captured with an **iPhone 11** smartphone (3024 × 4032 px, *f*/1.8, "
            "flash off) mounted perpendicularly in a fixed rig. Auto-exposure and auto-white-balance "
            "remained enabled (EXIF `ExposureMode = 0`, `WhiteBalance = 0`) to reflect typical mobile "
            "capture. Each page was photographed under three setups (10 × 3 = 30 images): **(1) Balanced "
            "Light** (ISO 50–64, 1/100 s), **(2) Soft / Gradient Shadow** (dimmed ambient light; ISO "
            "800–1000, 1/17–1/20 s), and **(3) Sharp Half-Page Shadow** (ISO 80–125, 1/50 s). Because "
            "dimmed lighting drove ISO up 12.5–20× and exposure time up 5–6×, *in addition to the "
            "shadow gradient, low-light and high-ISO image noise may also have influenced results "
            "under this setup; these effects were not measured separately*. Original HEIC images "
            "were converted to Q95 JPEG; this conversion may introduce additional compression loss "
            "(Gonzalez & Woods, 2018)."
        )
        b.body_p(
            "Pages S01 and S02 served strictly for development (parameter selection), while S03–S10 "
            "formed the test set. Table 1 summarizes EXIF settings and luminance statistics across "
            "the three setups for the central text body (2820 × 2935 px, excluding the top ID strip "
            "and outer margins). Figure 1 shows sample S03 captures alongside the "
            "four-step reference-free single-image pipeline."
        )

        cond_info = [
            ("dengeli", "Balanced Light", "ISO 50–64", "1/100 s"),
            ("hafif", "Soft Shadow", "ISO 800–1000", "1/17–1/20 s"),
            ("belirgin", "Sharp Shadow", "ISO 80–125", "1/50 s"),
        ]
        t1_rows = []
        for ck, cname, iso_s, exp_s in cond_info:
            sub = manifest_df[manifest_df["condition"] == ck]
            rat = sub["bg_max"] / sub["bg_min"]
            t1_rows.append([
                cname,
                iso_s,
                exp_s,
                f"{sub['mean_gray'].mean():.1f} ± {sub['mean_gray'].std(ddof=1):.1f}",
                f"{int(sub['bg_min'].min())}–{int(sub['bg_max'].max())}",
                f"{rat.mean():.2f} ± {rat.std(ddof=1):.2f}",
            ])
        b.table_caption(
            "Table 1",
            "Capture settings and central text-body luminance statistics of the 30-image dataset "
            "(10 A4 pages × 3 setups; iPhone 11, 3024 × 4032 px; BG ratio = max BG / min BG; mean ± SD).",
        )
        b.add_src_table(
            ["Lighting Setup", "ISO Range", "Exposure", "Mean Gray (± SD)", "BG Range", "BG Ratio (± SD)"],
            t1_rows,
            col_widths_pct=[21, 16, 16, 17, 14, 16],
        )
        b.body_p(
            "*Note:* Development set: S01 (12 pt Times New Roman, normal), S02 (9 pt Times New Roman, "
            "normal). Test set: S03 (15 pt, normal), S04 (11 pt, tight), S05 (12 pt, wide; low ink "
            "density), S06 (11 pt Arial, normal), S07 (9.5 pt Arial, tight), S08 (11 pt Georgia italic, "
            "normal), S09 (11 pt Cambria with headings, semi-tight), and S10 (mixed 9/11/14 pt).",
            space_after=4,
        )
        b.figure(
            FIG_DIR / "fig1_dataset_pipeline_en.png",
            15.6,
            "Figure 1",
            "Raw captures of sample page S03 under the three lighting setups (top row) and the "
            "four-step reference-free single-image OCR pipeline used in this study (bottom row; "
            "IC: Illumination Correction).",
        )

        b.h2("Compared Inputs and Illumination Correction")
        b.body_p("Four OCR inputs were generated for each cropped test image *I*(*x*, *y*):")
        b.list_item(
            "The cropped grayscale image was passed directly to Tesseract 5.4.0 without external "
            "binarization. According to the Tesseract User Manual, the default internal "
            "binarizer is Otsu, with adaptive Otsu and Sauvola options available since version 5.0.0 "
            "(Tesseract OCR Contributors, n.d.). In this study, direct grayscale represents the "
            "default internal binarization setting.",
            label="1. Direct Grayscale (Baseline):",
        )
        b.list_item(
            "A single global threshold *T*~Otsu~ maximizing between-class variance classifies pixels "
            "as ink (1) or paper (0) (Otsu, 1979):",
            label="2. Uncorrected Global Otsu:",
        )
        b.equation()
        b.list_item(
            "Slowly varying background illumination *L̂*~*G*~(*x*, *y*) is estimated with a large "
            "Gaussian low-pass filter (*σ* = 100; on 8-bit `uint8` images with `ksize = (0, 0)`, "
            "OpenCV generates a 601 × 601 px kernel; Gonzalez & Woods, 2018; Lu et al., 2010). The "
            "image is divided pixel-wise in `float32` by *L̂*~*G*~(*x*, *y*) + *ε* (*ε* = 1), "
            "rescaled to [0, 255] via full min–max normalization, and binarized with global Otsu:",
            label="3. Gaussian Illumination Correction + Otsu (Gaussian IC + Otsu):",
        )
        b.equation()
        b.list_item(
            "To verify that gains do not depend on a single background estimator, background "
            "illumination is alternatively estimated via morphological closing (*I* • *S*~*r*~) "
            "using an elliptical structuring element (*r* = 20, 41 × 41 px), followed by identical "
            "division, min–max normalization, and global Otsu (Gonzalez & Woods, 2018):",
            label="4. Morphological Closing + Otsu (Morphological IC + Otsu):",
        )
        b.equation()
        b.body_p(
            "For parameter selection on development pages (S01–S02), a fixed region of interest "
            "(ROI, 1880 px wide, centered on the shadow transition boundary and spanning three to "
            "four full lines of text) and pixel F1 (the harmonic mean of precision and recall with "
            "ink pixels treated as the positive class) were used. Scale parameters (*σ* = 100, "
            "*r* = 20) were selected to maximize mean ROI pixel F1 against a reference mask "
            "automatically generated from the balanced-light capture via polynomial background "
            "flattening and Otsu thresholding (*σ* ∈ {25, 35, 45, 60, 80, 100, 130}; "
            "*r* ∈ {15, 20, 25, 30, 40, 50}), without direct optimization on OCR CER, and were "
            "held constant on test pages (S03–S10). For every candidate value, ROI pixel F1 results "
            "on the development pages are provided in the open repository in "
            "`data/dev_parameter_grid.csv`."
        )

        b.h2("Evaluation Pipeline and Statistical Analysis")
        b.body_p(
            "**Reference-free single-image pipeline.** All test images (S03–S10) were processed without "
            "unshadowed reference captures or inter-image alignment. A fixed generic crop (2820 × 2935 px) "
            "removed the top ID strip and outer margins. Residual page tilt was estimated directly from "
            "each photograph using horizontal projection-profile variance and applied identically to "
            "all four OCR inputs of that image."
        )
        b.body_p(
            "**OCR and CER metric.** Recognition used **Tesseract OCR 5.4.0** with the English Latin "
            "model (`lang=\"eng\"`) and dictionary modules disabled (`--oem 1 --psm 6 "
            "-c load_system_dawg=0 -c load_freq_dawg=0`). Using Levenshtein edit distance (substitutions "
            "*S*~*c*~, deletions *D*~*c*~, insertions *I*~*c*~) between whitespace-normalized OCR output "
            "and the original printed source text of length *N*~*c*~, CER was computed as (Navarro, 2001):"
        )
        b.equation()
        b.body_p(
            "When insertion errors dominate, CER can exceed 100%."
        )
        b.body_p(
            "**Primary and secondary tests.** The sole primary hypothesis states that *Gaussian IC + "
            "Otsu reduces CER relative to direct grayscale input*. It was tested under soft and sharp "
            "shadows across *n* = 8 paired test pages using two-sided **exact Wilcoxon signed-rank "
            "tests** (Wilcoxon, 1945) with Bonferroni threshold *α* = 0.05/2 = 0.025 (smallest "
            "attainable exact *p* without ties at *n* = 8 is 2/2^8^ = 0.0078). Effect sizes report "
            "mean difference, raw median, **Hodges–Lehmann (HL)** estimate over all 36 Walsh pair "
            "averages (Hodges & Lehmann, 1963), and 10,000-resample (`seed = 42`) **95% percentile "
            "bootstrap confidence intervals (CIs)** for the mean difference (Efron, 1979). Because "
            "percentile bootstrap coverage can deviate from nominal levels at *n* = 8, CIs should be "
            "interpreted cautiously (Hesterberg, 2015)."
        )
        b.body_p(
            "**Secondary checks and software environment.** Gaussian IC vs. uncorrected Otsu, "
            "Morphological IC vs. grayscale and Otsu, and the balanced-light single-image control are "
            "reported as **secondary (exploratory)** checks. No superiority test between Gaussian and "
            "morphological estimators is performed. Because of the small sample size (*n* = 8), all "
            "inferential results should be interpreted as exploratory. Experiments ran in Python 3.12, "
            "OpenCV 5.0.0, NumPy 2.5.4 (Harris et al., 2020), Pandas 3.1.0 (McKinney, 2010), "
            "Matplotlib 3.11.2 (Hunter, 2007), Pillow 13.0.0, and `pytesseract` 0.3.13."
        )

        # =====================================================================
        # 4. RESULTS
        # =====================================================================
        b.h1("Results")

        b.h2("Primary Result: Illumination Correction Under Shadow")
        b.body_p(
            "Table 2 summarizes reference-free single-image CER across all three setups on test pages "
            "S03–S10. Figure 2 plots paired per-page shadow CER trajectories, and Table 3 lists all "
            "eight paired statistical comparisons."
        )

        m_labels = {
            "grayscale": "Direct Grayscale",
            "otsu": "Global Otsu",
            "yerel": "Local Mean",
            "sauvola": "Sauvola",
            "gauss_otsu": "Gaussian IC + Otsu",
            "morph_otsu": "Morphological IC + Otsu",
        }
        t2_rows = []
        for ck, cname in [
            ("hafif", "Soft Shadow"),
            ("belirgin", "Sharp Shadow"),
            ("dengeli", "Balanced (Control)"),
        ]:
            methods = (
                ("grayscale", "otsu", "yerel", "sauvola", "gauss_otsu", "morph_otsu")
                if ck != "dengeli"
                else ("grayscale", "otsu", "gauss_otsu", "morph_otsu")
            )
            sub_c = all_si[
                (all_si["condition"] == ck)
                & (all_si["method"].isin(methods))
            ]
            min_m = sub_c.groupby("method")["cer_pct"].mean().min()
            for mk in methods:
                vals = sub_c[sub_c["method"] == mk]["cer_pct"]
                ms = f"{vals.mean():.2f} ± {vals.std(ddof=1):.2f}"
                if abs(vals.mean() - min_m) < 1e-9:
                    ms = f"**{ms}**"
                t2_rows.append([
                    cname,
                    m_labels[mk],
                    ms,
                    f"{vals.median():.2f}",
                    f"{vals.min():.2f}–{vals.max():.2f}",
                ])
        b.table_caption(
            "Table 2",
            "Reference-free single-image dictionary-disabled Tesseract 5.4.0 CER (%) summary on test "
            "pages S03–S10 (*n* = 8; lower is better; local mean and Sauvola are secondary exploratory "
            "comparisons; balanced light is a secondary control).",
        )
        b.add_src_table(
            ["Lighting Setup", "OCR Input", "Mean ± SD (%)", "Median (%)", "Min–Max (%)"],
            t2_rows,
            col_widths_pct=[21, 27, 18, 14, 20],
            group_size=4,
        )

        b.body_p(
            "**Primary tests.** Under soft shadow, direct grayscale produced severe and variable errors "
            "(mean **57.93 ± 25.07%**, median 71.50%). Gaussian IC + Otsu lowered mean CER to "
            "**1.96 ± 2.63%** (median 0.73%), improving on **8/8** test pages (mean diff. **−55.97 pp**, "
            "HL = −54.96 pp, 95% CI [−71.84, −38.50], unadjusted exact Wilcoxon *p* = **0.0078** < 0.025)."
        )
        b.body_p(
            "Under sharp half-page shadow, direct grayscale produced a mean CER of **44.92 ± 1.47%**; "
            "a CER near 50% suggests that the shadowed half was largely unreadable. "
            "Gaussian IC + Otsu cut CER on **8/8** pages to **2.50 ± 3.28%** "
            "(median 0.77%; mean diff. **−42.42 pp**, HL = −43.13 pp, 95% CI [−44.85, −39.39], "
            "unadjusted *p* = **0.0078** < 0.025). Both primary comparisons show uniform directionality "
            "and large effect sizes across all eight pages."
        )
        b.body_p(
            "Local thresholding methods were evaluated only as secondary exploratory comparisons. "
            "In Table 2, local mean produced **2.85%/2.57%** and Sauvola **3.69%/2.98%** mean CER "
            "under soft/sharp shadow, respectively; no superiority test against Gaussian IC + Otsu "
            "was performed."
        )
        b.figure(
            FIG_DIR / "fig2_cer_pages_en.png",
            15.6,
            "Figure 2",
            "Per-page reference-free single-image CER (%) across test pages S03–S10 under soft and "
            "sharp shadows for the four OCR inputs. Vertical light-blue lines show paired drops from "
            "direct grayscale to Gaussian IC + Otsu; a symmetric log (`symlog`) y-axis displays 0% cleanly.",
        )

        b.h2("Secondary Analyses: Uncorrected Otsu and Morphological Closing")
        b.body_p(
            "Table 3 shows that illumination correction also outperformed external **uncorrected global "
            "Otsu** on 8/8 pages under both shadows: Gaussian IC + Otsu lowered CER by −62.33 pp under "
            "soft shadow (64.29% → 1.96%, *p* = 0.0078) and by −43.85 pp under sharp shadow (46.35% → "
            "2.50%, *p* = 0.0078)."
        )
        b.body_p(
            "Replacing Gaussian smoothing with **morphological closing** reproduced the same pattern: "
            "Morphological IC + Otsu reduced mean CER to **2.98 ± 3.20%** (soft) and **3.16 ± 4.28%** "
            "(sharp), improving over both grayscale and uncorrected Otsu on **8/8** pages (*p* = 0.0078 "
            "across all secondary pairs). This supports that the large OCR gain does not depend on a "
            "single background-estimation filter. No superiority test or claim is made between "
            "Gaussian and morphological estimators."
        )

        role_en = {"birincil": "Primary", "ikincil": "Secondary"}
        comp_en = {
            "Yumuşak: Gauss AD + Otsu − Gri Düzey": "Soft: Gaussian IC − Grayscale",
            "Belirgin: Gauss AD + Otsu − Gri Düzey": "Sharp: Gaussian IC − Grayscale",
            "Yumuşak: Gauss AD + Otsu − Otsu": "Soft: Gaussian IC − Otsu",
            "Belirgin: Gauss AD + Otsu − Otsu": "Sharp: Gaussian IC − Otsu",
            "Yumuşak: Morfolojik AD + Otsu − Gri Düzey": "Soft: Morphological IC − Grayscale",
            "Belirgin: Morfolojik AD + Otsu − Gri Düzey": "Sharp: Morphological IC − Grayscale",
            "Yumuşak: Morfolojik AD + Otsu − Otsu": "Soft: Morphological IC − Otsu",
            "Belirgin: Morfolojik AD + Otsu − Otsu": "Sharp: Morphological IC − Otsu",
        }
        t3_rows = []
        for _, r in stats_df.iterrows():
            t3_rows.append([
                role_en[r["role"]],
                comp_en[r["comparison"]],
                f"{int(r['n_improved'])}/8",
                fmt_signed(r["mean_diff"], 2),
                fmt_signed(r["median_diff"], 2),
                fmt_signed(r["hl_estimate"], 2),
                f"[{fmt_signed(r['boot_ci_low'], 2)}, {fmt_signed(r['boot_ci_high'], 2)}]",
                f"{r['exact_wilcoxon_p']:.4f}",
            ])
        b.table_caption(
            "Table 3",
            "Paired reference-free single-image CER (%) differences under shadow (S03–S10, *n* = 8; "
            "negative values favor the first method; Bonferroni *α* = 0.025 for the two primary tests).",
        )
        b.add_src_table(
            ["Type", "Comparison (CER Diff.)", "Impr.", "Mean (pp)", "Median", "HL", "95% CI", "*p*"],
            t3_rows,
            col_widths_pct=[11, 34, 7, 9, 8, 8, 15, 8],
            font_pt=8.8,
        )

        b.h2("Balanced-Light Control and Qualitative Example")
        b.body_p(
            "In the **balanced-light single-image control** (S03–S10), mean CER was **6.13 ± 6.00%** "
            "(median 3.91%) for direct grayscale, **6.01 ± 8.56%** (median 1.41%) for global Otsu, "
            "**1.74 ± 3.27%** (median 0.51%) for Gaussian IC + Otsu, and **1.94 ± 2.58%** (median "
            "0.76%) for Morphological IC + Otsu. Otsu's large SD was driven primarily by low-density "
            "**S05** (22.77%) and tight **S04** (15.68%), where Gaussian IC achieved 0.00% and 0.68%. "
            "Across the seven non-S05 pages, differences narrowed (grayscale 4.39%, Otsu 3.61%, "
            "Gaussian 1.99%, morphological 2.21%), and uncorrected Otsu scored lower than Gaussian on "
            "S09 (0.53% vs. 1.14%) and S10 (5.64% vs. 9.69%). Under balanced light, global Otsu is "
            "therefore also sensitive to page characteristics (ink density, spacing, and mild "
            "background variation; because global Otsu depends on the histogram of the cropped "
            "region, results may also vary under alternative crop frames, not tested here), while "
            "illumination "
            "correction avoids average degradation and stabilizes failure cases such as S05 and S04."
        )
        b.body_p(
            "Figure 3 illustrates the mechanism on sharp-shadow test page S03. On the raw grayscale "
            "profile (panel a), global Otsu (*T* = 143) sits above the entire shadowed paper region, "
            "turning the right half solid black (panel d; full-page single-image CER = 46.54%). After "
            "Gaussian correction (panel b), the background flattens across the line and the "
            "normalized-scale Otsu threshold (*T* = 109; not directly comparable to the raw scale) "
            "cleanly separates ink from paper across both halves (panel e; CER = 0.38%)."
        )
        b.figure(
            FIG_DIR / "fig3_qualitative_en.png",
            15.0,
            "Figure 3",
            "Qualitative example on sharp-shadow test page S03: (a) raw-scale 1D luminance profile and "
            "global Otsu threshold (*T* = 143), (b) normalized [0, 255] profile after Gaussian IC and "
            "updated Otsu threshold (*T* = 109; the two scales are not directly comparable), and (c–e) "
            "raw grayscale, uncorrected Otsu, and Gaussian IC + Otsu strips with full-page single-image "
            "CER values. (a–b) profiles are averages of five rows around row 910 in the cropped image "
            "(rows 908–912; x = 480–2360 pixels).",
        )

        # =====================================================================
        # 5. DISCUSSION
        # =====================================================================
        b.h1("Discussion")

        b.h2("Interpretation and Mechanism")
        b.body_p(
            "The central finding is that not only external uncorrected Otsu but also **direct grayscale "
            "input** fails severely inside Tesseract 5.4.0 on shadowed smartphone photos (57.93% soft, "
            "44.92% sharp CER). Figure 3 illustrates on sample page S03 that shadowed paper and "
            "illuminated ink intensities "
            "overlap before correction; after division and min–max normalization, background levels "
            "align horizontally so a single Otsu threshold captures text across both halves. The "
            "comparable drop achieved with morphological closing (2.98%/3.16% CER) is consistent with "
            "this explanation. Because division and min–max rescaling were not ablated separately, "
            "gains reflect the full normalization pipeline rather than division alone. Direct "
            "grayscale failure aligns with the Tesseract User Manual stating that Otsu is the "
            "default internal binarizer (Tesseract OCR Contributors, n.d.), though internal "
            "intermediate masks were not exported."
        )
        b.body_p(
            "Local mean and Sauvola also produced similarly low CER values under shadow. Therefore, "
            "the observed gain may not be unique to illumination correction; it may represent a "
            "shared success pattern among approaches that adapt to uneven illumination."
        )
        b.body_p(
            "The balanced-light control confirms that illumination correction does not degrade average "
            "OCR on unshadowed pages (grayscale 6.13%, Otsu 6.01%, Gaussian 1.74%). However, "
            "uncorrected Otsu's high balanced-light errors on both low-density S05 (22.77% CER; BG "
            "range 139–215, ratio 1.55; `data/dataset_manifest.csv` in the open repository) and "
            "tight-layout S04 (15.68% CER) indicate that global Otsu is sensitive to page "
            "characteristics (ink density, spacing, and background variation) even under balanced "
            "light; because the global threshold depends on the cropped region's histogram, results "
            "may vary under alternative crop frames (not tested in this study). Although the "
            "class-imbalance explanation is "
            "consistent with classical Otsu behavior on S05 (Kittler & Illingworth, 1985), it does "
            "not account for tight-layout S04, and this observation was not tested by controlled "
            "manipulation. Conversely, higher balanced-light error on mixed-size "
            "S10 (Gaussian 9.69% vs. Otsu 5.64%) shows that normalization is not universally superior "
            "on unshadowed layouts."
        )

        b.h2("Limitations")
        b.body_p("Eight limitations frame the interpretation of these results:")
        b.list_item(
            "All captures used one iPhone 11, one printer, plain white A4 paper, and a fixed "
            "perpendicular rig; free-angle handheld perspective distortion and curved book pages were "
            "not tested.",
            label="• Single device and fixed setup:",
        )
        b.list_item(
            "The test set contains *n* = 8 pages; because of this small sample size, all *p*-values "
            "and CIs should be interpreted as exploratory.",
            label="• Small sample and exploratory scope:",
        )
        b.list_item(
            "*Lorem ipsum* Latin text standardized pages, so diacritic-rich real-world documents "
            "(e.g., Turkish) require separate validation.",
            label="• Synthetic text content:",
        )
        b.list_item(
            "Only dictionary-disabled Tesseract 5.4.0 was evaluated; other OCR engines or "
            "dictionary-assisted pipelines may behave differently. The direct grayscale condition "
            "represents the default internal binarization setting.",
            label="• Single OCR engine:",
        )
        b.list_item(
            "Dimmed lighting elevated ISO to 800–1000 and exposure to 1/17–1/20 s, confounding "
            "gradient shadow effects with sensor noise.",
            label="• ISO confounding in soft shadow:",
        )
        b.list_item(
            "Parameters *σ* = 100 and *r* = 20 were selected on development pages (S01–S02) using "
            "mean ROI pixel F1 against an automatically generated balanced-light reference mask "
            "rather than direct OCR CER (*σ* ∈ {25, 35, 45, 60, 80, 100, 130}; "
            "*r* ∈ {15, 20, 25, 30, 40, 50}). The reference masks were generated automatically; "
            "therefore F1 is a proxy metric and does not directly measure true error boundaries.",
            label="• Hyperparameter tuning:",
        )
        b.list_item(
            "Local mean and Sauvola were reported only as descriptive secondary comparisons under "
            "shadow, without superiority tests; runtime benchmarks and deep learning models lie "
            "outside the scope of this study.",
            label="• Excluded methods:",
        )
        b.list_item(
            "Otsu results under balanced light may vary across alternative crop frames; only a "
            "single fixed crop (2820 × 2935 px) was applied to all images in this study, and the "
            "effect of alternative crop boundaries was not evaluated.",
            label="• Fixed crop boundary:",
        )
        b.body_p(
            "Future work should compare illumination-corrected Otsu against local adaptive methods on "
            "OCR, test handheld perspective-distorted photographs, include multiple cameras and "
            "diacritic-rich Turkish documents, and evaluate additional OCR engines."
        )

        # =====================================================================
        # 6. CONCLUSIONS
        # =====================================================================
        b.h1("Conclusions")
        b.body_p(
            "In this single-device (iPhone 11), fixed-setup, eight-test-page exploratory experiment, "
            "applying division-based illumination correction before global Otsu substantially reduced "
            "dictionary-disabled Tesseract 5.4.0 CER in shadowed smartphone photographs. Under the "
            "reference-free single-image pipeline, mean CER fell from 57.93% (soft) and 44.92% (sharp) "
            "with direct grayscale input to 1.96% and 2.50% with Gaussian IC + Otsu (8/8 pages, "
            "unadjusted *p* = 0.0078); morphological closing + Otsu reproduced the same 8/8 reduction "
            "(2.98% and 3.16%). Under balanced light, correction caused no average degradation and "
            "resolved the high Otsu errors on S05 and S04. Findings remain bounded by the tested "
            "device, *Lorem ipsum* text, fixed perpendicular rig, and single OCR engine."
        )

        # =====================================================================
        # DECLARATIONS
        # =====================================================================
        b.h1("Declarations", numbered=False)
        b.body_p(
            "**Ethics Statement:** This study involves no human or animal participants and relies "
            "exclusively on original text sheets printed by the authors; ethical approval is not required.",
            space_after=4,
        )
        b.body_p("**Funding:** This research received no external funding.", space_after=4)
        b.body_p(
            "**Conflict of Interest:** The authors declare no conflicts of interest.",
            space_after=4,
        )
        b.body_p(
            "**Author Contributions:** Both authors (Mehmet Çağdaş Kayalarlıoğulları and Furkan Akbaş) "
            "contributed equally to dataset preparation, software implementation, experimental "
            "evaluation, and manuscript writing.",
            space_after=4,
        )
        b.body_p(
            "**Data and Code Availability:** The 30-image dataset, source texts, development "
            "reference masks, OCR and statistics scripts, and CSV outputs are openly available at "
            "https://github.com/cagdaskayalar/belge-golge-bolutleme.",
            space_after=4,
        )

        # =====================================================================
        # REFERENCES (24 alphabetized APA 7 entries with clickable DOIs/URLs)
        # =====================================================================
        b.h1("References", numbered=False)
        for parts, doi_url in REFERENCES_SHORT_APA7:
            b.reference_entry(parts, doi_url)

        doc.save(str(OUT_DOCX))
    print(f"[3/3] Saved {OUT_DOCX} ({OUT_DOCX.stat().st_size:,} bytes)")


if __name__ == "__main__":
    build_docx()
