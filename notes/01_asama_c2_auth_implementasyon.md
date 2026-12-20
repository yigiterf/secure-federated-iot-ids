# Aşama C2 — İstemci Kimlik Doğrulama: Ne Yaptık, Neden Böyle?

## Fikir
Sunucu, bağlanan bir istemcinin "ben gerçekten client_1'im" demesine güvenmiyor. Bunun yerine **imzalı kanıt** istiyor: "Eğer gerçekten client_1'sen, şu rastgele sayıyı (challenge) kendi özel anahtarınla imzala, ben de senin kayıtlı açık anahtarınla doğrularım."

Bu, günlük hayattaki bir analojiye benziyor: biri "ben falanca kişiyim" dediğinde kimliğine bakman gibi — ama burada "kimlik" matematiksel bir imza.

## Neden Ed25519?
Ed25519, RSA'ya göre çok daha küçük anahtarlar üretir ve imzalama/doğrulama çok hızlıdır. Flower'ın kendi "Authenticate SuperNodes" özelliği de benzer bir mantık kullanıyor. Ödev metninde zaten "Aynı güvenlik hedefini sağlayan belgelenmiş bir eşdeğer de kabul edilir" diyor — biz kendi sadeleştirilmiş eşdeğerimizi yazdık ki hem anlaşılır olsun hem Flower'ın iç sürüm detaylarına bağımlı kalmayalım.

## Neden Python `cryptography` kütüphanesi değil de `openssl` komut satırı?
İnternet bağlantımız o an çok yavaş/kopuk olduğu için Python paketi kurulumunu bekleyemedik. `openssl` zaten işletim sisteminde hazır kurulu geliyor, hiçbir ek paket gerektirmiyor. `openssl pkeyutl -rawin` komutu Ed25519 gibi "ham mesajı doğrudan imzalayan" (ön-hash gerektirmeyen) algoritmaları destekliyor — bunu küçük bir Python fonksiyonuyla (`subprocess` ile openssl'i çağırarak) sardık (`src/auth/sign_verify.py`).

İleride istersek bunu `cryptography` paketiyle de (pip kurulduktan sonra) birebir aynı sonucu verecek şekilde yeniden yazabiliriz; ama openssl zaten güvenlik açısından endüstri standardı olduğu için bu bir "geçici çözüm" değil, kalıcı olarak da kullanılabilir.

## Dosyalar
- `scripts/generate_client_keys.sh` → 4 istemci için anahtar üretir. Özel anahtarlar `keys/` (asla git'e girmez), açık anahtarlar `certs/clients/` (git'e girer, çünkü açık anahtar paylaşılması gereken bilgidir).
- `configs/authorized_clients.json` → sunucunun "yetkili istemciler listesi". Her istemci için açık anahtarın dosya yolu ve `revoked` (yetkisi kaldırıldı mı?) bilgisi var.
- `src/auth/sign_verify.py` → ham imzalama/doğrulama fonksiyonları.
- `src/auth/server_auth.py` → sunucunun asıl karar mekanizması: `authenticate_client(...)`. Üç farklı red sebebi döndürebiliyor: `UNKNOWN_CLIENT`, `REVOKED`, `BAD_SIGNATURE`.
- `scripts/test_auth.py` → ödevin istediği 4 pozitif + 3 negatif testi otomatik çalıştırıp `results/auth_test_log.txt`'e kaydeder. Çalıştırdık, hepsi beklendiği gibi sonuçlandı.

## Henüz Yapılmayan (İleride)
Bu modül şu an **bağımsız/izole** çalışıyor — gerçek bir ağ bağlantısı (soket) üzerinden değil. Aşama B/C'de Flower sunucu-istemci kodunu yazarken, istemci bağlandığı anda bu `authenticate_client` fonksiyonunu çağırıp sonucuna göre bağlantıyı kabul/red edeceğiz. O zaman "sunucu günlükleri ve istemci çıktıları" ödevin istediği gibi gerçek bir bağlantı üzerinden de görünür hale gelecek.
