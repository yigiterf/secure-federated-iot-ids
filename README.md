# secure-federated-iot-ids

Bilgi Güvenliğinin Temelleri dersi dönem ödevi.

Fikir: 4 ayrı istemcinin kendi IoT trafiği kayıtlarını birbirine göstermeden, federe öğrenme (federated learning) ile ortak bir saldırı tespit modeli eğitmesi. Bunun üzerine istemci-sunucu iletişimi TLS ile şifreleniyor, istemciler kimlik doğrulamasından geçiyor, ardından yetkili bir istemcinin kasıtlı etiket bozması (label flipping / model zehirleme) ile ortak modelin ne kadar bozulduğu ve buna karşı basit bir savunmanın işe yarayıp yaramadığı inceleniyor.

Veri seti: [CICIoT2023](https://www.unb.ca/cic/datasets/iotdataset-2023.html).
Federe öğrenme çatısı: [Flower](https://flower.ai/).

## Durumu

Şu an geliştirme sürecinde. Dersten paylaşılacak ortak veri örneklemi henüz elimde değil, o yüzden önce veri setinden bağımsız kısımlarla (model mimarisi, TLS sertifikaları, istemci kimlik doğrulama, federe öğrenme iskeleti, zehirleme/savunma mantığı) ilerliyorum. Veri elime geçince merkezi eğitim ve federe deneylerin gerçek sonuçlarını ekleyeceğim.

## Kurulum

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Klasör yapısı

- `src/` — kaynak kodlar (model, veri hazırlama, federe sunucu/istemci, kimlik doğrulama, zehirleme, savunma)
- `configs/` — tüm deneylerde sabit tutulan ayarlar (seed, train/val/test oranı, hiperparametreler, yetkili istemci kaydı)
- `certs/` — TLS sertifikaları ve istemcilerin açık anahtarları (özel anahtarlar repoya dahil değil, bkz. `.gitignore`)
- `keys/` — istemci özel anahtarları (repoya dahil DEĞİL)
- `scripts/` — yardımcı script'ler ve testler
- `data/` — veri seti (repoya dahil değil, CICIoT2023'ten ayrıca indirilmeli)
- `report/` — dönem ödevi raporu
- `captures/` — TLS/şifresiz karşılaştırması için alınan ağ paket kayıtları (.pcap)
- `results/` — deney çıktıları (tablolar, grafikler, test logları)

## Çalıştırma

Henüz gerçek veri yok, bu yüzden her şey sentetik veriyle test ediliyor. Gerçek veri gelince bu bölüm güncellenecek.

TLS sertifikalarını ve istemci anahtarlarını üret (bir kere yeterli):
```bash
./scripts/generate_tls_certs.sh
./scripts/generate_client_keys.sh
```

İstemci kimlik doğrulama testleri (4 pozitif + 3 negatif):
```bash
python3 scripts/test_auth.py
```

Merkezi (federe olmayan) eğitim, sentetik veriyle:
```bash
python3 -m src.centralized_train --synthetic
```

Federe öğrenme sistemi (1 sunucu + 4 ayrı istemci süreci), sentetik veriyle:
```bash
./scripts/test_fl_local.sh          # şifresiz hızlı test
./scripts/test_fl_local.sh --tls    # TLS ile
```

Yanlış sertifikayla bağlantının reddedildiğini gösteren test:
```bash
./scripts/test_tls_rejection.sh
```

## Yapay zekâ kullanımı

Geliştirme sürecinde Claude (Anthropic) kullanıldı. Hangi kısımlarda ne şekilde yararlanıldığı rapor içinde ayrıca açıklanacak.
