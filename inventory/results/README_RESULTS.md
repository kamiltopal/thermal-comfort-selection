# ASHRAE DB II v2.1.0 — İlk veri envanteri

## Ana sayımlar

| Gösterge | Kayıt |
|---|---:|
| all_records | 109,033 |
| joined_metadata_records | 109,033 |
| without_metadata_records | 0 |
| valid_tsv | 99,167 |
| valid_preference | 85,991 |
| paired_tsv_preference | 79,335 |
| tsv_only | 19,832 |
| preference_only | 6,656 |
| neither | 3,210 |
| paired_ta_rh | 76,435 |
| paired_full_six | 44,783 |
| all_valid_tsv_with_full_six | 54,703 |
| paired_with_known_study | 77,915 |
| paired_without_study | 1,420 |
| unique_buildings_total | 809 |
| unique_buildings_paired | 665 |
| distinct_known_publications_total | 70 |
| distinct_known_publications_paired | 47 |
| unrecognized_nonmissing_preference | 0 |
| invalid_nonmissing_tsv | 7,004 |

## TSV × tercih tablosu (sayımlar)

|   tsv |   cooler |   no change |   warmer |
|------:|---------:|------------:|---------:|
|    -3 |       52 |          96 |     1537 |
|    -2 |      383 |        1471 |     2903 |
|    -1 |     1285 |        5983 |     6066 |
|     0 |     4624 |       27185 |     1935 |
|     1 |    10965 |        4137 |      423 |
|     2 |     6234 |        1005 |      197 |
|     3 |     2660 |         126 |       68 |

## Metodoloji uyarıları

- `publication` boşsa kaydı bağımsız çalışma olarak sayma; yayımlanmış çalışma kimliğini araştır.
- Tam 6 fiziksel değişken (ta, tr, rh, vel, met, clo) ayrı raporlanır; daha hafif alt-küme (ta + rh) da korunur.
- ASHRAE içinde eşleşmiş ve yalnızca TSV etiketli çalışmaların örnek dağılımlarını karşılaştır.
- Eşleşmiş kayıtlar model seçiminde ayrılmış test katına asla bilgi taşıyamaz.
- CTCD bağımsız sayılmadan önce kaynak çalışmalar ve olası mükerrer kayıtlar ayrıca incelenmeli.
- Bu envanter karar başarısı veya enerji tasarrufu hakkında deneysel sonuç içermez.
