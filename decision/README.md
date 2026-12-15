# Termal tercih modeli ne zaman seçilmeli?

Bu keşifsel analiz, thermal-comfort-selection deposundaki adaptive/results/oof_predictions.csv.gz dosyasını kullanır. Ham veriye ve yeniden eğitime ihtiyaç yoktur. Arşivi depo köküne açın. Kodun ve CSV dosyalarının bulunduğu decision klasörü oluşur. Depo kökünden çalıştırın.

    python decision/audit.py
    python decision/check.py

Test edilen sürümler pandas 2.2.3 ve NumPy 2.3.5. Kod girdi SHA-256 özetini denetler. Farklı konumdaki aynı dosyanın yolu iki programa da ilk argüman olarak verilebilir.

## Tasarım

Analiz birimi yayın. Her alt kümede en az 50 yanıtı olan yayınlar eşit ağırlıklı. Beş tekrardaki tahminler ayrı ayrı puanlanıp ortalanır. R kayıt düzeyinde, P yayın düzeyinde dışarıda bırakılan gözlemler için MBASE tahminlerini gösterir. T, ASHRAE 55 kabul bandından türetilen T3 sınıflandırma kuralıdır. Bütün örneklemde uygulanması standart uygunluğunu göstermez. NV doğal havalandırmalı kayıtları, monthly aylık dış sıcaklık ölçüsü bulunan kayıtları gösterir. NV tek başına standardın tüm uygulama koşullarını doğrulamaz.

- summary.csv ve sources.csv doğruluk ve üç ayrık hata türünü tüm yanıtların yüzdesi olarak verir. opposite zıt tercih, extra değişiklik istenmezken değişiklik tahmini, miss değişiklik istenirken değişmeme tahminidir. Farklar yüzde puandır.
- thresholds.csv içinde her yayının beş tekrar ortalamasında R veya P doğruluğunun T'yi belirtilen puandan kesin olarak fazla geçip geçmediği karşılaştırılır. R_only_P_negative grubunda R eşiği geçer, P ise T'nin altındadır. Eşikler senaryodur. R aynı kaynaktan eğitim verisi kullanabildiği için bu sayımlar yalnızca geriye dönük uyuşmazlık gösterir. Yeni bir sahada yanlış kurulum olasılığı olarak yorumlanamaz.
- local_summary.csv ve local_by_source.csv yerel seçim deneyini verir. Her kaynakta 500 kez yerine koymadan rastgele k yanıt seçilir. Her tekrarda P bu yanıtlarda T'yi margin puandan fazla geçerse P seçilir, diğer durumda T korunur. Kalan yanıtlar test içindir. Modeller sabittir. Her k için aynı çekilişin ilk k gözlemi kullanılır. vs_T ve vs_P seçim politikasının sabit seçeneklere kıyasla doğruluk kazancıdır. choose_P_pct modelin seçildiği denemelerin yüzdesidir. common en az 250 yanıtı olan sabit gruptur. common_short en fazla 20 etiketle tüm uygun yayınları, available ise test için en az 30 yanıt bırakan yayınları kullanır.
- lo ve hi yayın düzeyinde 20.000 bootstrap örneğinin %2,5 ve %97,5 yüzdelikleridir. Model eğitimi tekrarlanmamıştır. Aralıklar noktasaldır, çoklu karşılaştırma düzeltmesi uygulanmamıştır. Beş tekrar ve 500 çekiliş bağımsız yayın sayısını artırmaz.

## Bulgular ve sınırlar

30 yayında R ile T farkı +6,82 puan, P ile T farkı +1,17 puan. İki puanlık eşiği R ile geçen 22 yayının 12'si P ile geçemiyor. 8'inde P, T'nin gerisinde. Doğal havalandırmada P daha az değişim talebini kaçırırken daha fazla gereksiz değişim ve ters yön tahmini yapıyor. Aylık dış sıcaklık bulunan NV alt kümesinde üç farkın da yönü korunuyor.

Sabit 25 yayında 50 etiketle seçim (margin=0), hep T'ye göre +2,34 ve hep P'ye göre +0,96 puan kazandırdı. Bu sonuç 50 etiketin yeterli veya en uygun olduğunu kanıtlamaz. Bir yayın birden fazla bina içerebilir. Yanıtlar ayrı kişiler olmayabilir. Rastgele bölme zamansal aktarımı sınamaz. Oy tahminleri kontrol komutu, enerji tüketimi veya memnuniyet etkisi ölçmez.

## Sonraki doğrulama tasarımı

Yeni veriye bakmadan önce hedefi ve marjı sabitleyin. Dış döngüde bir saha kampanyasını tamamen ayırın. Yalnızca kalan kaynaklarla iç R ve P doğrulamasından ML ile T arasındaki beklenen farkı hesaplayın. Doğrulama etkisini izole etmek için iki kararda da aynı sabit modeli ve aynı test kayıtlarını kullanın. Kararı kilitledikten sonra dış kaynaktaki kazancı ölçün. Yerel seçim kolunda aynı dış kaynaktan ayrılan k yanıtı bütün yöntemlerin testinden çıkarın. Bina ve kişi kimlikleri ile zaman sırası varsa bunları dikkate alın. Yanlış kabul ve yanlış ret oranlarını paydalarıyla, ayrıca seçimin T ve sabit ML karşısındaki puan farkını raporlayın. Bu pilotta görülen hipotezleri bağımsız bir tercih veri kümesinde sınayın.
