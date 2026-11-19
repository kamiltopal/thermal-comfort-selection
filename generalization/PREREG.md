# Ön kayıt — Kaynak dışarıda bırakıldığında termal tercih modelleri basit kuralları geçiyor mu?

Yazılış: 2026-11-19. Bu belge, deney kodu yazılmadan ve çalıştırılmadan önce commitlenip push edilmiştir.
Önceki keşif amaçlı pilot: `pilot/` (aynı veri, yayın bazında gruplu; sonuçları bu tasarımı etkiledi).

## Konumlandırma
Zhang & Sun (Buildings 2026, 16(20), 4007) ASHRAE DB II v2.1'de **TSV**'yi sürekli hedef olarak, kayıt bazında
ve bina bazında doğrulamayla karşılaştırdı (MAE artışı %7–12). Tercih hedefi, yayın/kaynak bazında dışarıda
bırakma ve basit karar kurallarıyla karşılaştırma yoktu; kendi sınırlılıklarında farklı katlardaki binaların aynı
anket kampanyasını paylaşabileceğini belirtiyorlar. Bu çalışma bu üç noktayı ele alır.

## Veri
- ASHRAE DB II v2.1.0 (resmî CBE deposu). Pilotla aynı filtre: tam sayı TSV, tercih ∈ {cooler, no change, warmer},
  ta, rh, vel, met, clo dolu, `publication` bilinen kayıtlar.
- Özellikler: ta, rh, vel, met, clo + cooling_type, climate, building_type, season (one-hot).

## Bölme şemaları (dış döngü, 5 kat, aynı kayıtlar)
- **R:** kayıt bazında, tercihe göre tabakalı (StratifiedKFold).
- **B:** `building_id` bazında gruplu (GroupKFold).
- **P:** `publication` bazında gruplu (GroupKFold).
İç döngü (hiperparametre ve model seçimi): dış eğitim kümesinde aynı türde 3 katlı bölme. Seçim ölçütü:
iç çalışma-makro doğruluk. Dış test etiketleri hiçbir seçimde kullanılmaz.

## Modeller ve kurallar (her şema için)
- **M (en iyi model):** aday havuzundan iç döngüyle seçilen tek model. Havuz: lojistik regresyon (C=0,01; C=1),
  histogram gradient boosting (max_depth=3; max_leaf_nodes=31), 150 iterasyon, sabit tohum.
- **T0:** eğitim katındaki çoğunluk sınıfı.
- **T1:** eğitim katında cooling_type × season hücresinin çoğunluk sınıfı; görülmemiş hücrede T0.
- **T2 (PMV kuralı, yalnızca `pmv` dolu kayıtlar):** pmv > 0,5 → cooler; pmv < −0,5 → warmer; aksi → no change.
- **Tavan (model değil):** gerçek TSV'nin işareti.

## Metrikler
- Birincil: **çalışma-makro doğruluk** (her yayın ≥50 kayıt; yayın doğruluklarının ortalaması).
- Eş-birincil: **havuzlanmış makro-F1** (çoğunluk sınıfını ödüllendirmeyen ölçü).
- İkincil: havuzlanmış doğruluk, dengeli doğruluk; bina-makro doğruluk.
- Belirsizlik: yayınlar üzerinde 2000 tekrarlı eşleştirilmiş bootstrap, %95 yüzdelik aralık
  (tüm şemalarda aynı kayıtlar tahmin edildiği için yayın düzeyinde eşleştirme mümkündür).

## Hipotezler ve karar kapısı (değiştirilmeyecek)
- **HA — iyimserlik açığı:** doğruluk_M(R) − doğruluk_M(P) ≥ 3 yp ve %95 alt sınır > 0 (çalışma-makro).
  İkincil: R − B ve B − P aynı şekilde raporlanır.
- **HB — basit kurallara üstünlük (P şemasında):** doğruluk_M(P) − doğruluk_T1(P). Eşik: ≥ 3 yp ve alt sınır > 0.
- **HC — HB'nin makro-F1 sürümü:** makro-F1_M(P) − makro-F1_T1(P), yayın bootstrap'ı ile aralık; eşik ≥ 0,03.
- **Karar:** HA geçerse çalışma tam makaleye genişletilir. HB/HC sonucu çerçeveyi belirler: geçerse
  "küçük ama gerçek beceri", geçmezse "kaynak dışında basit kuralları geçemiyor". HA geçmezse "doğrulama
  şişirmesi" iddiası bırakılır ve sonuç kullanıcıyla yeniden değerlendirilir.

## Duyarlılık (karar kapısına girmez)
- Oseland (1998) değerlendirmeden çıkarılmış.
- B şeması yalnızca `building_id_inf = no` kayıtlarıyla.
- T2 karşılaştırmaları yalnızca pmv dolu alt kümede (M ve T1 de aynı alt kümede yeniden değerlendirilir).

## Değişiklik kuralı
Bu belgeden sapmalar ayrı commit'te gerekçesiyle yazılır ve makalede raporlanır.
