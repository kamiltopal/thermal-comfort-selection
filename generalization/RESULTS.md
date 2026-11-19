# Sonuçlar — kaynak dışarıda bırakılınca termal tercih tahmini

Ön kayıt: `PREREG.md` (commit e708c23, kod ve koşudan önce push edildi). Ön kayıttan sapma yok.
Veri: 65.131 kayıt, 32 yayın, 610 bina. Süre: 4,7 dk (2 CPU). Birincil farklar tahmin dosyasından bağımsız olarak yeniden hesaplandı ve aynı çıktı.

## Karar kapısı

| Hipotez | Fark | %95 aralık (yayın bootstrap) | Sonuç |
|---|---:|---|---|
| HA iyimserlik açığı: M(R) − M(P), çalışma-makro doğruluk | +4,74 yp | [2,90; 6,81] | Geçti |
| HB basit kurala üstünlük: M(P) − T1(P) | +4,29 yp | [1,29; 8,15] | Geçti |
| HC aynısı, makro-F1 | +0,078 | [0,012; 0,154] | Geçti |

Ön kayda göre: HA geçtiği için çalışma tam makaleye genişletilir. HB/HC geçtiği için çerçeve "küçük ama gerçek beceri"dir.

## Çalışma-makro doğruluk (ana veri)

| | R kayıt | B bina | P yayın |
|---|---:|---:|---:|
| M (seçilen model) | 0,635 | 0,610 | 0,588 |
| T0 her zaman "no change" | 0,535 | 0,535 | 0,535 |
| T1 cooling_type × season çoğunluğu | 0,546 | 0,546 | 0,545 |
| Gerçek TSV + işaret (tavan, model değil) | 0,654 | | |

Makro-F1: M(R) 0,540 → M(B) 0,492 → M(P) 0,436; T1(P) 0,358; T0 0,221.
Kademeli düşüş: R−B +2,56 yp [1,44; 3,81], B−P +2,19 yp [1,01; 3,56].

## Duyarlılık (kapıya girmez)
- **Oseland hariç:** bütün sonuçlar aynı kalıyor (HA +4,68; HB +4,41 yp).
- **Çıkarımla oluşturulmamış bina kimlikleri (33.882 kayıt, 16 yayın):** HA +3,25 yp [1,07; 6,38] ile sürüyor, ama **B−P farkı kayboluyor** (−0,08 yp). Bina ile yayın bazında bölme arasındaki fark, çıkarımla oluşturulmuş bina kimliklerine bağlı.
- **PMV dolu alt küme (38.496 kayıt, 21 yayın):** M(P), her zaman "no change" kuralını **geçemiyor** (−0,66 yp [−4,87; 2,42]). PMV işareti kuralı (T2) en kötüsü (0,422; M(P)'nin 16 yp altında).

## Yorum için uyarılar
- Etkiler küçük-orta: yayın dışarıda bırakılınca model, en basit kuralın yalnızca ~5 yp üstünde.
- T1 (bağlama göre çoğunluk) T0'dan anlamlı olarak iyi değil; asıl basit rakip T0.
- Tek tohum, küçük aday havuzu; seçimler şemaya göre değişiyor (R: hgb_deep; P: çoğunlukla lr_C0.01).
