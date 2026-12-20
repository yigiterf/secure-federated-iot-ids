# Sıfırdan Öğrenme Rehberi

Bu dosya, hiç ön bilgin olmadığını varsayarak projeyi baştan anlatan bir rehber. Sohbette konuştuklarımızın yazılı hali — sözlü savunmadan önce tekrar okuman için.

---

## Ders 1: Bu proje neyin peşinde? (Federe öğrenme nedir?)

**Senaryo:** 4 hastane var. Her biri kendi bilgisayar ağındaki "kötü" (saldırı) trafiği ile "normal" trafiği ayırt eden bir yapay zekâ modeli eğitmek istiyor. Ama hiçbiri kendi verisini (hangi cihazın ne zaman neyle konuştuğu gibi hassas bilgiler) ne birbirleriyle ne de ortak bir sunucuyla paylaşmak istemiyor.

**Soru:** Veriyi paylaşmadan, 4 hastanenin tecrübesini birleştiren TEK bir ortak model nasıl eğitilir?

**Cevap — Federe Öğrenme (Federated Learning):**
1. Her hastane ("istemci") modeli KENDİ verisiyle, KENDİ bilgisayarında eğitir.
2. Hastane, ham veriyi değil, sadece "modelin öğrendiği sayıları" (ağırlıklar/weights) ortak bir sunucuya gönderir.
3. Sunucu, 4 hastaneden gelen bu sayıları birleştirir (ortalamasını alır — buna **FedAvg** deniyor) ve yeni bir "ortak model" oluşturur, herkese geri yollar.
4. Bu birkaç kez ("tur"/round) tekrarlanır, model gittikçe iyileşir.

Bu projede 4 "istemci" gerçek hastane değil, aynı bilgisayarda açtığımız 4 ayrı program (süreç/process); gerçek bir ağ saldırı veri seti olan **CICIoT2023**'ün kendi paylarını kullanıyorlar.

**Neden bu konuyu "Bilgi Güvenliği" dersinde işliyoruz?** Çünkü federe öğrenmenin kendisi bir güvenlik/gizlilik ÇÖZÜMÜ (ham veri paylaşılmıyor), ama beraberinde YENİ güvenlik soruları getiriyor:
- İstemci-sunucu arasındaki konuşma (model ağırlıkları) başkası tarafından dinlenebilir mi? → **TLS** ile çözülüyor (Ders 2).
- Sunucuya "ben de hastaneyim" diyip sahte biri katılabilir mi? → **Kimlik doğrulama** ile çözülüyor (Ders 8).
- Yetkili bir hastane bilerek kötü/yanlış veriyle eğitim yapıp ortak modeli bozabilir mi? → **Zehirleme saldırısı** (Ders 9) ve buna karşı **savunma** (Ders 10).

---

## Ders 2: TLS nedir?

**Problem:** İki bilgisayar (istemci ↔ sunucu) ağ üzerinden konuşurken, trafiği normalde herkes okuyabilir — bir kartpostal gibi. Bizim projemizde bu trafik model ağırlıklarını taşıyor; biri dinlerse bilgiyi çalabilir ya da araya girip sahte bilgi gönderebilir ("ortadaki adam" / man-in-the-middle saldırısı).

**Çözüm — TLS (Transport Layer Security):** Kartpostalı, sadece alıcının açabileceği kilitli bir zarfa koymak gibi düşün. İki taraf konuşmaya başlamadan önce gizli bir "ortak şifre" üzerinde anlaşıyor (**el sıkışma / handshake**), sonra bütün konuşma bu şifreyle kilitleniyor. Şifreyi bilmeyen biri trafiği yakalasa bile rastgele görünen baytlardan başka bir şey göremiyor.

**Karşındakinin GERÇEKTEN doğru sunucu olduğunu nasıl anlarsın?** **Sertifika** — bir çeşit kimlik kartı. Gerçek hayatta bunu güvenilir bir otorite (CA — Certificate Authority) imzalar. Biz laboratuvar ortamında olduğumuz için kendi kendimizin otoritesi olduk (`scripts/generate_tls_certs.sh`), sunucu sertifikasını onunla imzaladık.

**Kanıtımız (gerçek, Wireshark'la kaydedilmiş):**
1. Şifresiz modda: gRPC servis adı (`/flwr.proto.FlowerService/Join`) ham baytlarda doğrudan okunabiliyordu.
2. TLS modda: her şey "Application Data" (şifreli, anlamsız bayt dizisi).
3. Sahte sertifikayla bağlanma denemesi reddedildi (`CERTIFICATE_VERIFY_FAILED`).

Kanıt dosyası: `captures/evidence.txt`.

---

## Ders 3: Projenin genel mimarisi

### Dosya/Klasör Haritası

| Yer | Ne işe yarıyor |
|---|---|
| `src/model.py` | Yapay zekâ modelinin tanımı — "beynin" kendisi |
| `src/data_prep.py` | Veriyi okur, ölçekler, 4 istemciye böler |
| `src/metrics.py` | Başarı ölçütlerini hesaplayan ortak fonksiyon |
| `src/centralized_train.py` | Aşama A: federe olmayan, "tek yerde" eğitim |
| `src/fl_common.py` | PyTorch ↔ Flower arasında çeviri yapan yardımcı |
| `src/fl_server.py` | Koordinatör sunucu programı |
| `src/fl_client.py` | İstemci (hastane) programı — 4 kere, 4 ayrı süreç |
| `src/auth/` | Kimlik doğrulama (sign_verify, server_auth, network_auth) |
| `src/poisoning.py` | Zehirleme saldırısı fonksiyonu |
| `src/defense.py` | Savunma (FedAvg ve medyan birleştirme) |
| `scripts/` | Sertifika/anahtar üretme, deney çalıştırma, paket yakalama |
| `configs/` | Yetkili istemci listesi |
| `certs/`, `keys/` | TLS sertifikaları ve kimlik doğrulama anahtarları |
| `data/FL_TLS_Ortak_Veri_v1/` | Hocanın verdiği gerçek veri seti |
| `results/` | Tüm deney çıktıları |
| `report/` | Teslim edilecek rapor |

### Bir Federe Eğitim Turunun Hikâyesi

1. **Hazırlık (bir kere):** `generate_tls_certs.sh` ve `generate_client_keys.sh` ile sertifikalar/anahtarlar üretildi.
2. **Sunucu başlar:** `val.csv`/`test.csv`'yi yükler (SADECE sunucuda kalır), birleştirme yöntemine (FedAvg/medyan) karar verir, TLS ile dinlemeye başlar.
3. **4 istemci başlar:** `train.csv`'nin kendi payını alır (IID/Non-IID bölme), varsa zehirleme uygular, TLS ile sunucuya bağlanır.
4. **Her tur:** Sunucu "eğit" der → istemciler 1 epoch eğitip ağırlıkları geri yollar (ham veri DEĞİL) → sunucu ağırlıkları birleştirir → `val.csv` ile değerlendirir → ekrana yazar. 10 kez tekrarlanır.
5. **Son tur:** `test.csv` ile nihai değerlendirme, sonuç `results/experiments/<deney>.json`'a kaydedilir.

---

## Ders 4 ve sonrası: Kod dosyalarını ÇALIŞMA SIRASINA göre okuma

Sıradaki dersler, projeyi sıfırdan çalıştırıyormuş gibi, gerçek sırayla ilerleyecek:

1. **Kurulum script'leri** — `generate_tls_certs.sh`, `generate_client_keys.sh` (sertifika/anahtar üretimi)
2. **Temel yapı taşları** — `model.py`, `data_prep.py`, `metrics.py` (başka her şeyin üzerine kurulduğu dosyalar)
3. **Aşama A** — `centralized_train.py` (en basit, federe olmayan sürüm)
4. **Kimlik doğrulama yapı taşları** — `auth/sign_verify.py`, `auth/server_auth.py`, `auth/network_auth.py`
5. **Zehirleme ve savunma** — `poisoning.py`, `defense.py`
6. **Asıl federe sistem** — `fl_common.py`, `fl_server.py`, `fl_client.py`
7. **Deneyleri çalıştırma ve kanıtlama** — `run_experiment.py`, `aggregate_results.py`, `make_plots.py`, `capture_traffic.sh`, `build_report_pdf.py`

---

## Durak 1 (Kurulum script'leri)

**`generate_tls_certs.sh`:** TLS için "güven zinciri" üretir.
1. `openssl genrsa` ile CA'nın özel anahtarını (`ca.key`) üretir.
2. CA kendi kendini imzalayıp `ca.pem`'i (herkese açık) üretir.
3. Sunucu için ayrı özel anahtar (`server.key`) + imza isteği (CSR) üretir.
4. `subjectAltName = DNS:localhost,IP:127.0.0.1` ekler (modern istemciler CN yerine buna bakıyor).
5. CA, sunucunun CSR'ını imzalayıp `server.pem`'i üretir — artık sunucu "CA onaylı" bir kimliğe sahip.
Özel anahtarlar (`.key`) asla paylaşılmaz/commit edilmez; açık sertifikalar (`.pem`) paylaşılır.

**`generate_client_keys.sh`:** 4 istemci için Ed25519 anahtar çifti üretir (TLS'ten BAĞIMSIZ, amaç kimlik kanıtlamak). Özel anahtar → `keys/` (paylaşılmaz), açık anahtar → `certs/clients/` (sunucuya kaydedilir).

## Durak 2 (Temel yapı taşları)

**`model.py`:** 39 girdi → 64 → 32 → 1 çıktı (logit) yapısında basit bir sinir ağı (`AttackDetectorMLP`). Hem Aşama A'da hem her istemcide AYNEN kullanılıyor (federe öğrenmenin şartı: herkes aynı mimari).

**`data_prep.py`:** `load_official_config` (ayarları okur) → `verify_integrity` (SHA-256 kontrolü) → `load_split` (train/val/test okur+ölçekler) → `partition_iid`/`partition_non_iid` (train'i 4 istemciye böler) → `client_features_labels` (bir istemcinin payını X/y'ye çevirir). Ölçekleme (mean/scale) SABİT, biz hesaplamıyoruz.

**`metrics.py`:** `evaluate_classification(model, X, y)` → Accuracy, Precision, Attack Recall, F1, FPR, karışıklık matrisi hesaplar. Hem merkezi hem federe tarafta AYNI fonksiyon kullanılıyor ki tanım kaymasın.

## Durak 3 (`centralized_train.py`)

Önceki 3 parçayı birleştirip gerçek eğitim yapan ilk program. Döngü: 10 epoch × (128'lik batch'lerle) eğit → her epoch sonunda `val` ile ara kontrol → en sonda `test` ile nihai skor. `loss.backward()`+`optimizer.step()` = modelin "öğrenme" adımı. Bu, E1 deneyinin (merkezi, %99 doğruluk) tam kodu.

## Durak 4 (`auth/` — Kimlik Doğrulama)

Analoji: bir fedai (sunucu), "ben client_1'im" diyen birine inanmıyor, rastgele bir kelimeyi KENDİ imza kalemiyle (özel anahtar) imzalamasını istiyor, imzayı elindeki örnek karta (açık anahtar) göre kontrol ediyor.

- **`sign_verify.py`:** `sign_challenge` (imzala) ve `verify_signature` (imzayı doğrula) — ikisi de openssl'i çağırıyor.
- **`server_auth.py`:** `authenticate_client` — 3 kapı: (1) kayıtlı mı? değilse `UNKNOWN_CLIENT`, (2) yetkisi kaldırılmış mı? ise `REVOKED`, (3) imza tutuyor mu? tutmuyorsa `BAD_SIGNATURE`. Üçü de geçerse KABUL. Bu 3 red sebebi = ödevin istediği 3 negatif test.
- **`network_auth.py`:** Bunu GERÇEK bir TCP soketi üzerinden çalıştırıyor. Sunucu bir portta bekliyor, bağlanan istemciden kimlik alıyor → rastgele challenge gönderiyor (her seferinde farklı, eski imza tekrar kullanılamasın diye) → imzayı alıp `authenticate_client`'a soruyor → ALLOWED/DENIED cevabı dönüyor. İstemci, buradan ALLOWED almadan Flower'ın asıl eğitim bağlantısına HİÇ geçmiyor.

## Durak 5 (`poisoning.py` + `defense.py`)

**`poisoning.py` → `flip_attack_labels_to_benign`:** İstemcinin yerel verisindeki "Saldırı" etiketli kayıtların bir kısmını (`flip_ratio`) rastgele seçip "Normal"a çeviriyor. Kötü niyetli istemci (hep `client_1`) kendi modeline yalan öğretiyor. `seed` aynı kayıtların tekrar seçilmesini garanti ediyor (tekrarlanabilirlik). TLS/kimlik doğrulama bunu engelleyemez çünkü sorun KİMLİKTE değil, VERİDE.

**`defense.py`:**
- `fedavg_aggregate` — normal yöntem: ağırlıklı ORTALAMA.
- `coordinate_median_aggregate` — savunma: ORTANCA (medyan) değer. Analoji: 4 notun biri saçma (0) ise ortalama çok etkilenir, medyan çok daha az etkilenir — çünkü medyan "ortadaki" değere bakar, uç değerlere değil.

## Durak 6 (`fl_common.py`, `fl_client.py`, `fl_server.py`) — Her şeyin birleştiği yer

**`fl_common.py`:** PyTorch format ↔ Flower format çevirici (`get_model_parameters`, `set_model_parameters`).

**`fl_client.py` (4 kopya halinde çalışır):**
- `load_client_data`: train.csv'den kendi payını alır (`partition_iid`/`non_iid`) → zehirliyse `flip_attack_labels_to_benign` uygular → sayısal forma çevirir.
- `AttackDetectorClient.fit`: sunucudan gelen ağırlıkları yükler, 1 epoch kendi verisiyle eğitir, YENİ ağırlıkları + kaç kayıtla eğittiğini geri yollar (ham veri ASLA gitmez).
- `__main__`: önce (varsa) `authenticate_over_network` ile kimlik kapısından geçer (reddedilirse Flower'a hiç bağlanmaz), sonra `start_numpy_client` ile (varsa `--ca-cert` ile TLS üzerinden) sunucuya bağlanır.

**`fl_server.py`:**
- `MedianStrategy`: Flower'ın `FedAvg`'ını miras alıp sadece birleştirme adımını `coordinate_median_aggregate` ile değiştirir.
- `make_evaluate_fn`: EN KRİTİK fonksiyon — sunucu, `val.csv`'yi (her tur) ve `test.csv`'yi (son tur) KENDİSİ yükleyip değerlendiriyor (istemci-taraflı sonuçlara güvenilmiyor, ödev şartı). Son tur sonucu `results/experiments/*.json`'a kaydediliyor.
- `__main__`: (varsa) `start_auth_server_background` ile kimlik kapısını arka planda açar, TLS sertifikalarını okur, `start_server` ile dinlemeye başlar.

(Devamı: Durak 7 — Deneyleri çalıştırma ve kanıtlama.)
