# Sonradan eklenen duyarlılık analizi — katkıcı (contributor) bazında gruplama

Yazılış: 2026-11-19, kod yazılmadan ve çalıştırılmadan önce commitlendi.
**Statü:** ön kayıtlı değil; `full/` sonuçları görüldükten sonra, taslağın iç değerlendirmesinde çıkan bir
itiraza yanıt olarak eklendi. Makalede "post hoc sensitivity analysis" olarak raporlanır ve karar kapısına girmez.

## Gerekçe
Binalar yayınların içinde iç içe (hiçbir bina birden fazla yayında yok), ancak 26 veri katkıcısından 3'ü
birden fazla yayında yer alıyor (Brager 4, de Dear 3, Nicol 2 yayın). Yayın bazında dışarıda bırakmada aynı
katkıcının başka bir yayını eğitimde kalabiliyor. Katkıcı bazında gruplama daha sıkı bir testtir.

## Tasarım
- Veri, özellikler, aday havuzu (8 model), iç/dış kat sayıları ve seçim ölçütü `full/PREREG.md` ile aynı.
- Yeni şema **C:** `contributor` (metadata) bazında GroupKFold, dış 5 kat, iç 3 kat aynı türde. 5 tekrar
  (tohum tabanı `1000*rep + 300`).
- Kaydedilen tahminler: M(C), T0(C), T1(C).
- Karşılaştırmalar (çalışma-makro doğruluk, ≥50 kayıtlı yayınlar, 5 tekrar ortalaması, yayın bootstrap'ı
  2000 tekrar): M(R) − M(C), M(P) − M(C), M(C) − T0(C), M(C) − T1(C). M(R) ve M(P), `full/results/oof_predictions.csv.gz`
  dosyasından alınır.

## Beklenti (yorum için, kapı değil)
Katkıcı bazında gruplama yayın bazından daha sıkı olduğu için M(C) ≤ M(P) beklenir. Fark küçükse (|M(P) − M(C)| < 1 yp)
yayın bazında sonuçların bu açıdan sağlam olduğu yazılır; büyükse ana metindeki iyimserlik ve beceri tahminleri
katkıcı düzeyiyle birlikte raporlanır.
