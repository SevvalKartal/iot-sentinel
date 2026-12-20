# IoT Sentinel

MQTT tabanlı IoT ağlarında hibrit (kural tabanlı + Isolation Forest) anomali tespiti.
ESOGÜ Bilgisayar Mühendisliği, Tasarım Süreçleri dersi dönem projesi.

## Ekip ve bileşen sahipleri

| Üye | Bileşen (klasör) |
| --- | --- |
| Şevval Kartal | `docs/`, `collector/`, `decision/` |
| Elif Özgür | `broker/`, `simulator/`, `attacks/`, `dataset/` |
| Birce Oğuz | `rules/`, `tests/` |
| Ceren Kökten | `ml/` |
| Abdulsamet Özkanlı | `api/`, `panel/`, `docker-compose.yml` |

## Kurulum

1. Git, Docker Desktop, Python 3.11+ kurulu olmalı.
2. `git clone <repo-linki>` ve klasöre gir.
3. `python -m venv .venv` sonra sanal ortamı aç (Windows: `.venv\Scripts\activate`, macOS/Linux: `source .venv/bin/activate`).
4. `pip install -r requirements.txt`
5. Test: `docker compose up broker` (Mosquitto 1883 portunda başlamalı).

## Çalışma kuralları

- `main` dalına doğrudan push yok; her iş issue + dal + pull request (PR).
- Dal adı: `feat/<klasör>-<kısa-ad>`. Commit mesajı İngilizce: `feat:`, `fix:`, `docs:`.
- Yalnızca kendi klasöründe çalış. Ortak dosyalar (`docs/contracts.md`, `docker-compose.yml`, `requirements.txt`) için önce sahibine haber ver.
- Ortak sözleşmeler: `docs/contracts.md`.

### ML modeli
`ml/model.joblib` git'te tutulmaz. ML ile çalıştırmadan önce modeli eğitin:

    python -m ml.train
    python -m ml.evaluate