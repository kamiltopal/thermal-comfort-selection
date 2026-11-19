# Araştırma protokolü — karar metrikleri ve TSV/tercih etiketleri

**Geçici, sonuç-öngörmeyen başlık**: *Does Sensation Accuracy Select the Right Comfort Model? Preference-Validated Model Selection under Context-Dependent Costs*.

## Bu aşamadaki dört zorunlu kontrol

1. ASHRAE DB II v2.1.0 içindeki TSV/tercih etiketlerinin kesişimini, çalışmalara ve iklimlere göre ölç.
2. Yalnızca TSV etiketli kayıtların hangi kaynak çalışmalardan geldiğini eşleşmiş kayıtlarla karşılaştır. Orijinal kaynak çalışmaların ayrı tutulduğu split oluştur.
3. TSV×tercih çapraz tablosunda işaret eşlemesinin yetersizliğini ve tercih koşullu dağılımını kontrol et. Karar sonucunu tabloya bakarak iddia etme.
4. CTCD'nin harmonizasyonu ve kaynak-çalışma örtüşmesi doğrulanmadan bağımsız test etiketi kullanma.

## Pilot deneydeki model aileleri

- Nominal TSV sınıflandırıcı.
- Ordinal TSV modeli ve Cen vd. usulü maliyet kuralı.
- Doğrudan tercih sınıflandırıcısı, **aynı tercih etiketi bütçesiyle**.
- Basit köprü `p(preference|TSV)`, kaba bağlam köprüsü `p(preference|TSV, iklim)`. Tam bağlam köprüsü `p(preference|TSV,x)` yalnızca ablasyon.
- TSV+tercih multi-task ortak gövde, iki çıkış başlığı. Literatürdeki DeepComfort dahil ilgili öncüllerle kontrollü karşılaştırma.

## İç içe model seçimi ve seçim pişmanlığı

- Dış katlar: `publication`/kaynak çalışma grupları; belirsiz yayın kimliği bulunan kayıtlar ayrıca ele alınır.
- İç katlar: yalnızca dış eğitim kaynak çalışmaları içinde grup-korumalı hiperparametre ve karar kuralı seçimi.
- `m_QWK` ve `m_pref`, **aynı aday model havuzundan**, iç doğrulamada seçilir.
- `L_pref` dış testte ölçülür. Model seçim pişmanlığı `L_pref(m_QWK)-L_pref(m_pref)`; negatif değerler de aynen raporlanır.
- Eşleştirilmiş çalışma düzeyinde bootstrap; binalar aynı yayına bağlıysa ayrı bağımsız birim sanılmaz.
- QWK ve tercih ölçümü farklı hedeflerdir. Tercih etiketleri yalnızca ilgili eğitim/validasyon dilimlerinde kullanılabilir, dış test etiketleri model seçiminde kullanılamaz.

## Etiket bütçesi ve alan kayması

- İlk analizde sadece aynı **eşleşmiş-kayıt** havuzundan tercih etiketlerini %10/%25/%50/%100 kısıtlayarak doğrudan, köprü ve multi-task yöntemlerini karşılaştır.
- TSV etiketleri aynı eğitim havuzundaki diğer eşleşmiş kayıtlar için gizli tercih etiketleriyle kullanılabilir; dış test kayıtları TSV dâhil hiçbir eğitim verisi olarak kullanılamaz.
- Yalnızca TSV etiketli **başka çalışmalar** ayrı domain-shift deneyine alınır; kazanımlar ek TSV örneği ve çalışma kompozisyonu etkileri şeklinde ayrıştırılır.

## Yayın iddialarının sınırı

- Birincil: gözlenen termal tercih önerisi (warmer/no change/cooler), HVAC'de gerçek eylem etkisi değildir.
- İkincil: fiziksel maliyet senaryolarının parametre taraması; ölçülmüş enerji tasarrufu değil.
- Aynı kişinin aynı anda bildirdiği TSV ve tercih *tamamen bağımsız* değişkenler değildir.
- Önceden konulacak anlamlı fark eşiği literatür taraması ve pilot öncesi protokolle netleştirilir; sayısal seçim pişmanlığına göre veri-güdümlü eşik seçilmez.
