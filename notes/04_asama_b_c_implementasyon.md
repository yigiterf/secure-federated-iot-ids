# Aşama B/C — Flower Sunucu/İstemci + TLS: Ne Yaptık, Neler Çıktı?

## Dosyalar
- `src/fl_common.py` — PyTorch model ağırlıkları ile Flower'ın beklediği "düz numpy listesi" formatı arasında çeviri yapan 2 küçük fonksiyon.
- `src/fl_client.py` — bir istemci sürecini başlatır. Şu an **sentetik** (rastgele) veriyle çalışıyor (gerçek veri gelince `make_synthetic_client_data` yerine istemcinin kendi payına düşen gerçek alt küme konacak). `--poison-flip-ratio` verilirse (Aşama D), eğitimden önce kendi etiketlerinin bir kısmını bozuyor.
- `src/fl_server.py` — koordinatör sunucuyu başlatır. `--strategy fedavg` (varsayılan, E2-E5) veya `--strategy median` (bizim savunma yöntemimiz, E6) seçilebiliyor. TLS sertifikaları verilirse (`--ca-cert`, `--server-cert`, `--server-key`) şifreli, verilmezse şifresiz çalışıyor.

## Gerçekten Test Ettik mi?
Evet — bunlar sadece "yazıldı ama denenmedi" kod değil. Gerçekten çalıştırdık:
1. **Şifresiz mod:** 1 sunucu + 4 istemci, hepsi GERÇEKTEN ayrı işletim sistemi süreci (process) olarak (`scripts/test_fl_local.sh`), 2 federe tur başarıyla tamamlandı.
2. **TLS modu:** Aynı test, bu sefer `certs/ca.pem` + `certs/server.pem` + `certs/server.key` ile — yine başarıyla tamamlandı.
3. **Medyan (savunma) stratejisi:** `--strategy median` ile de 2 tur sorunsuz tamamlandı — yani `src/defense.py`'deki fonksiyonumuz gerçekten Flower'ın içine doğru bağlanmış.
4. **Zehirli istemci bayrağı:** `client_1`'e `--poison-flip-ratio 0.3` verdiğimizde, logda "ZEHİRLENDİ: etiketlerin %30'i çevrildi" çıktısını gördük — yani `src/poisoning.py` da gerçek Flower istemcisine bağlı.
5. **Yanlış sertifika testi (`scripts/test_tls_rejection.sh`):** Gerçek sunucumuzun sertifikasıyla hiç alakası olmayan, bambaşka bir "rogue" CA ürettik ve istemciye KASITLI olarak bu yanlış CA'yı verdik. Sonuç: bağlantı TLS el sıkışması sırasında reddedildi, hata mesajı net:
   `CERTIFICATE_VERIFY_FAILED: unable to get local issuer certificate`
   Bu, ödevin istediği "yanlış sertifikayla bağlantı reddedilsin" kanıtının tam karşılığı. Log: `results/fl_local_test_logs/client_tls_reject_test.log`.

## Önemli Bir Not: Flower'ın "deprecated" Uyarısı
`fl.client.start_numpy_client` ve `fl.server.start_server` fonksiyonları, kurulan Flower sürümünde (1.45 — çok güncel) **kullanımdan kaldırılmak üzere** işaretlenmiş durumda. Flower artık yeni bir mimari öneriyor: `flower-supernode` (istemci) ve `flower-superlink` (sunucu) adında ayrı CLI araçları + `ClientApp`/`ServerApp` nesneleri. Bizim kullandığımız eski API hâlâ ÇALIŞIYOR (test ettik, hatasız tamamlanıyor) ama ileride (başka bir Flower sürümünde) kaldırılabilir.

**Şimdilik bilerek eski API ile devam ediyoruz** çünkü:
- Çalıştığını kanıtladık.
- Daha basit/az kod ile aynı güvenlik hedeflerine ulaşıyoruz.
- Ödev metninde zaten "Flower (veya aynı işlevi sağlayan bir çatı)" deniyor — yani Flower'ın hangi API'sini kullandığımız serbest.

Eğer zaman kalırsa veya hoca spesifik olarak yeni `flower-supernode`/`ClientApp` mimarisini isterse, bunu ileride bir aşamada taşıyabiliriz (notes dosyasına not düşüldü, PLAN.md'nin genel akışını bozmaz).

## Henüz Eksik Olan
- Gerçek veri entegrasyonu (hem merkezi hem federe tarafta).
- Aşama C2'deki kimlik doğrulama katmanımız (`src/auth/`) henüz bu Flower sunucusuna BAĞLANMADI — şu an ayrı/izole çalışıyor. Veri işi bitince bunu da sunucunun istemci kabul mantığına ekleyeceğiz.
- Gerçek Wireshark/tshark paket yakalama (şimdiye kadarki testler trafiğin TLS ile şifrelendiğini/reddedildiğini DOĞRULADI ama henüz paket düzeyinde görsel kanıt almadık — bu, veri + asıl deney aşamasında yapılacak).
