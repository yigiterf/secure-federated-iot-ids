Model: 4,673 parametre x 4 bayt (float32) = 18.3 KiB / aktarım.

| Yakalama | Paket | Sunucu→istemci yük (KiB) | İstemci→sunucu yük (KiB) | Toplam kablo (KiB) | Kuramsal yük s→i / i→s (KiB) |
|---|---:|---:|---:|---:|---:|
| Şifresiz, 2 tur (kanıt) | 180 | 154.2 | 173.8 | 339.6 | 146.0 / 164.3 |
| TLS 1.3, 2 tur (kanıt) | 184 | 169.3 | 181.1 | 362.2 | 146.0 / 164.3 |
| Şifresiz, 10 tur | 477 | 766.5 | 787.2 | 1,584.4 | 730.2 / 748.4 |
| TLS 1.3, 10 tur | 461 | 783.8 | 796.5 | 1,610.0 | 730.2 / 748.4 |

TLS'in 10 turluk toplam kablo trafiğine etkisi: 25.6 KiB (%+1.6).

| Deney | n | Süre, 10 tur (sn) |
|---|---:|---:|
| E1 merkezi eğitim (10 epoch) | 1 | 1.71 |
| E2_plaintext_iid | 1 | 26.4 |
| E3_iid_tls | 3 | 27.1 ± 2.1 |
| E4_noniid_tls | 3 | 25.0 ± 1.7 |
| E5_poison100 | 3 | 25.7 ± 6.4 |
| E5_poison30 | 3 | 24.7 ± 2.2 |
| E5_poison60 | 3 | 19.8 ± 2.3 |
| E6_defense_poison100 | 3 | 53.9 ± 20.6 |
| E6_defense_poison30 | 3 | 29.5 ± 3.2 |
| E6_defense_poison60 | 3 | 50.6 ± 9.8 |
| TIMING_fedavg | 3 | 18.8 ± 4.1 |
| TIMING_median | 3 | 17.3 ± 2.6 |
