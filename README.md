# secure-federated-iot-ids

Bilgi Güvenliğinin Temelleri dersi dönem ödevi.

Fikir: 4 ayrı istemcinin kendi IoT trafiği kayıtlarını birbirine göstermeden, federe öğrenme (federated learning) ile ortak bir saldırı tespit modeli eğitmesi. Bunun üzerine istemci-sunucu iletişimi TLS ile şifreleniyor, istemciler kimlik doğrulamasından geçiyor, ardından yetkili bir istemcinin kasıtlı etiket bozması (label flipping / model zehirleme) ile ortak modelin ne kadar bozulduğu ve buna karşı basit bir savunmanın işe yarayıp yaramadığı inceleniyor.

Veri seti: [CICIoT2023](https://www.unb.ca/cic/datasets/iotdataset-2023.html).
Federe öğrenme çatısı: [Flower](https://flower.ai/).

## Durumu

E1-E6 deney matrisinin tamamı (25 federe koşu dahil) gerçek veriyle tamamlandı. Özet sonuçlar `results/summary.md`, grafikler `report/figures/`, tam rapor `report/rapor.md` içinde. İstemci kimlik doğrulaması hem izole hem gerçek TCP soketi + Flower üzerinden uçtan uca doğrulandı. Paket yakalama kanıtları (şifresiz/TLS, 2 ve 10 turluk) `captures/` altında; ağ/işletim ölçümleri `results/network_ops_measurements.md` içinde.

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
- `data/FL_TLS_Ortak_Veri_v1/` — hocanın paylaştığı ortak veri paketi (repoya dahil DEĞİL, bkz. aşağıdaki "Veri setini yerleştirme")
- `report/` — dönem ödevi raporu
- `captures/` — TLS/şifresiz karşılaştırması için alınan ağ paket kayıtları (.pcap)
- `results/` — deney çıktıları (tablolar, grafikler, test logları)

## Veri setini yerleştirme

Hocanın paylaştığı `FL_TLS_Ortak_Veri_v1` paketini (zip) açıp şu şekilde yerleştirin:
```
data/FL_TLS_Ortak_Veri_v1/
├── README.md
├── ortak_yapilandirma.json
├── veri_yukle.py
├── SHA256SUMS.txt
└── veri/{train,val,test}.csv
```
Bütünlüğü doğrulayın:
```bash
cd data/FL_TLS_Ortak_Veri_v1 && sha256sum -c SHA256SUMS.txt && cd -
```

## Çalıştırma

TLS sertifikalarını ve istemci anahtarlarını üret (bir kere yeterli):
```bash
./scripts/generate_tls_certs.sh
./scripts/generate_client_keys.sh
```

İstemci kimlik doğrulama testleri (4 pozitif + 3 negatif):
```bash
python3 scripts/test_auth.py
```

Merkezi (federe olmayan) eğitim — E1 (gerçek veriyle):
```bash
python3 -m src.centralized_train --save-results results/e1_centralized.json
```
(`--synthetic` eklenirse veri bağımsız boru hattı sağlık testi yapar.)

Federe öğrenme sistemi (1 sunucu + 4 ayrı istemci süreci), sentetik veriyle:
```bash
./scripts/test_fl_local.sh          # şifresiz hızlı test
./scripts/test_fl_local.sh --tls    # TLS ile
```

Yanlış sertifikayla bağlantının reddedildiğini gösteren test:
```bash
./scripts/test_tls_rejection.sh
```

İstemci kimlik doğrulamasının gerçek TCP soketi üzerinden testi (4 pozitif + 3 negatif):
```bash
python3 scripts/test_network_auth.py
```

E2-E6 deney matrisinin tamamını çalıştırma (25 koşu; `--resume` yarım kalan koşuları atlar):
```bash
python3 scripts/run_experiment.py matrix --resume
python3 scripts/aggregate_results.py      # ortalama±std özet tablosu
python3 scripts/make_plots.py             # report/figures/ altına grafikler
```

Ağ/işletim ölçümleri (veri miktarı + çalışma süresi), gerçek süreçlerle kimlik reddi testi ve rapor PDF'i:
```bash
ROUNDS=10 ./scripts/capture_traffic.sh plaintext && ROUNDS=10 ./scripts/capture_traffic.sh tls
python3 scripts/measure_network.py        # results/network_ops_measurements.md
./scripts/test_auth_fl_clients.sh         # results/auth_negative_logs/
python3 scripts/build_report_pdf.py       # report/rapor.pdf
```

## Rapor

Tam rapor: [`report/rapor.md`](report/rapor.md). Deney sonuçları özeti: [`results/summary.md`](results/summary.md).

## Yapay zekâ kullanımı

Geliştirme sürecinde Claude (Anthropic) kullanıldı; hangi bileşenlerde nasıl yararlanıldığı `report/rapor.md` içindeki "Yapay Zekâ Kullanımı" bölümünde ayrıntılı açıklanmıştır.
