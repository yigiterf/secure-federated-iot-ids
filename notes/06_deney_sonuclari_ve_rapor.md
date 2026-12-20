# Deney Sonuçları, C2 Entegrasyonu ve Rapor: Son Durum

## Karşılaşılan ve Çözülen Bir Sorun: GPU Bellek Çakışması
Deney matrisini (25 koşu) ilk çalıştırdığımızda, 21. koşuda (E6, medyan savunma) istemci süreçlerinden 3'ü `CUDA_ERROR_OUT_OF_MEMORY` ile çöktü. Sebebi: bu bilgisayarda zaten SENİN başka bir eğitim işin (`src/train.py`, farklı bir proje) GPU'nun ~4.3GB'ını kullanıyordu; bizim 5 sürecimiz (1 sunucu + 4 istemci) aynı anda GPU'ya erişmeye çalışınca geri kalan bellek yetmedi. Çözüm: `run_experiment.py`'deki her alt sürece `CUDA_VISIBLE_DEVICES=""` ortam değişkeni verildi — modelimiz zaten çok küçük olduğu için GPU'ya hiç ihtiyacımız yok, CPU'da sorunsuz ve hızlı çalışıyor. `--resume` bayrağı da eklendi, böylece zaten tamamlanmış 20 koşuyu tekrar çalıştırmaya gerek kalmadı.

## C2'nin Gerçek Ağ Bağlantısına Entegrasyonu
Daha önce kimlik doğrulama (Ed25519 imza/doğrulama) sadece Python fonksiyon çağrılarıyla (aynı süreç içinde) test edilmişti. Şimdi `src/auth/network_auth.py` ile bunu GERÇEK bir TCP soketi üzerinden yapan bir "kapı" kurduk: istemci, Flower'a bağlanmadan ÖNCE bu kapıya bağlanıp kimliğini kanıtlamak zorunda; reddedilirse Flower'a hiç bağlanmıyor. Hem bu kapıyı tek başına (4 pozitif + 3 negatif, gerçek TCP ile) hem de kapı+Flower'ı BİRLİKTE (uçtan uca, gerçek veriyle, 2 federe tur) test ettik — ikisi de başarılı.

## Deney Sonuçlarının Yorumu
En dikkat çekici bulgu: 4 istemciden sadece 1'inin (eşit ağırlıklı FedAvg altında) etiket çevirmesi, %100 oranında bile olsa, Attack Recall'u sadece 0.0013 düşürdü. Bu "sonuç çıkmadı, bir şey ters gitti" değil — matematiksel olarak beklenen bir durum: 3 dürüst istemcinin doğru gradyanı, 1 zehirli istemcinin etkisini büyük ölçüde "sulandırıyor". Ödev zaten bu ihtimali öngörüyor ("etki anlamlı değilse raporlayıp nedenini tartışınız" diyor) — rapor bölüm 7-iii'te bunu ayrıntılı açıkladık.

## Rapor (`report/rapor.md`)
Ödevin istediği 6-10 sayfalık raporun TASLAĞI artık gerçek verilerle dolu: mimari, tehdit modeli, veri bölünmesi, tüm deney tabloları (E1-E6), 3 grafik (`report/figures/`), 5 analiz sorusunun yanıtları, ölçekleme/veri sızıntısı tartışması, ve yapay zekâ kullanım açıklaması. Henüz PDF'e çevrilmedi (Markdown halinde) — pandoc kurulu değil, istersen onu da kurup PDF üretebiliriz.

## Kalan Tek Şey: Paket Yakalama (Wireshark/tshark)
`tshark` kurulumu için `sudo apt-get install -y tshark` komutunu terminal sekmesinde çalıştırdık ama şifre girişinde bekliyor — senin terminale şifreni girmen gerekiyor. Bu, ödevin istediği .pcap kanıtı için son eksik parça.
