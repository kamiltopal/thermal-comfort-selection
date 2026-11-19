# Termal konfor — ASHRAE DB II v2.1.0 veri envanteri

Bu paket, TSV ve gözlenen termal tercihin aynı kayıtta bulunduğu örnek sayısını, eksikliği ve grup dağılımını ölçer. **Henüz model eğitimi, pişmanlık ölçümü veya enerji simülasyonu yapmaz.**

## Kurulum — Windows / PowerShell veya Linux

```bash
python -m pip install -r requirements.txt
python inventory.py --out results --raw-dir raw
```

Betik resmi CBE GitHub deposundaki [ölçüm](https://github.com/CenterForTheBuiltEnvironment/ashrae-db-II/blob/master/v2.1.0/db_measurements_v2.1.0.csv.gz) ve [metadata](https://github.com/CenterForTheBuiltEnvironment/ashrae-db-II/blob/master/v2.1.0/db_metadata.csv) dosyalarını indirir, indirilmiş kopyaları `raw/` klasöründe saklar. GitHub indirme engelleniyorsa resmi iki dosyayı indirip şöyle çalıştırın:

```bash
python inventory.py --measurements raw/db_measurements_v2.1.0.csv.gz --metadata raw/db_metadata.csv --out results
```

Opsiyonel bağımsız derlem (CTCD) için şu aşamada yalnızca **sütun ve eksiklik envanteri** alınır (doğrudan harmonizasyon yapılmaz):

```bash
python inventory.py --out results --ctcd "C:/datasets/CN_DB.csv"
```

CTCD için ayrıca alan eşleştirmesi, yayın/bina üstverisi denetimi ve ASHRAE ile olası örtüşmenin kaynak düzeyinde incelenmesi gerekmektedir. CTCD'nin ASHRAE'den bağımsız test olduğuna ilişkin bir varsayım yapılmaz.

## Önemli çıktılar

- `results/counts.csv`: tüm kayıtlar, TSV, tercih, eşleşmiş, yalnızca TSV, tam fiziksel değişken alt kümesi
- `results/tsv_preference_counts.csv`, `tsv_preference_row_percent.csv`: TSV × tercih çapraz tablosu
- `results/by_study_id.csv`, `by_building_type.csv`, `by_climate.csv`, `by_cooling_type.csv`, `by_country.csv`, `by_season.csv`: grup düzeyi sayımlar
- `results/study_missingness_regimes.csv`: yalnızca TSV/hem TSV+tercih içeren çalışma tipleri
- `results/label_regime_by_*.csv`: etiket eksikliği ile bağlam değişkenleri ilişkisi
- `results/field_coverage.csv`: fiziksel alanların veri bulunurluğu
- `results/provenance.json`: tam kaynak URL'leri, SHA-256 ve çalıştırma zamanı
- `results/README_RESULTS.md`: otomatik özet

## Metodolojik ayrımlar

- *Çalışma*: `publication` doluysa kaynak yayın düzeyinde gruplama; boşsa **ayrı çalışma sayılmaz** (ayrıca incelenmeli).
- *Tam fiziksel veri*: `ta, tr, rh, vel, met, clo` hepsi mevcut; `ta+rh` daha gevşek alt küme olarak ayrıca raporlanır.
- *Sıkı TSV kontrolü*: yalnızca -3..+3 arasındaki tam sayılar; *sıkı tercih*: cooler / no change / warmer. Başka değerler sessizce etiketlenmez.
- *Veri sızıntısı*: tercihler TSV→tercih köprüsünde sadece eğitim içindeki örneklerden öğrenilmeli.
- İlk deneyde çok görevli baseline; `p(t|y)` ana köprü; `p(t|y, climate)` ikincil; `p(t|y,x)` ablasyon olmalıdır.
- Etiket bütçesi deneyinde eşleşmiş kayıtlarla **aynı çalışma karışımı** içinde başlamalı; yalnızca TSV içeren çalışmalar daha sonra ayrı domain-shift deneyine alınmalıdır.

## Çalıştırma öncesi

Bu paket resmi sütun sözlüğüyle tasarlandı, fakat bu sohbet ortamında büyük GitHub veri dosyaları indirilemedi. Bu nedenle gerçek veri envanteri sayıları **henüz hesaplanmış değildir**. Betik, geçici sentetik test verisiyle komut satırında denenmiştir; gerçek veriyle ilk koşu yapıldığında sonuçları birlikte denetlemek gerekir.
