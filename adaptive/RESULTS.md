# Sonuçlar — adaptif sapma özelliği v4 (5 tekrar)

Ön kayıt: `PREREG.md` (commit 2408c3c, 14:11; kod ve koşudan önce push edildi). Kod: commit 61a076b (duman testi
sonrası, tam koşudan önce). Ön kayıttan sapma yok. Süre: 75 dk (2 CPU). H8/H9 ve diğer farklar
`oof_predictions.csv.gz` dosyasından ayrı kodla (`verify.py`) yeniden hesaplandı; nokta tahminleri ve aralıklar aynı.

OUT2: t_pma (`t_mot_isd`, eksikse `t_out`) dolu 42.261 kayıt, 30 yayın (v3'ün OUT'u 32.962 kayıt / 26 yayındı).

## Karar kapısı (OUT2, P şeması)

| Hipotez | Fark (yp) | %95 aralık | Daha iyi yayın | Sonuç |
|---|---:|---|---:|---|
| H8 adaptif yapı: M_ADAPT(P) − M_BASE(P) | +0,13 | [−1,19; 1,34] | %50 | Geçmedi |
| H9 model > kural: M_ADAPT(P) − T3 | +1,30 | [−0,52; 3,40] | %60 | Geçmedi |

Ön kayıttaki karar kuralına göre (H8 geçmedi): **model adaptif yapıdan yararlanamıyor; v3'ün "eğitimsiz adaptif
kural yeni kaynakta öğrenilmiş model kadar iyi" mesajı korunuyor.**

## Doğruluklar (çalışma-makro)

| | R | P | R − P (yp) [%95] |
|---|---:|---:|---|
| M_BASE | 0,642 | 0,585 | 5,65 [3,49; 8,16] |
| M_ADAPT | 0,639 | 0,587 | 5,22 [3,07; 8,04] |
| M_BASE+DEV | 0,645 | 0,593 | 5,15 [3,06; 7,84] |
| T0 | 0,540 | 0,540 | |
| T3 (eğitimsiz) | 0,573 | 0,573 | |

## Betimsel

- **v3 bulguları geniş kapsamda tekrarlandı.** İyimserlik (R − P) 5,7 yp; model T0'ı 4,5 yp [2,0; 7,3] geçiyor;
  T3 T0'ı 3,3 yp [0,4; 6,2] geçiyor; model − T3 = +1,17 yp [−0,86; 3,36] (aralık 0'ı kesiyor, yayınların yarısında).
- **İyimserlik adaptif yapıyla biraz azalıyor ama kaybolmuyor:** BASE 5,65 → ADAPT 5,22 → BASE+DEV 5,15 yp.
- **BASE+DEV (ikincil):** BASE'e küçük ama tutarlı katkı (+0,78 yp [0,10; 1,41], yayınların %63'ü) ve T3'ün
  önüne geçen tek set (+1,95 yp [0,12; 3,96]). Her ikisi de 2 yp eşiğinin altında; dev, `top`/`tr` ölçülmüşse
  ışınım bilgisi de taşıdığı için bu katkı yalnızca adaptif yapıya atfedilemez (ön kayıttaki uyarı).
- **Doğal havalandırmalı binalar (16 yayın):** model ve kural başa baş: M_BASE(P) − T3 = −0,56 yp [−3,73; 2,84],
  M_ADAPT(P) − T3 = +0,30 yp [−2,21; 2,94]. T3 T0'ı 12,5 yp geçiyor (yayınların %94'ü). İyimserlik en yüksek burada
  (7,6–8,4 yp).
- **Duyarlılık (yalnız `t_mot_isd` dolu kayıtlar, 26 yayın):** H8 +0,44 yp [−1,19; 1,98], H9 +0,88 yp
  [−1,05; 3,08]. Sonuç değişmiyor.
- **Seçim:** R iç döngüsü her sette rf_deep (BASE 21/25, ADAPT ve BASE+DEV 24/25). P'de BASE için lr_C0.01 (13/25),
  dev eklenince rf (ADAPT 18/25, BASE+DEV 21/25): dev, kaynaklar arası doğrusal olmayan bir yapıyı taşınabilir kılıyor.

## Keşifsel (sonuç görüldükten sonra; makalede keşifsel diye etiketlenmeli)

`top` gerçekten ölçülmüş kayıtlar (18.973 kayıt, 18 yayın) ve ölçülmemiş kayıtlar (23.288 kayıt, 12 yayın):

| | top ölçülmüş | top yok (ta veya (ta+tr)/2) |
|---|---|---|
| M_BASE(P) − T3 | +0,59 [−1,93; 3,32] | +2,03 [−1,39; 5,96] |
| M_ADAPT(P) − T3 | +0,76 [−1,47; 3,34] | +2,13 [−1,07; 5,71] |
| M_ADAPT(P) − M_BASE(P) | +0,16 [−1,54; 1,60] | +0,09 [−2,13; 2,18] |

Ölçülmüş operatif sıcaklıkla kural modele daha da yaklaşıyor; kural, doğru girdiyle beslendiğinde daha güçlü.

T3 − M_BASE(P) farkının yayın düzeyinde dağılımı (`exploratory_by_publication.csv`; her yayın baskın tipine göre):

| Grup | Yayın | Ortalama (yp) | Kuralın daha iyi olduğu yayın |
|---|---:|---:|---:|
| Klimalı | 14 | −3,86 | %29 |
| Karma mod | 8 | +1,93 | %62 |
| Doğal havalandırmalı | 8 | +0,43 | %50 |
| İklim: tropik/nemli | 13 | −3,15 | %31 |
| İklim: kurak | 5 | +0,33 | %40 |
| İklim: ılıman/Akdeniz | 11 | +0,23 | %55 |

Kural, standardın tasarlandığı bağlamda (doğal havalandırmalı/karma mod, ılıman iklim) modelle başa baş ya da önde;
model avantajı klimalı ve tropik/nemli binalarda toplanıyor. Bu, ASHRAE 55'in adaptif modeli klimalı binalara
uygulamamasıyla tutarlı.

## Makale için çerçeve (öneri)
1. **Olumsuz ön kayıtlı sonuç, olduğu gibi:** Adaptif konfor yapısını özellik olarak vermek (ta yerine sapma) yeni
   kaynakta beceri katmıyor (H8) ve modeli kuralın anlamlı biçimde önüne geçirmiyor (H9). Bu, v3'teki dış sıcaklık
   bulgusuyla (H5) birlikte tutarlı bir tablo çiziyor: bağlamsal/adaptif bilgi kaynaklar arası taşınabilir beceriye
   dönüşmüyor.
2. **Ana mesaj güçleniyor:** 30 yayında, üç farklı özellik setinde iyimserlik 5–6 yp ve hep anlamlı; kayıt bazında
   doğrulama hangi girdiyle kurulursa kurulsun yeni kaynak performansını abartıyor.
3. **Pratik öneri:** "Öğrenilmiş modeli yalnızca T0'a değil, eğitimsiz ASHRAE 55 adaptif kuralına karşı da
   kaynak-dışı doğrulamayla sınayın." Doğal havalandırmalı binalarda kural güçlü bir varsayılan; modelin farkı
   klimalı binalarda.

Sınırlılıklar: OUT2'nin %22'sinde t_pma `t_out`'tan geliyor (anlık/günlük dış sıcaklık, aylık ortalama değil);
`top` ölçülmemiş kayıtlarda operatif sıcaklık ta ile yaklaşıklanıyor; yayın düzeyi kırılımlar küçük gruplara
dayanıyor ve aralık verilmedi.
