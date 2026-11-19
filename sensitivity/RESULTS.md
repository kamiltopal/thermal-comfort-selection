# Sonuçlar — katkıcı bazında gruplama (sonradan eklenen duyarlılık)

Protokol: `PROTOCOL.md` (commit 008eaab, kod ve koşudan önce push edildi). Ön kayıtlı değil, kapıya girmez.
65.131 kayıt, 32 yayın, 26 katkıcı; 5 tekrar; süre 14 dk. Hiçbir katta katkıcı eğitim ve test arasında paylaşılmadı (kodda assert).

| Karşılaştırma (çalışma-makro doğruluk) | Fark (yp) | %95 aralık | Tekrar aralığı |
|---|---:|---|---|
| M(R) − M(C) | +4,56 | [3,02; 6,31] | [4,10; 5,02] |
| M(P) − M(C) | −0,43 | [−1,10; 0,21] | [−1,22; −0,08] |
| M(C) − T0(C) | +6,01 | [2,88; 9,62] | [5,55; 6,44] |
| M(C) − T1(C) | +5,15 | [2,10; 9,16] | [4,58; 5,47] |
| T1(C) − T0(C) | +0,87 | [−3,69; 4,83] | [0,80; 0,97] |

M(C) = 0,595 (tekrarlar 0,591–0,600), M(P) = 0,591, M(R) = 0,641.
Seçimler: lr_C0.01 15, rf 6, lr_C1 2, rf_deep 1, hgb_deep 1.

**Yorum (protokoldeki kurala göre):** |M(P) − M(C)| = 0,43 yp < 1 yp. Yayın bazındaki sonuçlar, aynı katkıcının
başka yayınlarının eğitimde kalmasına duyarlı değil. Katkıcı bazında gruplama ek bir düşüş getirmiyor; iyimserlik
ve beceri tahminleri yayın bazındakilerle aynı büyüklükte.
