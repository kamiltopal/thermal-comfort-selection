# Ön kayıt v5 — Bağımsız veritabanında dış doğrulama (CTCD) ve simülasyon

Yazılış: 2026-12-06. Bu belge, analiz kodu yazılmadan ve çalıştırılmadan önce commitlenip push edilmiştir.

**Bağlam:** v2–v4 sonuçları biliniyor (`full/`, `extensions/`, `adaptive/`). Hepsi tek veritabanı (ASHRAE DB II) içinde.
Bağımsız veri olarak Chinese Thermal Comfort Dataset (CTCD; Yang ve ark., Scientific Data 2023,
doi:10.17605/OSF.IO/D465N) indirildi. Yayımlanan CSV/SQL dosyalarında ısıl tercih sütunu (D4) **yok**; yalnızca
duyum (TSV), konfor ve kabul edilebilirlik oyları var. Bu nedenle dış doğrulama **duyum hedefiyle** yapılır ve
makalede ana hedefin (tercih) değil, yöntem iddiasının (kayıt bazlı doğrulama yeni kaynaktaki başarıyı abartır)
bağımsız testi olarak sunulur.

Yazılış öncesinde bakılanlar: CTCD sütun adları, doluluk oranları, kategori sözlükleri, TSV ölçeğinin değer kümesi
(−3…3, 0,1 adım), katkıcı × şehir grup sayıları; DB II'de TSV + beş sayısal girdi dolu kayıt sayısı (81.239 kayıt,
44 yayın; 4 yayın / 4.174 kayıt Çin) ve kategori sözlükleri. Hiçbir sonuç değişkeni dağılımına veya girdi–sonuç
ilişkisine bakılmadı. Tercih makalesindeki 65.131 kayıtlık eşleşmiş örneklemde Çin kaydı olmadığı doğrulandı.

## Ortak tanımlar
- **Hedef (3 sınıflı duyum):** TSV < −0,5 → serin (0); −0,5 ≤ TSV ≤ 0,5 → nötr (1); TSV > 0,5 → sıcak (2).
  Tamsayı ölçekte {≤ −1, 0, ≥ 1} ile aynıdır; sürekli ölçekli kayıtlar aynı eşiklerle sınıflanır.
- **Aday havuzu, iç içe seçim, metrikler:** v2–v4 ile aynı (8 aday; dış 5 / iç 3 kat; iç bölme dış ile aynı türde;
  seçim ölçütü kaynak-makro doğruluk; kaynak-makro yalnızca ≥ 50 kaydı olan kaynaklar üzerinden).
- **Belirsizlik:** kaynak düzeyinde 2000 tekrarlı yüzdelik bootstrap. Hipotez kapısı: fark ≥ eşik **ve** %95 alt
  sınır > 0.

## A — DB II'den CTCD'ye dış doğrulama
**Eğitim verisi:** DB II'de TSV ∈ [−3, 3] ve ta, rh, vel, met, clo dolu kayıtlar; **Çin'deki tüm binalar çıkarılır**
(CTCD katkıcılarından ikisi DB II'ye de veri vermiştir). Kaynak = yayın.
**Test verisi:** CTCD'nin üç sınıfı (I–III) birlikte, aynı girdiler dolu kayıtlar. Kaynak = katkıcı × şehir
(katkıcı adındaki boşluklar temizlenir).
**Özellik seti A:** ta, rh, vel, met, clo + cooling_type, building_type, season. İklim, iki veritabanında farklı
sınıflamalarla verildiği için (Köppen / Çin iklim bölgeleri) bu sette yoktur.
**CTCD eşlemeleri (sabit):**
- ta, rh, vel: ölçülen yüksekliklerin (0,1 / 0,6 / 1,1 m) ortalaması.
- cooling_type: `Naturally Ventilated` → naturally ventilated. Mekanik soğutma ya da hava tabanlı HVAC içeren modlar
  (Convection cooling, Convection heating, Radiant floor cooling, Floor radiation + fan coil, Split air conditioner,
  Cold radiation ceiling cooling, Air conditioning heating, Air conditioner + fan) → air conditioned. Yalnızca ısıtma
  yapan, soğutmasız modlar (Radiator heating, Radiant floor heating, Furnace heating, Ceiling capillary heating,
  self-heating, Small electric heater heating) → naturally ventilated (DB II soğutma stratejisine göre sınıflar).
  `Others` → missing.
- building_type: Office → office; Educational/Educationnal → classroom; Residential ve Dormitory → multifamily housing;
  Rural residence → others.
- season: Winter → winter; Summer → summer; Transition → ay 1–6 ise spring, 7–12 ise autumn.

**Prosedür (3 tekrar; tohumlar R `1000*rep + 600`, P `1000*rep + 610`):**
1. DB II içinde iç içe R ve P doğrulaması → tahminler est_R, est_P (yayın-makro doğruluk).
2. DB II'nin tamamında iç 3 katlı seçim (R boru hattı: kayıt bazlı iç bölme; P boru hattı: yayın gruplu iç bölme),
   seçilen adayın tüm DB II ile eğitilmesi, CTCD'de tahmin → ext_R, ext_P (CTCD kaynak-makro doğruluk).
3. T0: DB II eğitim verisindeki çoğunluk sınıfı.

**Hipotezler:**
- **H10 (kayıt bazlı tahmin dış başarıyı abartır):** est_R − ext_R ≥ 2 yp.
- **H11 (yayın bazlı tahmin dış başarıya daha yakındır):** |est_R − ext_R| − |est_P − ext_P| ≥ 2 yp.
- **H12 (model yeni veritabanında basit kuralı geçer):** ext_P − T0 ≥ 2 yp (CTCD kaynakları üzerinde eşleştirilmiş).

H10/H11 aralıkları: DB II yayınları ve CTCD kaynakları **bağımsız** olarak yeniden örneklenir; her bootstrap
tekrarında aynı yeniden örneklem R ve P tahminlerine birlikte uygulanır.

**Betimsel (kapı yok):**
- CTCD'de PMV kuralı (PMV < −0,5 serin, > 0,5 sıcak; CTCD'nin hesaplanmış PMV'si) ve adaptif kural (dev = t_op −
  (0,31·t_pma + 17,8), t_pma = aylık ortalama dış sıcaklık [10; 33,5] kırpılmış, t_op = CTCD operatif sıcaklığı;
  dev > 3,5 sıcak, < −3,5 serin) ile modelin karşılaştırılması (adaptif kural yalnızca t_pma dolu kayıtlarda).
- ext_P'nin DB II'deki yayın düzeyi P doğruluk dağılımı içindeki yeri (yüzdelik).
- Bina tipi ve CTCD iklim bölgesine göre dış doğruluk.
- **Duyarlılık:** yalnızca beş sayısal girdiyle (kategorik eşleme yok) A'nın 1 tekrarla yinelenmesi.

## B — CTCD içinde tekrar
CTCD tek başına; kaynak = katkıcı × şehir. Özellikler: ta, rh, vel, met, clo + cooling_type, building_type, season
(A eşlemeleriyle) + climate (CTCD iklim bölgesi; `Sever cold zone` → `Severe cold zone`). Hedef A ile aynı.
İç içe R ve G (kaynak gruplu) doğrulama, 3 tekrar; tohumlar R `1000*rep + 700`, G `1000*rep + 710`.
- **H13 (iyimserlik ikinci veritabanında da var):** M(R) − M(G) ≥ 2 yp (CTCD kaynakları üzerinde eşleştirilmiş).
- Betimsel: G altında M − T0; seçilen adayların dağılımı.

## C — Simülasyon (gerçek yeni-kaynak doğruluğu bilinen veri)
**Üretici süreç** (her tekrar için yeni çekilir):
- Eğitim dünyası 30 kaynak, test dünyası 30 **yeni** kaynak, aynı üst dağılımdan. Kaynak boyutu
  n_s = round(exp(N(log 700; 0,6²))), [150; 3000] aralığına kırpılır.
- Girdiler x ∈ R⁵: x ~ N(μ_s, I), μ_s ~ N(0, 0,5² I) (kaynaklar arası girdi kayması). Kaynak düzeyinde bağlam
  c_s ∈ {0, 1, 2, 3} (eşit olasılık), model girdisi olarak verilir.
- Gizil değişken z = 1,0·x1 + 0,3·x2 − 0,3·x3 + 0,2·x4 + 0,5·x5 + 0,5·x2·x3 + γ_c + u_s + b_s·x1 + ε;
  γ = (−0,3; 0; 0,2; 0,4); ε ~ Lojistik(0, 1). Sınıf: z < −1,6 → 0; z > 1,6 → 2; aksi halde 1.
- **Kaynak heterojenliği σ ∈ {0; 0,25; 0,5; 1,0}:** u_s ~ N(0, σ²), b_s ~ N(0, (σ/2)²).
**Değerlendirme (σ başına 10 tekrar; tohum `9000 + 100·σ_index + rep`):** öğreniciler lr_C1 ve rf_deep (havuzdaki
tanımlarla; seçim yok). R-CV (5 kat, katmanlı) ve P-CV (5 kat, kaynak gruplu) kaynak-makro doğruluk; **gerçek
değer:** tüm eğitim dünyasıyla eğitilen modelin 30 yeni kaynaktaki kaynak-makro doğruluğu.
- **H14:** σ = 0,5 ve rf_deep için R − gerçek ≥ 2 yp (10 tekrarın ortalaması; tekrarlar arası %2,5 yüzdeliği > 0).
- **H15:** σ = 0,5 ve rf_deep için |P − gerçek| ortalaması < 1 yp.
- **H16 (kontrol):** σ = 0'da her iki öğrenici için |R − gerçek| ortalaması < 1 yp.
- Betimsel: σ'ya göre R − gerçek ve P − gerçek eğrileri, öğreniciye göre (esneklik etkisi).

## Karar ve raporlama
- A ve B makalede "duyum hedefiyle bağımsız veritabanı testi" olarak, C "mekanizma simülasyonu" olarak raporlanır.
- Bütün hipotez sonuçları, geçsin ya da geçmesin, makalede raporlanır. Eşleme kuralları ve tohumlar değiştirilmez;
  zorunlu bir sapma olursa (ör. bir değer sözlükte yoksa) sapma `RESULTS.md`'de gerekçesiyle yazılır.
- CTCD ham verisi depoya konmaz; betikler indirilen klasörün yolunu argüman olarak alır.

## Değişiklik 1 (2026-12-06, tam koşudan önce; yalnızca C)
**Gerekçe:** C'nin tek tekrarlı duman testinde (yalnız sentetik veri; A/B'nin gerçek veri sonuçlarıyla ilgisi yok)
σ = 0,5 / rf_deep için R − gerçek = −0,03 yp, P − gerçek = −1,23 yp çıktı. Yukarıdaki tasarımda kaynaklar girdilerden
zayıf biçimde ayırt edilebiliyor (μ_s sd 0,5; 4 bağlam düzeyi), oysa gerçek veride yayınlar iklim, bina tipi, soğutma
tipi, mevsim ve ölçüm aralıklarıyla güçlü biçimde ayırt edilebilir. Kayıt bazlı iyimserlik hem kaynak etkisi hem de
kaynağın girdilerden tanınabilmesi gerektirir; bu ikinci koşul tasarımda eksik kalmıştı.
**Değişiklik:** Orijinal tasarım ("zayıf ayırt edilebilirlik", W) **aynen** koşulur ve raporlanır. Ek olarak "güçlü
ayırt edilebilirlik" (S) senaryosu koşulur: μ_s ~ N(0, 1,0² I); bağlam c_s ∈ {0, …, 11} (eşit olasılık),
γ_c = −0,3 + 0,7·c/11; diğer her şey aynı. Tohum S için `9500 + 100·σ_index + rep`.
**Hipotezler:** H14 ve H15 her iki senaryoda ayrı raporlanır; W sonucu ön kayıttaki asıl sonuçtur, S sonucu
değişiklik olarak etiketlenir. H16 her iki senaryoda σ = 0 için.
