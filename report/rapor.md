# Şifreli İletişim Kullanan Federe Öğrenme Tabanlı Saldırı Tespiti

**Bilgi Güvenliğinin Temelleri — Dönem Ödevi**

---

## 1. Amaç ve Senaryo

Bu çalışmada, birbirinden bağımsız dört kurumun kendi IoT ağ trafiği kayıtlarını birbirine (ve koordinatör sunucuya) göstermeden, federe öğrenme (federated learning) yöntemiyle ortak bir saldırı tespit modeli eğitmesi senaryosu uygulanmıştır. İstemci-sunucu iletişimi TLS ile şifrelenmiş, sunucu yalnızca önceden kayıtlı istemcilerin bağlantısını kabul edecek şekilde kimlik doğrulaması eklenmiş; ardından yetkili bir istemcinin kasıtlı veri zehirlemesinin (label flipping) ortak model üzerindeki etkisi ölçülmüş ve buna karşı bir savunma yöntemi değerlendirilmiştir.

## 2. Tehdit Modeli

**Varsayımlar:**

- Koordinatör sunucu dürüst fakat meraklıdır (honest-but-curious): protokolü doğru uygular, ancak eline geçen veriyi inceleyebilir. Bu yüzden istemciler ham veri değil, yalnızca model ağırlıklarını gönderir.
- Doğrulama (`val.csv`) ve test (`test.csv`) kümeleri yalnızca koordinatör sunucuda tutulur; istemcilere hiçbir zaman dağıtılmaz ve eğitimde kullanılmaz. Bu, hem federe öğrenmenin veri paylaşmama ilkesiyle hem de ödevin "test kümesine model/savunma seçimi için başvurulmaz" şartıyla uyumludur.
- Ağ üzerindeki bir saldırgan (man-in-the-middle), şifresiz iletişimde trafiği dinleyebilir; TLS bu saldırıya karşı savunma sağlar.
- Kayıtsız bir taraf (5. bir "istemci" veya yetkisi kaldırılmış eski bir istemci), sunucuya bağlanıp eğitime katılmaya çalışabilir; istemci kimlik doğrulaması bunu engeller.
- **Yetkili** bir istemci (client_1), kimlik doğrulamasını geçmiş olsa bile kötü niyetli olabilir: kendi yerel eğitim verisindeki etiketleri kasıtlı olarak bozabilir (label flipping). Bu saldırı türü, TLS ve kimlik doğrulamasının kapsamı DIŞINDADIR — ikisi de "kimin konuştuğunu" ve "konuşmanın dinlenemediğini" garanti eder, "ne söylediğinin doğru olup olmadığını" değil.

**Kapsam dışı:** Sunucunun kötü niyetli olması, istemciler arası yan kanal saldırıları, model çıkarım (model inversion) saldırıları.

## 3. Sistem Mimarisi

```
        ┌──────────────────────────┐
        │     Koordinatör Sunucu   │  (Flower sunucusu)
        │  - FedAvg / medyan       │
        │  - val.csv / test.csv    │  (yalnızca burada)
        │  - TLS sertifikası       │
        └─────────────┬────────────┘
           TLS 1.2/1.3 │ (4 ayrı bağlantı)
     ┌────────┬────────┼────────┬────────┐
 İstemci1  İstemci2 İstemci3 İstemci4
 (train.csv'nin kendi payı, ayrı süreçler)
```

- **Model:** MLP, giriş boyutu 39 (özellik sayısı), gizli katmanlar 64 ve 32 nöron (ReLU), çıkışta tek logit, `BCEWithLogitsLoss`.
- **Çatı:** Flower (flwr==1.44.0), `flwr.client.NumPyClient` / `flwr.server.strategy.FedAvg` tabanlı.
- **TLS:** Kendi kendine imzalı CA (`certs/ca.pem`) + sunucu sertifikası (`certs/server.pem`), TLS 1.2/1.3.
- **Kimlik doğrulama:** Her istemci için ayrı Ed25519 anahtar çifti; sunucu, challenge-signature doğrulamasıyla yalnızca kayıtlı 4 istemciyi kabul eder (bkz. Bölüm 6).

## 4. Veri Seti ve Ön İşleme

- **Kaynak:** CICIoT2023 (MERGED_CSV), dersin ortak paylaştığı örneklem (`FL_TLS_Ortak_Veri_v1`).
- **Boyut:** 50.000 kayıt (25.000 Normal / 25.000 Saldırı), seed 42 ile iadesiz rastgele örneklenmiş.
- **Bölme:** Etikete göre tabakalı %80/%10/%10 (train 40.000 / val 5.000 / test 5.000), sabit ve tüm deneylerde ortak.
- **Ön işleme:** 39 özellik, z-skor standardizasyonu — ortalama/ölçek değerleri **yalnızca train bölümünden** hesaplanmış ve sabitlenmiştir (`ortak_yapilandirma.json`); hiçbir deneyde yeniden hesaplanmamıştır. Bu, gerçek bir federe kurulumda sızıntı olmadan ortak ölçekleme nasıl elde edilir sorusuna da işaret eder (bkz. Bölüm 9).
- **İstemcilere bölme:** Yalnızca `train.csv` (40.000 kayıt) istemcilere bölünür.
  - **IID:** 4 istemciye eşit pay (5.000 Normal + 5.000 Saldırı/istemci).
  - **Non-IID:** İstemci başına normal oranı %20/%40/%60/%80 (föydeki örnek oranlar), her istemci yine 10.000 kayıt.

*(Tablo: istemci başına kayıt/sınıf sayıları — bkz. Bölüm 5, Tablo 2.)*

## 5. Deney Düzeni ve Sonuçlar

### 5.1 E1 — Merkezi (federe olmayan) temel model

| Metrik | Değer |
|---|---:|
| Accuracy | 0.9902 |
| Precision | 0.9984 |
| Attack Recall | 0.9820 |
| F1 | 0.9901 |
| FPR | 0.0016 |
| Eğitim süresi | 1.71 sn (10 epoch, CPU) |

Karışıklık matrisi (test, 5.000 kayıt): 2496 doğru Normal, 4 yanlış Saldırı (FP), 45 kaçırılan Saldırı (FN), 2455 doğru Saldırı. Tüm deneylerin karışıklık matrisleri Bölüm 5.6'dadır.


### 5.2 E2-E4 — Federe öğrenme (şifresiz / TLS, IID / Non-IID)

| Deney | n(tohum) | Accuracy | Precision | Attack Recall | F1 | FPR |
|---|---:|---:|---:|---:|---:|---:|
| E2 (şifresiz, IID) | 1 | 0.9904 | 0.9992 | 0.9816 | 0.9903 | 0.0008 |
| E3 (TLS, IID) | 3 | 0.9901 ± 0.0004 | 0.9986 ± 0.0008 | 0.9816 ± 0.0000 | 0.9900 ± 0.0004 | 0.0013 ± 0.0008 |
| E4 (TLS, Non-IID) | 3 | 0.9903 ± 0.0001 | 0.9989 ± 0.0002 | 0.9816 ± 0.0000 | 0.9902 ± 0.0001 | 0.0011 ± 0.0002 |

E2 ile E3 arasındaki (şifresiz vs. TLS) fark ölçüm hassasiyeti düzeyinde — beklenen sonuç, çünkü TLS yalnızca iletişimi şifreler, öğrenme algoritmasını değiştirmez. E3 (IID) ile E4 (Non-IID) arasındaki fark da ihmal edilebilir düzeyde: veri setindeki sınıflar görece ayrışabilir olduğu için dağılım dengesizliği bu deneyde performansı belirgin şekilde etkilememiştir (bkz. Bölüm 7-iv).

### 5.3 İstemci Veri Dağılımı Tablosu (Tablo 2)

**IID** (her istemci 10.000 kayıt, 5.000/5.000):

| İstemci | Normal | Saldırı | Toplam |
|---:|---:|---:|---:|
| 1 | 5.000 | 5.000 | 10.000 |
| 2 | 5.000 | 5.000 | 10.000 |
| 3 | 5.000 | 5.000 | 10.000 |
| 4 | 5.000 | 5.000 | 10.000 |

**Non-IID** (föydeki örnek oranlar, her istemci yine 10.000 kayıt):

| İstemci | Normal oranı | Normal | Saldırı | Toplam |
|---:|---:|---:|---:|---:|
| 1 | %20 | 2.000 | 8.000 | 10.000 |
| 2 | %40 | 4.000 | 6.000 | 10.000 |
| 3 | %60 | 6.000 | 4.000 | 10.000 |
| 4 | %80 | 8.000 | 2.000 | 10.000 |

Her iki bölme de `src/data_prep.py`'deki `partition_iid`/`partition_non_iid` fonksiyonlarıyla üretilmiş ve 40.000 kaydın tamamının, hiçbir çakışma olmadan, tam olarak bu sayılarla kullanıldığı doğrulanmıştır.

### 5.4 E5 — Zehirleme Saldırısı (label flipping)

| Etiket değiştirme oranı | n(tohum) | Accuracy | Precision | Attack Recall | F1 | FPR |
|---:|---:|---:|---:|---:|---:|---:|
| %30 | 3 | 0.9905 ± 0.0002 | 0.9996 ± 0.0000 | 0.9813 ± 0.0004 | 0.9904 ± 0.0002 | 0.0004 ± 0.0000 |
| %60 | 3 | 0.9905 ± 0.0002 | 0.9996 ± 0.0000 | 0.9813 ± 0.0004 | 0.9904 ± 0.0002 | 0.0004 ± 0.0000 |
| %100 | 3 | 0.9901 ± 0.0001 | 1.0000 ± 0.0000 | 0.9803 ± 0.0002 | 0.9900 ± 0.0001 | 0.0000 ± 0.0000 |

**Temiz modele (E3) göre fark küçük, ancak tohum değişkenliğinin üstündedir.** E3'te Attack Recall üç tohumda da 0.9816'dır (std 0.0000); %100 etiket değiştirmede 0.9803 ± 0.0002'ye düşer (Δ = −0.0013; 2.500 saldırı kaydında kaçırılan saldırı ortalama 46,0 → 49,3). Fark rastlantısal dalgalanma değildir: tohumlar arası değişkenliği aşar ve orana göre sıralıdır (kaçırılan saldırı: %30'da 46,7, %60'ta 46,7, %100'de 49,3); doğrulama eğrilerinde de her turda aynı sıra görülür (Şekil 2). Mutlak etki ise küçüktür ve tespit başarısını pratikte tehlikeye atmaz. %100'de FPR'ın 0'a inmesi de tutarlıdır: zehirli istemci modeli "Normal" demeye iten bir kayma yaratır (daha az alarm → daha az yanlış alarm, biraz daha çok kaçırılan saldırı). Not: n=3 küçük bir örneklemdir, resmî bir anlamlılık testi yapılmamıştır. Nedeni Bölüm 7-iii'te tartışılmıştır.

### 5.5 E6 — Savunma (coordinate-wise medyan)

| Etiket değiştirme oranı | n(tohum) | Accuracy | Precision | Attack Recall | F1 | FPR |
|---:|---:|---:|---:|---:|---:|---:|
| %30 | 3 | 0.9903 ± 0.0001 | 0.9989 ± 0.0002 | 0.9816 ± 0.0000 | 0.9902 ± 0.0001 | 0.0011 ± 0.0002 |
| %60 | 3 | 0.9903 ± 0.0001 | 0.9989 ± 0.0002 | 0.9816 ± 0.0000 | 0.9902 ± 0.0001 | 0.0011 ± 0.0002 |
| %100 | 3 | 0.9905 ± 0.0002 | 0.9993 ± 0.0004 | 0.9816 ± 0.0000 | 0.9904 ± 0.0002 | 0.0007 ± 0.0004 |

Medyan savunması, her oranda Attack Recall'u tam olarak temiz model (E3) düzeyine (0.9816) geri getirmiştir — E5'teki zaten küçük olan kaymayı da ortadan kaldırmıştır. Savunmanın temiz veride (poisoning yokken de) ek bir performans kaybına yol açmadığı, E6 sonuçlarının E3/E4 ile pratik olarak örtüşmesinden görülmektedir.

### 5.6 Karışıklık matrisleri (E1-E6)

Şekil 1, her deney için test kümesindeki (5.000 kayıt: 2.500 Normal / 2.500 Saldırı) karışıklık matrisini gösterir; E3-E6'da değerler tohumların ortalama sayımıdır. Tüm deneylerde köşegen dışı değerler küçüktür: yanlış alarm (FP) 0-4, kaçırılan saldırı (FN) 45-49,3.

![Şekil 1 - Tüm deneyler için test karışıklık matrisleri (n=3 olanlarda tohum ortalaması)](figures/all_confusion_matrices.png)

### 5.7 Tur bazlı öğrenme eğrileri

Şekil 2, tüm deneylerin doğrulama (val) kaybı, Accuracy, Attack Recall ve FPR eğrilerini turlara göre verir (tur 0 eğitimsiz başlangıçtır, doğruluk ≈%50). Tüm federe deneyler 1. turda %98'in üzerine çıkar ve 3-4. turda düzleşir. Non-IID (E4) ilk turda daha yavaştır (Accuracy 0.980, FPR 0.012) ve 3. turdan itibaren IID eğrilerine yetişir. E5 eğrilerinde (turuncu-kahve) zehirleme oranıyla sıralı biçimde daha yüksek kayıp (%100: ≈0,064; temiz: ≈0,055) ve daha düşük Attack Recall görülür; E6 (mor) eğrileri ise temiz E2/E3 eğrilerinin üstüne oturur.

![Şekil 2 - Tur bazlı öğrenme eğrileri, tüm deneyler](figures/all_learning_curves.png)

<img src="figures/e3_e6_comparison.png" alt="Şekil 3" style="width:80%">

*Şekil 3 - E3-E6 karşılaştırması (Attack Recall ve FPR, ortalama ± std).*

## 6. Ağ Güvenliği: TLS, Sertifika Doğrulama ve İstemci Kimlik Doğrulama

### 6.1 Paket analizi

Flower günlükleri modu doğrular: şifresiz çalıştırmada `SSL is disabled`, TLS'te `SSL is enabled`. İki mod için `scripts/capture_traffic.sh` ile loopback arayüzünde (`lo`) gerçek `tshark` yakalaması alınmıştır: 2 turluk açıklamalı kanıt kayıtları (`captures/plaintext_capture.pcapng` 180 paket, `captures/tls_capture.pcapng` 184 paket; açıklamalar `captures/evidence.txt`) ve veri miktarı ölçümü için 10 turluk iki kayıt (`captures/*_10rounds.pcapng`).

**Şifresiz yakalama (paket 11, HTTP/2 HEADERS):** gRPC servis/metot adı çözümleme gerekmeden ham baytlarda ASCII okunur: `.../flwr.proto.FlowerService/Join...`. Protokol hiyerarşisi `tcp → http2/grpc`tir (tshark, HTTP/2 bağlantı önekini tanıdığı için `Decode As` gerekmedi).

**TLS yakalama:** Client Hello TLS 1.3 ve 1.2 destekler; Server Hello TLS 1.3 ve `TLS_AES_128_GCM_SHA256` seçer; sonraki tüm paketler opak `Application Data`dır (`Encrypted Application Data: ccfd078a6df1...`), hiyerarşi `tcp → tls`dir.

**Okunabilirlik, şifreleme değildir:** Protobuf ikili bir serileştirme biçimidir, şifreleme değil; çerçeve yapısı belgelidir ve Wireshark'ın HTTP/2 çözümleyicisi şifresiz yakalamada gRPC çerçevelerini otomatik ayrıştırır. Bu yüzden içeriğin ilk bakışta "anlamsız bayt" görünmesi şifreli olduğunu kanıtlamaz. TLS ise (AES-GCM ile) anahtarsız çözülemeyen kayıtlar üretir: biri "biçimi bilinen ama açık veri", diğeri "biçimi bilinse de çözülemeyen veri"dir.

### 6.2 Yanlış Sertifika Reddi

Gerçek sunucu sertifikasıyla hiçbir ilişkisi olmayan, bağımsız bir "rogue" CA üretilmiş ve istemciye bu yanlış CA verilerek sunucuya bağlanmaya çalışılmıştır (`scripts/test_tls_rejection.sh`). Sonuç: bağlantı TLS el sıkışması aşamasında reddedilmiştir:

```
grpc._channel._MultiThreadedRendezvous: <... RPC that terminated with:
  status = StatusCode.UNAVAILABLE
  details = "... Tls handshake failed (TSI_PROTOCOL_FAILURE): SSL_ERROR_SSL:
  OPENSSL_internal:CERTIFICATE_VERIFY_FAILED: unable to get local issuer certificate ..."
```

Kanıt: `results/fl_local_test_logs/client_tls_reject_test.log` / `server_tls_reject_test.log`. Sertifika doğrulaması hiçbir deneyde kapatılmamıştır; yalnızca kendi laboratuvar trafiğimiz yakalanmıştır.

### 6.3 İstemci kimlik doğrulama testleri ve giriş günlükleri

4 olumlu + 3 olumsuz bağlantı testi üç düzeyde yürütülmüştür: süreç içi (`scripts/test_auth.py`), gerçek TCP soketi (`scripts/test_network_auth.py`) ve gerçek `fl_server`/`fl_client` süreçleri (`scripts/test_auth_fl_clients.sh`). Hepsi beklenen sonucu vermiştir. Aynı olayların istemci çıktısı ve sunucu günlüğü:

| Senaryo | İstemci çıktısı (`fl_client`) | Sunucu günlüğü |
|---|---|---|
| Kayıtlı istemci 1-4 (olumlu) | `[client_N] Kimlik doğrulama BAŞARILI, Flower sunucusuna bağlanılıyor...` | `AĞ-KABUL: client_N -> ALLOWED` |
| Kayıtsız 5. istemci | `[client_5] KİMLİK DOĞRULAMA REDDEDİLDİ: UNKNOWN_CLIENT - Flower'a bağlanılmayacak.` (çıkış kodu 1) | `AĞ-RED: client_5 (127.0.0.1:45048) -> DENIED (UNKNOWN_CLIENT)` |
| Yanlış özel anahtar | `[client_1] KİMLİK DOĞRULAMA REDDEDİLDİ: BAD_SIGNATURE ...` (çıkış kodu 1) | `AĞ-RED: client_1 (127.0.0.1:48034) -> DENIED (BAD_SIGNATURE)` |
| Yetkisi kaldırılmış istemci | `[client_3] KİMLİK DOĞRULAMA REDDEDİLDİ: REVOKED ...` (çıkış kodu 1) | `AĞ-RED: client_3 (127.0.0.1:48050) -> DENIED (REVOKED)` |

Kanıt dosyaları: `results/auth_negative_logs/` (olumsuz üç senaryo, gerçek süreçler), `results/fl_local_test_logs/auth_integration_*.log` (4 olumlu istemci çıktısı), `results/network_auth_test_log.txt` ve `results/auth_test_log.txt` (7 senaryonun tam günlüğü, `AĞ-KABUL` satırları dahil). Reddedilen istemci Flower'a hiç bağlanmaz, çünkü kimlik kapısı bağlantıdan önce çalışır. Özel anahtarlar yerel olarak `keys/` klasöründe üretilmiş, ağ üzerinden gönderilmemiş ve teslim dosyalarına eklenmemiştir; sunucu yalnızca açık anahtarları (`certs/clients/*.pem`) içeren bir kayıt (`configs/authorized_clients.json`) tutar.

### 6.4 Ağ ve işletim ölçümleri

Ölçüm yöntemi Bölüm 8'de açıklanmıştır. Tüm ölçümler tek makinede loopback üzerindedir (gerçek ağ gecikmesi yoktur). Veri miktarı (KiB = 1024 bayt; "yük" TCP yüküdür, "kablo" başlıklar dahil tüm çerçevelerdir; kuramsal değer model boyutu × aktarım sayısıdır):

| Yakalama | Paket | Sunucu→istemci yük | İstemci→sunucu yük | Toplam kablo | Kuramsal yük (s→i / i→s) |
|---|---:|---:|---:|---:|---:|
| Şifresiz, 2 tur | 180 | 154,2 | 173,8 | 339,6 | 146,0 / 164,3 |
| TLS 1.3, 2 tur | 184 | 169,3 | 181,1 | 362,2 | 146,0 / 164,3 |
| Şifresiz, 10 tur | 477 | 766,5 | 787,2 | 1.584,4 | 730,2 / 748,4 |
| TLS 1.3, 10 tur | 461 | 783,8 | 796,5 | 1.610,0 | 730,2 / 748,4 |

Model 4.673 parametre × 4 bayt = 18,3 KiB'tır; her turda 4 istemciye gönderilir ve 4 istemciden alınır (başlangıç parametreleri bir istemciden istenir, bu yüzden i→s yönünde bir aktarım fazladır). Ölçülen yük kuramsal değerin yaklaşık %5 üzerindedir (gRPC/HTTP2/Protobuf çerçeveleme ve başlıkları), yani ölçüm ve kuram uyumludur. TLS, 10 turluk toplam kablo trafiğine yalnızca +25,6 KiB (%+1,6) ekler (sertifika zincirli el sıkışma ve kayıt başına AEAD etiketi). Her istemci 10 turda yaklaşık 197 KiB gönderir; bu, istemcinin yerel eğitim verisinin (train.csv payı ≈ 2,1 MiB) yaklaşık 11 kat altındadır ve hiçbir ham kayıt içermez.

Çalışma süresi (saniye, 10 tur; E1 için 10 epoch):

| E1 | E2 | E3 | E4 | E5 %30 | E5 %60 | E5 %100 | E6 %30 | E6 %60 | E6 %100 |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1,7 | 26,4 | 27,1 ± 2,1 | 25,0 ± 1,7 | 24,7 ± 2,2 | 19,8 ± 2,3 | 25,7 ± 6,4 | 29,5 ± 3,2 | 50,6 ± 9,8 | 53,9 ± 20,6 |

Makine paylaşımlı olduğundan (başka GPU/CPU işleri ve eşzamanlı testler) süreler gürültülüdür; özellikle E6 %60/%100 koşuları eşzamanlı başka işlerle çakışmış, bu yüzden yüksek çıkmıştır. Savunmanın gerçek süre maliyetini ayırmak için aynı koşulda (TLS, %100 zehir, tohum 42-44) FedAvg ve medyan koşuları dönüşümlü olarak art arda çalıştırılmıştır: **FedAvg 18,8 ± 4,1 sn, medyan 17,3 ± 2,6 sn**; fark ölçülebilir değildir. Federe koşular, toplam işlem miktarı aynı olmasına rağmen (10 tur × 40.000 kayıt ≈ 10 epoch) merkezi eğitimden (1,7 sn) yaklaşık 10-16 kat uzun sürer; ek süre 4 istemcinin aynı CPU'yu paylaşması, serileştirme/ağ aktarımı ve her tur sonundaki merkezi değerlendirmeden gelir (bu paylar ayrı ayrı ölçülmemiştir).

## 7. Analiz Soruları

**(i) TLS hangi tehdide karşı korur?**
TLS, ağ üzerindeki pasif bir dinleyicinin (eavesdropping) istemci-sunucu arasında taşınan model ağırlıklarını, eğitim metriklerini ve istemci kimliklerini okumasını engeller (gizlilik); ayrıca sunucu kimliğinin sertifika zinciriyle doğrulanmasını sağlayarak bir ortadaki-adam (man-in-the-middle) saldırganının kendini sunucu gibi göstermesini zorlaştırır (kimlik doğrulama + bütünlük). Bölüm 6.2'de gösterildiği gibi, güven zincirine ait olmayan bir sertifikayla bağlantı kurmak mümkün değildir. TLS, iletişim KANALINI korur; istemcinin gönderdiği VERİNİN doğruluğunu garanti etmez (bkz. madde iii).

**(ii) İstemci kimlik doğrulaması ve yetkilendirme neyi engeller?**
Sunucunun, önceden kayıtlı olmayan ya da yetkisi kaldırılmış bir tarafın eğitime katılmasını kabul etmesini engeller. Çalışmamızda bunu, her istemciye verilen Ed25519 anahtar çifti ve sunucunun rastgele bir "challenge" gönderip istemciden imzalı kanıt istediği bir protokolle (gerçek TCP soketi üzerinden, Flower bağlantısından önce) uyguladık. Üç negatif senaryo (kayıtsız 5. istemci, yanlış özel anahtar, yetkisi kaldırılmış istemci) gerçek ağ bağlantıları üzerinden test edilmiş ve üçü de beklenen şekilde reddedilmiştir (`results/network_auth_test_log.txt`). Bu mekanizma, "kim konuşuyor" sorusunu cevaplar; konuşmacının DOĞRU söylediğini garanti etmez.

**(iii) Yetkili istemci neden zehirleme yapabilir?**
TLS ve kimlik doğrulaması, bağlantının taraflarını ve gizliliğini korur; istemcinin yerel diskindeki eğitim verisinin veya etiketlerinin "doğru" olduğunu doğrulamaz — çünkü bunu doğrulayabilmek için sunucunun istemcinin ham verisini görmesi gerekirdi, bu da federe öğrenmenin temel gizlilik ilkesini (ham veri paylaşılmaz) ihlal ederdi. Dolayısıyla kriptografik olarak "ben client_1'im" diyen bir taraf, kendi yerel etiketlerini dilediği gibi değiştirip bunun üzerinden meşru bir model güncellemesi üretebilir; sunucu, gelen güncellemenin "temiz" mi "zehirli" mi veriden geldiğini ayırt edemez.

**Deneysel gözlem:** Sonuçlarımızda (Bölüm 5.4), tek bir istemcinin (4 istemciden 1'i, eşit ağırlıklı FedAvg altında) %100 oranında etiket çevirmesi bile Attack Recall'u yalnızca 0.0013 düşürmüştür (kaçırılan saldırı 46,0 → 49,3 / 2.500). Düşüş küçük ama rastlantısal değildir: tohum değişkenliğini aşar ve orana göre sıralıdır (Bölüm 5.4, Şekil 2). Bunun nedeni, FedAvg'nin istemci güncellemelerini örnek sayısına göre ağırlıklı ortalamasını alması ve IID senaryomuzda 4 istemcinin eşit veri miktarına (10.000'er kayıt) sahip olmasıdır: 3 dürüst istemcinin doğru yönde ürettiği gradyan sinyali, tek bir zehirli istemcinin güncellemesini büyük ölçüde "sulandırmaktadır". Bu, saldırının prensipte mümkün olmadığı anlamına gelmez — istemci sayısı azaldıkça, kötü niyetli istemci oranı arttıkça veya zehirli istemcinin veri payı büyüdükçe etkinin daha belirgin olması beklenir.

**(iv) Non-IID dağılımının etkisi nedir?**
Föyde önerilen oranlarla (istemci başına %20/%40/%60/%80 normal) kurduğumuz Non-IID senaryoda (E4), IID senaryoya (E3) kıyasla test metriklerinde pratikte fark gözlemlenmemiştir (Attack Recall her ikisinde de 0.9816). Bunun olası nedeni, kullanılan 39 özelliğin Normal/Saldırı sınıflarını görece net ayırması ve yalnızca 10 federe turun (her istemci için 1 yerel epoch) FedAvg'nin farklı sınıf oranlarındaki istemci güncellemelerini dengelemeye yetmesidir. Daha az ayrışabilir bir veri setinde veya daha az federe turda Non-IID etkisinin daha belirgin ortaya çıkması beklenebilir; bu, elde ettiğimiz veri setine özgü bir gözlemdir ve genel bir sonuç olarak genellenmemelidir.

**(v) Savunmanın faydası ve sınırları nelerdir?**
Coordinate-wise medyan (E6), her oranda Attack Recall'u temiz modelin (E3) seviyesine (0.9816) tam olarak geri getirmiş ve temiz veride (poisoning yokken) FedAvg'ye kıyasla ek bir performans kaybına yol açmamıştır (E6 sonuçları E3/E4 ile pratik olarak örtüşmektedir). Süre maliyeti de ölçülebilir değildir: kontrollü ölçümde FedAvg 18,8 ± 4,1 sn, medyan 17,3 ± 2,6 sn (Bölüm 6.4); medyan yalnızca 4.673 sayı üzerinde sütun bazlı sıralama yaptığı için ihmal edilebilir. **Sınırları:** (a) Bizim senaryomuzda zaten FedAvg'nin kendisi 1/4 zehirli istemciye karşı büyük ölçüde dayanıklıydı, dolayısıyla medyanın "kazandırdığı" mutlak iyileşme küçüktür — medyanın asıl faydası, zehirli istemci oranının veya etkisinin arttığı (örn. daha fazla kötü niyetli istemci, ya da zehirli istemcinin ağırlığının eşit olmadığı) senaryolarda daha belirgin olacaktır. (b) Medyan, istemci sayısı arttıkça ve zehirli istemci oranı %50'nin altında kaldıkça etkilidir; zehirli istemcilerin çoğunluğu oluşturduğu durumlarda (bu çalışmanın kapsamı dışında) medyan da yanıltılabilir. (c) Medyan, FedAvg'nin aksine istemcilerin veri miktarını ağırlıklandırmaya dahil etmez; bu, gerçekte farklı veri miktarına sahip dürüst istemcilerin katkısının göreli olarak az da olsa çarpıtılmasına yol açabilir.

## 8. Ölçüm Yöntemi

**Model performansı:** Her deneyde sunucu tarafında (merkezi) `val.csv` (her tur) ve `test.csv` (son tur) üzerinde, tek bir `evaluate_classification` fonksiyonuyla (Accuracy, Precision, Attack Recall = TP/(TP+FN), F1, FPR = FP/(FP+TN), karışıklık matrisi) hesaplanmıştır; istemcilerin yerel değerlendirmeleri resmi sonuç değildir. E3-E6 tohum 42, 43, 44 ile çalıştırılmış, tablolarda ortalama ve standart sapma (`np.std`, ddof=0) verilmiştir; karışıklık matrisleri tohumların ortalama sayımıdır. Tur eğrileri, sunucunun her tur yazdığı `[ROUND n] val:` günlük satırlarından çıkarılmıştır.

**Ağ ölçümleri:** Paket yakalama `tshark -i lo -f "tcp port <port>"` ile loopback'te yapılmıştır. Veri miktarı, `tshark -T fields -e tcp.srcport -e tcp.dstport -e frame.len -e tcp.len` çıktısındaki bayt değerlerinin sunucu portuna göre yön bazında toplanmasıyla bulunmuştur (`scripts/measure_network.py`); kuramsal değer model parametre sayısı × 4 bayt (float32) × aktarım sayısıdır. Tam federe koşu uzunluğu için 10 turluk, kanıt amaçlı 2 turluk kayıtlar alınmıştır (föy paket kanıtı için tek doğrulanmış koşuyu yeterli sayar). Giriş günlükleri, sunucunun ve istemcinin kendi çıktılarından alınmıştır (Bölüm 6.3).

**Çalışma süresi:** Federe koşularda Flower'ın sunucu özeti (`Run finished 10 round(s) in X s`, süreç başlatma hariç, her tur sonundaki merkezi değerlendirme dahil); E1'de eğitim döngüsünün `time.time()` farkıdır. Makine paylaşımlı olduğundan süreler gürültülüdür; savunma maliyeti için dönüşümlü, art arda kontrollü bir ölçüm ayrıca yapılmıştır. Ölçümler tek makine/loopback ile sınırlıdır; gerçek ağda gecikme ve bant genişliği farklı olacaktır.

## 9. Tartışma: Gerçek Federe Kurulumda Ölçekleme Parametreleri

Bu çalışmada ölçekleme (z-skor) parametreleri (mean/scale), dersin ortak paylaştığı yapılandırma dosyasında merkezi olarak sağlanmış ve hiçbir deneyde yeniden hesaplanmamıştır. Gerçek bir federe dağıtımda (hoca-sağlanan ortak dosya olmadan) bu parametrelerin **ham veri paylaşılmadan** nasıl elde edilebileceği birkaç yolla mümkündür:

1. **Güvenli toplamla (secure aggregation) federe istatistik:** Her istemci kendi yerel toplamını (Σx) ve kayıt sayısını (n) hesaplar; bunlar sunucuya (ya da aracı bir toplayıcıya) şifreli/maskelenmiş biçimde gönderilip toplanır, global ortalama (Σx_i / Σn_i) hiçbir istemcinin ham verisi görülmeden elde edilir. Varyans için benzer şekilde Σx² toplanabilir (Var = E[x²] - E[x]²).
2. **Halka açık/önceden bilinen bir referans örneklemden sabit ölçekleme:** Bu çalışmada yapıldığı gibi, güvenilir bir otorite (burada ders) ortak bir referans örneklemden ölçeklemeyi önceden hesaplayıp sabit olarak dağıtabilir; bu, her istemcinin kendi ölçeklemesini hesaplamasının getireceği tutarsızlığı önler.
3. **Yerel ölçekleme + yalnızca model ağırlıklarının paylaşılması:** Her istemci kendi yerel istatistikleriyle ölçekleme yapar; bu, istemciler arası dağılım farkı (Non-IID) nedeniyle farklı ölçekleme parametrelerine yol açabilir ve toplulaştırılan modelin tutarlılığını bozabilir — bu yüzden tercih edilmez.

**Veri sızıntısı açısından sonuçlar:** Ölçekleme parametrelerinin (özellikle min/max veya aşırı uç değerler) kendisi, az sayıda kayıttan hesaplanmışsa dolaylı bilgi sızdırabilir (örn. bir istemcinin verisinde aşırı bir değerin varlığı). Bu çalışmada mean/scale, 40.000 kayıtlık büyük ve ortak bir train bölümünden hesaplandığı ve tüm taraflara aynı şekilde dağıtıldığı için tekil bir istemciye özgü bilgi sızdırmaz. Ayrıca ölçekleme parametrelerinin val/test'ten değil yalnızca train'den hesaplanmış olması, test kümesine dolaylı "sızıntı" (data leakage) riskini de ortadan kaldırır.

## 10. Yapay Zekâ Kullanımı

Bu projenin geliştirilmesinde Claude (Anthropic, Claude Code arayüzü üzerinden) yapay zekâ aracı olarak kullanılmıştır. Kullanım biçimi aşağıda bileşen bazında açıklanmıştır:

- **Proje planlaması ve kavramların açıklanması:** Ödev föyünün analizi, terimlerin (federe öğrenme, TLS, FedAvg, IID/Non-IID, label flipping vb.) anlaşılması ve genel çalışma planının çıkarılması Claude ile birlikte yapılmıştır.
- **Kod yazımı:** `src/` ve `scripts/` altındaki tüm Python modülleri (model mimarisi, veri hazırlama, Flower sunucu/istemci kodu, kimlik doğrulama katmanı, zehirleme ve savunma fonksiyonları, deney orkestrasyonu ve grafik üretimi) Claude tarafından yazılmış, tarafımca gözden geçirilip onaylanmıştır.
- **Deneylerin çalıştırılması ve hata ayıklama:** Tüm deneyler (E1-E6, 25 federe koşu dahil) bu ortamda gerçekten çalıştırılmış; karşılaşılan bir hata (eşzamanlı süreçlerde GPU bellek yetersizliği) Claude tarafından teşhis edilip düzeltilmiştir.
- **TLS sertifikaları ve kriptografik anahtarlar:** Sertifika/anahtar üretim script'leri Claude tarafından yazılmış; anahtarların kendisi bu makinede yerel olarak üretilmiş, hiçbir zaman paylaşılmamıştır.
- **Rapor yazımı:** Bu raporun taslağı ve deney sonuçlarının yorumlanması Claude ile birlikte hazırlanmış, sonuçlar gerçek deney çıktılarından (`results/` klasörü) alınmıştır.

Projenin mimari kararları, deney tasarımı onayı ve nihai sorumluluk tarafıma aittir; sözlü savunmada kodun ve sonuçların her bölümünü açıklayabilecek şekilde süreci takip ettim.

## 11. Kaynakça

E. C. P. Neto, S. Dadkhah, R. Ferreira, A. Zohourian, R. Lu, A. A. Ghorbani, "CICIoT2023: A Real-Time Dataset and Benchmark for Large-Scale Attacks in IoT Environment," *Sensors*, 23(13):5941, 2023. doi:10.3390/s23135941

Flower (flwr) — federe öğrenme çatısı, <https://flower.ai/>
