# Test Sonuçları (ara rapor)

> Durum: ara rapor. Ölçülmeyen her şey "Bekliyor" yazılıdır ve başarılı sayılmaz (plan.md §9). Bekleyen testler §8'dedir; yürütüldükçe bu dosya güncellenir.
> Hazırlayan: Birce Oğuz · Tarih: 2026-12-20 · İlgili issue: #9, #36

## 1. Özet: hedefler

| Hedef | Koşul | Ölçüm | Durum |
|---|---|---|---|
| Ö1 Doğruluk | ≥ %95 | Kurallar %100,00; ML / Hibrit(OR) %97,67 | Karşılandı (pencere bazlı, offline) |
| Ö2 Duyarlılık (recall) | ≥ %90 | Hepsi %100 | Karşılandı (offline) |
| Ö3 Yanlış alarm (FPR) | ≤ %5 | Kurallar %0; ML / Hibrit(OR) %2,70 | Karşılandı (offline) |
| Ö4 Tespit süresi | ≤ 10 sn (rapordaki daha sıkı ölçüt: ortalama ≤ 5 sn) | Canlı, yalnız kurallar: 25/25 tur, tür ortalamaları 1,6–4,0 sn, en uzun 5,8 sn (§7a). Canlı, hibrit (ML + k=3): 24/25 tur ölçüldü (spoofed_id'de 1 tur ölçülemedi), tür ortalamaları 1,7–4,9 sn, en uzun 6,1 sn (§7b) | Karşılandı; spoofed_id ortalaması §7b'de 4,9 sn (4 tur, 1 tur ölçülemedi), temiz kurulumla yeniden ölçümde (§7c) 3,6 sn (5/5 tur, en uzun 5,5 sn) (bilinen 5 tür; yalnız-ML senaryosu ölçülmedi) |
| Ö5 Saldırı türü | 5 türün tamamı | Offline: 5/5 tür recall 1,000. Canlı: 5/5 türde alarm üretildi, ilk alarmın tür etiketi yalnız kural ölçümünde 21/25, hibrit ölçümde 18/25 turda doğru | Karşılandı (etiket doğruluğu kısmi, §7a, §7b) |
| Ö6 F1 | ≥ %90 | Kurallar %100; ML / Hibrit(OR) %92,06 | Karşılandı (offline) |

Ö4 notu: `tests/plan.md` ve güvenlik gereksinimleri belgesi hedefi "≤ 10 sn", proje raporu "ortalama ≤ 5 sn" olarak yazıyor. Yalnız kural ölçümünde her türün ortalaması 5 sn'nin altında; hibrit ölçümde de öyle, ancak spoofed_id'nin 4,9 sn'lik ortalaması 4 turdan hesaplandı (1 tur ölçülemedi) ve 5 sn sınırına çok yakın. Tek tek turlarda 5 sn'yi aşan değerler yalnız kural ölçümünde 5,8 sn (spoofed_id), hibrit ölçümde 5,5 sn (flood) ve 6,1 sn (spoofed_id); hepsi 10 sn sınırının içinde.

## 2. Yöntem ve veri

- Veri: `dataset/windows_labeled.csv`; pencere 10 sn, adım 5 sn (veriden ölçüldü: tüm cihazlarda 5,00 sn), 20 cihaz.
- Bölme (`ml/splits.py`): her cihazın normal pencereleri zamana göre %60 eğitim / %20 doğrulama / %20 test (PURGE=2). Saldırı pencereleri yalnızca testte.
- Test kümesi: 1668 normal + 261 saldırı = 1929 pencere.
- Medium + high = alarm, low = normal.
- ML eşiği doğrulama (validation) normal skorlarının `TARGET_FPR` kantilinden seçilir. Eşik test saldırılarına bakılarak seçilmedi.
- Tekrar üretim: `python -m ml.train`, `python -m ml.evaluate`, `python -m ml.sweep`, `python -m ml.analyze`.

## 3. Birim testler

| ID | Senaryo | Beklenen | Gerçekleşen | Durum |
|---|---|---|---|---|
| T-01 | `python -m pytest -q` (main + PR #39) | Tümü geçer | 106 passed, 1 warning (httpx deprecation, zararsız) | Geçti |
| T-02 | `tests/test_rules.py` (5 saldırı türü + normal) | 20 test geçer | 20 passed | Geçti |
| T-03 | `tests/test_integration.py`: Collector → Rules → Decision (PR #39) | 11 test geçer | 11 passed | Geçti |

T-03 kapsamı: normal trafik (low, sink'e gitmez), 5 saldırı türü (kural → medium), kural + ML → high, yalnız ML → medium (`attack_type` boş), cihaz izolasyonu, iki meşru admin (bilinen `spoofed_id` yanlış alarmı). ML bu testte sahte fonksiyonla temsil edilir; MQTT broker kullanılmaz.

## 4. Yapılandırma karşılaştırması (test kümesi, eşik: hedef FPR 0,05)

| Yapılandırma | TN | FP | FN | TP | Doğruluk | Precision | Recall | F1 | FPR |
|---|---|---|---|---|---|---|---|---|---|
| Yalnız kurallar | 1668 | 0 | 0 | 261 | %100,00 | %100,00 | %100,00 | %100,00 | %0,00 |
| Yalnız ML | 1623 | 45 | 0 | 261 | %97,67 | %85,29 | %100,00 | %92,06 | %2,70 |
| Hibrit (OR) | 1623 | 45 | 0 | 261 | %97,67 | %85,29 | %100,00 | %92,06 | %2,70 |
| Hibrit (AND) | 1668 | 0 | 0 | 261 | %100,00 | %100,00 | %100,00 | %100,00 | %0,00 |

Yorum: Bu veride hibrit (OR), kurallardan daha iyi değil; ML eklenince yalnızca 45 yanlış alarm geldi. Plan beklentisinin tersi, açıkça raporlanmalı (bkz. §9).

## 5. Saldırı türüne göre recall (test)

| Tür | Pencere | Kurallar | ML | Hibrit (OR) |
|---|---|---|---|---|
| flood | 61 | 1,000 | 1,000 | 1,000 |
| value_spoof | 50 | 1,000 | 1,000 | 1,000 |
| unauthorized_cmd | 50 | 1,000 | 1,000 | 1,000 |
| brute_force | 50 | 1,000 | 1,000 | 1,000 |
| spoofed_id | 50 | 1,000 | 1,000 | 1,000 |

Kurallar doğrulama normal verisinde 0/1628 yanlış alarm verdi.

## 6. Eşik taraması (#36), test kümesi, eşikler doğrulamadan

| Hedef FPR | Eşik | Test FPR | Recall | Yanlış alarm penceresi / gün |
|---|---|---|---|---|
| 0,001 | -0,274 | %0,30 | 0,000 | 1036 |
| 0,005 | -0,261 | %0,36 | 0,000 | 1243 |
| 0,010 | -0,250 | %0,54 | 0,000 | 1865 |
| 0,020 | -0,224 | %1,62 | 0,153 | 5594 |
| 0,030 | -0,208 | %2,04 | 0,736 | 7045 |
| 0,035 | -0,132 | %2,28 | 1,000 | 7873 |
| 0,040 | -0,110 | %2,46 | 1,000 | 8495 |
| 0,045 | -0,104 | %2,58 | 1,000 | 8909 |
| 0,050 | -0,100 | %2,70 | 1,000 | 9324 |

- 0,030 ile 0,035 arasında recall uçurumu var (0,030'da flood recall 0).
- Yalnız eşik düşürmek yanlış alarmı en fazla yaklaşık %9–16 azaltıyor. Tek başına yeterli değil.
- Karar: eşik hedefi 0,05'te kaldı (`ml/config.yaml` değişmedi). 0,04 yanlış alarm penceresini yalnızca 45 → 41, k=1 olayını 29 → 25 azaltıyor; k=2 ve k=3'te iki eşik aynı sonucu veriyor. Asıl azalma ardışık pencere kuralından geliyor (§7).
- Uyarı: günlük değerler ~7 dk'lık test normal verisinden (cihaz başına 1668 pencere toplam) ekstrapolasyondur, kaba tahmindir.

## 7. Ardışık pencere kuralı (karar: k=3, PR #41)

ML-tek alarmların (kural sessiz) aynı cihazda k ardışık pencere sürmesi şartı. Offline hesap, `python -m ml.analyze`, test normali (k bu tabloya bakılarak seçildi):

| k | Yanlış alarm olayı | Olay/gün (kaba) | Yakalanan saldırı bölümü | Ek gecikme |
|---|---|---|---|---|
| 1 | 29 | 6005 | 26/26 | 0 sn |
| 2 | 16 | 3313 | 26/26 | 5 sn |
| 3 | 0 | 0 | 26/26 | 10 sn |

Bağımsız kontrol (`python -m ml.analyze`, bölüm 5): doğrulama normali her cihazda zamana göre ikiye bölündü. Eşik ilk yarıdan seçildi (774 pencere, eşik -0,1072); yanlış alarm olayları ikinci yarıda sayıldı (774 pencere, cihaz başına ~3,2 dk; ML yanlış alarm penceresi 26, FPR %3,36). Bu sayım ne eşiğin seçildiği veriyle ne de k'nin seçildiği test verisiyle aynıdır. Doğrulamada saldırı penceresi olmadığından yakalama burada ölçülemez.

| k | Yanlış alarm olayı | Olay/gün (kaba) | En uzun seri |
|---|---|---|---|
| 1 | 17 | 7586 | 2 |
| 2 | 9 | 4016 | 2 |
| 3 | 0 | 0 | 2 |

Karşılaştırma için (bağımsız değil; `python -m ml.analyze`, bölüm 5'in ikinci tablosu): aynı kural, eşiğin seçildiği tam doğrulama verisinde (1628 pencere) k=1: 52, k=2: 27, k=3: 2 olay verdi; en uzun seri 4 pencere.

Sonuç: k=3 her üç kümede yanlış alarm olayını büyük oranda azaltıyor (test 29 → 0, bağımsız yarı 17 → 0, tam doğrulama 52 → 2). Ancak örnekler kısa (cihaz başına 3–7 dk) ve tam doğrulamada 4 pencerelik bir seri görüldüğü için "k=3 ile sıfır yanlış alarm" genellenemez; uzun normal trafik ölçümü (T-13) gerekli.

Canlı karşılaştırma (Şevval, 23.12.2026 ~18:05–18:10): `docker-compose` simülatörü (`--devices 20`: 10 temp, 5 lock, 5 hvac), saldırı başlatılmadı. Aynı broker trafiği üzerinde üç `decision.service` süreci aynı anda çalıştı (`--ml-confirm 1`, `2`, `3`), eşik 0,05; 5 dk, tek koşu. Sayılan: logdaki `"risk_level": "medium"` satırları, yani birleştirilmiş olay değil pencere sayısı. Bu yüzden offline olay sayılarıyla birebir kıyaslanamaz; yalnız yön tutarlıdır.

| k | `medium` pencere (5 dk, saldırısız) |
|---|---|
| 1 | 37 |
| 2 | 15 |
| 3 | 0 |

Gözlem: 10 sn pencere / 5 sn adımla tek bir olay iki ardışık pencereye düştüğü için k=2 tek olaylık yanlış alarmları süzemiyor; k=3 süzüyor (PR #41'deki canlı kontrolle aynı). Sınırlama: tek koşu, kısa süre, simülatör trafiği.

Karar (Şevval, #36): k=3, eşik hedefi 0,05. Ek gecikme yalnız-ML alarm için ~10 sn (k−1 = 2 pencere × 5 sn); kural alarmı etkilenmez, gecikmesiz kalır. Uygulama: `decision.service --ml-confirm 3` (PR #41); `docker-compose.yml`'deki decision komutu `--ml-confirm 3` ile çalışıyor (#45).

Yanlış alarmlar cihazlara eşit dağılmıyor: toplam 45 FP'nin en az 23'ü lock cihazlarında (lock-04: 10/86, lock-02: 6/76, lock-01: 4/66, lock-03: 3). Cihaz tipine göre ayrı ML modeli denenebilir.

## 7a. Canlı tespit süresi (Ö4), 2026-12-20

Kurulum: `docker compose up -d --build` (broker, api, decision, simulator 20 cihaz, panel), `main` dalının #37 (decision döngüsünün sabit adıma alınması) birleşmeden önceki hâli (80ebc61), 20 cihaz normal trafikte. #37 sonrası ölçüm tekrarlanmadı; döngü zamanlaması değiştiği için süreler biraz farklı çıkabilir. Her tür için 5 tur, `--duration 30`, turlar arası 20 sn. Süre = `labels.csv` `start_epoch` ile hedef cihazın `events` tablosundaki ilk `medium`/`high` olayın `ts` değeri farkı (`docs/olc_tespit_suresi.py`).

**Önemli:** Docker imajında `ml/model.joblib` yok, bu yüzden `decision` servisi yalnızca kural motoruyla çalıştı (tüm olaylarda `ml_score` 0,0). Bu ölçüm kural katmanının sonucudur, hibritin değil.

| Tür | Hedef | Tur | Tespit | Ort (sn) | Min | Max | Durum |
|---|---|---|---|---|---|---|---|
| flood | temp-01 | 5 | 5/5 | 3,6 | 2,1 | 5,1 | Geçti |
| value_spoof | temp-02 | 5 | 5/5 | 1,6 | 0,0 | 3,6 | Geçti |
| unauthorized_cmd | lock-01 | 5 | 5/5 | 2,5 | 0,6 | 4,1 | Geçti |
| brute_force | lock-01 | 5 | 5/5 | 3,3 | 1,2 | 4,5 | Geçti |
| spoofed_id | lock-02 | 5 | 5/5 | 4,0 | 1,7 | 5,8 | Geçti |

Notlar:
- Olay zamanı saniye çözünürlüklü; ölçüm ±1 sn hassasiyetinde. 0,0 sn değeri, olayın saniyesinin saldırı başlangıcıyla aynı saniyeye düşmesinden gelir.
- İlk alarmın tür etiketi 4/25 turda saldırı türünden farklı: unauthorized_cmd'nin 1 turunda `spoofed_id`, brute_force'un 3 turunda `unauthorized_cmd` (sonraki alarmlarda `brute_force`). Saldırı yine tespit edildi (Ö4 sağlanıyor), ama ilk alarmın tür etiketi her zaman doğru değil. Tür doğruluğu turun tüm alarmları üzerinden ayrıca incelenmedi.
- API en fazla 100 olay döndürüyor; üç türde sonuç 100 olaya ulaştı. En eski turların ilk alarmı kesilmiş olabilir; bu durumda süre olduğundan uzun görünür (ölçüm kötümser yönde).
- Hedef cihaz başına tek cihaz denendi (örn. brute_force/unauthorized_cmd yalnız lock-01).

## 7b. Canlı tespit süresi (Ö4), hibrit: ML + k=3, 2026-12-23

Kurulum: `main` (d8bfe1e: #37 sabit adım, #38 imajda ML eğitimi, #41 + #45 `--ml-confirm 3`), `docker compose up -d --build`, 20 cihaz normal trafikte. Decision loglarında `ml_score` sıfırdan farklı; tek pencerelik ML şüpheleri "ML şüphesi 1/3" mesajıyla `low` kalıyor. Her tür için 5 tur, `--duration 30`; API en fazla 100 olay döndürdüğü için her turdan 12 sn sonra ayrı ölçüldü. Süre yöntemi §7a ile aynı (`docs/olc_tespit_suresi.py`).

| Tür | Hedef | Tur | Tespit | Ort (sn) | Min | Max | İlk alarm türü doğru | Durum |
|---|---|---|---|---|---|---|---|---|
| flood | temp-01 | 5 | 5/5 | 3,0 | 1,1 | 5,5 | 5/5 | Geçti |
| value_spoof | temp-02 | 5 | 5/5 | 3,5 | 2,4 | 4,6 | 5/5 | Geçti |
| unauthorized_cmd | lock-01 | 5 | 5/5 | 1,7 | 0,1 | 4,5 | 3/5 | Geçti |
| brute_force | lock-01 | 5 | 5/5 | 2,8 | 1,7 | 3,9 | 1/5 | Geçti |
| spoofed_id | lock-02 | 5 | 4/5 (1 tur ölçülemedi) | 4,9 (4 tur) | 3,9 | 6,1 | 4/5 | Geçti (4 tur; bkz. not) |

Notlar:
- 25 turun 24'ünde ilk alarm `high` (kural + ML). Kural isabeti olan pencerede ML anomalisi k beklemeden onaylandığı için k=3 bilinen 5 saldırı türünün tespit süresini uzatmadı; süreler yalnız-kural ölçümüyle (§7a) aynı düzeyde.
- spoofed_id 2. tur: ilk alarm 0,6 sn'de `medium`, `attack_type` boş, yani yalnız-ML. k=3 ile yalnız-ML alarm en erken ~10 sn sonra verilebildiği için bu alarm o turun saldırısına ait olamaz (önceki turun kalıntısı ya da lock-02'de ML yanlış alarmı). Bu tur ölçülemedi ve tabloda dışarıda bırakıldı: spoofed_id için ort 4,9 sn, min 3,9, max 6,1 yalnız kalan 4 turdan hesaplandı. O turda kuralın ilk alarm zamanı bu çıktıdan okunamadı; o tur 4,9 sn'den çok uzunsa (yaklaşık 5,4 sn üzeri) 5 turluk ortalama 5 sn'yi aşardı, bu yüzden bu koşuda spoofed_id'nin "ortalama ≤ 5 sn" ölçütünü karşıladığı kesin söylenemez. Yeniden ölçüm §7c'de yapıldı (spoofed_id 5/5 tur, ort 3,6 sn).
- İlk alarmın tür etiketi 7/25 turda saldırı türünden farklı: unauthorized_cmd'nin 2 turunda `spoofed_id`, brute_force'un 4 turunda `unauthorized_cmd`, spoofed_id'nin 1 turunda boş (ölçülemeyen tur).
- API sınırı kontrolü: her ölçümde "100 olay" uyarısı çıktı. Ölçüm sonunda en yeni 100 `medium`/`high` olay 18:17:34Z–18:27:54Z (~10 dk) aralığını kapsıyordu; bir tur ~45 sn sürdüğü için turların ilk alarmları bu sınırın içinde kaldı.
- Saldırısız bekleme: son saldırıdan sonraki ~3 dk'da (18:27:54Z sonrası) 20 cihazın hiçbirinde `medium`/`high` olay oluşmadı. Süre kısa; uzun normal trafik ölçümü (T-13) yine gerekli.
- Yalnız-ML alarmın ~10 sn ek gecikmesi (k−1 = 2 pencere × 5 sn) bu ölçümde gözlenmedi, çünkü 5 saldırı türünün hepsi kural tarafından da yakalanıyor. Kuralın tanımadığı bir saldırıda tespit süresine bu ~10 sn eklenir ve toplam 10 sn'yi aşabilir; bu senaryo canlı ölçülmedi.
- Her tür tek hedef cihazla denendi.

## 7c. Uçtan uca demo ölçümü (#19), hibrit: ML + k=3, 2026-12-25

Kurulum: `main` (c457261; kod d8bfe1e ile aynı, aradaki fark yalnız belgeler), temiz veritabanıyla (`docker compose down -v`, ardından `docker compose up -d`) başlatılmış yığın: broker, api, decision (`--ml-confirm 3`), simulator (20 cihaz), panel; normal trafikte. Saldırılar bilgisayardan `python -m attacks.<tür> --target <cihaz> --duration 30` ile verildi, her saldırıdan sonra 40 sn beklendi. Süre yöntemi §7a ve §7b ile aynı (`docs/olc_tespit_suresi.py`, ±1 sn). Ölçümü Şevval yaptı (§7b'den bağımsız bir koşu); API'nin 100 olay sınırı uyarısı çıkmadı.

| Tür | Hedef | Tur | Tespit | Ort (sn) | Min | Max | İlk alarm türü doğru | Durum |
|---|---|---|---|---|---|---|---|---|
| flood | temp-01 | 1 | 1/1 | 1,5 | 1,5 | 1,5 | 1/1 | Geçti |
| value_spoof | temp-02 | 1 | 1/1 | 4,8 | 4,8 | 4,8 | 1/1 | Geçti |
| unauthorized_cmd | lock-01 | 1 | 1/1 | 4,1 | 4,1 | 4,1 | 1/1 | Geçti |
| brute_force | lock-01 | 1 | 1/1 | 3,4 | 3,4 | 3,4 | 0/1 | Geçti |
| spoofed_id | lock-02 | 5 | 5/5 | 3,6 | 2,5 | 5,5 | 5/5 | Geçti |

Notlar:
- 9 turun hepsi tespit edildi ve hepsinde ilk alarm `high` (kural + ML).
- spoofed_id 5 turda ayrı ayrı 2,8 / 5,5 / 3,8 / 3,2 / 2,5 sn; ortalama 3,6 sn, "ortalama ≤ 5 sn" ölçütünü karşılıyor. Bu, §7b'de ölçülemeyen turu doldurmaz (farklı bir koşu); aynı hedefle yapılan bağımsız bir yeniden ölçümdür.
- Diğer dört türün her biri tek turdur; bu değerler ortalama değil tek gözlemdir (1,5–4,8 sn).
- brute_force'un ilk alarmı `unauthorized_cmd` etiketli geldi; §7a ve §7b'deki davranışla tutarlı.
- Yalnız-ML alarmın ~10 sn ek gecikmesi bu ölçümde de gözlenmedi, çünkü 5 saldırı türünün hepsi kural tarafından da yakalanıyor.
- Panelde her saldırıdan sonra alarmlar için ekran görüntüleri alındı (rapora eklenecek, depoda tutulmuyor).
- Bulgu (yalnız-ML yanlış alarm, k=3 açıkken): temiz kurulumdan sonraki ilk ~25 sn'de temp-10 için 4 yalnız-ML `medium` olay üretildi (panelde "bilinmeyen (ML)"), sonraki ~7 dk'da yeni `medium` olmadı. `decision.service` açılıştaki ilk pencereleri atmıyor (`dataset/record.py` ise ilk 10 sn'yi atıyor); olayların nedeni bu mu, incelenmedi.
- Ek gözlem (2026-12-30, ayrı bir açılış, aynı yapılandırma): yalnız-ML `medium` olay sayısı 12 (13:27Z'ye kadar), kart 13:28Z'de 15 gösterdi. 12 değeri 12:40Z–13:27Z (~47 dk) için API'den tek tek okundu: temp-03 5, temp-01 3, temp-07, temp-08, temp-09 ve temp-10 1'er; ilki açılıştan ~3 dk sonra, hepsinde kural skoru 0. 15 değeri 13:28Z civarında paneldeki "Orta Risk" kartından okundu; kart açılıştan beri kaydedilen tüm `medium` olayları sayar. Aradaki 3 olayın cihazı ve kural skoru kaydedilmedi. Veritabanı ~13:33Z'de P9 için silindiğinden (`down -v`) silme anındaki son sayı bilinmiyor. Bu sürede aralıklı saldırılar da verildi (lock-01'e 1 brute_force, temp-01'e 4 flood); kaydı alınan 12 olayın hiçbiri saldırı sürerken oluşmadı, ama koşu saldırısız olmadığı için T-13 yerine geçmez. k=3'ün canlıda yalnız-ML yanlış alarmı tamamen bitirmediğini gösterir. Neden incelenmedi.

## 8. Bekleyen testler

| ID | Senaryo | Beklenen | Durum |
|---|---|---|---|
| T-10 | Collector → Rules → Decision entegrasyon testi | Pencere → olay (low/medium/high) | Geçti (T-03) |
| T-11 | Ö4 canlı tespit süresi, kurallar (ML'siz): 5 tür × 5 tur | Ortalama/min/max ≤ 10 sn | Geçti (§7a) |
| T-11b | Ö4 canlı tespit süresi, hibrit (ML + k=3): 5 tür × 5 tur | Ortalama/min/max ≤ 10 sn | Geçti (§7b; spoofed_id'de 1 tur ölçülemedi); yeniden ölçüm §7c'de yapıldı (spoofed_id 5/5 tur) |
| T-12 | Flood ek deneme turu | Plan §ek tur | Bekliyor |
| T-13 | Normal trafik testi (yalnız normal, 20 cihaz) | Yanlış alarm sayısı raporlanır | Yapıldı: 5 dk canlı, saldırısız, k=1/2/3 karşılaştırması (§7). Uzun ölçüm yapıldı (2026-12-30, k=3, 61,9 dk): 11 yalnız-ML `medium`, 0 `high` (6 dizi, ayrıntı aşağıda) |
| T-14 | İki meşru admin senaryosu | `spoofed_id` yanlış alarmı (bilinen sınırlama) | Birim düzeyinde doğrulandı (T-03); canlı ölçüm Bekliyor |
| T-15 | Panel manuel testleri P1–P9 | Hepsi geçer | Geçti: 9/9 (2026-12-30, ayrıntı aşağıda) |
| T-16 | Yük testi 20 cihaz (mümkünse 50) | Gecikme/kayıp raporlanır | Kısmen: 20 cihazda CPU ve bellek ölçüldü (aşağıda); bu koşuda pencere üretim süresi, uçtan uca gecikme ve mesaj kaybı ölçülmedi. 50 cihaz: yapılmadı |
| T-17 | Eşik/k kararı sonrası yeniden ölçüm (önce/sonra) | Karar tablosu güncellenir | Offline (§6–§7) ve canlı (§7b, `--ml-confirm 3`) yapıldı |
| T-18 | Uçtan uca demo (#19): temiz kurulum, 5 saldırı türü, panel ekran görüntüleri | 5 türün tamamı tespit edilir ve panelde görünür | Tespit Geçti (§7c); ekran görüntüleri alındı; panel manuel testleri P1–P9 Geçti (T-15) |
| T-19 | ML tahmin süresi, tek pencere (plan §4.7) | < 50 ms | Geçti: ort 14,10 ms, p95 21,06 ms (decision konteyneri, aşağıda) |

### T-13: uzun normal trafik ölçümü (2026-12-30)

Kurulum: temiz veritabanı (`docker compose down -v`, `docker compose up -d`), 20 cihaz (10 temp, 5 lock, 5 hvac), `--ml-confirm 3`. Süre: açılıştan (13:33:57Z) son okumaya (14:35:51Z) kadar 61,9 dk, tek koşu. Olaylar `GET /api/events` ve `GET /api/stats` ile okundu. Saatler UTC.

| Ölçüm | Değer |
|---|---|
| `medium` olay | 11 (hepsi yalnız-ML: kural skoru 0, saldırı türü boş) |
| `high` olay | 0 |
| Dizi (aynı cihazda ~5 sn arayla ardışık olaylar tek sayılır) | 6 |
| İşlenen pencere (`--all` ile API'ye yazılan toplam olay, ölçüm) | 14836 |
| Beklenen pencere (TAHMİN: 20 cihaz × süre / 5 sn) | ~14857 |

| Dizi | Zaman | Cihaz | Olay | ML skoru | Önceki diziden sonra (dk) |
|---|---|---|---|---|---|
| 1 | 13:42:49Z, 13:42:54Z | temp-08 | 2 | 0,1084 / 0,1376 | 8,9 (açılıştan) |
| 2 | 13:51:09Z | temp-03 | 1 | 0,1331 | 8,2 |
| 3 | 13:52:54Z, 13:52:59Z, 13:53:04Z | temp-04 | 3 | 0,1083 / 0,1022 / 0,1047 | 1,8 |
| 4 | 14:07:39Z | temp-01 | 1 | 0,1454 | 14,6 |
| 5 | 14:30:59Z | temp-05 | 1 | 0,1035 | 23,3 |
| 6 | 14:35:08Z, 14:35:13Z, 14:35:18Z | temp-03 | 3 | 0,1074 / 0,1604 / 0,1012 | 4,2 |

- Cihaza göre olay: temp-03 4, temp-04 3, temp-08 2, temp-01 1, temp-05 1. lock ve hvac cihazlarında olay yok.
- Bu sürede saldırı verilmedi: son saldırı 13:14:12Z'de, veritabanı silinmeden önce bitti; broker bağlantı kaydında `attack-*` istemcisi yok ve hiçbir olayda kural tetiklenmedi. Bu yüzden 11 olayın tamamı yanlış alarmdır.
- Konteynerler ölçüm boyunca yeniden başlamadı.
- k=3 ile kısa canlı ölçümde (§7, 5 dk) ve offline testte 0 olan yalnız-ML yanlış alarm, uzun ölçümde sıfır değil. Kural katmanı yanlış alarm üretmedi.
- Sınırlama: tek koşu, simülatör trafiği. Alarmların neden yalnız temp cihazlarında çıktığı incelenmedi.

### T-15: panel manuel testleri (2026-12-30)

Testleri Şevval panelde elle yaptı (`docker compose up -d`, 20 cihaz, `--ml-confirm 3`). Saatler UTC. Alarmlar temp-01'e verilen flood ile üretildi (60 sn ve 120 sn'lik iki tur, `--no-label`).

| No | Test | Sonuç | Gözlem |
|---|---|---|---|
| P1 | Paneli açma | Geçti | Yeşil bağlantı noktası; kartlar 20 cihaz / 9415 olay / 8 orta / 84 yüksek; grafik toplamı 92 = 8 + 84 |
| P2 | Normal cihaz trafiği | Geçti | 20 cihaz, türleri adlarıyla aynı; Son Görülme 13:06:10Z → 13:06:50Z ilerledi |
| P3 | Saldırı başlatma | Geçti | temp-01 flood alarmı panelde göründü |
| P4 | Risk seviyesi | Geçti | Düşük / Orta / Yüksek filtrelerinde yalnız ilgili seviye (low / medium / high) listelendi |
| P5 | Saldırı türü | Geçti | Yüksek Risk filtresinde en üst satır `flood` |
| P6 | Yalnız ML anomalisi | Geçti | Orta Risk filtresinde 9 satır; hepsi "bilinmeyen (ML)", medium, kural skoru 0 |
| P7 | Cihaz ve zaman | Geçti | Aynı satırda temp-01, 2026-12-30T13:14:19Z |
| P8 | Yeni alarm oluşması | Geçti | Sayfa yenilenmeden 10 yeni flood satırı (13:12:49Z–13:13:34Z); yüksek risk 65 → 75, toplam olay 7835 → 8035 |
| P9 | Alarm bulunmaması | Geçti | `docker compose down -v` sonrası açılışta orta 0, yüksek 0, toplam olay 76; grafik "Gösterilecek olay bulunmuyor.", tablo "Bu filtreye uygun olay bulunamadı." |

### T-16: kaynak kullanımı, 20 cihaz (2026-12-30)

Ortam: yerel Docker Desktop (Windows 11, 16 CPU, 7,4 GiB bellek); sonuçlar başka donanıma taşınamaz. `docker stats --no-stream` ~30 sn arayla 3 kez alındı, tabloda 3 örneğin ortalaması var. Flood: temp-01, ~20 mesaj/sn, üç örnek de saldırı sürerken alındı. "Sayaç": konteynerin cgroup `cpu.stat` kullanım farkının süreye oranı (saldırısız 31 sn, flood 64 sn). %100 = 1 çekirdek.

| Servis | CPU saldırısız | CPU flood | Sayaç saldırısız | Sayaç flood | Bellek saldırısız (MiB) | Bellek flood (MiB) |
|---|---|---|---|---|---|---|
| broker | %0,13 | %0,76 | %1,37 | %1,58 | 9,6 | 9,7 |
| api | %0,28 | %9,85 | %8,21 | %8,51 | 63,5 | 63,6 |
| decision | %10,32 | %0,94 | %7,21 | %10,94 | 132,0 | 168,5 |
| simulator | %0,44 | %0,65 | %0,60 | %0,54 | 23,1 | 22,5 |
| panel | %0,00 | %0,00 | %0,11 | %0,06 | 13,5 | 14,0 |

- `docker stats` CPU değeri anlıktır; decision ve api 5 sn'de bir kısa süre yüklendiği için 3 örneğin ortalaması rastlantıya bağlıdır (decision saldırısız örnekleri: %30,86 / %0,07 / %0,04). CPU için sayaç sütunları esas alınmalıdır.
- decision bellek artışı flood'a bağlanamaz: saldırı bittikten sonra da 168,8 MiB idi ve iki ölçüm arasında aynı konteynerde ölçüm betikleri çalıştırıldı.

### T-19: ML tahmin süresi (2026-12-30)

`ml.predict`, `windows_labeled.csv`'deki ilk normal pencereyle (temp-06) art arda 1000 kez çağrıldı; sistem 20 cihazla çalışıyordu. Model yüklemesini içeren ilk çağrı hariçtir.

| Ortam | Ort (ms) | p95 (ms) | Max (ms) | İlk çağrı (ms) |
|---|---|---|---|---|
| decision konteyneri (Python 3.12) | 14,10 | 21,06 | 41,28 | 1850,7 |
| Windows (Python 3.14) | 14,29 | 20,22 | 44,20 | 1869,7 |

## 9. Karşılanmayan hedefler ve sınırlamalar

- Ö4 kural katmanı (§7a) ve hibrit (ML + k=3, §7b) için canlı ölçüldü. Kuralın tanımadığı bir saldırı senaryosu olmadığından yalnız-ML alarmın ~10 sn ek gecikmesi canlı ölçülmedi.
- Canlı ölçümde ilk alarmın tür etiketi yalnız kural ölçümünde 4/25, hibrit ölçümde 7/25 turda yanlıştı (§7a, §7b); en sık hata brute_force'un `unauthorized_cmd` olarak etiketlenmesi.
- Kuralların %100'ü beklenen bir sonuç: saldırılar kendi yazdığımız belirgin senaryolar ve kurallar bunlara göre yazıldı. Gerçek dünyadaki başarıyı temsil etmez.
- ML'in asıl değeri (bilinmeyen saldırılar) bu veri setiyle ölçülemiyor; tüm saldırı türleri kurallarca da yakalanıyor.
- Hibrit (OR) bu veride tek başına kurallardan iyi değil; yanlış alarm ekliyor.
- Test normal verisi kısa (~7 dk/cihaz); günlük yanlış alarm değerleri kaba ekstrapolasyon.
- Yanlış alarmlar lock cihazlarında yoğunlaşıyor.
- `spoofed_id` kuralı, iki meşru admin aynı anda bağlanırsa yanlış alarm verir (bilinen sınırlama).
- `ml/model.joblib` gitignore'da; Docker imajında model derleme sırasında `RUN python -m ml.train` ile eğitiliyor (#38).
- Saldırı pencereleri yalnızca test kümesinde var; doğrulama kümesinde saldırı yok. Eşik doğrulama normal verisinden seçilse de, hangi hedef FPR'nin ve hangi k değerinin saldırıları kaçırmadığına test kümesine bakılarak karar verildi (§6–§7). Bu seçim, test kümesinden bağımsız bir saldırı verisiyle doğrulanamadı; bu yüzden §6–§7'deki recall değerleri iyimser olabilir. Yanlış alarm tarafı ise doğrulama normalinde bağımsız olarak kontrol edildi (§7).
- k=3, ML'in 3 pencereden kısa süren (tek ya da iki pencerelik) gerçek bir anomalisini de süzer: kural motorunun yakalamadığı kısa süreli bir saldırı alarm üretmez. Kural motorunun tanıdığı 5 saldırı türü bundan etkilenmez.
- k=3 ile yalnız-ML alarm ~10 sn geç verilir; pencerenin dolma süresi de eklenince kuralın tanımadığı bir saldırıda tespit 10 sn'yi aşabilir (canlı Ö4 ölçümlerindeki saldırıların hepsi kural tarafından yakalandı).
