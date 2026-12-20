# Gerçek Veri Geldikten Sonra: Ne Değişti, Ne Çalıştırdık?

## Hocanın Verdiği Paket
`FL_TLS_Ortak_Veri_v1.zip` içinde tam olarak PLAN.md'de tahmin ettiğimiz şeyler vardı: hazır train/val/test (40.000/5.000/5.000), sabit ölçekleme parametreleri (`ortak_yapilandirma.json`), bir bütünlük dosyası (`SHA256SUMS.txt`) ve isteğe bağlı bir yükleme script'i (`veri_yukle.py`). Önce `sha256sum -c` ile bütünlüğü doğruladık (tüm dosyalar "OK" çıktı), sonra `veri_yukle.py`'yi (hiçbir ağ çağrısı/subprocess içermediğini görüp) güvenle çalıştırdık.

## `configs/common_config.yaml`'ı Neden Bıraktık?
Kendi tahmini yapılandırmamızdaki TÜM değerler (seed 42, lr 0.001, batch 128, 10 epoch, 10 tur) hocanın resmi `ortak_yapilandirma.json`'ındakilerle birebir aynı çıktı — işimiz kolaylaştı. Ama iki ayrı dosyada aynı sayıları tutmak, ileride biri güncellenip diğeri unutulursa sessiz bir tutarsızlığa yol açabilirdi. Bu yüzden **tek kaynak** (resmi json) ilkesine geçtik: `src/data_prep.py`, `centralized_train.py`, `fl_server.py`, `fl_client.py` artık hepsi `ortak_yapilandirma.json`'ı okuyor.

## `data_prep.py` Nasıl Değişti?
Eskiden (veri yokken) "kendi örneklememizi biz oluşturursak" diye bir senaryo için yazılmıştı (`sample_balanced`, kendi `fit_scaling_params`'ımız). Artık buna gerek yok — hoca zaten örneklemiş ve ölçeklemiş. Yeni haliyle dosya:
- Bütünlük doğrulama (`verify_integrity`)
- train/val/test yükleme + resmi ölçekleme uygulama (`load_split`)
- İstemcilere bölme: `partition_iid` (4×10.000, 5.000/5.000) ve `partition_non_iid` (föydeki %20/40/60/80 normal oranları)

Bölme fonksiyonlarını test ettik: toplam 40.000 kaydın tamamı, hiç çakışma olmadan, tam olarak istenen sayılarla 4 istemciye dağılıyor.

## Federe Tarafta Önemli Bir Düzeltme: Merkezi Değerlendirme
Resmi yapılandırmada açıkça şöyle yazıyor: *"evaluation: merkezi, sunucu tarafında val ve test ile"*. Yani değerlendirme istemcilerin kendi yerel verisiyle DEĞİL, sunucunun elindeki val/test ile yapılmalı. Flower'ın `FedAvg` stratejisi `evaluate_fn` adında tam bunun için bir kanca (hook) sunuyor: her turun sonunda sunucu, güncel ortak modeli KENDİ elindeki val.csv ile değerlendiriyor; son turda ayrıca test.csv ile de değerlendirip sonucu `results/experiments/<isim>.json`'a kaydediyor. Bunu `fl_server.py`'deki `make_evaluate_fn` fonksiyonuyla kurduk ve gerçek veriyle test ettik (2 turluk hızlı testte val/test metrikleri beklenen gibi geldi: round 0'da rastgele başlangıç ağırlıklarıyla ~%50 doğruluk, 2. turda ~%98).

## Deney Çalıştırıcı (`scripts/run_experiment.py`)
E2-E6'nın HER BİRİ "1 sunucu + 4 ayrı süreç" gerektiriyor ve E3-E6 3 farklı tohumla (42/43/44), E5-E6 ayrıca 3 farklı etiket-çevirme oranıyla (0.3/0.6/1.0) tekrarlanmalı — elle çalıştırmak 25 ayrı terminal komutu demek. Bunun yerine `run_experiment.py` her koşu için gerçekten `subprocess.Popen` ile ayrı süreçler başlatıp bitmelerini bekliyor, sonucu kaydediyor. `python scripts/run_experiment.py matrix` tüm 25 koşuyu sırayla çalıştırıyor.

## Sonuçların Toplanması (`scripts/aggregate_results.py`)
E3-E6 gibi birden fazla tohumla tekrarlanan deneylerde, ödev "ortalama ve standart sapma raporlayınız" diyor. Bu script `results/experiments/*.json` içindeki tüm koşuları okuyup aynı deneyin farklı tohumlarını grupluyor (örn. `E3_iid_tls_seed42/43/44` -> `E3_iid_tls` grubu) ve her metrik için ortalama±std hesaplıyor, hem JSON hem de rapora doğrudan yapıştırılabilecek bir Markdown tablosu üretiyor.
