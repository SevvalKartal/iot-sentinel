# Güvenlik Gereksinimleri (IoT Sentinel)

Hazırlayan: Birce Oğuz
Kaynaklar: OWASP IoT Top 10 (2018), MQTT 5.0 Standardı, Bölüm 5 (Security)
Kapsam: Sanal fabrikadaki MQTT tabanlı IoT ağı (sıcaklık sensörü, kapı kilidi, havalandırma)

Her gereksinim, projedeki saldırı türlerinden (`docs/contracts.md`, Bölüm 3) en az birine bağlanmıştır.
Doğrulama sütunu, gereksinimin test aşamasında nasıl sınanacağını gösterir.

| No | Gereksinim | Karşıladığı saldırı | Kaynak | Doğrulama |
|----|------------|---------------------|--------|-----------|
| G1 | Broker anonim bağlantıyı kabul etmemeli; her istemci kullanıcı adı ve parola ile kimlik doğrulamalıdır. **Prototipte kapsam dışıdır (broker anonim çalışır); gerçek ortamda uygulanır.** | brute_force, spoofed_id | OWASP I1, I9; MQTT 5.0 Kimlik Doğrulama | Raporda kapsam dışı gerekçesiyle belirtilir. |
| G2 | Komut topic'lerine (`factory/<tip>/<id>/command`) yalnızca yetkili istemciler (`admin-*`) komut gönderebilmelidir. Yetki kontrolü cihazda yapılır: cihaz yetkisiz (`admin-*` olmayan) istemciden gelen komutu reddeder ve `status` topic'ine `{"result": "denied", ...}` yazar. | unauthorized_cmd | OWASP I3; MQTT 5.0 Yetkilendirme | Yetkisiz istemciden gelen komut cihaz tarafından reddedilir, `status` topic'ine `denied` yazılır. |
| G3 | Bir istemciden kısa sürede gelen hatalı komut denemesi (`denied`) sayısı sınırlanmalı; sınır aşılınca sistem alarm üretmelidir. | brute_force | OWASP I1; MQTT 5.0 Anormal davranış tespiti | `failed_cmd_count` eşiği aşınca kural tetiklenir. |
| G4 | Her cihaz için mesaj hızı normal çalışma aralığıyla karşılaştırılmalı; normalin çok üzerindeki trafik alarm üretmelidir. | flood | OWASP I2; MQTT 5.0 Anormal davranış tespiti | Flood betiği çalıştırılınca `msg_rate` eşiği aşılır ve kural tetiklenir. |
| G5 | Sensör değerleri izin verilen aralıkta (sıcaklık için 20–30 °C) olmalı; aralık dışı değer, ani sıçrama ve sabit kalan değer alarm üretmelidir. | value_spoof | OWASP I7; MQTT 5.0 İleti bütünlüğü | Sahte değer yayınlandığında `value_min`, `value_max` ve `value_delta_max` kuralı tetiklenir. |
| G6 | Kimlik taklidiyle ilişkili şüpheli istemci davranışları tespit edilmelidir. Prototipte `spoofed_id`, aynı lock veya hvac cihazına 10 saniyelik pencere içerisinde farklı `admin-*` istemcilerinden komut gelmesi üzerinden tespit edilir. Payload içindeki `device_id` farklılıkları mevcut özellik setinde takip edilmez. İstemci kimliğinin doğrulanması ve yetkili olduğu topic'lerle sınırlandırılması (broker ACL) **prototipte kapsam dışıdır; gerçek ortamda uygulanır.** | spoofed_id | OWASP I1, I3; MQTT 5.0 Yetkilendirme | Aynı hedef cihaza farklı `admin-*` istemcilerinden komut geldiğinde `unique_clients` değeri 2 veya üzerine çıkar, `failed_cmd_count` 0 kalır ve `spoofed_id` kuralının tetiklenmesi beklenir. İki meşru yönetici senaryosu ayrıca sınanır. |
| G7 | Kural tabanlı tespit ile makine öğrenmesi birlikte kullanılmalı; ikisi de alarm verirse risk "yüksek", biri verirse "orta" olmalıdır. | Tüm türler | MQTT 5.0 Anormal davranış tespiti | Etiketli veri setinde her saldırı türü en az bir yöntemle yakalanır. |
| G8 | Alarm, tespit zamanı ve cihaz bilgisiyle kalıcı olarak kaydedilmeli ve panelden izlenebilmelidir. | Tüm türler | OWASP I8 (Cihaz yönetimi eksikliği) | Saldırı sonrası `events` tablosunda risk seviyeli kayıt görünür. |
| G9 | Sistem güvenli varsayılan ayarlarla çalışmalı; varsayılan parola kullanılmamalı, yalnızca gerekli port (1883) açık olmalıdır. **Prototipte kapsam dışıdır (broker anonim çalışır); gerçek ortamda uygulanır.** | brute_force | OWASP I2, I9 | Raporda kapsam dışı gerekçesiyle belirtilir. |
| G10 | Cihaz ile broker arasındaki iletişim ileride TLS (8883) ile şifrelenmelidir. Prototipte yerel ortam kullanıldığı için bu madde kapsam dışı bırakılmış, gelecek çalışma olarak not edilmiştir. | Dinleme ve değiştirme | OWASP I7; MQTT 5.0 Gizlilik | Raporda kapsam dışı gerekçesiyle belirtilir. |

## Notlar

- Saldırı türleri: `flood`, `value_spoof`, `unauthorized_cmd`, `brute_force`, `spoofed_id`.
- Hedef ölçütler: en az %95 doğruluk (accuracy), en az %90 duyarlılık (recall), en fazla %5 yanlış alarm oranı (FPR), en fazla 10 saniyede tespit, 5 saldırı türünün tamamının tespit edilmesi ve en az %90 F1 skoru.
- Başarı ölçütleri `tests/plan.md` (PR #22, Bölüm 2) ile uyumludur.
- Tespit süresi hedefi, 10 saniyelik kayan pencere ve 5 saniyelik pencere adımı dikkate alınarak belirlenmiştir.
- Eşik değerleri `rules/config.yaml` dosyasında tutulur.
- **Prototip kararı:** Broker anonim çalışır ve yetki kontrolü cihazda yapılır (kilit ve havalandırma cihazı `admin-*` olmayan istemciyi reddeder, `status` topic'ine `denied` yazar). Broker tarafında kimlik doğrulama ve ACL (G1, G6, G9) gerçek ortamda uygulanır. Bunun nedeni, broker komutu engellerse cihazın `denied` yazamaması ve bu komutlar için `failed_cmd_count` değerinin artmamasıdır; bu durumda `unauthorized_cmd` ve `brute_force` kuralları ilgili reddedilen komutları gözlemleyemez.

## G6 – Spoofed ID tespit mantığı ve bilinen sınırlılık

Toplayıcı (collector), özellik penceresini MQTT topic'inde belirtilen hedef cihaza göre oluşturur. Payload içindeki farklı `device_id` değerleri mevcut özellik setinde ayrıca takip edilmez.

Elif'in `spoofed_id` saldırı senaryosunda, aynı lock veya hvac cihazına 10 saniyelik pencere içerisinde farklı `admin-*` istemci kimliklerinden komut gelir.

Bu senaryoda:

- Komutlar cihaz tarafından kabul edilir.
- `failed_cmd_count` değeri 0 kalır.
- `unique_clients` değeri 2 veya üzerine çıkar.
- Kural motorunun `spoofed_id` alarmı üretmesi beklenir.

**Bilinen sınırlılık:** İki meşru yönetici istemcisinin aynı zaman penceresinde aynı cihaza geçerli komut göndermesi, mevcut özellik setiyle `spoofed_id` saldırısından güvenilir biçimde ayırt edilemez. Bu durumda yanlış alarm oluşabilir.

Prototip, gerçek istemci kimliğini doğrulamak yerine aynı cihaza kısa süre içerisinde farklı istemcilerden gelen komutları şüpheli davranış olarak değerlendirir.

Bu sınırlılık, `tests/plan.md` dosyasının 4.1.1 ve 4.4.1 bölümlerinde açıklanmış ve ayrı bir normal trafik test senaryosu olarak tanımlanmıştır. Alarm oluşması halinde yanlış pozitif olarak kaydedilir ve test sonuçlarında raporlanır.

Gerçek ortamda broker düzeyinde kimlik doğrulama, ACL ve istemci-cihaz yetki eşleşmeleri uygulanarak bu sınırlılığın azaltılması hedeflenir. Bu önleyici kontroller mevcut prototip kapsamı dışındadır.
