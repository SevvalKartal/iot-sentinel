# Veri seti kaydedici

Collector'ın ürettiği pencereleri etiketleyip `dataset/windows_labeled.csv` dosyasına yazar.
Simülatör ayrı çalışır, bu araç sadece dinleyip kaydeder. Sütunlar: collector'ın 14 özelliği
+ `label` (`normal` / `attack`) + `attack_type` (`normal` ya da saldırı türü).
Bu biçim, `ml/fake_windows.py` çıktısıyla aynıdır, yani Ceren modeli doğrudan bu dosyayla
eğitebilir (`label == "normal"` satırları).

## Kullanım (repo kökünden, broker çalışırken)

Normal trafik, saldırı yokken (simülatörü normal modda çalıştır):

    python -m dataset.record --label normal --seconds 900

Saldırı: önce simülatörde saldırıyı başlat, sonra kaydediciyi çalıştır. Kayıt bitince
kaydediciyi durdur, sonra saldırıyı kapat. `--target` hedef cihazdır, sadece onun pencereleri
"attack" olur, diğer cihazlar "normal" etiketlenir.

    python -m dataset.record --label attack --attack-type flood --target temp-01 --seconds 240
    python -m dataset.record --label attack --attack-type value_spoof --target temp-02 --seconds 240
    python -m dataset.record --label attack --attack-type unauthorized_cmd --target lock-01 --seconds 240
    python -m dataset.record --label attack --attack-type brute_force --target lock-01 --seconds 240
    python -m dataset.record --label attack --attack-type spoofed_id --target lock-02 --seconds 240

(`--target` değerleri örnek, kendi cihaz kimliklerini yaz.) Ctrl+C ile durdurursan o ana
kadar yazılanlar dosyada kalır. Özet ve eksik kontrolü:

    python -m dataset.summary

## Dikkat edilecekler

- **İlk 10 sn atılır** (`--warmup`). Pencere tamponu henüz dolmadığı için bu pencerelerde
  mesaj sayısı olduğundan düşük çıkar, modeli yanıltır.
- **Normal veri çeşitli olmalı:** kilitlere meşru admin komutları, iki farklı meşru admin
  istemcisi, ölçüm değerlerinde doğal dalgalanma. Model sadece normalle eğitildiği için
  burada görmediği her şeye anomali der.
- **Hedef sayılar (öneri):** normal en az ~300 pencere (cihaz başına ~15 dk = ~180 pencere),
  her saldırı türü için hedef cihazda en az ~30 pencere (~3-4 dk).
- **Yetkisiz saldırılar** (`unauthorized_cmd`, `brute_force`) admin-* olmayan `client_id`
  ile yapılmalı ki kilit `denied` yazsın ve `failed_cmd_count` artsın (docs/contracts.md).
- Aynı dosyaya eklemeli yazar; sütunlar uyuşmuyorsa durur. Veriyi baştan almak için dosyayı
  sil ya da `--out` ile başka isim ver.
- Dosya adı issue #7'deki gibi `windows_labeled.csv`. Test planı (tests/plan.md) farklı isim
  kullanıyorsa Birce ile tek isimde anlaşın.
