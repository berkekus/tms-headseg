# Hasta verisi olmadan anatomik aday nasıl belirlenir?

**Araştırma notu · 16 Aralık 2026 · MRI Workbench**

İlk deneyin sorusu, iki kişinin aynı makaleyi okuyup aynı şablonda birbirine yakın anatomik noktalar işaretleyip işaretleyemediğidir. İkinci soru, basit bir geometrik kuralın bu seçimlere ne kadar yaklaştığıdır. Bir noktanın tedavi sonucunu iyileştirdiği iddiası için ayrı bir klinik araştırma gerekir.

## Önce hangi örnek?

**İnme sonrası kronik, akıcı olmayan afazi** ile başlamak mantıklı. İlk kaynak anatomik sınırları tarif ediyor ve DK40'ta aynı isimde bir bölge bulunuyor. Konuşma bozukluğunun tipi henüz kesinleşmedi. Bu örneği dizartri, konuşma apraksisi, kekemelik veya tüm afazi tiplerine genellemeyin.

| Okuma sırası | Neresi okunmalı? | Çıkarılacak bilgi |
|---|---|---|
| 1. [Low ve ark., Neurology, 2025](https://pmc.ncbi.nlm.nih.gov/articles/PMC11863782/) | Methods → Participants ve Repetitive Transcranial Magnetic Stimulation, ardından Figure 3 | Sol hemisfer inmesi sonrası kronik, akıcı olmayan afazi. Kişinin kendi T1 görüntüsünde sağ inferior frontal girusun pars triangularis kısmını Sylvian fissürün ön ve yükselen dallarıyla sınırlandırdılar. Çalışma dil terapisiyle birlikte yürütüldü. |
| 2. [Naeser ve ark., Brain and Language, 2011](https://pubmed.ncbi.nlm.nih.gov/21864891/) | Abstract ve bölge karşılaştırması | Sekiz afazi olgusunda sağ pars triangularis ile komşu pars opercularis karşılaştırılmış. Resim adlandırma başarısı ile yanıt zamanı ayrı sonuçlardır. Komşu iki bölgeyi aynı etiketle kaydetmeyin. |
| 3. [Zumbansen ve ark., NORTHSTAR-CA, 2022](https://pubmed.ncbi.nlm.nih.gov/35337223/) | Methods, Results ve Conclusions | Subakut ve kronik grupları ayırın. Bu çalışmanın kronik grubunda 30. günde ek yarar gösterilmedi. Low çalışmasındaki 15 haftalık dil değerlendirmesiyle aynı ölçüm yapılmadı. |
| 4. [Fitzgerald ve ark., 2009](https://pubmed.ncbi.nlm.nih.gov/19145228/) | Abstract, lokalizasyon yöntemlerinin karşılaştırması | Tedaviye dirençli depresyonda sol dorsolateral prefrontal korteksin (DLPFC) BA 9/46 birleşimi bireysel yapısal MR üzerinden araştırılmış. DK40 bu birleşimi doğrudan kodlamıyor. |
| 5. [Kortikal kalınlık çalışması, 2015](https://pmc.ncbi.nlm.nih.gov/articles/PMC4571636/) | Methods, ROI seçimi ve Figure 1 | Rostral orta frontal girus, DLPFC için anatomik temsilci olarak kullanılmış. Makale morfometriyle ilgilidir. TMS için en etkili konumu doğrulamaz. |
| 6. [Cardenas ve ark., 2022](https://pubmed.ncbi.nlm.nih.gov/34767967/) ve [Du ve ark., 2022](https://pubmed.ncbi.nlm.nih.gov/36118495/) | Her ikisinde Methods ve Results | Farklı yer belirleme kurallarının bölge ve ağ karşılıkları değişebilir. Grup düzeyinde yakınlık tek kişide aynı doğruluğu garanti etmez. Du çalışması, proje literatür taramasındaki 35 numaralı kaynaktır. |

## Manuel deneme

1. İncelenen makaledeki tanıyı, hasta grubunu, tarafı, anatomik sınırları, görüntüleme yöntemini ve sonuç ölçütünü ayrı alanlara yazın. Çalışmanın verdiği bilgi ile ekibin yorumunu ayırın.
2. Workbench'te **Open → Head model folder** ile `00_ATLASLI_MR_MNI152_DK40_a2009s` klasörünü açın. **3D view → Study guide** içinde **DK40** veya **a2009s** atlasını, sonra **Aphasia** veya **Depression** seçin. Atlas seçmezseniz DK40 yüklenir. Seçili atlasın ilgili bölgesi aydınlatılır. Kaynakları **How was this region chosen?** ile açabilirsiniz.
3. Afazide sağ pars triangularis'in kama biçimini ve komşu pars opercularis'i ayırt edin. Depresyonda sol orta frontal girusun ön kısmını inceleyin. İkinci örnekteki etiket daha geniş bir anatomik yaklaşımı temsil eder.
4. Aydınlık bölgeye tıklayın. Beyaz nokta sizin seçiminizdir. Tekrar tıklayarak yerini değiştirebilirsiniz. İsteğe bağlı **Compare with example** düğmesi geometrik örneği sarı halkayla gösterir. Bu halka arkada kalan bir kıvrım üzerine de izdüşebilir. Milimetre farkı üç boyutlu konumlar arasındaki düz mesafedir.
5. **Add to Anatomy review** ile kendi noktanızı bir kez ekleyin. Açılan incelemede **Show MRI** ile üç kesiti kontrol edin, gerekçenizi not edin. **Save point** ile kaydedin. Hekim hesabında ilk kayıtta görünüme isim verin. **Save view** her iki atlasın eklenen noktalarını, notlarını ve görüntüleme ayarlarını birlikte saklar. Teknik hesapta **Save point** seçili noktayı JSON dosyasına yazar. Hastalık etiketi araştırma örneğini belirtir. Serbest ölçüm için doğrudan **Anatomy review** ile başlayabilirsiniz.
6. **Export → Anatomy report (PDF)** ile etkin atlasın raporunu alın. **Previous** bir önceki kayda, **Reference** seçtiğiniz araştırma örneğinin geometrik noktasına uzaklıktır. Birim milimetredir. Serbest seçimlerde referans alanında çizgi görürsünüz. Daha kısa mesafe klinik olarak daha iyi bir seçim anlamına gelmez.

## Geometrik kural ve örnek sonuç

İlgili taraftaki seçili atlas etiketinin bütün yüzey köşelerinin RAS koordinatlarını aritmetik olarak ortalıyoruz. Ardından aynı etikete ait ve ortalamaya Öklid uzaklığı en küçük olan gerçek yüzey köşesini seçiyoruz. Eşitlikte en küçük köşe indeksi kullanılır. Bu, ekibin tekrarlanabilirlik deneyi için seçilen bir başlangıç kuralıdır. Makaleler bu kuralı önermiyor.

| MNI152 örneği | Atlas ve etiket | Sıfır tabanlı yüzey indeksi | Model RAS, mm |
|---|---|---:|---|
| Afazi | DK40 sağ `parstriangularis` | 116778 | 49,9 / 37,1 / 9,8 |
| Depresyon | DK40 sol `rostralmiddlefrontal` | 111105 | −35,9 / 48,6 / 15,7 |
| Afazi | a2009s sağ `G_front_inf-Triangul` | 118279 | 58,4 / 33,7 / 8,6 |
| Depresyon | a2009s sol `G_front_middle` | 49688 | −37,4 / 33,1 / 38,0 |

a2009s atlasında depresyon örneği sol orta frontal girusun daha geniş bir kısmını kapsar. Bu nedenle iki atlasın referans noktaları farklıdır.

Bu değerler bu bilgisayardaki örnek yüzeyden hesaplandı. Bunlar yayımlanmış tedavi koordinatları değildir. Yüzey örnekleme yoğunluğu sonucu etkiler. Hasta anatomisi, lezyonu, bağlantısallığı, uygulama koşulları ve sonuçları hakkında bilgi taşımazlar.

## Ekibin ilk değerlendirmesi

İki değerlendirici aynı çalışma için iki ayrı oturumda birbirinden bağımsız işaretleme yapsın. Herkes ilk işaretini kaydedene kadar geometrik örneği gizleyin. Tekrarlanabilirliği değerlendirirken aynı kişinin iki seçimi, iki kişinin seçimleri ve her bir kişinin geometrik örneğe uzaklığı ayrı sütunlarda tutulmalı. Aynı atlas etiketine düşülüp düşülmediğini ayrıca kontrol edin. Örnek tek şablon olduğu için bunlardan hasta düzeyinde başarı oranı veya kabul eşiği üretmeyin.

| Çalışma | Değerlendirici kodu | Oturum | Taraf ve etiket | R / A / S (mm) | Anatomik gerekçe | Belirsizlik |
|---|---|---|---|---|---|---|
| | | | | | | |

Hasta verisi geldiğinde anatomik eşleştirme, lezyonun etkisi ve uzmanların bağımsız değerlendirmeleri yeniden incelenmeli. Hangi yöntemin klinik açıdan daha iyi olduğunu sınamak için hastalığa uygun sonuç ölçütleri ve takip verileri gerekir.
