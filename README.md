# Telefonla Çekilen Basılı Metin Görüntülerinde Aydınlatma ve Gölge Düzeneklerinin Otsu Eşiklemeye Etkisi ve Aydınlatma Düzeltmesinin Rolü: Kontrollü Bir Karşılaştırma

**Yazarlar:** Mehmet Çağdaş Kayalarlıoğulları\* (`cagdaskaya@hotmail.com`), Furkan Akbaş (`furkan@fixurelabs.dev`)  
**Kurum:** İzmir Kâtip Çelebi Üniversitesi, Yazılım Mühendisliği  
**Tam Metin PDF:** [`makale.pdf`](makale.pdf)

---

## Özet / Overview

Bu depo, akıllı telefonla (iPhone 11) sabit dik düzenekte üç farklı aydınlatma koşulunda (dengeli ışık, düşük ışıklı yumuşak gradyan gölge ve belirgin yarı sayfa gölgesi) çekilen 10 özgün basılı A4 metin sayfasından oluşan **30 görüntülük kontrollü veri setini**, alt-piksel doğrulukla hizalanmış görüntüleri, 2B polinom düzleştirme + Otsu ile otomatik üretilip görsel olarak doğrulanmış referans maskeleri (*ground truth*) ve tüm deneyleri canlı olarak çalıştıran tekrarlanabilir Quarto/Python kaynak kodunu içerir.

Karşılaştırılan beş temel metin bölütleme yöntemi ve hızlı `4b` çeşitlemesi:
1. **Küresel Otsu Eşikleme**
2. **Toplamsal Yerel Ortalama Eşikleme** ($w = 51, C = 14$)
3. **Sauvola Uyarlamalı Eşikleme** ($w = 51, k = 0{,}20, R = 128$)
4. **Gauss Aydınlatma Düzeltmesi + Otsu** ($\sigma = 100, \varepsilon = 1$)
   - **4b. 1/4 Ölçekli Alt Örneklenmiş Gauss AD + Otsu** (`INTER_AREA`, $\sigma = 25$ + `INTER_LINEAR` geri ölçekleme; çalışma süresi, ortalama ROI F1 ve OCR karşılaştırmalarında betimleyici çeşitleme)
5. **Morfolojik Kapanma + Otsu** ($r = 20$, $41 \times 41$ elips, $\varepsilon = 1$)

Ayrıca tam metin gövdesi OCR değerlendirmelerinde (Tesseract 5.4.0, sözlüksüz) **Doğrudan Gri Düzey** temel koşulu da karşılaştırmaya dâhil edilmiştir.

## Depo Yapısı / Repository Structure

```text
.
├── makale.qmd                  # Tüm deneyleri canlı çalıştıran Quarto (Typst + Python) kaynağı
├── makale.pdf                  # Derlenmiş makale çıktısı (28 sayfa)
├── references.bib              # 27 doğrulanmış akademik kaynak (BibTeX)
├── apa.csl                     # APA kaynakça stili (CSL)
├── reference.docx              # İsteğe bağlı DOCX dışa aktarma şablonu
├── requirements.txt            # Sabitlenmiş Python kütüphane sürümleri (scipy gerekmez)
├── LICENSE                     # Kaynak kod lisansı (MIT)
├── LICENSE-DATA                # Veri seti ve makale lisansı (CC BY 4.0)
├── scripts/
│   ├── run_ocr_eval.py         # 210 hizalanmış tam metin gövdesi sözlüksüz Tesseract 5.4.0 OCR (7 girdi × 10 sayfa × 3 koşul)
│   ├── run_single_image_ocr.py # 112 referanssız tekil çekim sözlüksüz Tesseract 5.4.0 OCR (7 girdi × 8 test sayfası × 2 gölge koşulu)
│   └── run_benchmarks.py       # 6 yöntemin (4b dâhil) bellek içi çalışma süresi (ms) ve alt-piksel hizalama duyarlılığı betiği
├── test_sayfalari/             # Yazdırılabilir 10 adet A4 deney sayfası (Typst + PDF)
├── image/                      # 30 adet özgün iPhone 11 HEIC fotoğrafı (kamera EXIF korunmuş, GPS temizlenmiştir)
└── data/
    ├── images/                 # Özgün çözünürlükte (3024×4032) Q95 JPEG görüntüler (30; EXIF/GPS yok)
    ├── aligned/                # SIFT+RANSAC+ECC ile hizalanıp kırpılmış gövdeler (2820×2935, 30)
    ├── masks/                  # Otomatik üretilip görsel olarak doğrulanmış referans maskeler (10 PNG) ve qc/
    ├── dataset_manifest.csv    # 30 görüntünün ortalama gri ve arka plan (AP) istatistikleri (Tablo 2, 8)
    ├── alignment_stats.csv     # 20 gölgeli görüntünün hizalama doğruluk ölçümleri
    ├── roi_boxes.csv           # 10 sayfanın sabit inceleme kesiti (ROI) koordinatları
    ├── mask_stats.csv          # Referans maske piksel ve metin oranı istatistikleri
    ├── pixel_metrics.csv       # 150 görüntü-yöntem çifti için Kesinlik, Duyarlılık, F1, PSNR ve DRD (5 temel yöntem; Tablo 4, 5, 9)
    ├── pixel_metrics_4b.csv    # 30 görüntü için 4b (1/4 ölçekli Gauss AD + Otsu) ROI piksel/DIBCO sonuçları (Bölüm 4.4)
    ├── sigma_sensitivity.csv   # Gauss σ ızgarası duyarlılık sonuçları (Tablo 10)
    ├── roi_otsu_diagnostics.csv # Belirgin gölgede S03–S10 normalize ROI içi Otsu F1 ve yarı duyarlılık (16 satır; Tablo 11)
    ├── statistical_tests.csv   # 23 keşfedici hipotez testi (11 ROI F1 [Tablo 5] + 12 hizalanmış OCR CER [Bölüm 4.3]; Wilcoxon, HL, %95 bootstrap GA)
    ├── ocr_gt.csv              # 10 sayfanın özgün kaynak metni ve sabit eğim açıları
    ├── ocr_results.csv         # 210 hizalanmış tam metin gövdesi OCR (CER/WER) sonucu (7 girdi × 10 sayfa × 3 koşul; Tablo 6, 13)
    ├── ocr_single_image.csv    # 112 referanssız tekil çekim OCR (CER/WER) sonucu (7 girdi × 8 test sayfası × 2 gölge koşulu; Tablo 6, 14)
    ├── runtime_stats.csv       # 6 yöntemin (4b dâhil) 2820×2935 görüntü başına 5 tekrarlı ortanca süreleri (ms; Tablo 7)
    └── alignment_sensitivity.csv # Alt-piksel kayma duyarlılığı ve saf maske üst sınır sonuçları (Tablo 12)
```

## Yeniden Üretim / Reproduction

1. Python 3.12+ ve [Quarto](https://quarto.org/) (Typst destekli 1.6+) kurulu olmalıdır. Tüm istatistiksel testler (kesin Wilcoxon, Hodges–Lehmann ve bootstrap) saf NumPy/Pandas ile uygulandığından `scipy` kurulumu gerekmez.
2. Python bağımlılıklarını yükleyin:
   ```bash
   pip install -r requirements.txt
   ```
3. (İsteğe bağlı) Hizalanmış ve referanssız tekil çekim OCR değerlendirmelerini yeniden üretmek için ayrıca **Tesseract OCR 5.4.0** sistem ikili dosyasını (`eng` dil paketi ile; örn. Windows’ta `winget install UB-Mannheim.TesseractOCR` veya Linux’ta `apt install tesseract-ocr`) kurup çalıştırın:
   ```bash
   python scripts/run_ocr_eval.py           # 210 hizalanmış tam metin gövdesi OCR
   python scripts/run_single_image_ocr.py   # 112 referanssız tekil çekim OCR (sabit dik düzenek)
   ```
4. (İsteğe bağlı) 6 yöntemin (`4b` dâhil) çalışma süresi ve hizalama kayma duyarlılığı tablolarını yeniden üretin:
   ```bash
   python scripts/run_benchmarks.py
   ```
5. Tüm tabloları, istatistiksel testleri, şekilleri, `data/pixel_metrics.csv`, `data/pixel_metrics_4b.csv`, `data/roi_otsu_diagnostics.csv`, `data/statistical_tests.csv`, `data/sigma_sensitivity.csv` çıktılarını ve PDF dosyasını tek komutla yeniden üretin (Quarto kurmadan doğrulama yapmak isteyenler doğrudan `data/*.csv` dosyalarını kullanabilir):
   ```bash
   quarto render makale.qmd
   ```

## Lisans / License

- Kaynak kod (`makale.qmd`, betikler ve yapılandırma dosyaları): **MIT** — bkz. [`LICENSE`](LICENSE)
- Veri seti, referans maskeler, CSV çıktıları ve makale metni: **CC BY 4.0** — bkz. [`LICENSE-DATA`](LICENSE-DATA)
