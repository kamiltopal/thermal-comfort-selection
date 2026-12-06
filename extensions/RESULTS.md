# Sonuçlar — güçlendirme analizleri v3 (5 tekrar)

Ön kayıt: `PREREG.md` (commit 15c3905, kod ve koşudan önce push edildi). Kod: commit 4f2a93f (duman testi sonrası,
tam koşudan önce). Ön kayıttan sapma yok. Süre: 33 dk (2 CPU). H5–H7 ve E2 farkları `e1_oof_predictions.csv.gz` ve
`e3_draws.csv.gz` dosyalarından ayrı kodla yeniden hesaplandı; nokta tahminleri aynı, aralıklar ±0,1 yp içinde.

## Karar kapısı

| Hipotez | Fark (yp) | %95 aralık | Sonuç |
|---|---:|---|---|
| H5 dış sıcaklık, P: M_BASE+OUT − M_BASE (OUT alt kümesi) | −0,09 | [−0,54; 0,32] | Geçmedi |
| H6 model > yerel çoğunluk, k = 20: M_shift − T_loc | +5,48 | [3,24; 8,13] | Geçti |
| H7 yerel kalibrasyon kazancı, k = 20: M_shift − M0 | −0,81 | [−1,81; 0,16] | Geçmedi |

## E1 — Dış ortam sıcaklığı (OUT: 32.962 kayıt, 26 yayın)

| | R | P | R − P (yp) [%95] |
|---|---:|---:|---|
| M_BASE | 0,638 | 0,575 | 6,31 [3,70; 9,23] |
| M_BASE+OUT | 0,647 | 0,574 | 7,27 [4,52; 10,43] |
| T0 | 0,531 | 0,531 | |

- `t_mot_isd` kayıt bazında doğrulamada doğruluğu artırıyor (+0,86 yp [0,35; 1,50]) ama yeni kaynakta hiç artırmıyor
  (H5: −0,09 yp). Yani dış sıcaklığın katkısı yalnızca bilinen kaynaklar içinde; **iyimserliği büyütüyor**
  (6,3 → 7,3 yp). Muhtemel yorum: aylık dış sıcaklık, yayının iklim/mevsim kimliğini taşıyan bir vekil.
- Doğal havalandırmalı binalarda (15 yayın) de aynı: R altında +0,96 yp, P altında fark yok; iyimserlik 10,5–11,5 yp.
- Seçim yine şemaya bağlı: R iç döngüsü 50 katın 40'ında rf_deep; P iç döngüsü dağınık (lr_C0.01 16, hgb_d3 12).

## E2 — Adaptif konfor kuralı T3 (eğitimsiz)

| Alt küme | T3 | M_BASE+OUT(P) | T0 | T3 − T0 [%95] | M − T3 [%95] |
|---|---:|---:|---:|---|---|
| OUT (26 yayın) | 0,572 | 0,574 | 0,531 | +4,02 [1,42; 6,74] | +0,27 [−2,08; 2,67] |
| OUT, doğal havalandırmalı (15) | 0,572 | 0,544 | 0,436 | +13,66 [8,62; 19,99] | −2,80 [−6,03; 0,51] |
| OUT ∩ PMV dolu (16) | 0,590 | 0,573 | 0,605 | −1,50 [−4,14; 0,35] | −1,75 [−7,33; 3,31] |

- **Eğitimsiz ASHRAE 55 adaptif kuralı, yeni kaynakta öğrenilmiş modelle aynı doğrulukta** (fark +0,27 yp).
  Doğal havalandırmalı binalarda (standardın uygulama alanı) kural modelin 2,8 yp önünde (aralık 0'ı kesiyor);
  15 yayının 15'inde T0'ı geçiyor. %90 bandı (±2,5 °C) burada daha da iyi (0,588; T0'a göre +15,2 yp).
- PMV dolu alt kümede T3 T0'ın biraz altında; ama PMV işaret kuralı T2'nin 17,7 yp [11,4; 24,2] önünde
  (T2 0,413). Aynı kayıtlarda adaptif eşleme PMV eşlemesinden çok daha iyi.

## E3 — Yeni kaynaktan az sayıda yerel etiket (P şeması, 32 yayın, 5 tekrar × 5 çekiliş)

| k | T0 | T_loc | M0 (lr) | M_shift (lr) | M_shift − T_loc [%95] | M_shift − M0 [%95] |
|---:|---:|---:|---:|---:|---|---|
| 10 | 0,535 | 0,517 | 0,597 | 0,577 | +6,05 [3,61; 9,03] | −1,98 [−3,15; −0,85] |
| 20 | 0,535 | 0,535 | 0,598 | 0,589 | +5,48 [3,24; 8,13] | −0,81 [−1,81; 0,16] |
| 40 | 0,534 | 0,544 | 0,596 | 0,595 | +5,15 [2,70; 8,11] | −0,08 [−0,91; 0,83] |

- Havuzlanmış model, yeni binadan toplanan 10–40 oyun çoğunluğuna dayanan kuraldan açıkça iyi (H6; yayınların %78'inde).
  Yerel çoğunluk kuralı k = 20'de bile T0'ı geçmiyor (−0,07 yp).
- Öncül kaydırması modele yardım etmiyor: k = 10'da zarar veriyor, k = 40'ta nötr (H7). Az sayıda oyla sınıf
  oranlarını tahmin etmenin gürültüsü, kaynaklar arası oran farkından kazanılanı siliyor. `hgb_d3` ile aynı örüntü.

## Makale için çerçeve (öneri)
1. **Dış sıcaklık:** "Girdiler zayıf" itirazına yanıt. En bilinen bağlamsal değişken yeni kaynakta beceri katmıyor,
   yalnızca iyimserliği büyütüyor; bu, ana bulguyu güçlendiriyor (iyimserlik kaynağa özgü bilgiden besleniyor).
2. **Adaptif kural:** Bina okuru için en önemli yeni bulgu. Yeni kaynakta, özellikle doğal havalandırmalı binalarda,
   eğitimsiz adaptif kural öğrenilmiş modelle başa baş ya da daha iyi; PMV eşlemesi ise en kötü. Basit rakipler
   listesine T3 eklenmeli ve öneriler "makine öğrenmesi modelini adaptif kurala karşı da sınayın" diye genişlemeli.
3. **Yerel etiket:** Az sayıda yerel tercih oyu ne tek başına (çoğunluk kuralı) ne de basit kalibrasyonla değer
   katıyor; havuzlanmış model bu bilgiden daha değerli. Daha zengin uyarlama (ör. yerel ince ayar) gelecek çalışma.

Sınırlılık: E1 ve E2 yalnızca `t_mot_isd` dolu yarı veride (26 yayın); E3 modeli `lr_C0.01` v2 sonuçları bilinerek seçildi.
