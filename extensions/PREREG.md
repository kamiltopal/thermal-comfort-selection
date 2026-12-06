# Ön kayıt v3 — Güçlendirme analizleri: dış sıcaklık, adaptif konfor kuralı, yerel kalibrasyon

Yazılış: 2026-12-01. Bu belge, analiz kodu yazılmadan ve çalıştırılmadan önce commitlenip push edilmiştir.
**Bağlam:** `full/` (v2) sonuçları ve makalenin Indoor and Built Environment'tan masa reddi biliniyor. Bu deney
o sonuçları gördükten sonra tasarlandı; amacı, ret incelemesinde çıkan üç zayıflığı test etmektir:
(i) dış ortam sıcaklığının yokluğu, (ii) adaptif konfor modeline dayalı bir kuralla karşılaştırma yapılmaması,
(iii) "yeni kaynakta ne yapılmalı" sorusunun yanıtsız kalması. Yazılış öncesinde yalnızca alanların
**doluluk oranlarına** bakıldı (sonuç değişkeniyle hiçbir ilişki hesaplanmadı):
eşleşmiş 65.131 kaydın %50,6'sında `t_mot_isd` dolu (26 yayında en az bir kayıt, 18 yayında ≥%90);
`top` %33,2, `tr` %66,6 dolu.

## Ortak tasarım (aksi yazılmadıkça `full/PREREG.md` ile aynı)
Veri ASHRAE DB II v2.1.0, aynı filtreler (65.131 kayıt, 32 yayın). Temel özellikler: ta, rh, vel, met, clo +
cooling_type, climate, building_type, season. Birincil metrik çalışma-makro doğruluk (≥50 kayıtlı yayınlar);
her yayının değeri önce tekrarlar (ve E3'te çekilişler) üzerinden ortalanır; fark aralıkları yayın bazında
2000 tekrarlı eşleştirilmiş yüzdelik bootstrap. Eş-rapor: havuzlanmış doğruluk, makro-F1, dengeli doğruluk.
5 tekrar (tohum tabanı `1000*rep + 400`). Hipotez kapısı: fark ≥ eşik **ve** %95 alt sınır > 0.

## E1 — Dış ortam sıcaklığı
- **Alt küme OUT:** `t_mot_isd` dolu kayıtlar. Değerlendirme, OUT içinde ≥50 kaydı olan yayınlarda.
- **Özellik setleri:** BASE (yukarıdaki 9 özellik) ve BASE+OUT (BASE + `t_mot_isd`, standartlaştırılmış).
- **Şemalar:** R (kayıt bazında, tercihe göre tabakalı) ve P (yayın gruplu), dış 5 / iç 3 kat, iç bölme dış ile aynı türde.
- **Model:** `full/` ile aynı 8 adaylı havuzdan iç döngüde seçilen model M (seçim ölçütü çalışma-makro doğruluk).
- **H5 (dış sıcaklığın yeni kaynakta katkısı):** OUT alt kümesinde M_BASE+OUT(P) − M_BASE(P) ≥ 2 yp.
- **Betimsel:** aynı farkın R altında değeri; iyimserlik açığı R − P'nin iki özellik setinde karşılaştırması
  (dış sıcaklık iyimserliği büyütüyor mu); M_BASE+OUT(P) − T0(P).

## E2 — Adaptif konfor kuralı (T3)
- **Kural (ASHRAE 55-2023 adaptif model):** t_cmf = 0,31·t_pma + 17,8; t_pma = `t_mot_isd`, [10; 33,5] °C
  aralığına kırpılır. Operatif sıcaklık: `top` doluysa o, değilse `tr` doluysa (ta + tr)/2, değilse ta.
  %80 kabul bandı ±3,5 °C: t_op > üst sınır → cooler; t_op < alt sınır → warmer; aksi halde no change.
  Hava hızı düzeltmesi uygulanmaz. Kuralın eğitimi yoktur.
- **Karşılaştırmalar (OUT alt kümesi, kapı yok, betimsel):** T3 − T0(P), M_BASE+OUT(P) − T3, ve T2 (PMV kuralı) ile
  karşılaştırma `pmv` de dolu kayıtlarda. Aynı karşılaştırmalar yalnızca doğal havalandırmalı binalarda
  (standardın uygulama alanı) ayrıca raporlanır. %90 bandı (±2,5 °C) duyarlılık olarak raporlanır.

## E3 — Yeni kaynakta az sayıda yerel etiketle kalibrasyon
- **Kurulum:** tam veri, P şeması (dış 5 kat yayın gruplu), 5 tekrar. Model: sabit `lr_C0.01` (v2'de P altında en
  iyi sabit aday ve makalede önerilen varsayılan; v2 sonuçları bilinerek seçildi). Ayrıca betimsel olarak `hgb_d3`.
- Her test yayınından, her tekrarda 5 bağımsız çekilişle, k kayıt "yerel etiket" olarak rastgele çekilir;
  değerlendirme o yayının **geri kalan** kayıtlarında yapılır. Tüm stratejiler aynı kalan kayıtlarda değerlendirilir.
- **Stratejiler:**
  - T0: eğitim katının çoğunluk sınıfı.
  - T_loc(k): k yerel etiketin çoğunluk sınıfı (eşitlikte T0'ın sınıfı).
  - M0: uyarlanmamış model.
  - M_shift(k): öncül kaydırması (prior shift); p'(c) ∝ p(c) · π_loc(c) / π_tr(c). π_loc, k yerel etiketin
    Laplace düzeltmeli (α = 1) sınıf oranları; π_tr eğitim katının sınıf oranları. Modelin yeniden eğitimi yok.
- **Birincil k = 20;** k = 10 ve 40 betimsel. Değerlendirme kalan kayıt sayısı ≥ 15 olan yayınlarda (k = 40'ta en
  küçük yayın 17 kayıtla kalır).
- **H6 (model yerel etikete değer katıyor mu):** M_shift(20) − T_loc(20) ≥ 2 yp.
- **H7 (yerel kalibrasyon modeli iyileştiriyor mu):** M_shift(20) − M0 ≥ 2 yp.
- **Betimsel:** T_loc(20) − T0; tüm farklar k ∈ {10, 20, 40} için; yayınların hangi oranında M_shift(20) > T_loc(20).

## Karar ve raporlama
- Hipotezlerin hepsi, geçsin ya da geçmesin, makalede raporlanır.
- H5 geçerse dış sıcaklık ana modele eklenir ve iyimserlik/beceri tahminleri OUT alt kümesinde de verilir;
  geçmezse "dış sıcaklık yeni kaynakta beceriyi anlamlı artırmıyor" olumsuz bulgusu yazılır.
- H6 geçmezse makalenin pratik önerisi "yeni binada az sayıda tercih oyu toplamak, havuzlanmış modelden daha
  değerli" yönüne çekilir. H7 sonucu kalibrasyon önerisinin dilini belirler.
- E2 betimseldir; adaptif kural T0'ı geçmezse PMV bulgusuyla birlikte "konfor indeksinin sabit bir eşlemesi
  tercih kararı için tek başına yeterli değil" olarak yorumlanır, geçerse makalede ek bir basit rakip olarak kullanılır.
