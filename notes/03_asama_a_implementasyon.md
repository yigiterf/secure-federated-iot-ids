# Aşama A — Merkezi MLP Eğitimi: Ne Yaptık?

`src/centralized_train.py`, ödevin istediği mimariyi (`src/model.py`: 64-32-1, ReLU, BCEWithLogitsLoss) Adam ile eğitiyor, epoch başına eğitim kaybını yazdırıyor, doğrulama verisiyle izliyor, sonunda test kümesinde Accuracy/Precision/Attack Recall/F1/FPR + karışıklık matrisi (confusion matrix) hesaplıyor.

## `--synthetic` bayrağı ne işe yarıyor?
Gerçek veri (CICIoT2023 örneklemi) elimize henüz geçmedi. Ama kodun doğru çalışıp çalışmadığını (veri yükleme, batch'leme, kayıp fonksiyonu, metrik hesaplama...) test etmek için **tamamen rastgele** sayılardan oluşan sahte bir veri seti ürettik (`make_synthetic_data`). Burada özellikler de etiketler de rastgele ve birbirinden bağımsız olduğu için model hiçbir şey "öğrenemiyor" — bu yüzden test doğruluğunun ~%50 (yazı tura atmak gibi) çıkması **beklenen ve doğru** bir sonuç. Önemli olan, kodun hatasız baştan sona çalışması.

Gerçek veri gelince tek yapmamız gereken `load_real_data()` fonksiyonunu doldurmak (data_prep.py'deki fonksiyonları çağıracak) — `train()` fonksiyonunun geri kalanı hiç değişmeyecek.

## Neden GPU'lu torch kuruldu?
`pip install torch flwr` komutunu çalıştırdığımızda, bilgisayarında gerçekten bir NVIDIA GPU (RTX 4050) olduğu tespit edilip GPU destekli sürüm indirildi (CPU-only sürümü denediğimizde ağ sorunları yüzünden indirilemedi). Bizim modelimiz çok küçük (64-32-1 nöron) olduğu için GPU'nun hızına hiç ihtiyacımız yok, CPU'da da göz açıp kapayana kadar eğitiliyor (0.47 saniyede 10 epoch) — ama paket zaten kurulu olduğu için öylece bıraktık, bir sorun teşkil etmiyor.
