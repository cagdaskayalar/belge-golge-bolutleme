# Gölgeli Telefon Fotoğraflarında Aydınlatma Düzeltmesinin OCR Doğruluğuna Etkisi: Keşfedici Bir Deney

**Yazarlar:** Mehmet Çağdaş Kayalarlıoğulları¹\*, Furkan Akbaş¹  
¹İzmir Kâtip Çelebi Üniversitesi, Fen Bilimleri Enstitüsü, Yazılım Mühendisliği Anabilim Dalı, 35620, İzmir, Türkiye  
\*Sorumlu yazar (E-posta: cagdaskaya@hotmail.com)

## Özet

**Amaç:** Bu çalışma, gölgeli akıllı telefon belge fotoğraflarında küresel Otsu eşiklemesi öncesinde uygulanan bölme tabanlı aydınlatma düzeltmesinin optik karakter tanıma (OCR) karakter hata oranına (CER) etkisini incelemektedir. **Yöntem:** On basılı A4 sayfası tek bir akıllı telefonla (iPhone 11) sabit dik düzenekte dengeli ışık, yumuşak gölge ve belirgin yarı sayfa gölgesi altında çekilmiştir (30 görüntü). Parametreler iki geliştirme sayfasında (S01–S02) belirlenmiş; değerlendirme sekiz test sayfasında (S03–S10, *n* = 8) referanssız tekil çekim hattında yürütülmüştür. Sözlüksüz Tesseract 5.4.0 ile Gauss aydınlatma düzeltmesi + Otsu’nun doğrudan gri düzey girdisine göre CER farkı iki yönlü kesin Wilcoxon testi (Bonferroni *α* = 0,025), Hodges–Lehmann (HL) tahmini ve %95 yüzdelik bootstrap güven aralığı (GA) ile sınanmış; morfolojik kapanma + Otsu, düzeltmesiz Otsu ve dengeli ışık kontrolü ikincil analiz olarak raporlanmıştır. **Bulgular:** Yumuşak/belirgin gölgede ortalama CER gri düzeyde %57,93/%44,92 ve Otsu’da %64,29/%46,35 iken Gauss düzeltmesiyle %1,96/%2,50’ye (8/8 sayfa, düzeltilmemiş *p* = 0,0078), morfolojik kapanmayla %2,98/%3,16’ya inmiştir. Dengeli ışıkta ise düzeltmesiz Otsu çöküşü ağırlıklı olarak S05 (%22,77) ve S04’te (%15,68) gözlenmiştir. **Sonuç:** Bu tek cihazlı, sabit düzenekli ve sekiz test sayfalı keşfedici denemede aydınlatma düzeltmesi gölgeli koşullarda Tesseract CER’ini büyük ölçüde düşürmüştür.

**Anahtar Kelimeler:** belge binarizasyonu, gölge, aydınlatma düzeltmesi, Otsu eşikleme, akıllı telefon, OCR, karakter hata oranı.

## Abstract

**Effect of Illumination Correction on OCR Accuracy in Shadowed Smartphone Photographs: An Exploratory Experiment**

**Purpose:** This study examines whether division-based illumination correction applied before global Otsu thresholding reduces optical character recognition (OCR) Character Error Rate (CER) in shadowed smartphone photographs of printed text. **Method:** Ten printed A4 pages were captured with a single smartphone (iPhone 11) in a fixed perpendicular setup under balanced light, soft shadow, and sharp half-page shadow (30 images). Parameters were fixed using two development pages (S01–S02), and eight test pages (S03–S10, *n* = 8) were evaluated with a reference-free single-image pipeline. Using dictionary-disabled Tesseract 5.4.0, CER differences between Gaussian illumination correction + Otsu and direct grayscale input were tested via two-sided exact Wilcoxon signed-rank tests (Bonferroni *α* = 0.025), Hodges–Lehmann (HL) estimates, and 95% percentile bootstrap confidence intervals (CIs); morphological closing + Otsu, uncorrected Otsu, and balanced-light controls were reported as secondary checks. **Results:** Under soft/sharp shadows, mean CER fell from 57.93%/44.92% (grayscale) and 64.29%/46.35% (Otsu) to 1.96%/2.50% (Gaussian; 8/8 pages, unadjusted *p* = 0.0078) and 2.98%/3.16% (morphological). Under balanced light, uncorrected Otsu failures occurred mainly on S05 (22.77%) and S04 (15.68%). **Conclusion:** In this single-device, fixed-setup, eight-page exploratory study, illumination correction substantially reduced shadowed-document Tesseract CER.

**Keywords:** document binarization, shadow, illumination correction, Otsu thresholding, smartphone, OCR, character error rate.

---

# Giriş

Akıllı telefon kameralarının yaygınlaşmasıyla birlikte basılı belgeler
masaüstü tarayıcıların yanı sıra mobil cihazlarla da
sayısallaştırılabilmektedir (Burie vd., 2015). Bu görüntülerden
aranabilir ve düzenlenebilir metin elde etmek için optik karakter tanıma
(*Optical Character Recognition*, OCR) sistemlerinden yararlanılır
(Smith, 2007). OCR öncesinde harf piksellerini kâğıt yüzeyinden ayıran
ikilileştirme (*binarizasyon*) adımı, özellikle görüntünün parlaklık
dağılımı bozulduğunda okuma doğruluğunu doğrudan etkileyen temel bir ön
işlemdir (Gonzalez & Woods, 2018; Sezgin & Sankur, 2004).

Tekdüze aydınlatılmış yüksek kontrastlı sayfalarda küresel eşikleme
yöntemleri çoğu zaman yeterli sonuç verebilmektedir (Otsu, 1979; Sezgin
& Sankur, 2004). Buna karşılık telefonla çekilen fotoğraflarda ışık yönü
veya çekim sırasında elin ya da telefonun ışığı perdelemesi nedeniyle
sayfa üzerinde yumuşak veya keskin sınırlı gölgeler oluşabilmektedir
(Bako vd., 2017; Jung vd., 2019). Gölge düştüğünde koyulaşan beyaz kâğıt
piksellerinin gri düzeyleri, aydınlık bölgedeki siyah harflerin gri
düzeyine yaklaşmakta hatta altına inebilmektedir (Gonzalez & Woods,
2018). Bu durumda tek bir küresel eşik ya gölgeli kâğıdın büyük bölümünü
mürekkep olarak işaretler ya da eşik düşürüldüğünde aydınlık yarıdaki
harfleri inceltip kaybetmeye başlar (Gonzalez & Woods, 2018).

Bu çalışmada tek bir araştırma sorusu ele alınmaktadır: *Bölme tabanlı
aydınlatma düzeltmesi, gölgeli telefon fotoğraflarında sözlüksüz
Tesseract 5.4.0 OCR’ın karakter hata oranını (CER) doğrudan gri düzey
girdisine ve düzeltmesiz küresel Otsu’ya göre düşürür mü?* Soruyu
sınamak amacıyla piksel düzeyinde referans maske veya görüntü hizalama
gerektirmeyen, doğrudan ham gölgeli fotoğraflar üzerinde çalışan bir
**referanssız tekil çekim** değerlendirme hattı kullanılmıştır. Bu
tasarım, ölçümü doğrudan özgün basılı kaynak metne dayandırarak
değerlendirme aşamasında referans maske kalitesine bağımlılığı ortadan
kaldırmaktadır; referans maskeler yalnızca geliştirme sayfalarında
parametre seçimi için kullanılmıştır.

Çalışma yeni bir algoritma önerme iddiası taşımamaktadır. Temel katkı,
aynı basılı sayfaların dengeli ışık ve iki farklı gölge düzeneğindeki
eşleştirilmiş telefon çekimleri üzerinde, klasik aydınlatma düzeltmeli
Otsu yaklaşımının OCR başarımına etkisini şeffaf, açık verili ve yeniden
üretilebilir bir protokolle nicel olarak ortaya koymaktır. Tüm deney
verileri ve betikler açık depoda paylaşılmıştır.

# Literatür Taraması

Belge binarizasyonu literatüründe yöntemler genel olarak küresel
eşikleme, yerel uyarlamalı eşikleme ve ön işlem tabanlı aydınlatma
düzeltmesi başlıkları altında gruplandırılır (Gonzalez & Woods, 2018).
Küresel yaklaşımların en yaygın örneği olan Otsu eşikleme, sınıflar
arası varyansı maksimize eden tek bir eşik değeri seçer (Otsu, 1979);
ancak düzensiz aydınlatma ve ciddi sınıf dengesizliği altında eşik
seçimi kırılgan hâle gelebilir (Kittler & Illingworth, 1985; Sezgin &
Sankur, 2004).

Yerel uyarlamalı eşikleme yöntemleri ise her piksel için komşuluk
istatistiklerini kullanarak yerel bir eşik hesaplar. Klasik örnekler
arasında yerel ortalama ve standart sapmaya dayanan Niblack (Niblack,
1986) ile bu yaklaşımın arka plan gürültüsünü azaltan Sauvola ve
Pietikäinen (Sauvola & Pietikäinen, 2000) yöntemleri yer alır. Bu
yöntemler gölge altında küresel eşikten daha esnek davranabilse de
pencere boyutu ve duyarlılık katsayısı gibi parametrelere bağlıdır
(Sezgin & Sankur, 2004).

Düzensiz aydınlatmayı doğrudan eşikleme aşamasına bırakmak yerine ön
işlem olarak modelleyen yaklaşımlar da yaygın biçimde incelenmiştir. Lu
vd. (2010) yinelemeli polinom yüzey kestirimiyle arka plan parlaklığını
dengelemiş, Bako vd. (2017) ise yerel ve küresel arka plan oranlarından
bir gölge haritası üreterek kamera çekimi belgelerdeki gölgeleri
bastırmıştır. Jung vd. (2019) difüzyon temelli su doldurma
(*water-filling*) yaklaşımıyla hızlı gölge giderme önermiştir. Son
yıllarda derin öğrenme tabanlı yöntemler (örneğin seçici
oto-kodlayıcılar (Calvo-Zaragoza & Gallego, 2019) ve koşullu üretken
çekişmeli ağlar (Souibgui & Kessentini, 2022)) güçlü sonuçlar üretmekle
birlikte eğitim verisi gereksinimleri nedeniyle bu çalışmanın eğitimsiz
klasik yaklaşım odağı dışında bırakılmıştır.

Akıllı telefonla belge çekimi ve OCR odaklı güncel çalışmalarda da
aydınlatma bozulmalarının önemli bir zorluk olduğu görülmektedir (Burie
vd., 2015). Bloechle vd. (2024) düzensiz aydınlatmalı belge görüntüleri
için makine öğrenmesi gerektirmeyen, integral görüntülere dayalı
uyarlamalı bir binarizasyon yöntemi sunmuş; Chaves vd. (2025) ise
fotoğraflanmış belgelerde binarizasyon yöntemlerini kalite, süre ve
bellek boyutlarıyla karşılaştırmıştır. Bu çalışma, aynı basılı
sayfaların eşleştirilmiş telefon çekimleri üzerinde klasik Gauss ve
morfolojik kapanma tabanlı aydınlatma düzeltmesinin OCR hata oranına
etkisini referanssız bir düzenekte ölçmektedir.

# Materyal ve Yöntem

## Veri Seti ve Çekim Protokolü

Çalışmada farklı tipografik özellikleri temsil eden 10 özgün A4 basılı
metin sayfası (S01–S10) hazırlanmıştır. Metin içeriğini sayfalar
arasında standartlaştırmak amacıyla *Lorem ipsum* metni kullanılmış ve
OCR sırasında sözlük düzeltme modülleri kapatılmıştır. Sayfalar yazı
tipi (Serif / Sans-Serif), punto büyüklüğü (9–15 pt) ve satır/harf
aralığı (sıkışık, orta-sıkışık, normal, geniş) bakımından
çeşitlendirilmiştir. Baskılar Epson L3550 yazıcıda düz beyaz A4 kâğıda
gri ölçekte ve %100 gerçek ölçekle alınmış; arka yansımayı önlemek için
sayfaların altına boş beyaz kâğıt konmuştur.

Fotoğraflar **iPhone 11** akıllı telefon kamerasıyla (3024 × 4032
piksel, *f*/1,8, flaş kapalı) sayfaya dik ve sabit bir düzenekte
çekilmiştir. Gerçekçi mobil çekimi yansıtmak üzere otomatik pozlama ve
otomatik beyaz dengesi açık bırakılmıştır (EXIF `ExposureMode = 0`,
`WhiteBalance = 0`). Her sayfa üç aydınlatma koşulunda çekilerek toplam
$10 \times 3 = 30$ görüntü elde edilmiştir: **(1) Dengeli Işık** (ISO
50–64, 1/100 s), **(2) Yumuşak / Gradyan Gölge** (ortam ışığı
azaltılmış; ISO 800–1000, 1/17–1/20 s) ve **(3) Belirgin Yarı Sayfa
Gölgesi** (ISO 80–125, 1/50 s). Yumuşak gölge koşulunda ortam ışığının
kısılması kameranın ISO değerini 12,5–20 kat artırıp pozlama süresini
5–6 kat uzattığından, *bu koşulda gölge gradyanına ek olarak düşük ışık
ve yüksek ISO ile ilişkili görüntü gürültüsü de sonuçları etkilemiş
olabilir; bu etkiler ayrı ayrı ölçülmemiştir*. Görüntüler özgün HEIC
dosyalarından Q95 JPEG biçimine dönüştürülmüştür; bu dönüşüm ek
sıkıştırma kaybına yol açabilir (Gonzalez & Woods, 2018).

S01 ve S02 sayfaları yalnızca geliştirme (hiperparametre seçimi),
S03–S10 sayfaları ise değerlendirme (test) seti olarak ayrılmıştır.
Tablo 1, üstteki sayfa
kimlik şeridi ve dış kenar boşlukları çıkarılmış orta metin gövdesi
(`2820 × 2935` piksel) için üç aydınlatma koşulundaki ortalama gri
düzeylerini, arka plan parlaklık aralıklarını ve EXIF ayarlarını
özetlemektedir. Şekil 1
ise S03 sayfasının üç aydınlatma koşulundaki örnek fotoğrafları ile bu
çalışmada kullanılan dört adımlı referanssız tekil çekim hattını
göstermektedir.

Tablo 1: Veri setinin (10 A4 sayfa × 3 aydınlatma koşulu = 30 görüntü;
iPhone 11, 3024 × 4032 px) çekim ayarları ve orta metin gövdesi
parlaklık istatistikleri (AP: Arka Plan; AP Oranı: en yüksek AP / en
düşük AP; ortalama ± SS).

| Aydınlatma Koşulu | ISO Aralığı | Pozlama | Ort. Gri (± SS) | AP Aralığı | AP Oranı (± SS) |
|:---|:--:|:--:|:--:|:--:|:--:|
| Dengeli Işık | ISO 50–64 | 1/100 s | 179,4 ± 1,3 | 133–216 | 1,54 ± 0,04 |
| Yumuşak Gölge | ISO 800–1000 | 1/17–1/20 s | 80,4 ± 2,0 | 46–130 | 2,56 ± 0,12 |
| Belirgin Gölge | ISO 80–125 | 1/50 s | 139,7 ± 1,7 | 43–229 | 4,67 ± 0,40 |

*Not:* Geliştirme seti: S01 (12 pt Times New Roman, normal), S02 (9 pt
Times New Roman, normal). Test seti: S03 (15 pt, normal), S04 (11 pt,
sıkışık), S05 (12 pt, geniş; düşük harf yoğunluğu), S06 (11 pt Arial,
normal), S07 (9,5 pt Arial, sıkışık), S08 (11 pt Georgia italik,
normal), S09 (11 pt Cambria başlıklı, orta-sıkışık) ve S10 (karma
9/11/14 pt).

![](figures_kisa/fig1_veri_akis_tr.png)

Şekil 1: Örnek deney sayfası S03’ün üç aydınlatma koşulundaki ham
görüntüleri (üst sıra) ve bu çalışmada kullanılan dört adımlı
referanssız tekil çekim OCR değerlendirme hattı (alt sıra; AD:
Aydınlatma Düzeltmesi).

## Karşılaştırılan Girdiler ve Aydınlatma Düzeltmesi

Her kırpılmış test görüntüsü $I(x, y)$ için dört OCR girdisi
üretilmiştir:

1.  **Doğrudan Gri Düzey (Temel Koşul):** Herhangi bir harici
    ikilileştirme uygulanmaksızın gri düzey görüntü doğrudan Tesseract
    5.4.0’a verilmiştir. Tesseract kılavuzuna göre varsayılan dahili
    ikilileştirme Otsu’dur (`thresholding_method = 0`; motor ayrıca
    `1 = LeptonicaOtsu` ve `2 = Sauvola` seçeneklerini sunar) (Tesseract
    OCR Contributors, t.y.). Bu çalışmada doğrudan gri düzey koşulu
    varsayılan Otsu ayarını temsil eder.
2.  **Düzeltmesiz Küresel Otsu:** Görüntü histogramının sınıflar arası
    varyansını maksimize eden tek bir eşik $T_{\text{Otsu}}$ belirlenip
    pikseller metin (1) veya arka plan (0) olarak sınıflandırılmıştır
    (Otsu, 1979):

$$B_{\text{Otsu}}(x, y) = \begin{cases} 1, & I(x, y) \le T_{\text{Otsu}} \\ 0, & \text{diğer} \end{cases}$$

3.  **Gauss Aydınlatma Düzeltmesi + Otsu (Gauss AD + Otsu):** Yavaş
    değişen arka plan aydınlatması $\hat{L}_G(x, y)$, büyük ölçekli bir
    Gauss alçak geçiren süzgeciyle ($\sigma = 100$; 8-bit `uint8`
    görüntülerde `ksize = (0, 0)` ile OpenCV’nin ürettiği
    $601 \times 601$ piksellik çekirdek) kestirilmiştir (Gonzalez &
    Woods, 2018; Lu vd., 2010). Görüntü `float32` duyarlılığında arka
    plan kestirimine bölünmüş ($\varepsilon = 1$), tam min–maks
    normalizasyonu ile $[0, 255]$ aralığına ölçeklenmiş ve ardından
    küresel Otsu uygulanmıştır:

$$R_G(x, y) = \frac{I(x, y)}{\hat{L}_G(x, y) + \varepsilon}, \qquad I_{\text{düz},G}(x, y) = 255 \cdot \frac{R_G(x, y) - \min(R_G)}{\max(R_G) - \min(R_G)}$$

4.  **Morfolojik Kapanma + Otsu (Morfolojik AD + Otsu):** Aydınlatma
    düzeltmesi kazanımının tek bir arka plan kestirimine bağlı
    olmadığını göstermek için arka plan yüzeyi bu kez eliptik
    yapılandırma elemanı $S_r$ ($r = 20$, $41 \times 41$ piksel)
    kullanılarak morfolojik kapanma ($I \bullet S_r$) ile kestirilmiş,
    aynı bölme ve min–maks ölçekleme sonrasında küresel Otsu
    uygulanmıştır (Gonzalez & Woods, 2018):

$$R_M(x, y) = \frac{I(x, y)}{(I \bullet S_r)(x, y) + \varepsilon}, \qquad I_{\text{düz},M}(x, y) = 255 \cdot \frac{R_M(x, y) - \min(R_M)}{\max(R_M) - \min(R_M)}$$

Geliştirme sayfalarında (S01–S02) parametre seçimi için gölge geçiş
sınırını ortalayan ve üç–dört tam metin satırını kapsayan sabit bir
inceleme kesiti (ROI, 1880 piksel genişliğinde) ile harf piksellerinin
pozitif sınıf kabul edildiği kesinlik–duyarlılık harmonik ortalaması
(piksel F1 puanı) kullanılmıştır. Ölçek parametreleri ($\sigma = 100$,
$r = 20$), dengeli ışık görüntüsünden polinom arka plan düzleştirme ve
Otsu ile otomatik üretilmiş referans maskeye göre ortalama ROI piksel
F1’ini en yüksek yapan değerler olarak seçilmiş
($\sigma \in \{25, 35, 45, 60, 80, 100, 130\}$;
$r \in \{15, 20, 25, 30, 40, 50\}$), doğrudan OCR CER üzerinden
eniyilenmemiş ve değerlendirme setinde (S03–S10) değiştirilmeden
uygulanmıştır.

## Değerlendirme Hattı ve İstatistiksel Analiz

**Referanssız tekil çekim hattı.** Tüm test görüntüleri (`S03–S10`)
gölgesiz çekime veya görüntüler arası hizalamaya başvurulmadan
işlenmiştir. Üstteki sayfa kimlik şeridini ve dış kenar boşluklarını
çıkarmak için tüm ham karelere aynı sabit kırpma (`2820 × 2935` piksel)
uygulanmıştır. Küçük çekim eğimini düzeltmek amacıyla eğim açısı
doğrudan ilgili fotoğrafın kendisinden yatay projeksiyon profili
varyansı ile kestirilmiş ve o görüntünün dört OCR girdisine de özdeş
biçimde uygulanmıştır.

**OCR ve CER ölçütü.** Karakter tanıma işlemi **Tesseract OCR 5.4.0**
ile İngilizce Latin karakter modeli (`lang="eng"`) ve sözlük düzeltmesi
kapalı (`--oem 1 --psm 6 -c load_system_dawg=0 -c load_freq_dawg=0`)
ayarlarıyla çalıştırılmıştır. Boşlukları normalize edilmiş OCR çıktısı
ile özgün kaynak metin arasındaki Levenshtein düzenleme mesafesi (yerine
koyma $S_c$, silme $D_c$, ekleme $I_c$) kullanılarak CER şu biçimde
hesaplanmıştır (Navarro, 2001):

$$\text{CER (\%)} = \frac{S_c + D_c + I_c}{N_c} \times 100$$

Burada $N_c$ kaynak metindeki toplam karakter sayısıdır (ekleme hataları
baskın olduğunda değer %100’ü aşabilir).

**Birincil ve ikincil istatistiksel testler.** Çalışmanın tek birincil
hipotezi, *Gauss AD + Otsu’nun doğrudan gri düzey girdisine göre CER’i
düşürdüğü* iddiasıdır. Bu hipotez yumuşak gölge ve belirgin gölge
koşullarında $n = 8$ eşleştirilmiş test sayfası üzerinde **iki yönlü
kesin Wilcoxon işaretli sıra testi** (Wilcoxon, 1945) ile sınanmıştır.
İki birincil test için Bonferroni düzeltmeli anlamlılık eşiği
$\alpha = 0{,}05 / 2 = 0{,}025$ olarak belirlenmiştir (sıfır fark
bulunmayan $n = 8$ çiftte ulaşılabilecek en küçük iki yönlü kesin $p$
değeri $2/2^8 = 0{,}0078$’dir). Etki büyüklüğü olarak ortalama fark, ham
medyan fark, 36 Walsh çift ortalamasının ortancası olan **Hodges–Lehmann
(HL) tahmini** (Hodges & Lehmann, 1963) ve ortalama fark için 10.000
yeniden örneklemeli (`seed = 42`) **%95 yüzdelik bootstrap güven aralığı
(GA)** raporlanmıştır (Efron, 1979). Küçük örneklemde ($n = 8$) yüzdelik
bootstrap aralıklarının kapsama olasılığı hedef düzeyden
sapabileceğinden bu aralıklar ihtiyatla yorumlanmalıdır (Hesterberg,
2015).

**İkincil analizler ve uygulama ortamı.** Gauss AD + Otsu’nun
düzeltmesiz Otsu’ya karşı farkları, Morfolojik AD + Otsu’nun gri düzey
ve Otsu’ya karşı farkları ile dengeli ışık kontrolü **ikincil
(keşfedici)** analizler olarak sunulmuştur. Bu çalışmada Gauss ile
morfolojik kestirim arasında “hangisinin daha iyi olduğu” yönünde bir
üstünlük sınaması yapılmamıştır. Küçük örneklem ($n = 8$) nedeniyle tüm
çıkarımsal sonuçlar keşfedici nitelikte yorumlanmalıdır. Deneyler Python
3.12, OpenCV 5.0.0, NumPy 2.5.4 (Harris vd., 2020), Pandas 3.1.0
(McKinney, 2010), Matplotlib 3.11.2 (Hunter, 2007), Pillow 13.0.0 ve
`pytesseract` 0.3.13 ortamında yürütülmüştür.

# Bulgular

## Birincil Sonuç: Gölgeli Koşullarda Aydınlatma Düzeltmesi ve OCR Hatası

Sekiz test sayfasının (`S03–S10`) üç aydınlatma koşulundaki referanssız
tekil çekim CER sonuçları
Tablo 2’te, sayfa bazlı
gölge sonuçları
Şekil 2’da ve
eşleştirilmiş istatistiksel testler
Tablo 3’te
sunulmuştur.

Tablo 2: Değerlendirme setinde (S03–S10, n = 8) referanssız tekil çekim
hattında dört OCR girdisi için sözlüksüz Tesseract 5.4.0 CER (%) özet
sonuçları (düşük değer daha iyidir; dengeli ışık ikincil kontrol
koşuludur).

| Aydınlatma Koşulu | OCR Girdisi | Ort. ± SS (%) | Ortanca (%) | En Düşük–En Yüksek (%) |
|:---|:---|:--:|:--:|:--:|
| Yumuşak Gölge | Doğrudan Gri Düzey | 57,93 ± 25,07 | 71,50 | 12,61–85,92 |
| Yumuşak Gölge | Küresel Otsu | 64,29 ± 26,70 | 72,55 | 10,34–98,62 |
| Yumuşak Gölge | Gauss AD + Otsu | 1,96 ± 2,63 | 0,73 | 0,08–6,25 |
| Yumuşak Gölge | Morfolojik AD + Otsu | 2,98 ± 3,20 | 1,41 | 0,08–8,04 |
| Belirgin Gölge | Doğrudan Gri Düzey | 44,92 ± 1,47 | 44,94 | 42,09–47,38 |
| Belirgin Gölge | Küresel Otsu | 46,35 ± 1,60 | 46,64 | 42,66–47,62 |
| Belirgin Gölge | Gauss AD + Otsu | **2,50 ± 3,28** | 0,77 | 0,00–8,44 |
| Belirgin Gölge | Morfolojik AD + Otsu | 3,16 ± 4,28 | 1,72 | 0,49–13,58 |
| Dengeli Işık (Kontrol) | Doğrudan Gri Düzey | 6,13 ± 6,00 | 3,91 | 0,92–18,38 |
| Dengeli Işık (Kontrol) | Küresel Otsu | 6,01 ± 8,56 | 1,41 | 0,15–22,77 |
| Dengeli Işık (Kontrol) | Gauss AD + Otsu | **1,74 ± 3,27** | 0,51 | 0,00–9,69 |
| Dengeli Işık (Kontrol) | Morfolojik AD + Otsu | 1,94 ± 2,58 | 0,76 | 0,00–6,58 |

**Birincil test sonuçları.** Yumuşak gölge koşulunda doğrudan gri düzey
girdisi yüksek ve değişken hata üretmiştir (ortalama **%57,93 ± 25,07**;
ortanca %71,50). Gauss AD + Otsu uygulandığında ortalama CER **%1,96 ±
2,63**’e (ortanca %0,73) düşmüştür; azalma sekiz test sayfasının
**8/8**’inde aynı yöndedir (ortalama fark **−55,97 yp**, HL = −54,96 yp,
%95 GA \[−71,84; −38,50\], düzeltilmemiş kesin Wilcoxon *p* = **0,0078**
\< 0,025).

Belirgin yarı sayfa gölgesinde ise doğrudan gri düzey girdisi tüm
sayfalarda gölgeli yarının kaybedilmesiyle ortalama **%44,92 ± 1,47**
CER vermiştir. Gauss AD + Otsu bu hatayı **8/8** sayfada ortalama
**%2,50 ± 3,28**’e (ortanca %0,77) indirmiştir (ortalama fark **−42,42
yp**, HL = −43,13 yp, %95 GA \[−44,85; −39,39\], düzeltilmemiş *p* =
**0,0078** \< 0,025). Her iki birincil testte de fark sekiz sayfanın
tamamında aynı yöndedir ve etki büyüklükleri çok geniştir.

![](figures_kisa/fig2_cer_sayfalar_tr.png)

Şekil 2: Değerlendirme setindeki sekiz test sayfası (S03–S10) için
yumuşak ve belirgin gölge koşullarında dört OCR girdisinin referanssız
tekil çekim CER (%) değerleri. Düşey açık mavi çizgiler her sayfadaki
doğrudan gri düzeyden Gauss AD + Otsu’ya düşüşü gösterir; 0 değerini
görünür kılmak için dikey eksende simetrik logaritmik (`symlog`) ölçek
kullanılmıştır.

## İkincil Analizler: Düzeltmesiz Otsu ve Morfolojik Kapanma

Tablo 3
incelendiğinde, aydınlatma düzeltmesinin yalnızca Tesseract’ın dahili
gri düzey eşiklemesine karşı değil, harici **düzeltmesiz küresel Otsu**
girdisine karşı da benzer bir düşüş sağladığı görülmektedir. Yumuşak
gölgede Gauss AD + Otsu, harici Otsu’ya (%64,29 ± 26,70) kıyasla
ortalama −62,33 yp (8/8 sayfa, *p* = 0,0078); belirgin gölgede (%46,35 ±
1,60) ise ortalama −43,85 yp (8/8 sayfa, *p* = 0,0078) daha düşük CER
üretmiştir.

Arka plan kestirimini Gauss yerine **morfolojik kapanma** ile
gerçekleştirmek de aynı örüntüyü tekrarlamıştır: Morfolojik AD + Otsu
ortalama CER’i yumuşak gölgede **%2,98 ± 3,20**’ye, belirgin gölgede
**%3,16 ± 4,28**’e indirerek her iki koşulda hem gri düzey hem
düzeltmesiz Otsu girdilerini **8/8** sayfada geride bırakmıştır (tüm
ikincil çiftlerde *p* = 0,0078). Bu sonuç, gözlenen büyük OCR
iyileşmesinin tek bir süzgeç seçimine özgü olmadığını desteklemektedir.
Gauss ile morfolojik kapanma arasındaki küçük betimleyici farklar için
bu çalışmada bir üstünlük sınaması veya yorumu yapılmamıştır.

Tablo 3: Gölgeli koşullarda referanssız tekil çekim eşleştirilmiş CER
(%) farkları (S03–S10, n = 8; negatif değer ilk yöntemin daha düşük hata
verdiğini gösterir; iki birincil test için Bonferroni eşiği α = 0,025).

| Tür | Karşılaştırma (CER Farkı) | İyileşme | Ort. (yp) | Medyan | HL | %95 GA | *p* |
|:--:|:---|:--:|:--:|:--:|:--:|:--:|:--:|
| Birincil | Yumuşak: Gauss AD + Otsu − Gri Düzey | 8/8 | −55,97 | −67,92 | −54,96 | \[−71,8; −38,5\] | 0,0078 |
| Birincil | Belirgin: Gauss AD + Otsu − Gri Düzey | 8/8 | −42,42 | −44,14 | −43,13 | \[−44,9; −39,4\] | 0,0078 |
| İkincil | Yumuşak: Gauss AD + Otsu − Otsu | 8/8 | −62,33 | −69,00 | −68,23 | \[−78,3; −44,0\] | 0,0078 |
| İkincil | Belirgin: Gauss AD + Otsu − Otsu | 8/8 | −43,85 | −45,47 | −45,12 | \[−46,2; −40,7\] | 0,0078 |
| İkincil | Yumuşak: Morfolojik AD + Otsu − Gri Düzey | 8/8 | −54,95 | −67,71 | −54,65 | \[−71,6; −36,5\] | 0,0078 |
| İkincil | Belirgin: Morfolojik AD + Otsu − Gri Düzey | 8/8 | −41,76 | −42,80 | −42,65 | \[−44,1; −38,7\] | 0,0078 |
| İkincil | Yumuşak: Morfolojik AD + Otsu − Otsu | 8/8 | −61,31 | −68,79 | −67,20 | \[−77,9; −42,0\] | 0,0078 |
| İkincil | Belirgin: Morfolojik AD + Otsu − Otsu | 8/8 | −43,19 | −45,10 | −44,00 | \[−45,4; −40,3\] | 0,0078 |

## Dengeli Işık Kontrolü ve Nitel Örnek

Gölge bulunmayan **dengeli ışık kontrolünde** (tekil çekim, S03–S10)
dört girdinin ortalama CER değerleri doğrudan gri düzeyde **%6,13 ±
6,00** (ortanca %3,91), küresel Otsu’da **%6,01 ± 8,56** (ortanca
%1,41), Gauss AD + Otsu’da **%1,74 ± 3,27** (ortanca %0,51) ve
morfolojik kapanmada **%1,94 ± 2,58** (ortanca %0,76) olmuştur. Küresel
Otsu’nun yüksek standart sapması özellikle düşük harf yoğunluklu **S05**
(%22,77 CER) ve sıkışık **S04** (%15,68 CER) sayfalarından
kaynaklanmıştır; buna karşın Gauss AD + Otsu aynı sayfalarda %0,00 ve
%0,68 CER vermiştir. S05 dışındaki yedi sayfada ise farklar küçülmekte
(gri %4,39; Otsu %3,61; Gauss %1,99; morfolojik %2,21), hatta S09 (Otsu
%0,53; Gauss %1,14) ve S10 (Otsu %5,64; Gauss %9,69) sayfalarında
düzeltmesiz Otsu daha düşük hata üretmektedir. Dolayısıyla küresel Otsu
dengeli ışıkta dahi sayfa özelliklerine (harf yoğunluğu, aralık ve hafif
arka plan değişimi) duyarlı davranmakta (küresel eşik kırpılan bölgenin
histogramına bağlı olduğundan sonuçlar farklı çerçevelerde de
değişebilir; bu çalışmada sınanmamıştır); aydınlatma düzeltmesi ise
ortalama düzeyde bozulma yaratmadan S05 ve S04 gibi yüksek hatalı
durumlarda kararlılık sağlamaktadır.

Şekil 3, belirgin yarı
sayfa gölgesi altındaki S03 sayfasında aydınlatma düzeltmesinin çalışma
mekanizmasını görsel olarak göstermektedir. Ham gri düzey profilde
(panel a) küresel Otsu eşiği ($T = 143$) koyu sağ yarıdaki kâğıt
parlaklığının üzerinde kaldığından, düzeltmesiz Otsu çıktısında (panel
d) sayfanın gölgeli yarısı tamamen siyaha dönmüş ve tam sayfa CER %46,54
olmuştur. Gauss aydınlatma düzeltmesi sonrasında (panel b) arka plan
yatay bir düzleme oturmuş ve normalize $[0, 255]$ ölçeğindeki yeni Otsu
eşiği ($T = 109$; ham ölçekle doğrudan karşılaştırılamaz) tüm satır
boyunca harf–kâğıt ayrımını koruyarak S03 tam sayfa CER’ini %0,38’e
indirmiştir.

![](figures_kisa/fig3_nitel_s03_tr.png)

Şekil 3: Belirgin yarı sayfa gölgesi altındaki S03 test sayfası için
nitel örnek: (a) ham gri ölçekte 1B parlaklık profili ve küresel Otsu
eşiği ($T = 143$), (b) Gauss aydınlatma düzeltmesi sonrası normalize
$[0, 255]$ ölçekteki profil ve yeni Otsu eşiği ($T = 109$; iki ölçek
doğrudan karşılaştırılamaz), (c–e) aynı kesitte ham gri düzey,
düzeltmesiz Otsu ve Gauss AD + Otsu çıktıları ile tam sayfa tekil çekim
CER değerleri.

# Tartışma

## Bulguların Yorumu ve Çalışma Mekanizması

Bu deneyin en belirgin bulgusu, yalnızca düzeltmesiz harici Otsu’nun
değil, **doğrudan gri düzey girdinin** de Tesseract 5.4.0 altında
gölgeli telefon fotoğraflarında başarısız olmasıdır (yumuşak gölgede
%57,93, belirgin gölgede %44,92 CER).
Şekil 3’teki parlaklık
profilleri, düzeltme öncesinde gölgedeki kâğıt yoğunlukları ile aydınlık
yarıdaki harf yoğunluklarının S03 örneğinde üst üste bindiğini
göstermektedir. Bölme ve min–maks normalizasyonu sonrasında arka plan
düzeyleri yatay eksende hizalandığından, tek bir küresel Otsu eşiği
sayfanın her iki yarısındaki metni aynı anda yakalayabilmektedir. Bu
açıklama, morfolojik kapanma ile elde edilen benzer düşüş (%2,98/%3,16
CER) ile de tutarlıdır. Ancak bu çalışmada bölme işlemi ile min–maks
ölçekleme adımını birbirinden ayıran bir ablasyon deneyi
yapılmadığından, gözlenen kazanım tek başına bölmeye değil normalizasyon
hattının tamamına atfedilmelidir. Ayrıca doğrudan gri düzey girdinin
neden başarısız olduğu, Tesseract kılavuzunda varsayılan dahili
ikilileştirmenin Otsu (`thresholding_method = 0`) olduğunun
belirtilmesiyle uyumludur (Tesseract OCR Contributors, t.y.); ancak
motor içi ara maske ayrıca dışa aktarılıp incelenmemiştir.

Dengeli ışık kontrolü, aydınlatma düzeltmesinin gölgesiz fotoğraflarda
ortalama hata oranını artırmadığını göstermektedir (gri %6,13, Otsu
%6,01, Gauss %1,74). Buna karşın dengeli ışıkta düzeltmesiz Otsu’nun hem
düşük harf yoğunluklu S05 (%22,77 CER; AP aralığı 139–215, oran 1,55;
açık depodaki `data/dataset_manifest.csv`) hem de yoğun metinli S04
(%15,68 CER) sayfalarında yüksek hata üretmesi, küresel Otsu’nun dengeli
ışıkta dahi sayfa yapısına (harf yoğunluğu, aralık ve arka plan
değişimi) duyarlı olduğunu göstermektedir; küresel eşik kırpılan
bölgenin histogramına bağlı olduğundan sonuçlar farklı çerçevelerde
değişebilir (bu çalışmada sınanmamıştır). Sınıf dengesizliği yorumu S05
için klasik Otsu analiziyle uyumlu olsa da (Kittler & Illingworth, 1985)
yoğun metinli S04’teki artışı açıklamamakta ve bu gözlem kontrollü bir
manipülasyonla sınanmamıştır. Öte yandan S10 sayfasında dengeli ışıkta
Gauss AD + Otsu’nun (%9,69) düzeltmesiz Otsu’dan (%5,64) yüksek hata
vermesi, normalizasyonun gölgesiz karma puntolu sayfalarda her zaman
üstün olmayacağını göstermektedir.

## Sınırlılıklar

Sonuçlar yorumlanırken aşağıdaki sekiz temel sınırlılık dikkate
alınmalıdır:

- **Tek cihaz ve sabit düzenek:** Tüm çekimler iPhone 11 kamerası, tek
  yazıcı, düz beyaz A4 kâğıt ve sayfaya dik sabit bir düzenekle
  alınmıştır; elde serbest açıyla çekilmiş perspektif bozulmalı
  fotoğraflar ve bombeli kitap sayfaları kapsam dışındadır.
- **Küçük örneklem ve keşfedici tasarım:** Değerlendirme seti $n = 8$
  test sayfasından oluşmaktadır; bu küçük örneklem boyutu nedeniyle tüm
  *p* değerleri ve güven aralıkları keşfedici nitelikte yorumlanmalıdır.
- **Yapay metin içeriği:** Sayfalar arası karşılaştırılabilirlik için
  *Lorem ipsum* metni ve yalnızca Latin karakterler kullanılmıştır;
  Türkçe diakritikli gerçek belgeler ayrıca test edilmelidir.
- **Tek OCR motoru:** Değerlendirme yalnızca sözlüksüz Tesseract 5.4.0
  ile yapılmıştır; farklı OCR motorları veya sözlük destekli ardışık
  işlemler farklı sonuçlar üretebilir. Tesseract 5’in yerleşik
  uyarlamalı eşikleme seçenekleri (`thresholding_method = 1`
  \[LeptonicaOtsu\] ve `2` \[Sauvola\]) denenmemiştir; “doğrudan gri
  düzey” koşulu varsayılan Otsu ayarını temsil eder.
- **Yumuşak gölgede ISO karışıklığı:** Düşük ortam ışığında ISO 800–1000
  ve uzun pozlama (1/17–1/20 s) kullanıldığından gölge gradyanı ile
  algılayıcı gürültüsünün etkileri birbirinden ayrılmamıştır.
- **Hiperparametre ayarı:** $\sigma = 100$ ve $r = 20$ değerleri
  geliştirme sayfalarında (S01–S02) doğrudan OCR CER üzerinden değil,
  dengeli ışık görüntüsünden otomatik üretilmiş referans maskeye göre
  ortalama ROI piksel F1’i üzerinden belirlenmiştir
  ($\sigma \in \{25, 35, 45, 60, 80, 100, 130\}$;
  $r \in \{15, 20, 25, 30, 40, 50\}$); farklı değerler sıkışık
  sayfalarda (ör. S04, S07) sonuçları değiştirebilir.
- **Kapsam dışı bırakılan yöntemler:** Yerel eşikleme yöntemleri (yerel
  ortalama, Sauvola), çalışma süresi kıyaslamaları ve derin öğrenme
  yaklaşımları bu çalışmanın kapsamı dışındadır.
- **Sabit kırpma sınırı:** Dengeli ışıkta Otsu sonuçları farklı kırpma
  çerçevelerinde değişebilir; bu çalışmada tüm görüntülere yalnızca tek
  bir sabit kırpma (`2820 × 2935` piksel) uygulanmış ve farklı kırpma
  sınırlarının etkisi değerlendirilmemiştir.

Gelecek çalışmalarda yerel eşikleme yöntemleriyle kontrollü OCR
karşılaştırmaları, elde çekilmiş perspektif bozulmalı görüntüler, farklı
kameralar, Türkçe diakritikli gerçek belgeler ve farklı OCR motorlarının
birlikte değerlendirilmesi önerilmektedir.

# Sonuç

Bu tek cihazlı (iPhone 11), sabit dik düzenekli ve sekiz test sayfalı
keşfedici deneyde, küresel Otsu eşiklemesi öncesinde bölme tabanlı
aydınlatma düzeltmesi uygulamak, gölgeli telefon fotoğraflarında
sözlüksüz Tesseract 5.4.0 karakter hata oranını büyük ölçüde
düşürmüştür. Referanssız tekil çekim hattında ortalama CER yumuşak ve
belirgin gölgede doğrudan gri düzey girdide %57,93 ve %44,92 iken Gauss
aydınlatma düzeltmesi + Otsu ile %1,96 ve %2,50’ye inmiştir (8/8 test
sayfası, düzeltilmemiş *p* = 0,0078); morfolojik kapanma + Otsu da aynı
8/8 yönlü düşüşü (%2,98 ve %3,16) doğrulamıştır. Dengeli ışık
kontrolünde ise düzeltme genel bir bozulma yaratmamış, özellikle S05 ve
S04 sayfalarındaki yüksek Otsu hatalarını gidermiştir; buna karşın
sonuçlar kullanılan cihaz, *Lorem ipsum* metni, sabit çekim düzeneği ve
tek OCR motoru ile sınırlıdır.

# Beyanlar

**Etik Beyan:** Bu çalışma insan veya hayvan katılımcı içermemekte olup
yalnızca yazarlar tarafından basılmış özgün deney sayfaları üzerinde
yürütülmüştür; etik kurul izni gerektirmemektedir.

**Finansman:** Bu çalışma için herhangi bir kurum veya kuruluştan
finansman alınmamıştır.

**Çıkar Çatışması:** Yazarlar herhangi bir çıkar çatışması bulunmadığını
beyan eder.

**Yazar Katkısı:** Her iki yazar (Mehmet Çağdaş Kayalarlıoğulları ve
Furkan Akbaş) veri setinin hazırlanması, görüntü işleme ve istatistiksel
analiz kodlarının geliştirilmesi, deneylerin yürütülmesi ve makale
metninin yazımına eşit katkı sağlamıştır.

**Veri ve Kod Erişilebilirliği:** Veri seti (30 görüntü), kaynak
metinler, geliştirme referans maskeleri, OCR ve istatistik betikleri ile
CSV çıktıları açık erişimli olarak
`https://github.com/cagdaskayalar/belge-golge-bolutleme` adresinde
paylaşılmıştır.

# Kaynakça

- Bako, S., Darabi, S., Shechtman, E., Wang, J., Sunkavalli, K., & Sen, P. (2017). Removing shadows from images of documents. *Computer Vision – ACCV 2016, Lecture Notes in Computer Science*, *10113*, 173-183. <https://doi.org/10.1007/978-3-319-54187-7_12>

- Bloechle, J.-L., Hennebert, J., & Gisler, C. (2024). ZigZag: A robust adaptive approach to non-uniformly illuminated document image binarization. *Proceedings of the ACM Symposium on Document Engineering 2024 (DocEng ’24)*, 1-10. <https://doi.org/10.1145/3685650.3685661>

- Burie, J.-C., Chazalon, J., Coustaty, M., Eskenazi, S., Luqman, M. M., Mehri, M., Nayef, N., Ogier, J.-M., Prum, S., & Rusiñol, M. (2015). ICDAR2015 competition on smartphone document capture and OCR (SmartDoc). *2015 13th International Conference on Document Analysis and Recognition (ICDAR)*, 1161-1165. <https://doi.org/10.1109/ICDAR.2015.7333943>

- Calvo-Zaragoza, J., & Gallego, A.-J. (2019). A selectional auto-encoder approach for document image binarization. *Pattern Recognition*, *86*, 37-47. <https://doi.org/10.1016/j.patcog.2018.08.011>

- Chaves, G. P., Vieira, T., F. P. e Silva, G. de, Lins, R. D., & Simske, S. J. (2025). Binarizing photographed document images 2025: Quality, time and space assessment. *Proceedings of the 2025 ACM Symposium on Document Engineering (DocEng ’25)*, 1-10. <https://doi.org/10.1145/3704268.3758318>

- Efron, B. (1979). Bootstrap methods: Another look at the jackknife. *The Annals of Statistics*, *7*(1), 1-26. <https://doi.org/10.1214/aos/1176344552>

- Gonzalez, R. C., & Woods, R. E. (2018). *Digital image processing* (4. bs.). Pearson.

- Harris, C. R., Millman, K. J., Walt, S. J. van der, Gommers, R., Virtanen, P., Cournapeau, D., Wieser, E., Taylor, J., Berg, S., Smith, N. J., Kern, R., Picus, M., Hoyer, S., Kerkwijk, M. H. van, Brett, M., Haldane, A., Fernández del Río, J., Wiebe, M., Peterson, P., … Oliphant, T. E. (2020). Array programming with NumPy. *Nature*, *585*(7825), 357-362. <https://doi.org/10.1038/s41586-020-2649-2>

- Hesterberg, T. C. (2015). What teachers should know about the bootstrap: Resampling in the undergraduate statistics curriculum. *The American Statistician*, *69*(4), 371-386. <https://doi.org/10.1080/00031305.2015.1089789>

- Hodges, J. L., & Lehmann, E. L. (1963). Estimates of location based on rank tests. *The Annals of Mathematical Statistics*, *34*(2), 598-611. <https://doi.org/10.1214/aoms/1177704172>

- Hunter, J. D. (2007). Matplotlib: A 2D graphics environment. *Computing in Science & Engineering*, *9*(3), 90-95. <https://doi.org/10.1109/MCSE.2007.55>

- Jung, S., Hasan, M. A., & Kim, C. (2019). Water-filling: An efficient algorithm for digitized document shadow removal. *Computer Vision – ACCV 2018, Lecture Notes in Computer Science*, *11363*, 398-414. <https://doi.org/10.1007/978-3-030-20887-5_25>

- Kittler, J., & Illingworth, J. (1985). On threshold selection using clustering criteria. *IEEE Transactions on Systems, Man, and Cybernetics*, *SMC-15*(5), 652-655. <https://doi.org/10.1109/TSMC.1985.6313443>

- Lu, S., Su, B., & Tan, C. L. (2010). Document image binarization using background estimation and stroke edges. *International Journal on Document Analysis and Recognition (IJDAR)*, *13*(4), 303-314. <https://doi.org/10.1007/s10032-010-0130-8>

- McKinney, W. (2010). Data structures for statistical computing in Python. *Proceedings of the 9th Python in Science Conference (SciPy 2010)*, 56-61. <https://doi.org/10.25080/Majora-92bf1922-00a>

- Navarro, G. (2001). A guided tour to approximate string matching. *ACM Computing Surveys*, *33*(1), 31-88. <https://doi.org/10.1145/375360.375365>

- Niblack, W. (1986). *An introduction to digital image processing*. Prentice-Hall.

- Otsu, N. (1979). A threshold selection method from gray-level histograms. *IEEE Transactions on Systems, Man, and Cybernetics*, *9*(1), 62-66. <https://doi.org/10.1109/TSMC.1979.4310076>

- Sauvola, J., & Pietikäinen, M. (2000). Adaptive document image binarization. *Pattern Recognition*, *33*(2), 225-236. <https://doi.org/10.1016/S0031-3203(99)00055-2>

- Sezgin, M., & Sankur, B. (2004). Survey over image thresholding techniques and quantitative performance evaluation. *Journal of Electronic Imaging*, *13*(1), 146-165. <https://doi.org/10.1117/1.1631315>

- Smith, R. (2007). An overview of the Tesseract OCR engine. *Ninth International Conference on Document Analysis and Recognition (ICDAR 2007)*, 629-633. <https://doi.org/10.1109/ICDAR.2007.4376991>

- Souibgui, M. A., & Kessentini, Y. (2022). DE-GAN: A conditional generative adversarial network for document enhancement. *IEEE Transactions on Pattern Analysis and Machine Intelligence*, *44*(3), 1180-1191. <https://doi.org/10.1109/TPAMI.2020.3022406>

- Tesseract OCR Contributors. (t.y.). *Improving the quality of the output*. Tesseract User Manual. Erişim tarihi: 23 Aralık 2026, https://tesseract-ocr.github.io/tessdoc/ImproveQuality.html.

- Wilcoxon, F. (1945). Individual comparisons by ranking methods. *Biometrics Bulletin*, *1*(6), 80-83. <https://doi.org/10.2307/3001968>
