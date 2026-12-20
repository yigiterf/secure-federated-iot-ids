# Dönem Ödevi Planı — Şifreli İletişim Kullanan Federe Öğrenme Tabanlı Saldırı Tespiti

Bu belge, `Odev.odt` dosyasındaki ödev tanımının senin için (hiçbir ön bilgi varsaymadan) açıklanmış ve uygulanabilir adımlara bölünmüş hâlidir. Terimlerin çoğuna hakim olmadığını söylediğin için önce **ne yapacağımızı günlük dille** anlatıyorum, sonra teknik planı veriyorum.

---

## 1. Bu ödev aslında ne istiyor? (Günlük dille özet)

4 farklı "kurum" (hastane, şirket vs. gibi düşün) var. Her birinin kendi IoT cihazlarından (kamera, sensör gibi ağa bağlı küçük cihazlar) topladığı ağ trafiği kayıtları var. Bu kayıtlarda hangi trafiğin **normal**, hangisinin **saldırı** olduğu etiketlenmiş.

Bu 4 kurum, verilerini birbirine **göstermeden**, yine de ortak bir "bu trafik saldırı mı değil mi?" tahmin modeli eğitmek istiyor. Bunun adı **Federe Öğrenme (Federated Learning)**: Her kurum kendi verisiyle kendi bilgisayarında eğitim yapar, sadece öğrendiği "model güncellemesini" (ham veri değil, sayısal ağırlıkları) ortak bir sunucuya gönderir. Sunucu bu güncellemeleri birleştirip ortak bir model oluşturur ve herkese geri yollar. Bu birkaç tur tekrarlanır.

Senin projende 4 ayrı güvenlik konusunu da bu sistemin üzerine inşa etmen isteniyor:

1. **Gizlilik/şifreleme (TLS):** Kurumlar ile sunucu arasındaki iletişim şifrelenmeli, araya biri girip trafiği okuyamamalı.
2. **Kimlik doğrulama:** Sunucu, sadece önceden tanıdığı 4 kurumu kabul etmeli; sahte biri "ben de kurumum" diyip katılamamalı.
3. **Saldırı (zehirleme):** Kayıtlı/yetkili kurumlardan biri **kötü niyetli** olursa ne olur? (Kendi etiketlerini bilerek bozarsa, örneğin saldırı kayıtlarını "normal" diye işaretlerse, ortak model ne kadar bozulur?) Buna **"model zehirleme" (poisoning)** veya özel olarak **"label flipping" (etiket çevirme)** deniyor.
4. **Savunma:** Bu zehirlemeye karşı basit bir savunma yöntemi uygulayıp, modelin ne kadar korunduğunu ölçmen gerekiyor.

Yani ödev üç ayağı olan bir proje: **makine öğrenmesi** (saldırı tespiti modeli) + **ağ güvenliği** (TLS, paket analizi) + **güvenlik saldırısı/savunması** (zehirleme ve savunma deneyi).

---

## 2. Terimler Sözlüğü (çok kısa, günlük dilden)

| Terim                                            | Ne anlama geliyor                                                                                                                                                                                                                                                                       |
| ------------------------------------------------ | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **MLP (Multi-Layer Perceptron)**                 | Basit bir yapay sinir ağı. Sayısal verileri girdi alır, birkaç katmandan geçirir, sonunda tek bir sayı (0 ile 1 arası "saldırı olasılığı" gibi) üretir.                                                                                                                                 |
| **ReLU**                                         | Sinir ağındaki bir katmanın çıkışına uygulanan basit bir matematiksel işlem (negatifleri sıfırlar). Detayını bilmen gerekmiyor, sadece "model mimarisinin bir parçası" de yeter.                                                                                                        |
| **BCEWithLogitsLoss**                            | Modelin ne kadar "yanıldığını" ölçen matematiksel formül (iki sınıflı — normal/saldırı — problemler için standart).                                                                                                                                                                     |
| **Epoch**                                        | Eğitim verisinin tamamının modele bir kez baştan sona gösterilmesi. "10 epoch" = veriyi 10 kez tekrar tekrar göster.                                                                                                                                                                    |
| **Batch size**                                   | Modelin her adımda bir kerede kaç kayıt üzerinden öğrendiği (128 = her adımda 128 satır).                                                                                                                                                                                               |
| **Adam**                                         | Modelin ağırlıklarını güncellemek için kullanılan standart bir optimizasyon algoritması.                                                                                                                                                                                                |
| **Accuracy / Precision / Recall / F1 / FPR**     | Modelin ne kadar iyi tahmin yaptığını ölçen farklı yüzdeler. Örneğin **Attack Recall** = gerçekten saldırı olan kayıtların kaçını model doğru yakaladı. **FPR (False Positive Rate)** = gerçekten normal olan kayıtlardan kaçına model yanlışlıkla "saldırı" dedi (yanlış alarm oranı). |
| **Federe Öğrenme (Federated Learning)**          | Yukarıda anlattığım: veriyi paylaşmadan, sadece model güncellemelerini paylaşarak ortak model eğitme yöntemi.                                                                                                                                                                           |
| **FedAvg**                                       | Federe öğrenmedeki en temel birleştirme yöntemi: her kurumun gönderdiği model güncellemelerinin ağırlıklı ortalamasını alır (ağırlık = o kurumun kaç kayıtla eğitim yaptığı).                                                                                                           |
| **IID / Non-IID**                                | "Verinin kurumlar arasında dağılımı dengeli mi, dengesiz mi?" IID = her kurumda normal/saldırı oranı aşağı yukarı aynı. Non-IID = kurumlar arasında bu oran çok farklı (biri çoğunlukla normal veri görüyor, biri çoğunlukla saldırı görüyor gibi).                                     |
| **TLS (Transport Layer Security)**               | İnternet trafiğini şifreleyen protokol (https'nin "s"si budur). Burada istemci–sunucu bağlantısını şifrelemek için kullanılacak.                                                                                                                                                        |
| **Sertifika / Sertifika zinciri**                | Sunucunun "gerçekten o sunucu olduğunu" kanıtlayan dijital kimlik belgesi. TLS bağlantısı kurulurken bu kontrol edilir.                                                                                                                                                                 |
| **Wireshark / tshark**                           | Ağ trafiğini (gidip gelen paketleri) yakalayıp gösteren bir program. Wireshark görsel arayüzlü, tshark komut satırı versiyonu.                                                                                                                                                          |
| **.pcap / .pcapng**                              | Wireshark ile kaydedilen ağ trafiği dosyası uzantıları — "bu trafiği gerçekten yakaladım" kanıtı.                                                                                                                                                                                       |
| **gRPC / HTTP2**                                 | Flower'ın (aşağıda) istemci-sunucu konuşması için kullandığı iletişim protokolü/formatı.                                                                                                                                                                                                |
| **Asimetrik anahtar çifti (açık/özel anahtar)**  | Biri gizli tutulan (özel anahtar), biri herkese açık olabilen (açık anahtar) iki parçalı şifreleme anahtarı. Burada her kurumun kimliğini kanıtlaması için kullanılacak (imza gibi).                                                                                                    |
| **SuperNode / "Authenticate SuperNodes"**        | Flower çatısının istemcilere verdiği isim ve bu istemcilerin kimliklerini açık anahtarla doğrulama özelliği.                                                                                                                                                                            |
| **Model zehirleme (poisoning) / Label flipping** | Yetkili bir kurumun, kendi verisindeki etiketleri kasıtlı olarak yanlış göstermesi (örn. saldırı kayıtlarının bir kısmını "normal" diye işaretlemesi) ve bunun ortak modele zarar vermesi.                                                                                              |
| **Savunma (Robust Aggregation)**                 | FedAvg'nin basit ortalama alma yöntemi yerine, "aşırı uçtaki" (muhtemelen zehirli) güncellemelerin etkisini azaltan alternatif birleştirme yöntemleri (örn. medyan alma).                                                                                                               |
| **Flower**                                       | Federe öğrenme deneyleri kurmak için kullanılan hazır bir Python kütüphanesi/çatısı (framework). Sunucu ve istemci kodunu senin yerine büyük ölçüde hazırlar.                                                                                                                           |
| **CICIoT2023**                                   | Kanada'daki bir üniversitenin yayınladığı, IoT ağ trafiği kayıtlarından oluşan, bu tür saldırı tespiti araştırmalarında standart olarak kullanılan hazır veri seti.                                                                                                                     |

---

## 3. Proje Mimarisi (büyük resim)

```
        ┌──────────────────────────┐
        │     Koordinatör Sunucu    │   (1 adet - Flower "server")
        │  - Model güncellemelerini │
        │    toplar, FedAvg yapar   │
        │  - TLS sertifikası var    │
        │  - Sadece kayıtlı 4       │
        │    istemciyi kabul eder   │
        └─────────────┬─────────────┘
           TLS şifreli │ bağlantı (4 ayrı kanal)
     ┌────────┬────────┼────────┬────────┐
     │        │        │        │        │
 İstemci1  İstemci2 İstemci3 İstemci4
 (kötü     (dürüst) (dürüst) (dürüst)
  niyetli
  olacak -
  Aşama D)
```

Her istemci kendi ayrı süreç/konteyner olarak çalışacak (yani 4 ayrı terminal/Docker konteyneri gibi — hepsi aynı Python programının içinde simüle edilmeyecek).

---

## 4. Aşama Aşama Ne Yapacağız?

### Aşama A — "Tek bilgisayarda" temel model (Federe olmayan, karşılaştırma için)
- Tüm 50.000 kaydı (25.000 normal + 25.000 saldırı) tek bir yerde birleştirip klasik bir MLP modeli eğiteceğiz.
- Bu, federe öğrenmenin "ne kadar başarı kaybına" (ya da kazancına) yol açtığını ölçmek için referans noktası olacak.
- Çıktı: eğitilmiş model + Accuracy/Precision/Recall/F1/FPR sonuçları + karışıklık matrisi (confusion matrix: model kaç saldırıyı doğru/yanlış bildi gibi bir tablo).

### Aşama B — Federe öğrenme sistemini kurmak
- Flower kütüphanesiyle 1 sunucu + 4 istemci süreci kuracağız.
- Her istemci kendi payına düşen veriyle, aynı MLP mimarisiyle yerel eğitim yapacak, sadece ağırlıkları sunucuya gönderecek.
- 10 "tur" (round) boyunca bu tekrarlanacak, FedAvg ile birleştirilecek.
- Hem "IID" (dengeli dağıtılmış veri) hem "Non-IID" (dengesiz dağıtılmış veri) senaryosunu deneyeceğiz ve karşılaştıracağız.

### Aşama C — Ağ güvenliği: TLS + paket yakalama
- İstemci-sunucu bağlantısını gerçek ağ soketleri üzerinden (localhost'ta farklı portlar/konteynerler) kuracağız.
- Bir kere **şifresiz**, bir kere **TLS ile şifreli** çalıştırıp Wireshark/tshark ile trafiği kaydedeceğiz.
- Şifresiz modda trafiğin okunabildiğini, TLS modda okunamadığını (ama bağlantının teknik olarak hâlâ çalıştığını) göstereceğiz.
- Ayrıca "yanlış/sahte sertifika" ile bağlanmaya çalışıp bağlantının reddedildiğini kanıtlayacağız.

### Aşama C2 — İstemci kimlik doğrulama
- Her istemciye ayrı bir açık/özel anahtar çifti üreteceğiz.
- Sunucu, sadece bu 4 kayıtlı anahtara sahip istemcileri kabul edecek.
- 4 "başarılı bağlantı" testi + 3 "başarısız bağlantı" testi (kayıtsız 5. istemci, yanlış özel anahtar, yetkisi kaldırılmış istemci) yapıp sunucu/istemci loglarıyla kanıtlayacağız.

### Aşama D — Zehirleme saldırısı deneyi
- İstemci 1'i "kötü niyetli" yapacağız: kendi yerel verisindeki saldırı kayıtlarının %30'unu (sonra %60 ve %100'ünü) "normal" diye yeniden etiketleyeceğiz.
- Bu zehirli veriyle eğitilen federe modelin, temiz modele göre performansının (özellikle Attack Recall ve FPR'ın) ne kadar bozulduğunu ölçeceğiz.
- TLS ve kimlik doğrulamanın bu saldırıyı **neden önleyemediğini** yazılı olarak açıklayacağız (çünkü istemci 1 zaten "yetkili" — sadece veri/etiket seviyesinde kötü niyetli, bağlantı seviyesinde değil).

### Aşama E — Savunma
- FedAvg yerine (ya da ona ek olarak) en az bir "robust aggregation" (dayanıklı birleştirme) yöntemi uygulayacağız — örn. koordinat bazlı medyan alma.
- Temiz / zehirlenmiş / savunmalı 3 senaryoyu aynı koşullarda karşılaştırıp savunmanın hem zehirlemeye karşı faydasını hem de temiz veride olası performans kaybını raporlayacağız.

---

## 5. Zorunlu Deney Matrisi (ödevin istediği 6 deney)

| Deney | Veri dağılımı | İletişim | Kötü niyetli istemci | Toplulaştırma |
|---|---|---|---|---|
| E1 | Merkezi (tek yerde) | Yerel eğitim (ağ yok) | Yok | — |
| E2 | IID | Şifresiz (izole test) | Yok | FedAvg |
| E3 | IID | TLS | Yok | FedAvg |
| E4 | Non-IID | TLS | Yok | FedAvg |
| E5 | IID | TLS | 1 istemci, %30/%60/%100 etiket değişimi | FedAvg |
| E6 | IID | TLS | E5 ile aynı saldırılar | Savunma yöntemi |

- E3–E6 her biri **3 farklı rastgele tohumla** (42, 43, 44) çalıştırılıp ortalama ± standart sapma raporlanacak.
- E2 sadece şifresiz/TLS karşılaştırması için — tek seferlik izole bir test, 3 tohum gerekmiyor.

---

## 6. Teslim Edilecekler (checklist)

- [ ] **Kaynak kod** + bağımlılık listesi (örn. `requirements.txt`, sabitlenmiş sürümlerle) + README (sıfırdan nasıl çalıştırılır)
- [ ] **6–10 sayfalık PDF rapor**: mimari, tehdit modeli, veri bölünmesi, deney düzeni, sonuç tabloları/grafikleri, ağ analizi, tartışma, kaynakça
- [ ] **En az 2 açıklamalı .pcap/.pcapng** dosyası (şifresiz + TLS karşılaştırması için)
- [ ] Kimlik doğrulama testlerinin (4 başarılı + 3 başarısız) logları
- [ ] **Hiçbir özel anahtar, parola veya erişim belirteci teslim dosyasına konulmayacak** (bunu .gitignore ile de garantileyeceğiz)
- [ ] Yapay zekâ araçlarından (yani benden) nerede/nasıl yardım alındığının açıklaması (rapor içinde bir bölüm)

**Not — not dağılımı:** Puanın büyük kısmı (90/100) **sözlü savunmada** (canlı çalıştırma + kod değişikliği istekleri + sorular). Yani kodun sadece çalışması yetmiyor, **senin de her parçayı anlatabilmen** gerekiyor. Bu yüzden plan boyunca sana her adımı neden yaptığımızı da açıklayacağım.

---

## 7. Önerilen Klasör Yapısı

```
DonemOdevi/
├── Odev.odt                 ← GitHub'a YÜKLENMEYECEK (gitignore'da)
├── PLAN.md                  ← bu belge
├── README.md                ← teslimat için (kurulum + çalıştırma talimatları)
├── report/                  ← PDF rapor ve kaynak (LaTeX/Markdown) burada
├── data/                    ← CICIoT2023'ten alınan ortak örneklem (muhtemelen gitignore'da, büyük dosya)
├── configs/                 ← ortak yapılandırma dosyası (seed, split oranları, ölçekleme parametreleri)
├── src/
│   ├── model.py             ← MLP mimarisi (Aşama A/B ortak)
│   ├── centralized_train.py ← Aşama A
│   ├── fl_server.py         ← Aşama B/C/C2 sunucu kodu
│   ├── fl_client.py         ← Aşama B/C/C2 istemci kodu
│   ├── poisoning.py         ← Aşama D (label flipping)
│   ├── defense.py           ← Aşama E (robust aggregation)
│   └── auth/                ← anahtar üretimi, kayıt, doğrulama yardımcı kodları
├── certs/                   ← TLS sertifikaları (ÖZEL ANAHTARLAR gitignore'da!)
├── captures/                ← .pcap/.pcapng dosyaları
└── results/                 ← tablo/grafik çıktıları
```

---

## 8. Git / GitHub Kullanımı — Önemli Güvenlik Notu

Sen repoyu kendin oluşturacaksın. Repo oluşturduktan sonra ilk işimiz birlikte şunları yapmak olacak:

1. `.gitignore` dosyası ekleyeceğiz; bu dosya şunları **asla** commit'lenmeyecek şekilde işaretleyecek:
   - `Odev.odt` (senin özel isteğin)
   - Özel anahtarlar (`*.key`, `*.pem` içindeki özel anahtar dosyaları)
   - Büyük veri seti dosyaları (`data/*.csv` gibi — GitHub'da yer kaplamasın, zaten paylaşılan ortak dosya)
   - `.pcap` dosyaları isteğe bağlı olarak büyükse LFS ile ya da ayrı paylaşılabilir
2. Ben hiçbir zaman `git push` ya da uzak sunucuya yükleme işlemini senden onay almadan yapmayacağım.

---

## 9. Önerilen Çalışma Sırası / Zaman Çizelgesi

Teslim tarihi "finallerden önceki hafta Pazartesi 17:00" olduğu için, geriye sayarak:

1. **1. hafta:** Ortam kurulumu (Python, Flower, veri seti indirme) + Aşama A (merkezi model) — bu en az riskli, önce "makine öğrenmesi" tarafını sağlam temele koyar.
2. **2. hafta:** Aşama B (temel federe öğrenme, IID/Non-IID) — şifresiz, kimlik doğrulamasız halde çalıştırmak (E1, E2'nin temeli).
3. **3. hafta:** Aşama C + C2 (TLS + kimlik doğrulama) — burada Wireshark kayıtlarını da alırız.
4. **4. hafta:** Aşama D (zehirleme) + Aşama E (savunma) — E5, E6 deneyleri.
5. **Son hafta:** 3 farklı tohumla tekrarlar (E3–E6), rapor yazımı, README, sözlü savunma provası.

Bunu senin gerçek takvimine (finaller ne zaman?) göre birlikte ayarlayabiliriz — istersen final tarihini söyle, haftaları ona göre netleştiririm.

---

## 10. Repo İsmi Önerileri

GitHub'da teknik ve açıklayıcı bir isim öneriyorum (küçük harf, tire ile ayrılmış — GitHub kuralı):

1. **`secure-federated-iot-ids`** *(önerilen)* — "güvenli federe IoT saldırı tespit sistemi" anlamına gelir, en açıklayıcı.
2. `fl-tls-poisoning-defense` — projenin güvenlik odaklı kısmını (TLS + zehirleme + savunma) ön plana çıkarır.
3. `federated-attack-detection-cic2023` — veri setine atıfta bulunur, akademik/ödev havası verir.
4. `bgt-donem-odevi-fl-ids` — dersin kısaltmasıyla daha kişisel/ders odaklı bir isim.

Hangisini istersen onu kullanabiliriz; istersen ben de repoyu `secure-federated-iot-ids` ismiyle burada (lokal olarak `git init`) hazırlayabilirim, GitHub'a push etmeyi sen üstlenirsin.

---

## 11. Sıradaki Adım

Bana şunları söylersen devam edelim:
- Repo ismini onaylıyor musun, değiştirmek ister misin?
- Git reposunu sen mi oluşturacaksın (yerelde `git init` + GitHub'da boş repo), yoksen yerel `git init`'i ben yapayım mı (GitHub'a push etmeden)?
- Python ortamı (örn. `conda`, `venv`) tercihin var mı, yoksa senin için ben mi kurayım?
- Final tarihini söylersen zaman çizelgesini netleştiririm.
