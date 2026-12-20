# Aşama D & E — Zehirleme ve Savunma: Ne Yaptık, Neden Böyle?

## Aşama D — `src/poisoning.py`

`flip_attack_labels_to_benign(df, label_col, flip_ratio, seed, ...)`:
- Veri çerçevesindeki (DataFrame) etiket sütununda `1` (Saldırı) olan satırları buluyor.
- Bunların `flip_ratio` (örn. 0.3 = %30) kadarını rastgele seçip `0` (Normal) yapıyor.
- `seed` parametresi önemli: aynı seed ile her çalıştırdığımızda AYNI kayıtlar çevrilir — bu da deneyin tekrarlanabilir olmasını sağlıyor (ödev 3 farklı seed ile tekrar istiyor: 42, 43, 44 — her biri farklı ama kendi içinde tutarlı bir "hangi kayıtlar çevrildi" seçimi yapacak).
- Normal (0) etiketli hiçbir kayıda dokunmuyor — sadece saldırı kayıtları etiketi bozuluyor, bu da gerçek "label flipping" saldırısının tanımı.

Sentetik (1000 satırlık rastgele) veriyle test ettik: %30 isteyince gerçekten saldırı kayıtlarının tam %30'u (158/527) çevrildi, normal kayıtlar hiç değişmedi.

## Aşama E — `src/defense.py`

İki fonksiyon var:

1. **`fedavg_aggregate`** — ödevin varsayılan yöntemi. Her istemcinin gönderdiği ağırlıkları, o istemcinin kaç kayıtla eğitim yaptığına göre ağırlıklı ortalamasını alıyor. Sorun: bir istemci "zehirli" bile olsa, ortalamaya dahil ediliyor ve payına düşen kadar sonucu bozuyor.

2. **`coordinate_median_aggregate`** — savunma yöntemi. Ortalama yerine **medyan** kullanıyor. Medyanın önemli özelliği: "ortadaki değeri" seçtiği için, aşırı uç bir değer (zehirli istemcinin gönderdiği) medyanı neredeyse hiç etkilemiyor (3 dürüst + 1 zehirli durumunda, zehirli değer en uçta kalıp medyana giremiyor).

### Yaptığımız sağlık testi (gerçek deney değil!)
3 "dürüst" istemciyi taklit eden, birbirine yakın (0'a yakın) rastgele ağırlıklar + 1 "zehirli" istemciyi taklit eden çok uç bir değer (50.0) ürettik:
- FedAvg sonucu: ortalama |değer| = 12.5 → zehirli istemci sonucu ciddi şekilde bozdu.
- Medyan sonucu: ortalama |değer| = 0.003 → neredeyse hiç bozulmadı.

Bu, ödevin E5 (zehirleme) ve E6 (savunma) deneylerinde göreceğimiz mantığın küçük, kontrollü bir kanıtı. **Gerçek deney**, bu fonksiyonları gerçek CICIoT2023 verisiyle eğitilmiş gerçek model ağırlıklarına uygulayıp Attack Recall/FPR/F1 üzerindeki etkiyi ölçmek olacak — bu kısmı veri gelince yapacağız.

## Sırada Ne Var?
Bu iki fonksiyon şu an "saf" (pure) fonksiyonlar — herhangi bir ağ/Flower bağlantısı olmadan çalışıyorlar. Aşama B'de Flower sunucu kodunu yazarken, Flower'ın "aggregation strategy" (toplulaştırma stratejisi) arayüzüne bu fonksiyonları bağlayacağız; böylece E3/E4 deneylerinde `fedavg_aggregate`, E6 deneyinde `coordinate_median_aggregate` kullanılacak.
