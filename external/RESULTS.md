# Sonuçlar — v5: bağımsız veritabanında dış doğrulama (CTCD) ve simülasyon

Ön kayıt: `PREREG.md` (commit 05881cc, 16:39; kod ve koşudan önce push edildi). Değişiklik 1 (yalnız C,
commit 70c5237, 16:46; tam koşudan önce). Kod: commit 0b2154e (duman testi sonrası, tam koşudan önce).
A/B için ön kayıttan sapma yok; eşleme sözlüklerinde eşlenemeyen değer çıkmadı. Tek uygulama ayrıntısı: tüm DB II
üzerindeki son seçim için iç bölme tohumu `1000*rep + off + 50` (ön kayıtta belirtilmemişti).
Süreler: A 29 dk, B 9 dk, C 33 dk (2 CPU). Hipotez istatistikleri `verify.py` ile model kodu kullanılmadan, kaydedilen
tahminlerden yeniden hesaplandı; nokta tahminleri aynı, bootstrap aralıkları ±0,2 yp içinde (farklı tohum).

Veri: DB II'de TSV ve beş sayısal girdi dolu, Çin dışı 77.065 kayıt (40 yayın, 39'u ≥ 50 kayıt). CTCD 41.977 kayıt,
60 katkıcı × şehir kaynağı (39'u ≥ 50 kayıt). CTCD'nin yayımlanan dosyalarında ısıl tercih yok; hedef 3 sınıflı
duyum (serin / nötr / sıcak).

## Karar kapısı

| Hipotez | Fark (yp) | %95 aralık | Sonuç |
|---|---:|---|---|
| H10 kayıt bazlı tahmin dış başarıyı abartır: est_R − ext_R | +10,39 | [5,56; 15,47] | Geçti |
| H11 yayın bazlı tahmin dışa daha yakın: \|est_R − ext_R\| − \|est_P − ext_P\| | +9,12 | [0,21; 13,57] | Geçti (alt sınır sınırda; bağımsız hesapta 0,06) |
| H12 model > T0 (CTCD): ext_P − T0 | +1,31 | [−3,99; 7,15] | Geçmedi |
| H13 iyimserlik CTCD içinde de var: M(R) − M(G) | +7,58 | [5,36; 10,22] | Geçti |
| H14 simülasyon, R abartır (σ = 0,5, rf_deep) — W (asıl) | +0,77 | yüzdelik 2,5: −0,02 | Geçmedi |
| H14 — S (değişiklik 1) | +2,57 | yüzdelik 2,5: 0,21 | Geçti |
| H15 simülasyon, \|P − gerçek\| < 1 yp — W (asıl) | 0,83 | | Geçti |
| H15 — S (değişiklik 1) | 2,03 | | Geçmedi |
| H16 kontrol, σ = 0'da \|R − gerçek\| < 1 yp — W | lr 0,75; rf 0,78 | | Geçti |
| H16 — S | lr 1,89; rf 1,51 | | Geçmedi |

## A — DB II'den CTCD'ye dış doğrulama (3 tekrar)

| | DB II içi tahmin | CTCD'de gerçek | Tahmin − gerçek (yp) |
|---|---:|---:|---|
| Kayıt bazlı (R) boru hattı | 0,584 | 0,480 | +10,39 [5,56; 15,47] |
| Yayın gruplu (P) boru hattı | 0,461 | 0,473 | −1,27 [−6,14; 3,48] |
| T0 (hep nötr) | 0,425 | 0,460 | |

- **Ana bulgu bağımsız veride doğrulandı.** Kayıt bazlı doğrulama, modelin hiç görmediği bir veritabanındaki
  doğruluğu 10 yp abartıyor; yayın gruplu doğrulamanın tahmini gerçek değere 1,3 yp yakın. CTCD'deki gerçek doğruluk,
  DB II'deki yayın düzeyi P doğruluklarının tam ortasında (yüzdelik 0,49).
- İki boru hattı tam veride çoğunlukla aynı modeli seçti (R: 3/3 rf_deep; P: 2/3 rf_deep, 1/3 lr_C0.01), bu yüzden
  ext_R ≈ ext_P. Fark seçilen modelde değil, **vaat edilen doğrulukta**.
- Model yeni veritabanında "hep nötr" kuralını anlamlı biçimde geçmiyor (H12; kaynakların %54'ünde daha iyi).
- **Basit kurallar (betimsel):** PMV kuralı modelden 3,44 yp [0,59; 6,36] iyi. Dış sıcaklığı olan 28 kaynakta eğitimsiz
  adaptif kural modelden **10,20 yp [7,01; 13,52]** iyi (0,565 vs 0,463; kaynakların 26'sında model daha iyi değil).
- **Duyarlılık (yalnız sayısal girdiler, 1 tekrar):** H10 +6,72 yp [2,19; 11,42]; H11 +3,29 yp [−5,25; 10,26];
  est_P − ext_P −3,43 yp. Kayıt bazlı abartma kategorik eşlemeye bağlı değil; P'nin üstünlüğü bu sette belirsiz.
- Bina tipine göre ext_P: ofis 0,508 (16 kaynak), konut/yurt 0,451 (29), derslik 0,448 (5). İklim bölgelerine göre
  0,42–0,49.

## B — CTCD içinde tekrar (3 tekrar)

| | Doğruluk |
|---|---:|
| M(R) kayıt bazlı | 0,640 |
| M(G) kaynak gruplu | 0,564 |
| T0 | 0,460 |

- İyimserlik ikinci veritabanında da var ve daha büyük: **7,58 yp [5,36; 10,22]**, kaynakların %95'inde; her tekrarda
  6,5–8,4 yp. DB II tercih analizindeki 4,99 yp ile aynı yönde.
- Kaynak gruplu doğrulamada model T0'ı 10,35 yp [4,66; 16,68] geçiyor (CTCD içinde eğitilince model beceri gösteriyor;
  DB II'den taşınınca göstermiyor, bkz. H12).
- Seçim yine şemaya bağlı: R iç döngüsü 15/15 rf_deep; G dağınık (hgb_d3 9, lr_C1 3, lr_C0.01 2, hgb_deep 1).

## C — Simülasyon (σ başına 10 tekrar; gerçek yeni-kaynak doğruluğu biliniyor)

R − gerçek (yp, ortalama):

| σ | W lr_C1 | W rf_deep | S lr_C1 | S rf_deep |
|---:|---:|---:|---:|---:|
| 0 | +0,20 | −0,03 | +1,70 | +1,34 |
| 0,25 | +0,19 | +0,06 | +1,71 | +1,12 |
| 0,5 | +0,68 | +0,77 | +3,14 | +2,57 |
| 1,0 | +2,15 | +2,95 | +3,71 | +7,14 |

P − gerçek (yp, ortalama): W'de her koşulda −0,62 ile +0,07 arası; S'de σ ≤ 0,5 için −0,70 ile +0,31 arası, σ = 1,0'da
−3,4 / −4,2 (karamsar).

- Kayıt bazlı iyimserlik kaynak heterojenliği ile büyüyor ve en çok esnek öğrenicide (S, σ = 1: rf_deep +7,1,
  lr +3,7 yp). Kaynaklar ayırt edilemezse (W) etki küçük kalıyor; gerçek verideki büyüklüğe (5–10 yp) yalnızca
  ayırt edilebilir kaynaklar ve büyük heterojenlikle ulaşılıyor.
- S'de σ = 0'da bile R abartıyor (+1,3–1,7 yp): kaynaklar arası girdi kayması tek başına iyimserlik üretiyor
  (H16'nın S'de geçmemesinin nedeni). Yani iyimserliğin iki kaynağı var: kaynağa özgü etki ve girdi kayması.
- P ortalamada yansız ya da hafif karamsar; ama 30 kaynaklı bir veri setinde tekrarlar arası oynaklığı büyük
  (H15 S'de geçmedi: ortalama mutlak sapma 2,0 yp). Çok yüksek heterojenlikte P gerçek değerin altında kalıyor
  (eğitimde 30 yerine 24 kaynak kullanılması).

## Makale için çerçeve (öneri)
1. **Bağımsız dış doğrulama (en güçlü ek):** DB II'den bağımsız bir veritabanına (CTCD) taşınan modelde kayıt bazlı
   doğrulama dış doğruluğu 10 yp abartıyor, yayın gruplu doğrulama 1 yp içinde tahmin ediyor. Bu, makalenin ana
   iddiasının (kayıt bazlı doğrulama yeni kaynaktaki başarıyı abartır; kaynak gruplu doğrulama gerçekçi) doğrudan testi.
   Hedefin duyum olduğu açıkça yazılmalı.
2. **İkinci veritabanında tekrar:** CTCD içinde iyimserlik 7,6 yp; bulgu DB II'ye özgü değil.
3. **Basit kurallar:** Bağımsız veride eğitimsiz adaptif kural, öğrenilmiş modelden 10 yp iyi; PMV kuralı bile 3 yp
   iyi. v3/v4'teki "kural model kadar iyi" bulgusu, gerçek dış veride "kural modelden iyi"ye dönüşüyor.
4. **Simülasyon:** Mekanizmayı gösteriyor (iyimserlik heterojenlik, kaynak ayırt edilebilirliği ve model esnekliğiyle
   büyüyor; girdi kayması da katkı veriyor). Karışık hipotez sonuçları olduğu gibi raporlanmalı; asıl (W) tasarımda
   H14 geçmedi, değişiklikle eklenen S tasarımında geçti.

Sınırlılıklar: dış doğrulama tercih değil duyum hedefiyle; CTCD tek ülke; kategorik değişkenler iki veritabanı
arasında eşlendi (sayısal-girdi duyarlılığı yön olarak aynı); H11'in alt sınırı sıfıra yakın; simülasyon tasarımı
duman testinden sonra genişletildi (değişiklik gerekçesiyle kayıtlı).
