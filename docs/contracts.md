# Ortak sözleşmeler (taslak)

Değişiklik gerekirse önce grupta konuşulur, sonra PR ile bu dosya güncellenir.

## 1. MQTT topic'leri
`<tip>`: `temp`, `lock`, `hvac` · `<id>`: `temp-01`, `lock-03` gibi.

| Topic | Yön | Açıklama |
| --- | --- | --- |
| `factory/<tip>/<id>/telemetry` | cihaz -> broker | Ölçüm veya durum (sıcaklık 5 sn'de bir) |
| `factory/<tip>/<id>/command` | yönetim -> cihaz | Komut (`unlock`, `lock`, `set_speed`) |
| `factory/<tip>/<id>/status` | cihaz -> broker | Komuta yanıt, durum bildirimi |

## 2. Mesaj biçimi (JSON, UTF-8, zaman ISO 8601 UTC)
```json
{"device_id": "temp-01", "type": "temp", "ts": "2026-12-05T10:00:00Z", "seq": 128, "value": 24.3, "unit": "C"}
{"device_id": "lock-02", "type": "lock", "ts": "2026-12-05T10:00:03Z", "client_id": "admin-1", "cmd": "unlock"}
```
Reddedilen komutlarda cihaz `status` topic'ine `"result": "denied"` içeren bir mesaj yayınlar:
```json
{"device_id": "lock-02", "type": "lock", "ts": "2026-12-05T10:00:04Z", "client_id": "intruder-1", "result": "denied"}
```

Collector `failed_cmd_count` değerini bu mesajlardan hesaplar.

## 3. Saldırı etiketleri (`attack_type`; normal trafik: `normal`)
| Etiket | Hedef cihaz | Anlam |
| --- | --- | --- |
| `flood` | temp | Mesaj yağmuru |
| `value_spoof` | temp | 20-30 °C dışı veya ani sıçrama, sabit değer |
| `unauthorized_cmd` | lock, hvac | Yetkisiz istemciden komut |
| `brute_force` | lock | Tekrarlanan hatalı kimlik/komut denemesi |
| `spoofed_id` | hvac, lock | Başka cihazın kimliğiyle yayın |

## 4. Özellik penceresi
Collector her cihaz için 10 sn'lik kayan pencere üretir. Kural motoru ve ML aynı sözlüğü alır.

`device_id, window_start, msg_count, msg_rate, value_mean, value_std, value_min, value_max, value_delta_max, interval_mean, interval_std, cmd_count, unique_clients, failed_cmd_count`

Veri setinde ayrıca `label` (`normal` veya saldırı etiketi) bulunur. Sütunlar genişletilebilir, çıkarılamaz.

## 5. Python fonksiyon imzaları
```python
rules.evaluate(window: dict) -> dict   # {"hit": bool, "attack_type": str | None, "score": float}
ml.predict(window: dict) -> dict       # {"anomaly": bool, "score": float}
decision.decide(rule: dict, ml: dict) -> dict  # {"risk_level": "low"|"medium"|"high", "attack_type": str | None}
```

ML modülünün `score` değeri `-decision_function` olarak verilir: yüksek değer daha anormal demektir. `anomaly` ise `decision_function` değeri `ml/config.yaml`'daki eşiğin altındaysa `true` olur. Eşik doğrulama kümesindeki normal pencerelerden seçilir, test verisine bakılmaz.

İlk karar kuralı: yalnız kural tetiklenirse orta; yalnız ML anomali derse orta; ikisi de derse yüksek; ikisi de sessizse düşük.

## 6. Veri tabanı ve API (SQLite, `data/sentinel.db`)
| Tablo | Sütunlar |
| --- | --- |
| `devices` | id, type, first_seen, last_seen |
| `events` | id, ts, device_id, attack_type, rule_score, ml_score, risk_level, message |

| Uç | Açıklama |
| --- | --- |
| `GET /api/health` | Servis ayakta mı |
| `GET /api/devices` | Cihaz listesi ve son görülme |
| `GET /api/events?since=&risk=` | Olay listesi, süzülür |
| `POST /api/events` | `decision` servisi olay yazar |
| `GET /api/stats` | Risk seviyesine göre sayılar |

Ortam değişkenleri: `MQTT_HOST=broker`, `MQTT_PORT=1883`, `API_URL=http://api:8000`, `DB_PATH=/data/sentinel.db`.
