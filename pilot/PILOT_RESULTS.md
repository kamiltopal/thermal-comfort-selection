# Pilot sonuçları (ön kayda göre)

Veri: 65.131 eşleşmiş kayıt, 32 yayın (5 fiziksel değişken + bilinen yayın). Dış döngü: yayın bazında 5 kat. Süre: 5,5 dk (2 CPU).

## Tercih uyumu (çalışma-makro)

| Strateji | Çalışma-makro | Havuzlanmış | Makro-F1 |
|---|---:|---:|---:|
| Her zaman "no change" (referans) | 0,535 | 0,496 | – |
| S1 QWK seçimi + işaret | 0,555 | 0,519 | 0,423 |
| S2 QWK seçimi + bölge Bayes | 0,541 | 0,496 | 0,443 |
| S3 Tercih seçimi + işaret | 0,571 | 0,536 | 0,402 |
| S4 Bağlam köprüsü | 0,588 | 0,551 | 0,409 |
| S5 Doğrudan tercih | 0,589 | 0,551 | 0,440 |
| S6 Çok görevli | 0,593 | 0,551 | 0,437 |
| Gerçek TSV + işaret (tavan, model değil) | 0,654 | 0,731 | – |

Seçilen TSV modellerinin dış testte QWK'sı: S1 0,269, S3 0,223.

## Karar kapısı

| Kapı | Fark (yp) | %95 aralık | Sonuç |
|---|---:|---|---|
| G1 seçim pişmanlığı (S3−S1) | +1,61 | [−0,03; 3,60] | **Geçmedi** |
| G2 TSV yolunun bedeli (S5−S1) | +3,33 | [1,18; 5,61] | **Geçti (sınırda)** |

Oseland hariç tutulduğunda sonuçlar değişmiyor (G1 +1,68; G2 +3,41).

## Betimsel
- İç döngüde QWK ile tercih uyumu sıralamaları arasındaki Kendall τ beş katın beşinde negatif (−0,02 … −0,20).
- S4 ≈ S5 ≈ S6 (aralarındaki farklar anlamsız); bağlam köprüsü doğrudan modelin kazancını büyük ölçüde geri alıyor.
- S2 (bölge Bayes) işaret kuralından 1,5 yp kötü, ama makro-F1'i daha yüksek.
- Yayın dışarıda bırakılınca bütün modeller "her zaman no change" referansına yakın (+2 ile +6 yp).
