# Telefonla Çekilen Basılı Metin Görüntülerinde Gölgenin Otsu Eşiklemeye Etkisi ve Aydınlatma Düzeltmesinin Rolü

**Yazarlar:** Mehmet Çağdaş Kayalarlıoğulları\* (`cagdaskaya@hotmail.com`), Furkan Akbaş (`furkan@fixurelabs.dev`)  
**Kurum:** İzmir Kâtip Çelebi Üniversitesi, Yazılım Mühendisliği  
**Tam Metin PDF:** [`makale.pdf`](makale.pdf)

---

## Özet / Overview

Bu depo, akıllı telefonla (iPhone 11) üç farklı aydınlatma koşulunda (dengeli ışık, düşük ışıklı yumuşak gradyan gölge ve belirgin yarı-sayfa gölgesi) çekilen 10 özgün basılı A4 metin sayfasından oluşan **30 görüntülük kontrollü veri setini**, alt-piksel doğrulukla hizalanmış görüntüleri, görsel olarak doğrulanmış referans maskeleri (*ground truth*) ve tüm deneyleri canlı olarak çalıştıran tekrarlanabilir Quarto/Python kaynak kodunu içerir.

Karşılaştırılan beş metin bölütleme yöntemi:
1. **Küresel Otsu Eşikleme**
2. **Toplamsal Yerel Ortalama Eşikleme** ($w = 51, C = 14$)
3. **Sauvola Uyarlamalı Eşikleme** ($w = 51, k = 0{,}20, R = 128$)
4. **Gauss Aydınlatma Düzeltmesi + Otsu** ($\sigma = 100, \varepsilon = 1$)
5. **Morfolojik Kapanma + Otsu** ($r = 20$, $41 \times 41$ elips, $\varepsilon = 1$)

## Depo Yapısı / Repository Structure

```text
.
├── makale.qmd                  # Tüm deneyleri canlı çalıştıran Quarto (Typst + Python) kaynağı
├── makale.pdf                  # Derlenmiş makale çıktısı
├── references.bib              # 24 doğrulanmış akademik kaynak (BibTeX)
├── requirements.txt            # Sabitlenmiş Python kütüphane sürümleri (scipy gerekmez)
├── LICENSE                     # Kaynak kod lisansı (MIT)
├── LICENSE-DATA                # Veri seti ve makale lisansı (CC BY 4.0)
├── scripts/
│   ├── run_ocr_eval.py         # 150 tam sayfa sözlüksüz Tesseract OCR (CER/WER) betiği
│   └── run_benchmarks.py       # Çalışma süresi (ms) ve alt-piksel hizalama duyarlılığı betiği
├── test_sayfalari/             # Yazdırılabilir 10 adet A4 deney sayfası (Typst + PDF)
├── image/                      # 30 adet özgün iPhone 11 HEIC fotoğrafı (kamera EXIF korunmuş, GPS temizlenmiştir)
└── data/
    ├── images/                 # Özgün çözünürlükte (3024×4032) Q95 JPEG görüntüler (30; EXIF/GPS yok)
    ├── aligned/                # SIFT+RANSAC+ECC ile hizalanıp kırpılmış gövdeler (2820×2935, 30)
    ├── masks/                  # Referans ikili maskeler (10 PNG) ve görsel QC bindirmeleri (qc/)
    ├── dataset_manifest.csv    # 30 görüntünün ortalama gri ve arka plan (AP) istatistikleri
    ├── alignment_stats.csv     # 20 gölgeli görüntünün hizalama doğruluk ölçümleri
    ├── roi_boxes.csv           # 10 sayfanın sabit inceleme kesiti (ROI) koordinatları
    ├── mask_stats.csv          # Referans maske piksel ve metin oranı istatistikleri
    ├── pixel_metrics.csv       # 150 görüntü-yöntem çifti için tam duyarlıklı Kesinlik, Duyarlılık, F1, PSNR ve DRD (Tablo 3, 4, 8)
    ├── sigma_sensitivity.csv   # Gauss σ ızgarası duyarlılık sonuçları (Tablo 9)
    ├── ocr_gt.csv              # 10 sayfanın özgün kaynak metni ve sabit eğim açıları
    ├── ocr_results.csv         # 150 tam sayfa OCR (CER/WER) sonuç tablosu (Tablo 5, 11)
    ├── runtime_stats.csv       # 5 yöntemin 2820×2935 görüntü başına çalışma süreleri (ms; Tablo 6)
    └── alignment_sensitivity.csv # Alt-piksel kayma duyarlılığı ve saf maske üst sınır sonuçları (Tablo 10)
```

## Yeniden Üretim / Reproduction

1. Python 3.12+ ve [Quarto](https://quarto.org/) (Typst destekli 1.6+) kurulu olmalıdır. Tüm istatistiksel testler (kesin Wilcoxon, Hodges–Lehmann ve bootstrap) saf NumPy/Pandas ile uygulandığından `scipy` kurulumu gerekmez.
2. Python bağımlılıklarını yükleyin:
   ```bash
   pip install -r requirements.txt
   ```
3. (İsteğe bağlı) 150 tam sayfa OCR değerlendirmesini yeniden üretmek için ayrıca **Tesseract OCR 5.4.0** sistem ikili dosyasını (`eng` dil paketi ile; örn. Windows’ta `winget install UB-Mannheim.TesseractOCR` veya Linux’ta `apt install tesseract-ocr`) kurup çalıştırın:
   ```bash
   python scripts/run_ocr_eval.py
   ```
4. (İsteğe bağlı) Çalışma süresi ve hizalama kayma duyarlılığı tablolarını yeniden üretin:
   ```bash
   python scripts/run_benchmarks.py
   ```
5. Tüm tabloları, istatistiksel testleri, şekilleri, `data/pixel_metrics.csv` / `data/sigma_sensitivity.csv` çıktılarını ve PDF dosyasını tek komutla yeniden üretin (Quarto kurmadan doğrulama yapmak isteyenler doğrudan `data/*.csv` dosyalarını kullanabilir):
   ```bash
   quarto render makale.qmd
   ```

## Lisans / License

- Kaynak kod (`makale.qmd`, betikler ve yapılandırma dosyaları): **MIT** — bkz. [`LICENSE`](LICENSE)
- Veri seti, referans maskeler, CSV çıktıları ve makale metni: **CC BY 4.0** — bkz. [`LICENSE-DATA`](LICENSE-DATA)
