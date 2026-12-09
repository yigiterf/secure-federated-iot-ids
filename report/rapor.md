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
| Accuracy | <!--E1_ACCURACY--> |
| Precision | <!--E1_PRECISION--> |
| Attack Recall | <!--E1_RECALL--> |
| F1 | <!--E1_F1--> |
| FPR | <!--E1_FPR--> |

*(Karışıklık matrisi: Şekil 1.)*

### 5.2 E2-E4 — Federe öğrenme (şifresiz / TLS, IID / Non-IID)

<!--E2_E4_TABLE-->

### 5.3 İstemci Veri Dağılımı Tablosu (Tablo 2)

<!--PARTITION_TABLE-->

### 5.4 E5 — Zehirleme Saldırısı (label flipping)

<!--E5_TABLE-->

### 5.5 E6 — Savunma (coordinate-wise medyan)

<!--E6_TABLE-->

*(Tur bazlı öğrenme eğrileri: Şekil 2.)*

## 6. Ağ Güvenliği: TLS, Sertifika Doğrulama ve İstemci Kimlik Doğrulama

### 6.1 Paket Analizi

<!--NETWORK_ANALYSIS-->

### 6.2 Yanlış Sertifika Reddi

<!--TLS_REJECTION_EVIDENCE-->

### 6.3 İstemci Kimlik Doğrulama Testleri

4 pozitif (kayıtlı istemciler) + 3 negatif (kayıtsız istemci, yanlış özel anahtar, yetkisi kaldırılmış istemci) bağlantı testi yapılmıştır; tüm testler beklenen sonucu vermiştir (bkz. `results/auth_test_log.txt`).

Özel anahtarlar yerel olarak `keys/` klasöründe üretilmiş, hiçbir zaman ağ üzerinden gönderilmemiş veya teslim dosyalarına eklenmemiştir; sunucu yalnızca açık anahtarları (`certs/clients/*.pem`) içeren bir kayıt (`configs/authorized_clients.json`) tutar.

## 7. Analiz Soruları

**(i) TLS hangi tehdide karşı korur?**
<!--DISCUSSION_I-->

**(ii) İstemci kimlik doğrulaması ve yetkilendirme neyi engeller?**
<!--DISCUSSION_II-->

**(iii) Yetkili istemci neden zehirleme yapabilir?**
<!--DISCUSSION_III-->

**(iv) Non-IID dağılımının etkisi nedir?**
<!--DISCUSSION_IV-->

**(v) Savunmanın faydası ve sınırları nelerdir?**
<!--DISCUSSION_V-->

## 8. Ölçüm Yöntemi

Model performansı, her deneyde sunucu tarafında (merkezi) `val.csv` (her tur) ve `test.csv` (son tur) üzerinde hesaplanmıştır; istemcilerin kendi yerel değerlendirmeleri resmi sonuç olarak kullanılmamıştır. Ağ/işletim ölçümleri (paket yakalama, bağlantı reddi logları) ilgili script'lerin çıktısından alınmıştır (bkz. `results/` klasörü).

## 9. Tartışma: Gerçek Federe Kurulumda Ölçekleme Parametreleri

<!--SCALING_DISCUSSION-->

## 10. Yapay Zekâ Kullanımı

<!--AI_USAGE-->

## 11. Kaynakça

E. C. P. Neto, S. Dadkhah, R. Ferreira, A. Zohourian, R. Lu, A. A. Ghorbani, "CICIoT2023: A Real-Time Dataset and Benchmark for Large-Scale Attacks in IoT Environment," *Sensors*, 23(13):5941, 2023. doi:10.3390/s23135941

Flower (flwr) — federe öğrenme çatısı, <https://flower.ai/>
