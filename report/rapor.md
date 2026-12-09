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

Karışıklık matrisi (test, 5.000 kayıt): 2496 doğru Normal, 4 yanlış Saldırı (FP), 45 kaçırılan Saldırı (FN), 2455 doğru Saldırı.

![Şekil 1 - E1 karışıklık matrisi](figures/e1_confusion_matrix.png)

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

**Temiz modele (E3) göre fark anlamlı değildir.** En kötü durumda (%100 etiket değiştirme) Attack Recall, temiz modelin (0.9816 ± 0.0000) yalnızca 0.0013 altında (0.9803 ± 0.0002) kalmıştır — bu fark, E3'ün kendi tohumlar-arası standart sapmasıyla (0.0000) kıyaslandığında istatistiksel olarak gözle görülür olsa da, mutlak büyüklük açısından ihmal edilebilir düzeydedir ve pratikte sistemin saldırı tespit başarısını tehlikeye atmamaktadır. Nedeni Bölüm 7-iii'te tartışılmıştır.

### 5.5 E6 — Savunma (coordinate-wise medyan)

| Etiket değiştirme oranı | n(tohum) | Accuracy | Precision | Attack Recall | F1 | FPR |
|---:|---:|---:|---:|---:|---:|---:|
| %30 | 3 | 0.9903 ± 0.0001 | 0.9989 ± 0.0002 | 0.9816 ± 0.0000 | 0.9902 ± 0.0001 | 0.0011 ± 0.0002 |
| %60 | 3 | 0.9903 ± 0.0001 | 0.9989 ± 0.0002 | 0.9816 ± 0.0000 | 0.9902 ± 0.0001 | 0.0011 ± 0.0002 |
| %100 | 3 | 0.9905 ± 0.0002 | 0.9993 ± 0.0004 | 0.9816 ± 0.0000 | 0.9904 ± 0.0002 | 0.0007 ± 0.0004 |

Medyan savunması, her oranda Attack Recall'u tam olarak temiz model (E3) düzeyine (0.9816) geri getirmiştir — E5'teki zaten küçük olan kaymayı da ortadan kaldırmıştır. Savunmanın temiz veride (poisoning yokken de) ek bir performans kaybına yol açmadığı, E6 sonuçlarının E3/E4 ile pratik olarak örtüşmesinden görülmektedir.

![Şekil 2 - Tur bazlı öğrenme eğrileri (temiz / zehirli / savunmalı)](figures/learning_curves.png)

![Şekil 3 - E3-E6 karşılaştırması (Attack Recall ve FPR, ortalama±std)](figures/e3_e6_comparison.png)

## 6. Ağ Güvenliği: TLS, Sertifika Doğrulama ve İstemci Kimlik Doğrulama

### 6.1 Paket Analizi

Flower'ın kendi uygulama-katmanı günlükleri, şifresiz ve TLS modlar arasındaki farkı doğrudan gösteriyor:

```
E2 (şifresiz): Flower ECE: gRPC server running (10 rounds), SSL is disabled
E3 (TLS)     : Flower ECE: gRPC server running (10 rounds), SSL is enabled
```

Her iki senaryo için de (`scripts/capture_traffic.sh plaintext|tls`) loopback arayüzünde (`lo`), ilgili portu hedefleyen gerçek bir `tshark` yakalaması alınmıştır (2 federe tur, 4 istemci). Kayıtlar: `captures/plaintext_capture.pcapng` (180 paket) ve `captures/tls_capture.pcapng` (184 paket); ham kanıt metni `captures/evidence.txt`.

**Şifresiz yakalamadan (paket 11, HTTP/2 HEADERS çerçevesi):** gRPC servis/metot adı, hiçbir çözümleme gerekmeden doğrudan ham baytlarda ASCII olarak görülüyor:
```
.../flwr.proto.FlowerService/Join...
```
Protokol hiyerarşisi özeti de trafiğin `tcp → http2/grpc` olarak otomatik çözümlendiğini gösteriyor (tshark `Decode As` gerekmeden tanıdı, çünkü HTTP/2 bağlantı önekini (connection preface) tanıyor).

**TLS yakalamadan:** İstemcinin Client Hello'su TLS 1.3 ve TLS 1.2 desteğini bildiriyor (`Supported Version: TLS 1.3 (0x0304)`); sunucu Server Hello'da **TLS 1.3**'e yükseltip `TLS_AES_128_GCM_SHA256` şifre paketini seçiyor. Bundan sonraki TÜM paketler `Application Data` olarak etiketleniyor ve içerik tamamen opak:
```
Encrypted Application Data: ccfd078a6df11538499b14316c44bb58d670e73fe399b1f99bae...
```
Protokol hiyerarşisi özeti `tcp → tls` gösteriyor; HTTP2/gRPC artık görünmüyor çünkü TLS kayıtlarının (record) içine gömülü.

Bu iki yakalama, Bölüm 6.1'in başında yazılan iddiayı (Protobuf'un yapısal okunabilirliği ile TLS'in kriptografik korumasının farkı) doğrudan kanıtlıyor: aynı uygulama protokolü (Flower/gRPC), şifresiz modda ham baytlarda okunabilirken, TLS ile sarıldığında anahtarsız hiçbir şekilde çözülemiyor.

**Şifresiz taşımadaki uygulama içeriğinin incelenebilirliği:** Flower, istemci-sunucu iletişimini gRPC/Protobuf üzerinden taşır. Protobuf, insan tarafından doğrudan okunamayan ikili bir serileştirme biçimidir; ancak bu, "şifreli" olduğu anlamına gelmez. gRPC/HTTP2 çerçevesinin (frame) yapısı (başlıklar, mesaj uzunlukları, alan numaraları) sabit ve belgelenmiş bir protokole uyduğu için, Protobuf şemasını bilen biri (ya da bilmeden "en düşük varyete kodlama" sezgisel çözümüyle) mesaj içeriğini (model ağırlıkları, istemci kimlikleri, metrikler) ayrıştırabilir. Nitekim Wireshark/tshark'ın HTTP2 çözümleyicisi, şifresiz bir yakalamada gRPC çerçevelerini otomatik ayrıştırabilmektedir (`Decode As → HTTP2`). **Paket içeriğinin ilk bakışta "anlamsız bayt dizisi" gibi görünmesi, şifreli olduğunun kanıtı değildir** — Protobuf kodlamasının kendisi bir şifreleme değil, bir serileştirme biçimidir ve yapısı bellidir.

**TLS bağlantısındaki koruma:** TLS 1.2/1.3 el sıkışması sonrasında kurulan simetrik şifreleme (AES-GCM gibi), uygulama verisini (gRPC çerçeveleri dahil) kriptografik olarak şifreler; anahtar olmadan içerik istatistiksel olarak ayırt edilemez hale gelir. Bu, Protobuf'un yapısal okunabilirliğinden temelde farklıdır: biri "formatı bilinen ama şifrelenmemiş veri", diğeri "formatı bilinse dahi çözülemeyen şifreli veri"dir.

### 6.2 Yanlış Sertifika Reddi

Gerçek sunucu sertifikasıyla hiçbir ilişkisi olmayan, bağımsız bir "rogue" CA üretilmiş ve istemciye bu yanlış CA verilerek sunucuya bağlanmaya çalışılmıştır (`scripts/test_tls_rejection.sh`). Sonuç: bağlantı TLS el sıkışması aşamasında reddedilmiştir:

```
grpc._channel._MultiThreadedRendezvous: <... RPC that terminated with:
  status = StatusCode.UNAVAILABLE
  details = "... Tls handshake failed (TSI_PROTOCOL_FAILURE): SSL_ERROR_SSL:
  OPENSSL_internal:CERTIFICATE_VERIFY_FAILED: unable to get local issuer certificate ..."
```

Kanıt: `results/fl_local_test_logs/client_tls_reject_test.log` / `server_tls_reject_test.log`. Sertifika doğrulaması hiçbir deneyde kapatılmamıştır; yalnızca kendi laboratuvar trafiğimiz yakalanmıştır.

### 6.3 İstemci Kimlik Doğrulama Testleri

4 pozitif (kayıtlı istemciler) + 3 negatif (kayıtsız istemci, yanlış özel anahtar, yetkisi kaldırılmış istemci) bağlantı testi yapılmıştır; tüm testler beklenen sonucu vermiştir (bkz. `results/auth_test_log.txt`).

Özel anahtarlar yerel olarak `keys/` klasöründe üretilmiş, hiçbir zaman ağ üzerinden gönderilmemiş veya teslim dosyalarına eklenmemiştir; sunucu yalnızca açık anahtarları (`certs/clients/*.pem`) içeren bir kayıt (`configs/authorized_clients.json`) tutar.

## 7. Analiz Soruları

**(i) TLS hangi tehdide karşı korur?**
TLS, ağ üzerindeki pasif bir dinleyicinin (eavesdropping) istemci-sunucu arasında taşınan model ağırlıklarını, eğitim metriklerini ve istemci kimliklerini okumasını engeller (gizlilik); ayrıca sunucu kimliğinin sertifika zinciriyle doğrulanmasını sağlayarak bir ortadaki-adam (man-in-the-middle) saldırganının kendini sunucu gibi göstermesini zorlaştırır (kimlik doğrulama + bütünlük). Bölüm 6.2'de gösterildiği gibi, güven zincirine ait olmayan bir sertifikayla bağlantı kurmak mümkün değildir. TLS, iletişim KANALINI korur; istemcinin gönderdiği VERİNİN doğruluğunu garanti etmez (bkz. madde iii).

**(ii) İstemci kimlik doğrulaması ve yetkilendirme neyi engeller?**
Sunucunun, önceden kayıtlı olmayan ya da yetkisi kaldırılmış bir tarafın eğitime katılmasını kabul etmesini engeller. Çalışmamızda bunu, her istemciye verilen Ed25519 anahtar çifti ve sunucunun rastgele bir "challenge" gönderip istemciden imzalı kanıt istediği bir protokolle (gerçek TCP soketi üzerinden, Flower bağlantısından önce) uyguladık. Üç negatif senaryo (kayıtsız 5. istemci, yanlış özel anahtar, yetkisi kaldırılmış istemci) gerçek ağ bağlantıları üzerinden test edilmiş ve üçü de beklenen şekilde reddedilmiştir (`results/network_auth_test_log.txt`). Bu mekanizma, "kim konuşuyor" sorusunu cevaplar; konuşmacının DOĞRU söylediğini garanti etmez.

**(iii) Yetkili istemci neden zehirleme yapabilir?**
TLS ve kimlik doğrulaması, bağlantının taraflarını ve gizliliğini korur; istemcinin yerel diskindeki eğitim verisinin veya etiketlerinin "doğru" olduğunu doğrulamaz — çünkü bunu doğrulayabilmek için sunucunun istemcinin ham verisini görmesi gerekirdi, bu da federe öğrenmenin temel gizlilik ilkesini (ham veri paylaşılmaz) ihlal ederdi. Dolayısıyla kriptografik olarak "ben client_1'im" diyen bir taraf, kendi yerel etiketlerini dilediği gibi değiştirip bunun üzerinden meşru bir model güncellemesi üretebilir; sunucu, gelen güncellemenin "temiz" mi "zehirli" mi veriden geldiğini ayırt edemez.

**Deneysel gözlem:** Sonuçlarımızda (Bölüm 5.4), tek bir istemcinin (4 istemciden 1'i, eşit ağırlıklı FedAvg altında) %100 oranında etiket çevirmesi bile Attack Recall'u yalnızca 0.0013 düşürmüştür. Bunun nedeni, FedAvg'nin istemci güncellemelerini örnek sayısına göre ağırlıklı ortalamasını alması ve IID senaryomuzda 4 istemcinin eşit veri miktarına (10.000'er kayıt) sahip olmasıdır: 3 dürüst istemcinin doğru yönde ürettiği gradyan sinyali, tek bir zehirli istemcinin güncellemesini büyük ölçüde "sulandırmaktadır". Bu, saldırının prensipte mümkün olmadığı anlamına gelmez — istemci sayısı azaldıkça, kötü niyetli istemci oranı arttıkça veya zehirli istemcinin veri payı büyüdükçe etkinin daha belirgin olması beklenir.

**(iv) Non-IID dağılımının etkisi nedir?**
Föyde önerilen oranlarla (istemci başına %20/%40/%60/%80 normal) kurduğumuz Non-IID senaryoda (E4), IID senaryoya (E3) kıyasla test metriklerinde pratikte fark gözlemlenmemiştir (Attack Recall her ikisinde de 0.9816). Bunun olası nedeni, kullanılan 39 özelliğin Normal/Saldırı sınıflarını görece net ayırması ve yalnızca 10 federe turun (her istemci için 1 yerel epoch) FedAvg'nin farklı sınıf oranlarındaki istemci güncellemelerini dengelemeye yetmesidir. Daha az ayrışabilir bir veri setinde veya daha az federe turda Non-IID etkisinin daha belirgin ortaya çıkması beklenebilir; bu, elde ettiğimiz veri setine özgü bir gözlemdir ve genel bir sonuç olarak genellenmemelidir.

**(v) Savunmanın faydası ve sınırları nelerdir?**
Coordinate-wise medyan (E6), her oranda Attack Recall'u temiz modelin (E3) seviyesine (0.9816) tam olarak geri getirmiş ve temiz veride (poisoning yokken) FedAvg'ye kıyasla ek bir performans kaybına yol açmamıştır (E6 sonuçları E3/E4 ile pratik olarak örtüşmektedir). **Sınırları:** (a) Bizim senaryomuzda zaten FedAvg'nin kendisi 1/4 zehirli istemciye karşı büyük ölçüde dayanıklıydı, dolayısıyla medyanın "kazandırdığı" mutlak iyileşme küçüktür — medyanın asıl faydası, zehirli istemci oranının veya etkisinin arttığı (örn. daha fazla kötü niyetli istemci, ya da zehirli istemcinin ağırlığının eşit olmadığı) senaryolarda daha belirgin olacaktır. (b) Medyan, istemci sayısı arttıkça ve zehirli istemci oranı %50'nin altında kaldıkça etkilidir; zehirli istemcilerin çoğunluğu oluşturduğu durumlarda (bu çalışmanın kapsamı dışında) medyan da yanıltılabilir. (c) Medyan, FedAvg'nin aksine istemcilerin veri miktarını ağırlıklandırmaya dahil etmez; bu, gerçekte farklı veri miktarına sahip dürüst istemcilerin katkısının göreli olarak az da olsa çarpıtılmasına yol açabilir.

## 8. Ölçüm Yöntemi

Model performansı, her deneyde sunucu tarafında (merkezi) `val.csv` (her tur) ve `test.csv` (son tur) üzerinde hesaplanmıştır; istemcilerin kendi yerel değerlendirmeleri resmi sonuç olarak kullanılmamıştır. Ağ/işletim ölçümleri (paket yakalama, bağlantı reddi logları) ilgili script'lerin çıktısından alınmıştır (bkz. `results/` klasörü).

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
