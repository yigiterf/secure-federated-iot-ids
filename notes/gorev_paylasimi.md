# Görev Paylaşımı — 3 Kişilik Grup Çalışması

Bu proje 3 kişi arasında, ödevin kendi aşama yapısına (A, B/C, C2, D, E) sadık kalarak, **mantıksal olarak bütün** 3 parçaya bölündü. Herkes kendi parçasını derinlemesine öğrenecek, ama sözlü savunmada "genel akışı" da bilmesi gerektiği için önce ortak bir temel okuma var.

**Yük dengesi (gerçek kod satırı sayısına göre, `wc -l` ile ölçüldü):** Kişi 1 — 633 satır, Kişi 2 — 679 satır, Kişi 3 — 640 satır (toplam 1952 satır arasında en fazla ~%7 fark; rapor eksikleri tamamlanırken eklenen script'lerle yeniden ölçüldü). İlk bölüşümde Kişi 3 (federe sistem + saldırı/savunma + TÜM deney orkestrasyonu) Kişi 1'in neredeyse 3 katı yük taşıyordu; `aggregate_results.py`, `make_plots.py` ve `build_report_pdf.py` (sonuç analizi/raporlama — "veri" temasına Kişi 1'in işine daha yakın) Kişi 3'ten Kişi 1'e taşınarak dengelendi.

## Herkesin önce okuması gereken (ortak temel)

Kendi parçanıza geçmeden önce, 3 kişi de şunları okumalı — bunlar olmadan kendi parçanız da havada kalır:

1. [`00_proje_ozeti_ve_terimler.md`](00_proje_ozeti_ve_terimler.md) — proje ne, neden var, temel terimler (federe öğrenme, TLS, FedAvg, IID/Non-IID, label flipping) sözlüğü.
2. [`10_sifirdan_ogrenme_rehberi.md`](10_sifirdan_ogrenme_rehberi.md) — projenin baştan sona, dosya dosya, çalışma sırasına göre anlatımı (7 durak). Bu dosya sözlü savunma için en önemli referans.

Bunları okuduktan sonra, aşağıdaki kendi bölümünüze geçin.

---

## 👤 Kişi 1 — Veri, Merkezi Model ve Sonuç Analizi (Aşama A + raporlama)

**Ne öğreneceksin:** Veri setinin nereden geldiğini, nasıl hazırlandığını/bölündüğünü, "federe olmayan" referans modelin (E1) nasıl eğitildiğini, ve 25 deneyin ham sonuçlarının nasıl tabloya/grafiğe/PDF'e dönüştürüldüğünü.

### Sorumlu olduğun dosyalar
| Dosya | Ne işe yarıyor |
|---|---|
| `src/model.py` | Yapay zekâ modelinin mimarisi (39→64→32→1 MLP) |
| `src/data_prep.py` | Veri yükleme, bütünlük doğrulama, ölçekleme, istemcilere bölme (IID/Non-IID) |
| `src/metrics.py` | Accuracy/Precision/Attack Recall/F1/FPR hesaplama |
| `src/centralized_train.py` | Aşama A: merkezi (tek bilgisayarda) eğitim — E1 deneyinin kodu |
| `scripts/aggregate_results.py` | 25 deney sonucunu (JSON) toplayıp ortalama±std tablosu üreten script |
| `scripts/make_plots.py` | Log ve sonuç dosyalarından grafik üretir (tüm deneyler için karışıklık matrisi ve tur eğrileri dahil) |
| `scripts/build_report_pdf.py` | Raporu Markdown'dan PDF'e çeviren script |
| `data/FL_TLS_Ortak_Veri_v1/` | Hocanın verdiği gerçek veri paketi (README, ortak_yapilandirma.json, train/val/test.csv) |

### İlgili notlar
- [`03_asama_a_implementasyon.md`](03_asama_a_implementasyon.md)
- [`05_gercek_veri_ve_deneyler.md`](05_gercek_veri_ve_deneyler.md) (özellikle veri/bölme kısmı)
- [`06_deney_sonuclari_ve_rapor.md`](06_deney_sonuclari_ve_rapor.md) (özellikle toplama/grafik/PDF kısmı)
- `10_sifirdan_ogrenme_rehberi.md` içindeki **Durak 2**, **Durak 3** ve **Durak 7**'nin ilk yarısı

### Öğrenmen gereken kavramlar
CSV formatı, train/val/test ayrımı, z-skor ölçekleme (ve neden yeniden hesaplanmadığı), ağırlık (weight) kavramı, epoch/batch/loss/optimizer, Adam, BCEWithLogitsLoss, Accuracy/Precision/Recall/F1/FPR'ın ne anlama geldiği, karışıklık matrisi, IID vs Non-IID bölme, ortalama±standart sapma ile tekrarlanabilirlik, regex ile log ayrıştırma mantığı.

### Sözlü savunmada anlatabilmen gerekenler
- Veri setinin kaynağı (CICIoT2023) ve hocanın verdiği ortak örneklemin yapısı (50.000 kayıt, %80/10/10 bölme).
- `partition_iid`/`partition_non_iid` fonksiyonlarının tam olarak ne yaptığı ve neden çakışmasız/tam kullanım garantisi olduğu.
- E1'in (merkezi model) neden var olduğu — diğer tüm federe deneylerin karşılaştırıldığı referans noktası budur.
- E1 sonucu: Accuracy 0.9902, Attack Recall 0.9820, FPR 0.0016.
- 25 deneyin farklı tohumlarının (`_seed42/43/44`) nasıl gruplanıp ortalama±std'ye dönüştürüldüğü, grafiklerin hangi veriden (log satırlarından) üretildiği.

### Canlı gösterebileceğin komutlar
```bash
python -m src.centralized_train
python scripts/aggregate_results.py
python scripts/make_plots.py
```

---

## 👤 Kişi 2 — Ağ Güvenliği: TLS ve Kimlik Doğrulama (Aşama C, C2)

**Ne öğreneceksin:** İstemci-sunucu iletişiminin nasıl şifrelendiğini, sunucunun istemcileri nasıl doğruladığını ve bunların gerçek ağ trafiğiyle nasıl kanıtlandığını.

### Sorumlu olduğun dosyalar
| Dosya | Ne işe yarıyor |
|---|---|
| `scripts/generate_tls_certs.sh` | CA + sunucu TLS sertifikası üretimi |
| `scripts/generate_client_keys.sh` | 4 istemci için Ed25519 anahtar çifti üretimi |
| `src/auth/sign_verify.py` | İmzalama/imza doğrulama (openssl sarmalayıcı) |
| `src/auth/server_auth.py` | Yetkili istemci kaydı + kabul/red kararı |
| `src/auth/network_auth.py` | Kimlik doğrulamasını gerçek bir TCP soketi üzerinden yapan kapı |
| `scripts/test_auth.py` | 4 pozitif + 3 negatif kimlik doğrulama testi (izole) |
| `scripts/test_network_auth.py` | Aynı testler, gerçek TCP soketi üzerinden |
| `scripts/test_tls_rejection.sh` | Yanlış sertifikayla bağlantının reddedildiğini kanıtlayan test |
| `scripts/capture_traffic.sh` | Wireshark/tshark ile şifresiz vs TLS paket yakalama (`ROUNDS=10` ile tam deney uzunluğunda) |
| `scripts/test_auth_fl_clients.sh` | 3 negatif kimlik senaryosunu gerçek `fl_server`/`fl_client` süreçleriyle çalıştırıp istemci çıktısı + sunucu günlüğü üretir |

### İlgili notlar
- [`01_asama_c2_auth_implementasyon.md`](01_asama_c2_auth_implementasyon.md)
- [`04_asama_b_c_implementasyon.md`](04_asama_b_c_implementasyon.md) (TLS kısmı)
- `10_sifirdan_ogrenme_rehberi.md` içindeki **Durak 1** ve **Durak 4**

### Öğrenmen gereken kavramlar
Şifreleme/TLS el sıkışması, sertifika/CA (Certificate Authority), kendi kendine imzalı sertifika, Ed25519 imzalama, challenge-response kimlik doğrulama, gRPC/HTTP2/Protobuf'un "yapısal okunabilirliği" ile şifrelemenin farkı, Wireshark/tshark paket analizi.

### Sözlü savunmada anlatabilmen gerekenler
- CA + sunucu sertifikası nasıl üretildi, neden kendi kendine imzalı bir CA kullandık.
- Kimlik doğrulama protokolünün tam akışı (challenge gönder → imzala → doğrula → ALLOWED/DENIED).
- 3 negatif test senaryosunun (kayıtsız istemci, yanlış anahtar, yetkisi kaldırılmış istemci) her birinin neden reddedildiği.
- Wireshark kanıtı: şifresiz modda gRPC servis adının ham baytlarda okunabildiğini, TLS modda her şeyin "Application Data" (opak) olduğunu gösterebilmek.
- TLS'in NEYİ koruduğunu, NEYİ korumadığını (bkz. Kişi 3'teki zehirleme konusu) net ayırt edebilmek.

### Canlı gösterebileceğin komutlar
```bash
./scripts/generate_tls_certs.sh
./scripts/generate_client_keys.sh
python scripts/test_auth.py
python scripts/test_network_auth.py
./scripts/test_tls_rejection.sh
./scripts/test_auth_fl_clients.sh
./scripts/capture_traffic.sh tls
ROUNDS=10 ./scripts/capture_traffic.sh tls   # veri miktarı ölçümü için
```

---

## 👤 Kişi 3 — Federe Sistem, Saldırı/Savunma ve Deneyler (Aşama B, D, E)

**Ne öğreneceksin:** 1 sunucu + 4 istemcinin gerçekte nasıl bir araya geldiğini, bir istemcinin modeli nasıl zehirleyebildiğini, buna karşı savunmanın nasıl çalıştığını ve tüm deney matrisinin nasıl otomatik çalıştırıldığını.

### Sorumlu olduğun dosyalar
| Dosya | Ne işe yarıyor |
|---|---|
| `src/fl_common.py` | PyTorch ↔ Flower format çevirici |
| `src/fl_server.py` | Koordinatör sunucu (FedAvg/medyan, merkezi değerlendirme) |
| `src/fl_client.py` | İstemci süreci (4 kopya) |
| `src/poisoning.py` | Etiket çevirme (label flipping) saldırısı |
| `src/defense.py` | FedAvg ve coordinate-wise medyan toplulaştırma |
| `scripts/run_experiment.py` | E2-E6 deney matrisini (25 koşu) otomatik çalıştıran orkestratör |
| `scripts/measure_network.py` | Ağ/işletim ölçümleri: pcap'ten gönderilen/alınan veri miktarı, loglardan çalışma süresi, kuramsal model boyutuyla karşılaştırma |
| `results/` | Tüm deney çıktıları (JSON sonuçlar, loglar) |

### İlgili notlar
- [`02_asama_d_e_implementasyon.md`](02_asama_d_e_implementasyon.md)
- [`04_asama_b_c_implementasyon.md`](04_asama_b_c_implementasyon.md) (Flower kısmı)
- `10_sifirdan_ogrenme_rehberi.md` içindeki **Durak 5** ve **Durak 6**

### Öğrenmen gereken kavramlar
Federe öğrenme turu (fit → aggregate_fit → evaluate_fn döngüsü), FedAvg vs coordinate-wise medyan, label flipping saldırısı ve neden "sulandığı" (dilution), merkezi (sunucu-taraflı) değerlendirmenin neden şart olduğu, ayrı süreç (subprocess) kavramı, ortalama±std ile tekrarlanabilirlik.

### Sözlü savunmada anlatabilmen gerekenler
- Bir federe turun tam akışı: sunucu "eğit" der → istemciler 1 epoch eğitir → ağırlıklar toplanır (FedAvg/medyan) → sunucu `val.csv` ile puanlar.
- Neden zehirlemenin (4 istemciden 1'i, %100 oranında bile) etkisinin çok küçük kaldığı (3 dürüst istemcinin ortalamayı/medyanı baskılaması).
- Medyan savunmasının FedAvg'den farkı ve neden daha dayanıklı olduğu.
- 25 deneyin (`run_experiment.py matrix`) nasıl otomatik, ayrı süreçler olarak çalıştırıldığı (sonuçların tabloya/grafiğe dönüştürülmesi Kişi 1'in işi — ama sonuç JSON'larının nereden geldiğini sen üretiyorsun).
- Ağ/işletim ölçümleri: 10 turda ≈770-790 KiB yük/yön (4.673 parametre × 4 bayt = 18,3 KiB × aktarım sayısına ~%5 yakın), TLS'in toplam trafiğe etkisi %+1,6, FedAvg ≈ medyan süre (18,8 vs 17,3 sn).

### Canlı gösterebileceğin komutlar
```bash
./scripts/test_fl_local.sh --tls
python scripts/run_experiment.py run --name demo --distribution iid --tls --seed 42
python scripts/measure_network.py
```

---

## Son not

Sözlü savunmada hoca bir kişiye diğer kısımla ilgili de soru sorabilir — bu yüzden **herkes en azından `10_sifirdan_ogrenme_rehberi.md`'deki genel akışı** bilmeli, kendi derinlemesine uzmanlığınız kendi bölümünüzde olsun.
