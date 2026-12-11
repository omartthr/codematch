# CodeMatch Deney 01 — AST Tabanlı Fonksiyon Benzerliği

Bu rapor deney çalıştırıcısının gerçek çıktılarından otomatik üretilmiştir. Skorlar işlevsel eşdeğerlik olasılığı değildir.

## Sonuçlar

| Fonksiyon A | Fonksiyon B | Beklenen ilişki | Raw AST | Normalize AST |
|---|---|---|---:|---:|
| `sum_builtin` | `sum_builtin_copy` | equivalent | 1.0000 | 1.0000 |
| `add` | `add_renamed` | equivalent | 1.0000 | 1.0000 |
| `sum_builtin` | `total_values` | equivalent | 1.0000 | 1.0000 |
| `sum_builtin` | `sum_loop` | equivalent | 0.5217 | 0.4783 |
| `add` | `subtract` | similar_but_not_equivalent | 0.9412 | 0.9412 |
| `add` | `multiply` | similar_but_not_equivalent | 0.9412 | 0.9412 |
| `linear_search` | `linear_search_while` | equivalent | 0.7708 | 0.3333 |
| `linear_search` | `contains_value` | similar_but_not_equivalent | 0.4746 | 0.4407 |
| `max_builtin` | `max_loop` | equivalent | 0.3750 | 0.3438 |
| `absolute_branch` | `absolute_expression` | equivalent | 0.6383 | 0.4681 |
| `first_or_none` | `is_even` | different | 0.6190 | 0.5238 |
| `factorial` | `greet` | different | 0.4211 | 0.3860 |
| `subtract` | `multiply` | similar_but_not_equivalent | 0.9412 | 0.9412 |

## İlişki sınıfına göre ortalamalar

- `equivalent` (7 çift): raw=0.7580, normalize=0.6605
- `similar_but_not_equivalent` (4 çift): raw=0.8246, normalize=0.8161
- `different` (2 çift): raw=0.5201, normalize=0.4549

## Araştırma sorularının değerlendirmesi

- **İsim değişiklikleri:** `add`/`add_renamed` için raw skor 1.0000, normalize skor 1.0000. Yöntem A yalnızca node türlerini kullandığı için isimlerden zaten etkilenmez; normalizasyon Yöntem B'de yerel ad farklarını giderir.
- **Normalizasyonun katkısı:** Adlandırma farkı olan aynı şekilli fonksiyonlarda normalize temsil tam eşleşmeye yaklaşır. Ancak operatör, literal ve dış çağrı adları korunur; dolayısıyla her fark silinmez.
- **Farklı algoritmalar:** `sum_builtin`/`sum_loop` raw=0.5217, normalize=0.4783. Çağrı ile döngü farklı düğüm ve hiyerarşiler ürettiğinden aynı işlev düşük skor alabilir.
- **Yanlış pozitif riski:** `add`/`subtract` raw=0.9412, normalize=0.9412. Yöntem A operatör metnini görmediği için özellikle yüksek skor verir. Yöntem B operatörü korusa da ortak iskelet nedeniyle skor hâlâ yüksek olabilir.
- **AST yeterli mi?:** Hayır. AST yürütme anlamını, girdi alanını, hata davranışını, yan etkileri ve kütüphane sözleşmelerini tek başına kanıtlamaz. Bu skorlar yalnızca aday sıralama sinyalidir.
- **Sonraki adım:** CFG eklemek kontrol akışındaki eşdeğer yolları; Data Flow Analysis eklemek tanım-kullanım ve değer bağımlılıklarını yakalamak için mantıklıdır. Sonraki deneyde ikisini ayrı ablation ölçümleriyle değerlendirmek uygundur.

## Sınırlar

Eşdeğerlik etiketleri `pairs.json` içindeki açık varsayımlara bağlıdır. Boş koleksiyonlar, kayan nokta toplama sırası, özel Python nesnelerinin operatör yan etkileri ve hata türleri sonucu değiştirebilir. Ağaç eşleştirme sıralı ve sözdizimseldir; değişmeli işlemleri veya cebirsel eşdeğerliği tanımaz.

## Ayrıntılı özellikler ve yorumlar

### `sum_builtin` ↔ `sum_builtin_copy`

- Beklenen: `equivalent`
- Varsayımlar: Aynı Python ortamı ve sum davranışı; tüm girdiler.
- A özellikleri: `{"assignments": 0, "ast_nodes": 17, "calls": 1, "conditionals": 0, "loops": 0, "parameters": 1, "returns": 1}`
- B özellikleri: `{"assignments": 0, "ast_nodes": 17, "calls": 1, "conditionals": 0, "loops": 0, "parameters": 1, "returns": 1}`
- Yorum: Çok yüksek yapısal benzerlik; yine de işlevsel eşdeğerlik kanıtı değildir.

### `add` ↔ `add_renamed`

- Beklenen: `equivalent`
- Varsayımlar: + işlemini destekleyen, yan etkisiz operandlar.
- A özellikleri: `{"assignments": 0, "ast_nodes": 17, "calls": 0, "conditionals": 0, "loops": 0, "parameters": 2, "returns": 1}`
- B özellikleri: `{"assignments": 0, "ast_nodes": 17, "calls": 0, "conditionals": 0, "loops": 0, "parameters": 2, "returns": 1}`
- Yorum: Çok yüksek yapısal benzerlik; yine de işlevsel eşdeğerlik kanıtı değildir.

### `sum_builtin` ↔ `total_values`

- Beklenen: `equivalent`
- Varsayımlar: Sonlu iterable; sum çağrısı hata vermez.
- A özellikleri: `{"assignments": 0, "ast_nodes": 17, "calls": 1, "conditionals": 0, "loops": 0, "parameters": 1, "returns": 1}`
- B özellikleri: `{"assignments": 0, "ast_nodes": 17, "calls": 1, "conditionals": 0, "loops": 0, "parameters": 1, "returns": 1}`
- Yorum: Çok yüksek yapısal benzerlik; yine de işlevsel eşdeğerlik kanıtı değildir.

### `sum_builtin` ↔ `sum_loop`

- Beklenen: `equivalent`
- Varsayımlar: Boş veya sayısal sonlu liste; eleman toplama sırası farkının kayan nokta sonucunu değiştirmediği durumlar.
- A özellikleri: `{"assignments": 0, "ast_nodes": 17, "calls": 1, "conditionals": 0, "loops": 0, "parameters": 1, "returns": 1}`
- B özellikleri: `{"assignments": 2, "ast_nodes": 29, "calls": 0, "conditionals": 0, "loops": 1, "parameters": 1, "returns": 1}`
- Yorum: Yapısal benzerlik düşük; farklı algoritmalar yine de aynı sonucu üretebilir.

### `add` ↔ `subtract`

- Beklenen: `similar_but_not_equivalent`
- Varsayımlar: Sayısal operandlar; operatör farkı sonucu değiştirir.
- A özellikleri: `{"assignments": 0, "ast_nodes": 17, "calls": 0, "conditionals": 0, "loops": 0, "parameters": 2, "returns": 1}`
- B özellikleri: `{"assignments": 0, "ast_nodes": 17, "calls": 0, "conditionals": 0, "loops": 0, "parameters": 2, "returns": 1}`
- Yorum: Çok yüksek yapısal benzerlik; yine de işlevsel eşdeğerlik kanıtı değildir.

### `add` ↔ `multiply`

- Beklenen: `similar_but_not_equivalent`
- Varsayımlar: Sayısal operandlar; benzer yapı farklı işlem yapar.
- A özellikleri: `{"assignments": 0, "ast_nodes": 17, "calls": 0, "conditionals": 0, "loops": 0, "parameters": 2, "returns": 1}`
- B özellikleri: `{"assignments": 0, "ast_nodes": 17, "calls": 0, "conditionals": 0, "loops": 0, "parameters": 2, "returns": 1}`
- Yorum: Çok yüksek yapısal benzerlik; yine de işlevsel eşdeğerlik kanıtı değildir.

### `linear_search` ↔ `linear_search_while`

- Beklenen: `equivalent`
- Varsayımlar: Sonlu, indekslenebilir liste; eşitlik karşılaştırmaları yan etkisiz; ilk eşleşmenin indeksi veya -1.
- A özellikleri: `{"assignments": 0, "ast_nodes": 42, "calls": 1, "conditionals": 1, "loops": 1, "parameters": 2, "returns": 2}`
- B özellikleri: `{"assignments": 2, "ast_nodes": 54, "calls": 1, "conditionals": 1, "loops": 1, "parameters": 2, "returns": 2}`
- Yorum: Node dizisi benzer, ancak normalize edilmiş ağaç yapısında önemli farklar var.

### `linear_search` ↔ `contains_value`

- Beklenen: `similar_but_not_equivalent`
- Varsayımlar: Aynı arama niyeti; biri indeks/-1, diğeri bool döndürür.
- A özellikleri: `{"assignments": 0, "ast_nodes": 42, "calls": 1, "conditionals": 1, "loops": 1, "parameters": 2, "returns": 2}`
- B özellikleri: `{"assignments": 0, "ast_nodes": 17, "calls": 0, "conditionals": 0, "loops": 0, "parameters": 2, "returns": 1}`
- Yorum: Yapısal benzerlik düşük; farklı algoritmalar yine de aynı sonucu üretebilir.

### `max_builtin` ↔ `max_loop`

- Beklenen: `equivalent`
- Varsayımlar: Boş olmayan, dilimlenebilir sayısal liste; karşılaştırmalar yan etkisiz.
- A özellikleri: `{"assignments": 0, "ast_nodes": 17, "calls": 1, "conditionals": 0, "loops": 0, "parameters": 1, "returns": 1}`
- B özellikleri: `{"assignments": 2, "ast_nodes": 47, "calls": 0, "conditionals": 1, "loops": 1, "parameters": 1, "returns": 1}`
- Yorum: Yapısal benzerlik düşük; farklı algoritmalar yine de aynı sonucu üretebilir.

### `absolute_branch` ↔ `absolute_expression`

- Beklenen: `equivalent`
- Varsayımlar: Karşılaştırma ve unary - destekleyen sayısal değerler.
- A özellikleri: `{"assignments": 0, "ast_nodes": 25, "calls": 0, "conditionals": 1, "loops": 0, "parameters": 1, "returns": 2}`
- B özellikleri: `{"assignments": 0, "ast_nodes": 22, "calls": 0, "conditionals": 1, "loops": 0, "parameters": 1, "returns": 1}`
- Yorum: Yapısal benzerlik düşük; farklı algoritmalar yine de aynı sonucu üretebilir.

### `first_or_none` ↔ `is_even`

- Beklenen: `different`
- Varsayımlar: Normal geçerli girdiler; amaçlar ve çıktı anlamları farklı.
- A özellikleri: `{"assignments": 0, "ast_nodes": 24, "calls": 0, "conditionals": 1, "loops": 0, "parameters": 1, "returns": 2}`
- B özellikleri: `{"assignments": 0, "ast_nodes": 18, "calls": 0, "conditionals": 0, "loops": 0, "parameters": 1, "returns": 1}`
- Yorum: Yapısal benzerlik düşük; farklı algoritmalar yine de aynı sonucu üretebilir.

### `factorial` ↔ `greet`

- Beklenen: `different`
- Varsayımlar: factorial negatif olmayan int, greet string alır; amaçlar farklı.
- A özellikleri: `{"assignments": 2, "ast_nodes": 39, "calls": 1, "conditionals": 0, "loops": 1, "parameters": 1, "returns": 1}`
- B özellikleri: `{"assignments": 0, "ast_nodes": 18, "calls": 0, "conditionals": 0, "loops": 0, "parameters": 1, "returns": 1}`
- Yorum: Yapısal benzerlik düşük; farklı algoritmalar yine de aynı sonucu üretebilir.

### `subtract` ↔ `multiply`

- Beklenen: `similar_but_not_equivalent`
- Varsayımlar: Sayısal operandlar; aynı şekle rağmen farklı operatörler.
- A özellikleri: `{"assignments": 0, "ast_nodes": 17, "calls": 0, "conditionals": 0, "loops": 0, "parameters": 2, "returns": 1}`
- B özellikleri: `{"assignments": 0, "ast_nodes": 17, "calls": 0, "conditionals": 0, "loops": 0, "parameters": 2, "returns": 1}`
- Yorum: Çok yüksek yapısal benzerlik; yine de işlevsel eşdeğerlik kanıtı değildir.
