# Ön kayıt v2 — Tam deney: doğrulama şeması, beceri ve model seçimi

Yazılış: 2026-11-19. Bu belge, tam deneyin kodu yazılmadan ve çalıştırılmadan önce commitlenip push edilmiştir.
Önceki ön kayıtlı deney: `generalization/` (HA, HB, HC geçti). Bu deney onu tekrarlı ve geniş havuzla yineler
ve model seçimi hipotezini (H3) ekler. v1 sonuçları bu tasarımı etkiledi; değişiklikler aşağıda açıkça yazılı.

## Veri ve özellikler
`generalization/PREREG.md` ile aynı: ASHRAE DB II v2.1.0, 65.131 kayıt, 32 yayın; ta, rh, vel, met, clo +
cooling_type, climate, building_type, season.

## Bölme şemaları
R (kayıt bazında, tercihe göre tabakalı), B (`building_id` gruplu), P (`publication` gruplu). Dış 5 kat, iç 3 kat.
**5 tekrar** (tohum 0–4); her tekrarda dış ve iç bölmeler yeniden karıştırılır.

## Aday havuzu (8 model, sabit hiperparametre)
lr_C0.01, lr_C1 (lojistik regresyon); hgb_d3 (max_depth=3), hgb_deep (max_leaf_nodes=31) (150 iterasyon);
rf (200 ağaç, min_samples_leaf=20); rf_deep (200 ağaç, min_samples_leaf=5); et (ExtraTrees, 200 ağaç,
min_samples_leaf=20); mlp (64 gizli birim, alpha=1e-3, early stopping). Tüm tohumlar sabit.

## Stratejiler
- **M(S):** S şemasının dış katında, aynı türde iç bölmeyle seçilen model (S ∈ {R, B, P}).
- **M_Rsel(P):** P dış katında, **R türü** (kayıt bazında) iç bölmeyle seçilen model. Uygulamadaki yaygın
  durumu temsil eder: kayıt bazında doğrulamayla model seçip yeni bir kaynağa uygulamak.
- **Aday düzeyi:** her adayın her şemadaki dış performansı (seçim yok).
- **T0:** her zaman eğitim çoğunluğu. **T1:** cooling_type × season çoğunluğu. **T2:** PMV işareti (pmv dolu alt küme).
- Seçim ölçütü (iç döngü): çalışma-makro doğruluk.

## Metrikler ve belirsizlik
Birincil: çalışma-makro doğruluk (≥50 kayıtlı yayınlar). Eş-rapor: havuzlanmış makro-F1, dengeli doğruluk.
Her yayının doğruluğu önce 5 tekrar üzerinden ortalanır; aralıklar bu ortalamalar üzerinde yayın bazında
2000 tekrarlı eşleştirilmiş bootstrap ile hesaplanır. Tekrarlar arası yayılım (min–maks) ayrıca raporlanır.

## Hipotezler ve eşikler (değiştirilmeyecek)
- **H1 (iyimserlik açığı, v1 HA'nın tekrarı):** M(R) − M(P) ≥ 3 yp ve %95 alt sınır > 0.
- **H2 (beceri, P şemasında):** M(P) − T0(P) ≥ 3 yp ve alt sınır > 0.
  *v1'den değişiklik:* basit rakip T1 yerine T0, çünkü v1'de T1 T0'dan anlamlı olarak iyi değildi (+0,97 yp, aralık 0'ı içeriyor). T1 yine raporlanır.
- **H3 (doğrulama kaynaklı seçim pişmanlığı):** M(P) − M_Rsel(P) ≥ 2 yp ve alt sınır > 0.
- **H4 (betimsel, kapı yok):** her aday için R − P farkı; aday sıralamalarının R ve P arasındaki Spearman korelasyonu.

## Karar
- H1 ve H2 geçerse makalenin ana iddiaları bunlardır. H3 geçerse "kayıt bazında doğrulama yanlış modeli de seçtiriyor" katkısı eklenir; geçmezse olumsuz bulgu olarak raporlanır.
- H1 veya H2 geçmezse v1 bulgusu tekrarlanamamış sayılır ve makale planı kullanıcıyla yeniden değerlendirilir.

## Duyarlılık (kapıya girmez)
Oseland hariç değerlendirme; PMV dolu alt kümede H2 ve T2 karşılaştırması.

## Literatür karşılaştırması (betimsel)
Kayıt bazında bölmede havuzlanmış doğruluk, rastgele bölmeyle raporlanmış ASHRAE II tercih çalışmalarıyla
yan yana verilir (ör. Al-Sharif vd. 2024: %61–70). Özellik setleri farklı olduğu için yalnızca büyüklük karşılaştırmasıdır.
