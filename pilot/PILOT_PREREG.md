# Pilot ön kaydı (sonuçlar görülmeden önce yazıldı)

Tarih: 2026-11-19. Veri: ASHRAE Global Thermal Comfort Database II v2.1.0 (resmî CBE deposu).

## Veri
- Kayıtlar: TSV tam sayı (−3…+3) **ve** tercih ∈ {cooler, no change, warmer} **ve** ta, rh, vel, met, clo dolu **ve** `publication` biliniyor.
- Özellikler: ta, rh, vel, met, clo (sayısal) + cooling_type, climate, building_type, season (one-hot, bilinmeyen kategori yok sayılır).
- tr, t_out kullanılmaz (eksiklik yüksek). Ondalıklı TSV'ler dışarıda.

## Değerlendirme düzeni
- Dış döngü: `publication` bazında GroupKFold, 5 kat. Her yayın tam olarak bir dış test katında.
- İç döngü: yalnızca dış eğitim yayınları içinde GroupKFold, 3 kat. Tüm seçimler (model, hiperparametre) iç döngüde yapılır.
- Dış test etiketleri hiçbir seçimde kullanılmaz.

## Stratejiler (hepsi aynı dış katlarda)
- **S1 — QWK seçimi + işaret kuralı (standart uygulama):** TSV aday havuzundan iç QWK'sı en yüksek model; tercih = argmax TSV'nin işareti.
- **S2 — QWK seçimi + bölge Bayes kuralı:** aynı model; tercih = argmax{P(y<0), P(y=0), P(y>0)}.
- **S3 — Tercih seçimi + işaret kuralı:** aynı TSV havuzundan iç tercih uyumu en yüksek model.
- **S4 — Bağlam köprüsü:** p(t|x) = Σ_y p(t|y, cooling_type) p(y|x); köprü yalnızca eğitim kayıtlarından; TSV modeli iç tercih uyumuyla seçilir.
- **S5 — Doğrudan tercih modeli:** tercih etiketleriyle eğitilir, iç tercih uyumuyla seçilir.
- **S6 — Çok görevli model:** ortak gövde, TSV (7) ve tercih (3) başlıkları; iç tercih uyumuyla seçilir.

## Metrikler
- Birincil: **çalışma-makro tercih uyumu** = dış testte her yayın için doğruluk, sonra yayınlar üzerinden ortalama (≥50 test kaydı olan yayınlar).
- İkincil: havuzlanmış doğruluk, makro-F1; TSV için QWK, MAE, doğruluk.
- Belirsizlik: yayınlar üzerinde 2000 tekrarlı bootstrap, %95 yüzdelik aralık.

## Karar kapısı (değiştirilmeyecek)
- **G1 (H1 — seçim pişmanlığı):** Δ = uyum(S3) − uyum(S1). Devam: Δ ≥ 3 yüzde puan **ve** %95 aralığın alt sınırı > 0.
- **G2 (TSV yolunun bedeli, önceden belirlenmiş ikincil):** Δ = uyum(S5) − uyum(S1). Aynı eşik.
- G1 geçerse: makale planlandığı gibi. G1 başarısız, G2 geçerse: makalenin ana iddiası yeniden çerçevelenmeli (karar kullanıcıya ait). İkisi de başarısızsa: fikir bu haliyle bırakılır.
- Duyarlılık (karar kapısına girmez): Oseland (1998) değerlendirmeden çıkarılmış hali; havuzlanmış doğruluk.
- Eşikler bu belge yazıldıktan sonra değiştirilmez; S4/S6 sonuçları kapıya girmez, betimsel raporlanır.

> Not: Bu belge 2026-11-19'da pilot çalıştırılmadan önce yazıldı, ancak repoya sonuçlardan sonra commitlendi.
> Git geçmişi bu nedenle ön kaydın zamanlamasını kanıtlamaz; pilot makalede keşif amaçlı (exploratory) raporlanmalıdır.
> Sonraki deneylerin ön kayıtları çalıştırmadan önce commitlenip push edilecektir.
