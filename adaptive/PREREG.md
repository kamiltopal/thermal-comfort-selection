# Ön kayıt v4 — Adaptif konfor bilgisini modele vermek ve kapsamı genişletmek

Yazılış: 2026-12-01. Bu belge, analiz kodu yazılmadan ve çalıştırılmadan önce commitlenip push edilmiştir.
**Bağlam:** v3 sonuçları (`extensions/RESULTS.md`) biliniyor: ham `t_mot_isd` yeni kaynakta katkı vermedi (H5),
eğitimsiz ASHRAE 55 adaptif kuralı T3 yeni kaynakta öğrenilmiş modelle başa baş çıktı. Bu deney iki soruyu sorar:
(i) adaptif modelin yapısı (odanın adaptif konfor sıcaklığından sapması) modele verilirse yeni kaynakta beceri
artar ve kural geçilir mi; (ii) v3 bulguları, dış sıcaklık kapsamı genişletildiğinde korunuyor mu.
Yazılış öncesinde yalnızca doluluk oranlarına bakıldı: `t_mot_isd`, eksikse `t_out` ile doldurulduğunda eşleşmiş
kayıtların %64,9'u kapsanıyor ve 30 yayında ≥50 kayıt var (yalnız `t_mot_isd`: %50,6, 26 yayın).

## Ortak tasarım (aksi yazılmadıkça v3 ile aynı)
Veri, filtreler, aday havuzu (8 aday), iç içe seçim (dış 5 / iç 3 kat, iç bölme dış ile aynı türde, seçim ölçütü
çalışma-makro doğruluk), metrikler, yayın bazında 2000 tekrarlı eşleştirilmiş yüzdelik bootstrap, 5 tekrar.
Tohumlar: R için `1000*rep + 500`, P için `1000*rep + 510`; üç özellik seti aynı bölmeleri kullanır (eşleştirilmiş).
Hipotez kapısı: fark ≥ eşik **ve** %95 alt sınır > 0.

## Tanımlar
- **t_pma:** `t_mot_isd`; eksikse `t_out`. [10; 33,5] °C aralığına kırpılır.
- **t_op:** `top`; eksikse `tr` doluysa (ta + tr)/2; aksi halde ta (v3 ile aynı).
- **t_cmf = 0,31·t_pma + 17,8;** **dev = t_op − t_cmf** (°C).
- **T3:** dev > 3,5 → cooler; dev < −3,5 → warmer; aksi halde no change (v3 ile aynı kural).
- **Alt küme OUT2:** t_pma dolu kayıtlar. Değerlendirme OUT2'de ≥50 kaydı olan yayınlarda.

## Özellik setleri
- **BASE:** ta, rh, vel, met, clo + cooling_type, climate, building_type, season (v2/v3 ile aynı).
- **ADAPT (birincil):** BASE'te ta yerine dev. Hipotez: konforu belirleyen mutlak sıcaklık değil, adaptif
  konfor sıcaklığından sapmadır; bu ilişki kaynaklar arasında taşınabilir.
- **BASE+DEV (ikincil):** BASE + dev.
Not: dev, `top`/`tr` ölçülmüşse ışınım bilgisi taşır; BASE taşımaz. Bu fark sonuçların yorumunda belirtilecek
ve aşağıdaki keşifsel analizle sınırlanacak.

## Hipotezler (OUT2, P şeması)
- **H8 (adaptif yapı yeni kaynakta yardım eder):** M_ADAPT(P) − M_BASE(P) ≥ 2 yp.
- **H9 (adaptif bilgiyle model kuralı geçer):** M_ADAPT(P) − T3 ≥ 2 yp.

## Betimsel (kapı yok)
- v3 bulgularının OUT2'de tekrarı: M_BASE(R) − M_BASE(P), M_BASE(P) − T0(P), T3 − T0(P), M_BASE(P) − T3.
- İyimserlik R − P'nin BASE, ADAPT ve BASE+DEV için karşılaştırması (adaptif yapı iyimserliği azaltıyor mu).
- M_BASE+DEV(P) − M_BASE(P), M_BASE+DEV(P) − T3.
- Yukarıdakilerin doğal havalandırmalı binalarda ayrıca raporlanması.
- **Duyarlılık:** OUT2 tahminleri `t_mot_isd` dolu kayıtlarla (v3'ün OUT alt kümesi) sınırlanarak H8/H9 farklarının
  yeniden hesaplanması (yeniden eğitim yok).

## Keşifsel (sonuç görüldükten sonra yorumlanabilir; makalede keşifsel diye etiketlenecek)
- `top` gerçekten ölçülmüş kayıtlarla sınırlı T3 ve model karşılaştırması.
- T3 ile M_BASE(P) arasındaki yayın düzeyi farkın soğutma tipi ve iklim sınıfına göre dağılımı.

## Karar ve raporlama
- H8 ve H9 geçerse: makalenin önerisi "öğrenilmiş modeller adaptif konfor yapısıyla birlikte kurulmalı" olur.
- H8 geçer, H9 geçmezse: adaptif yapı modeli kurala yaklaştırır ama kuralı aşmaz; öneri "adaptif kural güçlü bir
  varsayılan, model ancak onu geçtiği gösterilirse kullanılmalı" olur.
- H8 geçmezse: modelin adaptif bilgiden yararlanamadığı olumsuz bulgusu raporlanır; v3'ün "kural model kadar iyi"
  mesajı korunur.
- Bütün hipotez sonuçları, geçsin ya da geçmesin, makalede raporlanır.
