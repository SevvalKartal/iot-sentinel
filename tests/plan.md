# Test Planı (IoT Sentinel)

Hazırlayan: Birce Oğuz
Kapsam: MQTT tabanlı sanal fabrikada hibrit anomali tespiti (kural tabanlı + Isolation Forest)

Bu plan Tasarım raporuna girer. Sonuçlar 20-24 Aralık'ta `tests/sonuclar.md` dosyasına işlenir.

## 1. Amaç

Sistemin, hedef ölçütleri karşılayarak saldırıları zamanında tespit ettiğini ve normal trafikte yanlış alarm oranını kabul edilebilir seviyede tuttuğunu göstermek.

Kural tabanlı, makine öğrenmesi tabanlı ve hibrit tespit yöntemlerinin başarımları karşılaştırılır. Sistemin mevcut sınırlılıkları ve farklı çalışma koşullarındaki davranışları test edilir.

## 2. Başarı ölçütleri

| No | Ölçüt | Hedef | Ölçen |
|----|-------|-------|-------|
| Ö1 | Doğruluk (accuracy) | en az %95 | `ml/evaluate.py` ve `tests/` |
| Ö2 | Duyarlılık (recall) | en az %90 | `ml/evaluate.py` ve `tests/` |
| Ö3 | Yanlış alarm oranı (FPR) | en fazla %5 | `ml/evaluate.py` ve `tests/` |
| Ö4 | Tespit süresi | en fazla 10 sn | `dataset/labels.csv` saldırı başlangıcı ile `events` tablosunda saldırı başladıktan sonra hedef cihaz için gelen ilk `medium` veya `high` riskli olay arasındaki fark |
| Ö5 | Saldırı türü sayısı | 5 saldırı türünün tamamı | Tür bazlı sonuç tablosu |
| Ö6 | F1 skoru | en az %90 | `ml/evaluate.py` ve `tests/` |

Tespit süresi hedefi, 10 saniyelik pencere ve 5 saniyelik pencere adımı dikkate alınarak 10 saniye olarak belirlenmiştir. Bu hedef analiz raporundaki N1 gereksinimiyle uyumludur.

F1 skoru, dengesiz veri setlerinde doğruluk değerinin tek başına yanıltıcı olabilmesi nedeniyle başarı ölçütlerine eklenmiştir.

Saldırı sınıfı pozitif, normal trafik negatif olarak kabul edilir. Orta ve yüksek risk seviyeleri alarm, düşük risk seviyesi normal durum olarak değerlendirilir.

Ek hedefler: `ml.predict` tek pencereyi 50 ms altında yanıtlar; sistem 20 cihazla kararlı çalışır (uygunsa 50).

## 3. Test düzeyleri

| Düzey | Ne sınanır | Araç | Sorumlu |
|-------|-----------|------|---------|
| Birim | `rules.evaluate`, `decision.decide`, özellik çıkarımı | `pytest` (`tests/test_rules.py`, `decision/test_decision.py`, `collector/test_windows.py`) | Birce, Şevval |
| Bileşen | Toplayıcı pencere üretimi, `ml.predict`, API uçları | `pytest`, `collector.fake_publisher` | Şevval, Ceren, Abdulsamet |
| Bütünleşik | Toplayıcı, kural motoru, ML ve karar zinciri | `docker compose up` ve saldırı betikleri | Birce, Şevval |
| Başarım | Doğruluk, duyarlılık, F1, yanlış alarm, tespit süresi | `ml/evaluate.py`, `dataset/windows_labeled.csv`, `dataset/labels.csv` | Ceren, Birce |
| Yük | 20 ve 50 cihazda gecikme ve kaynak kullanımı | `python -m simulator --temp 10 --lock 5 --hvac 5` | Elif, Abdulsamet |
| Kullanıcı arayüzü | Panelde alarm, risk seviyesi ve cihaz bilgilerinin gösterimi | Elle test | Abdulsamet, Birce (önerilen) |

## 4. Test senaryoları

### 4.1 Kural motoru (birim)

Her kural için en az bir normal ve bir saldırı penceresi el ile yazılır, veri setini beklemeden çalışır.

| Kural | Saldırı penceresi | Beklenen | Normal pencere | Beklenen |
|-------|-------------------|----------|----------------|----------|
| flood | `msg_rate` yapılandırılmış eşiği aşar | `flood` | `msg_rate` yaklaşık 0,2 | alarm yok |
| value_spoof | değer izin verilen aralık dışında, ani sıçrama veya yapılandırılmış sabit değer koşulu | `value_spoof` | değer 24-25 °C | alarm yok |
| unauthorized_cmd | `failed_cmd_count` 1 veya 2 (uygun cihazlarda) | `unauthorized_cmd` | `failed_cmd_count` 0 | alarm yok |
| brute_force | `failed_cmd_count` 3 veya üstü (kilit) | `brute_force` | `failed_cmd_count` 0 | alarm yok |
| spoofed_id | `unique_clients` 2 veya üstü (lock/hvac saldırı senaryosunda) | `spoofed_id` | `unique_clients` 1 | alarm yok |

Tablodaki eşik değerleri mevcut test senaryolarını temsil eder. Kesin eşikler `rules/config.yaml` dosyasından alınır ve veri setiyle yapılan eşik ayarı sonucunda güncellenebilir.

**Normal mesaj hızı referansları**

Simülatördeki cihazların periyodik yayın aralıklarına göre normal mesaj hızı referansları aşağıdaki gibidir:

| Cihaz | Yayın aralığı | Normal msg_rate (mesaj/sn) |
|-------|---------------|---------------------------|
| Sıcaklık (temp) | 5 sn | yaklaşık 0,2 |
| Kapı kilidi (lock) | 10 sn | yaklaşık 0,1 |
| Havalandırma (hvac) | 10 sn | yaklaşık 0,1 |

Bu değerler normal periyodik yayın hızlarını temsil eder. Komut ve durum mesajları toplam mesaj hızını etkileyebilir. Flood testindeki sıcaklık sensörü için normal `msg_rate` değeri yaklaşık 0,2 olarak korunur. Bu referans değerler saldırı tespit eşikleri değildir; `rules/config.yaml` içindeki eşikler bu güncellemede değiştirilmez.

Uç durumlar:

- Eksik alanların güvenli biçimde ele alınması.
- NaN değerlerin kontrol edilmesi.
- Eşik değerinin hemen altı, eşit olduğu durum ve hemen üstünün sınanması.
- Sıcaklık sensörüne komut kurallarının uygulanmaması.
- Çıktının sözleşmeye uygun olması (`hit`, `attack_type`, `score`).
- `score` değerinin 0-1 aralığında olması.

#### 4.1.1 Spoofed ID saldırısının tespit mantığı

Toplayıcı, pencereyi MQTT topic'inde belirtilen cihaza göre oluşturur. Payload içindeki farklı `device_id` değerleri mevcut özellikler arasında ayrıca tutulmamaktadır.

Elif'in `spoofed_id` saldırı betiği, hedef lock veya hvac cihazına aynı 10 saniyelik pencere içerisinde farklı `admin-*` istemci kimlikleriyle komut gönderir.

Örnek istemci kimlikleri:

- `admin-1`
- `admin-2`
- `admin-3`

Bu senaryoda:

- Komutlar cihaz tarafından kabul edilir.
- `failed_cmd_count` değeri 0 kalır.
- `unique_clients` değeri 2 veya üzerine çıkar.
- Kural motorunun `spoofed_id` tespiti üretmesi beklenir.

Mevcut prototip, gerçek kimlik taklidini doğrudan doğrulamaz. Aynı cihaza kısa süre içerisinde farklı istemcilerden gelen komutları şüpheli davranış olarak değerlendirir.

Bu nedenle iki meşru yönetici istemcisinin aynı zaman penceresinde aynı cihaza komut göndermesi, mevcut özelliklerle `spoofed_id` saldırısından ayırt edilemeyebilir. Bu durum sistemin bilinen bir sınırlılığıdır.

#### 4.1.2 Hatalı komut sayacı testi (PR #24)

`failed_cmd_count` özelliğinin yalnızca ilgili komut reddi durumlarında artması doğrulanır.

| Senaryo | Beklenen |
|---------|----------|
| Telemetry topic'inde `result: error` mesajı | `failed_cmd_count` artmaz |
| Status topic'inde reddedilen komut (`result: denied`) | `failed_cmd_count` bir artar |
| Başarılı komut yanıtı | `failed_cmd_count` artmaz |
| Normal sıcaklık sensörü telemetrisi | `failed_cmd_count` artmaz |

Bu test ile normal telemetri hatalarının yetkisiz komut veya brute force saldırısı olarak değerlendirilmesi önlenir.

### 4.2 Hibrit karar (birim)

| Kural | ML | Beklenen risk | Beklenen `attack_type` |
|-------|----|---------------|------------------------|
| sessiz | sessiz | düşük | yok |
| tetikli | sessiz | orta | kuralın türü |
| sessiz | anomali | orta | yok (panelde "bilinmeyen") |
| tetikli | anomali | yüksek | kuralın türü |

Her kombinasyon birim testlerle ayrı ayrı doğrulanır.

Kural motoru tarafından saldırı türü belirlenmediğinde ML modelinin anomali kararı tek başına belirli bir saldırı türü olarak etiketlenmez.

### 4.3 Uçtan uca (bütünleşik)

Her saldırı betiği çalıştırılır:

`python -m attacks.<tür> --target <cihaz> --duration 60`

Komut parametreleri saldırı betiklerinin güncel arayüzüne göre doğrulanır.

Beklenen: `events` tablosunda ilgili cihaz için risk seviyeli alarm kaydı oluşur ve panelde görünür.

| Saldırı | Hedef cihaz | Beklenen tür | Beklenen risk |
|---------|-------------|--------------|---------------|
| flood | temp | flood | orta veya yüksek |
| value_spoof | temp | value_spoof | orta veya yüksek |
| unauthorized_cmd | lock, hvac | unauthorized_cmd | orta veya yüksek |
| brute_force | lock | brute_force | orta veya yüksek |
| spoofed_id | lock, hvac | spoofed_id | orta veya yüksek |

Elif’in bildirdiği veri toplama çalışmasında her saldırı türü beş tur çalıştırılmıştır. Flood için ayrıca bir deneme turu vardır. PR #27 kapsamındaki saldırı betikleri her tur için `dataset/labels.csv` dosyasına ayrı satır ekler. Sütunlar: `attack_type,target,start,end,start_epoch,end_epoch`.

Uçtan uca başarım ölçümünde her tür için beş değerlendirme turu kullanılır. Flood deneme turunun ayrı tutulması önerilir; ilgili etiket ve pencereler Elif ve Ceren ile doğrulanarak değerlendirme kümesi belirlenir.

Tekrarlar arasında önceki saldırının etkisinin sonraki test pencerelerine taşınmaması sağlanır.

Her tekrar için saldırı türü, hedef cihaz, beklenen sonuç, gerçekleşen sonuç ve tespit süresi kaydedilir.

### 4.4 Normal trafik (yanlış alarm)

En az 15 dakikalık saldırısız normal trafik değerlendirilir. Elif’in bildirdiği tamamlanan kayıtta 20 cihaz ile 3576 pencere elde edilmiştir. Normal trafik için `dataset/windows_labeled.csv` içindeki normal etiketli pencereler kullanılır. Ham MQTT kayıt dosyası üretilmediğinden değerlendirme pencere verisi üzerinden yapılır.

Temel normal trafik senaryosunda simülatör `admin-1` ve `admin-2` yönetici istemcilerini kullanır. Komutlar 12 saniyeden sık gönderilmediği için aynı 10 saniyelik pencerede iki yönetici istemcisi birlikte görünmez.

Beklenen:

- Normal trafik düşük risk olarak değerlendirilir.
- Yüksek riskli alarm üretilmemesi hedeflenir.
- Orta ve yüksek riskli yanlış alarm oranı Ö3 hedefini aşmaz.
- Düşük riskli normal durum kayıtları yanlış alarm olarak sayılmaz.

Yanlış alarm oranı:

FPR = FP / (FP + TN)

Burada FP yanlış pozitif, TN doğru negatif pencere sayısıdır.

#### 4.4.1 İki meşru yönetici istemcisi senaryosu

Aynı lock veya hvac cihazına aynı 10 saniyelik pencere içerisinde iki farklı yetkili yönetici istemcisinden geçerli komut gönderilir.

| Özellik | Beklenen değer |
|---------|----------------|
| `unique_clients` | 2 |
| `failed_cmd_count` | 0 |
| Gerçek trafik etiketi | normal |
| İstenen sistem davranışı | alarm yok |
| Mevcut kuralın olası sonucu | `spoofed_id` alarmı |

Mevcut özellik seti iki meşru yöneticinin davranışını `spoofed_id` saldırısından güvenilir biçimde ayıramamaktadır.

Alarm oluşması halinde yanlış pozitif olarak kaydedilir ve bilinen sistem sınırlılığı şeklinde raporlanır.

Bu senaryo temel normal trafik testinden ayrı olarak yürütülür. Temel testin yanı sıra bu senaryoyu içeren genişletilmiş yanlış alarm sonucu da ayrıca raporlanır.

Gelecekte kimlik doğrulama bilgileri, istemci-cihaz yetki eşleşmeleri veya ek davranışsal özelliklerle bu sınırlılık azaltılabilir.

### 4.5 Başarım

1. Etiketli pencere veri seti (`dataset/windows_labeled.csv`) üzerinde her pencere için sistem kararı ile `label` karşılaştırılır. Pencere özellikleri, `label` ve `attack_type` aynı dosyada bulunur. `attack_type` tür bazlı değerlendirmede kullanılır; etiket alanları model girdisi olarak kullanılmaz.
2. Karışıklık matrisinden doğruluk, duyarlılık, kesinlik, F1 ve yanlış alarm oranı hesaplanır.
3. Saldırı türüne göre ayrı sonuç tablosu çıkarılır.
4. Üç yapılandırma aynı test veri seti üzerinde karşılaştırılır: yalnız kural, yalnız ML, hibrit.
5. Hibrit yöntemin daha başarılı olması bir beklenti olarak değerlendirilir; gerçek sonuçlar ölçümle belirlenir.
6. Tespit süresi, `dataset/labels.csv` dosyasındaki saldırı başlangıç zamanı ile `events` tablosundaki ilk ilgili alarm zamanı arasındaki fark olarak hesaplanır. İlgili alarm, saldırı başladıktan sonra hedef cihaz için gelen ilk `medium` veya `high` riskli olaydır.
7. Her saldırı türünün beş değerlendirme turuna ait ortalama, minimum ve maksimum tespit süreleri raporlanır. Flood ek deneme turu ayrıca belirtilir.
8. Tespit edilemeyen saldırılar başarısız olarak kaydedilir; tespit süresi hesaplarında gizlenmez.

Başarım ölçütlerinin hesaplanması:

| Ölçüt | Formül |
|-------|--------|
| Accuracy | (TP + TN) / (TP + TN + FP + FN) |
| Recall | TP / (TP + FN) |
| Precision | TP / (TP + FP) |
| F1 | 2 x Precision x Recall / (Precision + Recall) |
| FPR | FP / (FP + TN) |
| Tespit süresi | İlk ilgili alarm zamanı - saldırı başlangıç zamanı |

TP: doğru pozitif  
TN: doğru negatif  
FP: yanlış pozitif  
FN: yanlış negatif

Paydanın sıfır olduğu durumlar açıkça belirtilir.

Tespit süresi ölçümünde saldırı başlangıcı ve alarm zamanının aynı zaman referansını kullandığı doğrulanır.

Ö4 hedefi, her başarılı tespitin 10 saniye içerisinde gerçekleşmesi açısından değerlendirilir. Ortalama değerin yanında maksimum süre de raporlanır. Tespit edilmeyen saldırılar hedefi karşılamamış kabul edilir.

Beş saldırı türünün tamamının tespit edilmesi hedeflenir. Tür bazında doğru sınıflandırma ve başarılı tespit tekrarlarının oranı ayrıca raporlanır.

Yalnız ML yapılandırmasında belirli bir saldırı türünün sınıflandırılması değil, normal/anomali ayrımının başarısı değerlendirilir.

### 4.6 Panel için elle test kontrol listesi

| No | Test | Beklenen sonuç |
|----|------|---------------|
| P1 | Paneli açma | Panel hatasız görüntülenir |
| P2 | Normal cihaz trafiğini izleme | Cihaz bilgileri doğru gösterilir |
| P3 | Saldırı başlatma | İlgili alarm panelde görünür |
| P4 | Risk seviyesi kontrolü | Düşük, orta ve yüksek risk doğru gösterilir |
| P5 | Saldırı türü kontrolü | Kural tarafından belirlenen saldırı türü doğru gösterilir |
| P6 | Yalnız ML anomalisi | Saldırı türü "bilinmeyen" olarak gösterilir |
| P7 | Cihaz ve zaman bilgisi | Alarmın ilgili cihazı ve zamanı doğru gösterilir |
| P8 | Yeni alarm oluşması | Panel yeni alarmı güncel olarak gösterir |
| P9 | Alarm bulunmaması | Panel hatasız çalışır ve olmayan alarmı göstermez |

Her test sonucu başarılı veya başarısız olarak kaydedilir. Başarısız durumlara açıklama ve gerektiğinde ekran görüntüsü eklenir.

### 4.7 Yük ve gecikme testi

Öncelikle 20 sanal cihaz ile sistem çalıştırılır:

`python -m simulator --temp 10 --lock 5 --hvac 5`

Bilgisayar kaynakları yeterliyse test 50 cihaza çıkarılır.

Test sırasında aşağıdaki değerler kaydedilir:

- CPU kullanımı.
- Bellek kullanımı.
- Pencere üretim süreleri.
- ML tahmin süresi.
- Uçtan uca tespit süresi.
- Varsa servis hataları ve mesaj kayıpları.

ML tahmin süresinin tek pencere için 50 ms altında olması hedeflenir.

20 cihazla kararlı çalışma temel hedeftir. 50 cihaz testi ek hedef olarak değerlendirilir.

## 5. Eşik ayarı

Etiketli pencere veri seti (`dataset/windows_labeled.csv`) 8 Aralık'ta depoya eklendi (#31, #34). `rules/config.yaml` eşikleri veriyle ayarlanmadı, ilk tahmin değerleridir: veri setinden önce yazıldı (#21) ve sonradan değiştirilmedi. 13-16 Aralık için planlanan kural eşiği ayarı yapılmadı; aşağıdaki adımlar ayar yapılırsa izlenecek yöntemdir.

Her saldırı türü için yakalama ve yanlış alarm oranı not alınır.

Veri seti eğitim, doğrulama ve test bölümlerine ayrılır. Eşik ayarı yalnızca eğitim ve doğrulama bölümleri kullanılarak yapılır. Nihai sonuçlar ayrı tutulan test bölümünde ölçülür.

Isolation Forest modelinin eğitimi için ayrılmış normal eğitim verisi kullanılır.

Örtüşen zaman pencerelerinin veya aynı saldırı tekrarına ait ilişkili kayıtların eğitim ve test bölümlerine dağılması engellenerek veri sızıntısı riski azaltılır.

Eşik ayarından önceki ve sonraki değerler karşılaştırmalı olarak kaydedilir.

Test sonuçları görüldükten sonra eşik ayarı yapılması gerekirse bağımsız bir nihai değerlendirme veri bölümü kullanılır.

Issue #8, eşik ayarı ve saldırı türü bazlı yakalama oranı ölçümü tamamlanana kadar açık tutulur.

## 6. Test ortamı

- Docker Compose: broker (Mosquitto 2), simülatör, toplayıcı, karar servisi, API.
- Python 3.11 veya üzeri, `pytest`, `scikit-learn`, `pandas`.
- Pencere uzunluğu: 10 saniye.
- Pencere adımı: 5 saniye.
- Sanal cihazlar: önce 20, bilgisayar yeterse 50.
- Normal trafik kaydı: en az 15 dakika; Elif’in bildirdiği gerçekleşen kayıt 20 cihaz ve 3576 penceredir.
- Etiketli veri setinin hedef teslim tarihi: 12 Aralık.

Veri seti dosya isimleri:

| Dosya | İçerik |
|-------|--------|
| `dataset/windows_labeled.csv` | Pencere özellikleri, `label` ve `attack_type` |
| `dataset/labels.csv` | Her saldırı turu için `attack_type,target,start,end,start_epoch,end_epoch` |

Elif’in son PR #22 geri bildirimi doğrultusunda Issue #7 ve `python -m dataset.record` komutunun kullandığı `windows_labeled.csv` adı esas alınır. Recorder ham MQTT kaydı üretmez. PR #27 kapsamındaki saldırı betikleri her tur için etiket kaydı oluşturur.

Dosya şemaları Elif ve Ceren ile doğrulanır.

Birim testlerin çalıştırılması:

`python -m pytest tests/ -q`

Decision ve collector birim testleri de ilgili test dosyaları üzerinden çalıştırılır.

## 7. Takvim

| Tarih | İş |
|-------|-----|
| 8-10 Aralık | Test planı (bu belge), kural birim testleri |
| 9 Aralık (önceki hedef) | Normal trafik kaydı tamamlandı: 15 dakika, 20 cihaz, 3576 pencere (Elif’in bildirimi) |
| 12 Aralık | Etiketli veri setinin hedef teslimi |
| 13-16 Aralık | Eşik ayarı (kural eşikleri için yapılmadı, bkz. §5), saldırı türü bazlı yakalama ve yanlış alarm oranı |
| 19 Aralık | İlk uçtan uca sürüm hazır |
| 20-24 Aralık | Test yürütme, panel testleri, yük testleri ve `tests/sonuclar.md` |
| 25-28 Aralık | Sonuçların final raporuna işlenmesi |

## 8. Riskler

| Risk | Önlem |
|------|-------|
| Veri seti gecikir | El yapımı pencerelerle birim testlere devam edilir |
| Kilit komutu reddi `status` topic'ine yazılmaz, `failed_cmd_count` hep 0 kalır | Şevval'in hazırladığı PR #3 mesaj sözleşmesi birleştirilmiştir. Elif'in kilit simülatöründe ilgili status mesajını yayınlaması uçtan uca testte doğrulanır |
| Telemetry hata mesajı yanlışlıkla başarısız komut sayılır | PR #24 kapsamında telemetry `result:error` mesajının `failed_cmd_count` değerini artırmadığı test edilir |
| İki meşru yönetici aynı cihaza komut gönderdiğinde spoofed_id alarmı oluşur | Ayrı normal trafik senaryosuyla test edilir ve mevcut özellik setinin sınırlılığı olarak raporlanır |
| Payload içindeki farklı device_id doğrudan tespit edilemez | Mevcut spoofed_id kuralının unique_clients özelliğine dayandığı açıkça belirtilir |
| 50 cihaz bilgisayara ağır gelir | 20 cihazda kalınır, nedeni raporda yazılır |
| Yanlış alarm oranı yüksek çıkar | Kural eşikleri ve ML eşiği eğitim/doğrulama verisi üzerinde ayarlanır |
| ML modelinin eski sahte veriyle eğitilmesi nedeniyle normal trafikte yanlış alarm gözlenmiştir (Ö3) | Ceren (#23), modeli gerçek `dataset/windows_labeled.csv` dosyasındaki normal eğitim pencereleriyle yeniden eğitir; yanlış alarm oranı bağımsız test verisinde tekrar ölçülür. |
| Pencere yapısı ve servis gecikmeleri nedeniyle tespit süresi 10 saniyeyi aşar | Pencere ve servis gecikmeleri ölçülür, başarısız sonuçlar raporlanır |
| Dengesiz veri seti doğruluk değerini yanıltıcı hale getirir | Recall, precision, F1 ve FPR birlikte değerlendirilir |
| Eğitim ve test verileri arasında veri sızıntısı oluşur | Zaman ve saldırı oturumu bazlı ayrım uygulanır |

## 9. Test sonuçlarının raporlanması

Test sonuçları 20-24 Aralık tarihlerinde `tests/sonuclar.md` dosyasına işlenir.

| Test ID | Senaryo | Beklenen sonuç | Gerçekleşen sonuç | Durum | Açıklama |
|---------|---------|----------------|-------------------|-------|----------|
| T-01 | Test sırasında doldurulacak | - | - | Bekliyor | - |

Sonuç raporunda aşağıdaki bilgiler bulunur:

- Birim testlerin başarılı ve başarısız test sayıları.
- Beş saldırı türünün ayrı ayrı tespit sonuçları.
- Karışıklık matrisi.
- Accuracy, recall, precision, F1 ve FPR değerleri.
- Yalnız kural, yalnız ML ve hibrit yöntem karşılaştırması.
- Her saldırının tespit süresi ve beş değerlendirme turunun sonuçları; flood ek deneme turu ayrıca belirtilir.
- Eşik ayarı öncesi ve sonrası değerler.
- Normal trafik ve iki meşru yönetici senaryosu sonuçları.
- Panel test sonuçları.
- 20 ve mümkünse 50 cihazlık yük testi sonuçları.
- Karşılanamayan hedefler ve sistemin bilinen sınırlılıkları.

Henüz yürütülmemiş testler başarılı olarak işaretlenmez. Tüm sonuçlar gerçek ölçümlere dayanır.
