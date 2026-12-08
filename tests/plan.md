# Test Planı (IoT Sentinel)

Hazırlayan: Birce Oğuz
Kapsam: MQTT tabanlı sanal fabrikada hibrit anomali tespiti (kural tabanlı + Isolation Forest)
Bu plan Tasarım raporuna girer. Sonuçlar 20-24 Aralık'ta `tests/sonuclar.md` dosyasına işlenir.

## 1. Amaç

Sistemin, hedef ölçütleri karşılayarak saldırıları zamanında tespit ettiğini ve normal trafikte yanlış alarm üretmediğini göstermek.

## 2. Başarı ölçütleri

| No | Ölçüt | Hedef | Ölçen |
|----|-------|-------|-------|
| Ö1 | Doğruluk (accuracy) | en az %95 | `ml/evaluate.py` ve `tests/` |
| Ö2 | Duyarlılık (recall) | en az %90 | `ml/evaluate.py` ve `tests/` |
| Ö3 | Yanlış alarm oranı | en fazla %5 | `ml/evaluate.py` ve `tests/` |
| Ö4 | Tespit süresi | en fazla 5 sn | `dataset/labels.csv` (saldırı başlangıcı) ile `events` tablosundaki ilk kayıt arasındaki fark |
| Ö5 | Saldırı türü sayısı | en az 4 tür tespit | Tür bazlı sonuç tablosu |

Ek hedefler: `ml.predict` tek pencereyi 50 ms altında yanıtlar; sistem 20 cihazla kararlı çalışır (uygunsa 50).

## 3. Test düzeyleri

| Düzey | Ne sınanır | Araç | Sorumlu |
|-------|-----------|------|---------|
| Birim | `rules.evaluate`, `decision.decide`, özellik çıkarımı | `pytest` (`tests/test_rules.py`, `decision/test_decision.py`) | Birce, Şevval |
| Bileşen | Toplayıcı pencere üretimi, `ml.predict`, API uçları | `pytest`, `collector.fake_publisher` | Şevval, Ceren, Abdulsamet |
| Bütünleşik | Toplayıcı, kural motoru, ML ve karar zinciri | `docker compose up` ve saldırı betikleri | Birce, Şevval |
| Başarım | Doğruluk, duyarlılık, yanlış alarm, tespit süresi | `ml/evaluate.py`, `dataset/labels.csv` | Ceren, Birce |
| Yük | 20 ve 50 cihazda gecikme ve kaynak kullanımı | `python -m simulator --temp 10 --lock 5 --hvac 5` | Elif, Abdulsamet |

## 4. Test senaryoları

### 4.1 Kural motoru (birim)

Her kural için en az bir normal ve bir saldırı penceresi el ile yazılır, veri setini beklemeden çalışır.

| Kural | Saldırı penceresi | Beklenen | Normal pencere | Beklenen |
|-------|-------------------|----------|----------------|----------|
| flood | `msg_rate` normalin çok üzerinde | `flood` | `msg_rate` ~0,2 | alarm yok |
| value_spoof | değer 20-30 °C dışı, ani sıçrama veya sabit değer | `value_spoof` | değer 24-25 °C | alarm yok |
| unauthorized_cmd | `failed_cmd_count` 1 veya 2 | `unauthorized_cmd` | `failed_cmd_count` 0 | alarm yok |
| brute_force | `failed_cmd_count` 3 veya üstü (kilit) | `brute_force` | `failed_cmd_count` 0 | alarm yok |
| spoofed_id | `unique_clients` 2 veya üstü | `spoofed_id` | `unique_clients` 1 | alarm yok |

Uç durumlar: eksik alan, NaN değer, sıcaklık sensörüne komut kuralları uygulanmaması, çıktının sözleşmeye uyması (`hit`, `attack_type`, `score`, puan 0-1 arası).

### 4.2 Hibrit karar (birim)

| Kural | ML | Beklenen risk | Beklenen `attack_type` |
|-------|----|---------------|------------------------|
| sessiz | sessiz | düşük | yok |
| tetikli | sessiz | orta | kuralın türü |
| sessiz | anomali | orta | yok (panelde "bilinmeyen") |
| tetikli | anomali | yüksek | kuralın türü |

### 4.3 Uçtan uca (bütünleşik)

Her saldırı betiği çalıştırılır: `python -m attacks.<tür> --target <cihaz> --duration 60`.
Beklenen: `events` tablosunda ilgili cihaz için risk seviyeli kayıt oluşur ve panelde görünür.

| Saldırı | Hedef cihaz | Beklenen tür | Beklenen risk |
|---------|-------------|--------------|---------------|
| flood | temp | flood | orta veya yüksek |
| value_spoof | temp | value_spoof | orta veya yüksek |
| unauthorized_cmd | lock, hvac | unauthorized_cmd | orta veya yüksek |
| brute_force | lock | brute_force | orta veya yüksek |
| spoofed_id | lock, hvac | spoofed_id | orta veya yüksek |

### 4.4 Normal trafik (yanlış alarm)

30 dakikalık normal trafik (`dataset/normal_raw.csv`) hiçbir saldırı olmadan çalıştırılır.
Beklenen: yüksek risk üretilmez; düşük ve orta alarm oranı Ö3'ü aşmaz.

### 4.5 Başarım

1. Etiketli veri seti (`dataset/features.csv`) üzerinde her pencere için sistem kararı ile `label` karşılaştırılır.
2. Karışıklık matrisinden doğruluk, duyarlılık, kesinlik, F1 ve yanlış alarm oranı hesaplanır, saldırı türüne göre ayrı tablo çıkarılır.
3. Üç yapılandırma karşılaştırılır: yalnız kural, yalnız ML, hibrit. Hibritin her ikisinden de iyi olması beklenir.
4. Tespit süresi: `labels.csv` başlangıç zamanı ile ilk alarm zamanı arasındaki fark, her saldırı için beş tekrarın ortalaması alınır.

## 5. Eşik ayarı

Veri seti 12 Aralık'ta paylaşıldıktan sonra `rules/config.yaml` eşikleri 13-16 Aralık'ta ayarlanır.
Her saldırı türü için yakalama ve yanlış alarm oranı not alınır. Ayar, yalnız eğitim bölümünde yapılır; sonuçlar ayrı bir test bölümünde ölçülür.

## 6. Test ortamı

- Docker Compose: broker (Mosquitto 2), simülatör, toplayıcı, karar servisi, API.
- Python 3.11 veya üzeri, `pytest`, `scikit-learn`, `pandas`.
- Sanal cihazlar: önce 20, bilgisayar yeterse 50.
- Veri: normal trafik (6 Aralık), etiketli veri seti (12 Aralık).

## 7. Takvim

| Tarih | İş |
|-------|-----|
| 8-10 Aralık | Test planı (bu belge), kural birim testleri |
| 13-16 Aralık | Eşik ayarı, saldırı türü bazlı yakalama ve yanlış alarm oranı |
| 19 Aralık | İlk uçtan uca sürüm hazır |
| 20-24 Aralık | Test yürütme, `tests/sonuclar.md` |
| 25-28 Aralık | Sonuçların final raporuna işlenmesi |

## 8. Riskler

| Risk | Önlem |
|------|-------|
| Veri seti gecikir | El yapımı pencerelerle birim testler (hazır) |
| Kilit komutu reddi `status` topic'ine yazılmaz, `failed_cmd_count` hep 0 kalır | Elif'in düzeltmesi PR #3'te; uçtan uca testte doğrulanır |
| 50 cihaz bilgisayara ağır gelir | 20 cihazda kalınır, nedeni raporda yazılır |
| Yanlış alarm oranı yüksek çıkar | Eşikler gevşetilir, ML eşiği `ml/config.yaml` içinde ayarlanır |
