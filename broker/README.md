# broker

Mosquitto (eclipse-mosquitto:2), port 1883. Yapilandirma: `mosquitto.conf`.

## Calistirma

Proje kokunden:

    docker compose up -d broker      # arka planda baslat
    docker compose logs -f broker    # loglari izle (Ctrl+C cikar)
    docker compose restart broker    # mosquitto.conf degisince
    docker compose down              # durdur

Docker Desktop acik olmali.

## Kontrol

Broker acikken baska bir terminalde:

    python -m collector.main

`[collector] broker'a baglandi (Success)` yazisi gorulmeli.

## Tasarim notu

Broker anonim baglantiya aciktir (`allow_anonymous true`). Yetkisiz komut
saldirilari cihaz katmaninda yakalanir: simulator, `admin-` ile baslamayan
`client_id` icin `{"result": "denied"}` yayinlar. Broker seviyesinde
kimlik dogrulama ve ACL gercek ortam icin onerilir, prototipte kapsam disidir.