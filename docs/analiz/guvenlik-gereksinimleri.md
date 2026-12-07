# Güvenlik Gereksinimleri (IoT Sentinel)

Hazırlayan: Birce Oğuz
Kaynaklar: OWASP IoT Top 10 (2018), MQTT 5.0 Standardı, Bölüm 5 (Security)
Kapsam: Sanal fabrikadaki MQTT tabanlı IoT ağı (sıcaklık sensörü, kapı kilidi, havalandırma)

Her gereksinim, projedeki saldırı türlerinden (`docs/contracts.md`, Bölüm 3) en az birine bağlanmıştır.
Doğrulama sütunu, gereksinimin test aşamasında nasıl sınanacağını gösterir.

| No | Gereksinim | Karşıladığı saldırı | Kaynak | Doğrulama |
|----|------------|---------------------|--------|-----------|
| G1 | Broker anonim bağlantıyı kabul etmemeli; her istemci kullanıcı adı ve parola ile kimlik doğrulamalıdır. | brute_force, spoofed_id | OWASP I1, I9; MQTT 5.0 Kimlik Doğrulama | Kimliksiz bağlantı denemesi reddedilir. |
| G2 | Komut topic'lerine (`factory/<tip>/<id>/command`) yalnızca yetkili istemciler (`admin-*`) yayın yapabilmelidir; yetkisiz istemci komut gönderemez. | unauthorized_cmd | OWASP I3; MQTT 5.0 Yetkilendirme (ACL) | Yetkisiz istemciden gelen komut reddedilir, `status` topic'ine `denied` yazılır. |
| G3 | Bir istemciden kısa sürede gelen hatalı kimlik veya komut denemesi sayısı sınırlanmalı; sınır aşılınca sistem alarm üretmelidir. | brute_force | OWASP I1; MQTT 5.0 Anormal davranış tespiti | `failed_cmd_count` eşiği aşınca kural tetiklenir. |
| G4 | Her cihaz için mesaj hızı normal çalışma aralığıyla karşılaştırılmalı; normalin çok üzerindeki trafik alarm üretmelidir. | flood | OWASP I2; MQTT 5.0 Anormal davranış tespiti | Flood betiği çalıştırılınca `msg_rate` eşiği aşılır ve kural tetiklenir. |
| G5 | Sensör değerleri izin verilen aralıkta (sıcaklık için 20–30 °C) olmalı; aralık dışı değer, ani sıçrama ve sabit kalan değer alarm üretmelidir. | value_spoof | OWASP I7; MQTT 5.0 İleti bütünlüğü | Sahte değer yayınlandığında `value_min`, `value_max` ve `value_delta_max` kuralı tetiklenir. |
| G6 | Bir istemci yalnızca kendi cihaz kimliğine ait topic'lerde yayın yapabilmeli; başka cihazın kimliğiyle yayın tespit edilmelidir. | spoofed_id | OWASP I1, I3; MQTT 5.0 Yetkilendirme | Başka cihaz kimliğiyle yayın yapılınca `unique_clients` kuralı tetiklenir. |
| G7 | Kural tabanlı tespit ile makine öğrenmesi birlikte kullanılmalı; ikisi de alarm verirse risk "yüksek", biri verirse "orta" olmalıdır. | Tüm türler | MQTT 5.0 Anormal davranış tespiti | Etiketli veri setinde her saldırı türü en az bir yöntemle yakalanır. |
| G8 | Alarm, tespit zamanı ve cihaz bilgisiyle kalıcı olarak kaydedilmeli ve panelden izlenebilmelidir. | Tüm türler | OWASP I8 (Cihaz yönetimi eksikliği) | Saldırı sonrası `events` tablosunda risk seviyeli kayıt görünür. |
| G9 | Sistem güvenli varsayılan ayarlarla çalışmalı; varsayılan parola kullanılmamalı, yalnızca gerekli port (1883) açık olmalıdır. | brute_force | OWASP I2, I9 | Yapılandırma dosyaları gözden geçirilir; varsayılan parola bulunmaz. |
| G10 | Cihaz ile broker arasındaki iletişim ileride TLS (8883) ile şifrelenmelidir. Prototipte yerel ortam kullanıldığı için bu madde kapsam dışı bırakılmış, gelecek çalışma olarak not edilmiştir. | Dinleme ve değiştirme | OWASP I7; MQTT 5.0 Gizlilik | Raporda kapsam dışı gerekçesiyle belirtilir. |

## Notlar

- Saldırı türleri: `flood`, `value_spoof`, `unauthorized_cmd`, `brute_force`, `spoofed_id`.
- Hedef ölçütler: %95 doğruluk, %90 duyarlılık, en fazla %5 yanlış alarm, 5 saniyede tespit, en az 4 saldırı türü.
- Eşik değerleri `rules/config.yaml` dosyasında tutulur.
