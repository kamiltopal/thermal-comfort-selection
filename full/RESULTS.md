# Sonuçlar — tam deney v2 (5 tekrar, 8 aday, 3 şema)

Ön kayıt: `PREREG.md` (commit e378e71, kod ve koşudan önce push edildi). Ön kayıttan sapma yok.
Veri: 65.131 kayıt, 32 yayın, 610 bina. Süre: 73 dk (2 CPU). H1–H3 farkları `oof_predictions.csv.gz` dosyasından
bağımsız olarak yeniden hesaplandı; nokta tahminleri aynı, aralıklar ±0,1 yp içinde (bootstrap sırası farkı).

## Karar kapısı

| Hipotez | Fark (yp) | %95 aralık | Tekrar aralığı | Sonuç |
|---|---:|---|---|---|
| H1 iyimserlik: M(R) − M(P) | +4,99 | [3,43; 6,72] | [4,19; 6,24] | Geçti |
| H2 beceri: M(P) − T0(P) | +5,58 | [2,32; 9,51] | [4,34; 6,36] | Geçti |
| H3 seçim pişmanlığı: M(P) − M_Rsel(P) | +0,20 | [−0,62; 1,12] | [−1,15; 1,08] | Geçmedi |

Ön kayda göre: H1 ve H2 makalenin ana iddialarıdır (v1 bulgusu tekrarlandı). H3 olumsuz bulgu olarak raporlanır.

## Çalışma-makro doğruluk (5 tekrar ortalaması)

| | R kayıt | B bina | P yayın |
|---|---:|---:|---:|
| M (seçilen model) | 0,641 | 0,606 | 0,591 |
| T0 her zaman "no change" | 0,535 | 0,535 | 0,535 |
| T1 cooling_type × season | 0,546 | 0,542 | 0,543 |

Kademeli düşüş: R−B +3,47 yp [2,19; 4,96], B−P +1,52 yp [0,39; 2,57]. Makro-F1: M(R) 0,547 → M(B) 0,486 → M(P) 0,455.
T1, T0'dan anlamlı olarak iyi değil (+0,76 yp [−3,76; 4,69]), v1 ile tutarlı.

## H3 neden geçmedi: P altında aday manzarası düz

| Aday | R | P | R − P (yp) [%95] |
|---|---:|---:|---|
| lr_C0.01 | 0,612 | **0,595** | 1,68 [0,85; 2,62] |
| lr_C1 | 0,614 | 0,585 | 2,93 [1,66; 4,42] |
| hgb_d3 | 0,630 | 0,592 | 3,88 [2,60; 5,37] |
| hgb_deep | 0,635 | 0,584 | 5,03 [3,50; 6,78] |
| rf | 0,633 | 0,592 | 4,08 [2,48; 5,89] |
| rf_deep | **0,641** | 0,589 | 5,20 [3,50; 7,16] |
| et | 0,618 | 0,581 | 3,63 [1,96; 5,54] |
| mlp | 0,628 | 0,582 | 4,59 [3,04; 6,37] |

- R iç döngüsü 25 katın 24'ünde rf_deep seçiyor; P iç döngüsü çoğunlukla lr_C0.01 (18/25).
- Kayıt bazında doğrulama sıralamayı değiştiriyor (R'de en iyi rf_deep, P'de en iyi lr_C0.01). Ancak P altında
  adayların yayılımı yalnızca 1,4 yp. Yanlış model seçilse bile kayıp küçük: rf_deep (P) 0,589, M(P) 0,591.
- R ile P arasında aday sıralamalarının Spearman korelasyonu kararsız: tekrarlarda −0,31 ile +0,50 arası.
- **İyimserlik model esnekliğiyle büyüyor:** düzenlileştirilmiş LR'de 1,7 yp, derin ağaç topluluklarında 5,0–5,2 yp.
  Kayıt bazında doğrulamanın ödüllendirdiği ek karmaşıklık, yeni kaynakta karşılık bulmuyor.
- Not: P altında iç seçim de en iyi sabit adayın (lr_C0.01, 0,595) biraz gerisinde (M(P) 0,591).

## Duyarlılık (kapıya girmez)
- **Oseland hariç (31 yayın):** H1 +4,89 [3,26; 6,75], H2 +5,68 [2,26; 9,77], H3 +0,17 [−0,70; 1,08]. Değişmiyor.
- **PMV dolu alt küme (38.496 kayıt, 21 yayın):** M(P) yine T0'ı geçemiyor (−0,40 yp [−4,20; 2,23]). T1 bu alt
  kümede T0'ın altında (−6,04 yp). PMV işaret kuralı T2 en kötüsü (0,422; T0'ın 16,8 yp altında).

## Literatür karşılaştırması (betimsel)
R şemasında havuzlanmış doğruluk 0,619 (tekrarlar 0,618–0,620; çalışma-makro 0,641). Rastgele 80/20 bölmeyle
ASHRAE II tercih tahmini bildiren Al-Sharif vd. (2024) %61–70 raporluyor (RF %69,1, LightGBM %70,0). Özellik setleri
ve filtreler farklı olduğu için yalnızca büyüklük karşılaştırmasıdır. Bizim R sonucumuz bu aralığın alt ucunda; aynı
modeller yayın dışarıda bırakılınca ~%55 havuzlanmış doğruluğa iniyor (M(P) 0,550; T0 0,496).

## Makale için çerçeve
1. Kayıt bazında doğrulama tercih tahmininde ~5 yp iyimser; bunun ~3,5 yp'si bina, ~1,5 yp'si yayın düzeyinde.
2. Yayın dışarıda bırakılınca beceri küçük ama gerçek (+5,6 yp T0'a göre); yayınların üçte birinde ve PMV alt
   kümesinde en basit kuralı geçemiyor.
3. İyimserlik model esnekliğiyle artıyor; ama P altında adaylar birbirine çok yakın olduğu için yanlış doğrulama
   şeması seçimi değiştirse de anlamlı bir doğruluk kaybı yaratmıyor (H3 olumsuz).
