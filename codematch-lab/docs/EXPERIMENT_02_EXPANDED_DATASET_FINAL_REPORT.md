# CodeMatch — Experiment 02 Genişletilmiş Dataset ve Eşdeğerlik-Duyarlı Değerlendirme Final Raporu

**Tarih:** 31 Ekim 2026  
**Dataset sürümü:** `codematch_experiment_02_expanded_v1`  
**Kapsam:** Python fonksiyon-fonksiyon araması; dataset, AST baseline, tam corpus sıralama ve değerlendirme altyapısı  
**Önemli sınır:** Bu aşamada embedding modeli indirilmedi, eğitilmedi, fine-tune edilmedi veya çalıştırılmadı.

## 1. Yönetici özeti

Experiment 02'nin veri ve değerlendirme katmanı CodeMatch kaynak koduna doğrudan entegre edildi. Sistem artık tek terminal komutuyla 120 Python fonksiyonundan oluşan benchmark'ı üretmekte, Tree-sitter ile fonksiyonları yüklemekte, ham ve normalize AST skorlarını tüm corpus üzerinde hesaplamakta, adayları sıralamakta, iki farklı değerlendirme modunu çalıştırmakta ve ham sıralamalar ile metrikleri JSON/JSONL/CSV dosyalarına kaydetmektedir.

Uçtan uca akış şöyledir:

```text
Dataset üretimi
  -> FunctionRecord oluşturma ve Function Extraction/Loading
  -> AST Similarity (raw + normalized)
  -> 119 adayın tam sıralaması
  -> general relevance + strict equivalence evaluation
  -> JSONL / JSON / CSV sonuç dosyaları
```

Gerçek ölçümde 24 sorgunun her biri, kendisi hariç 119 fonksiyonla karşılaştırılmıştır. Her AST yöntemi için 2.856, iki yöntem toplamında 5.712 skor hesaplanmıştır. 2.856 sorgu-aday çiftinin tamamı etiketlidir. Sonuçlar AST'nin sözdizimsel yakınlık sinyali verdiğini, fakat tek başına işlevsel eşdeğerlik için güvenilir olmadığını göstermiştir: raw AST strict P@1 `0,0417`, normalize AST strict P@1 `0,0000` çıkmıştır.

## 2. Amaç, kapsam ve temel ilke

Bu çalışmanın amacı embedding deneyi yapmak değil, gelecekteki embedding ve hibrit modelleri güvenilir şekilde ölçebilecek tekrarlanabilir altyapıyı hazırlamaktır. Bütün dataset üretimi, doğrulama, fonksiyon yükleme, AST karşılaştırması, sıralama ve metrik hesaplama `src/codematch` altındaki Python modülleri tarafından yapılmaktadır.

Codex yalnızca kaynak kodu geliştirmek, test etmek ve raporu gerçek artifact'lerden hazırlamak için kullanılmıştır. Çalışma zamanında hiçbir fonksiyon çifti sohbet modeline sorulmamış, hiçbir tahmin manuel olarak sonuç dosyasına yazılmamış ve algoritma qrel etiketlerinden skor kopyalamamıştır. Qrel'ler yalnızca sonuç sıralamasını değerlendirmek için kullanılmıştır.

Bu aşamada tamamlanmayan kapsam:

- Embedding üretimi ve cosine similarity
- Model indirme, training veya fine-tuning
- AST + embedding hibrit sıralama
- Dev split üzerinde threshold/weight seçimi
- Dış kaynaklı, bağımsız insan annotator değerlendirmesi
- Güvenilmeyen dış kodu sandbox içinde çalıştırma

## 3. Yapılan işlemler

1. Mevcut 20 fonksiyonlu Experiment 02 sanity dataset'i ve Experiment 01 sonuçları korunmuştur.
2. `FunctionRecord` geriye dönük uyumlu biçimde `input_contract`, `output_contract`, `assumptions`, `side_effects` ve `exception_behavior` alanlarıyla genişletilmiştir.
3. On iki kategoride 24 fonksiyon ailesi ve her ailede beş implementasyon tanımlanmıştır: üç eşdeğer implementasyon ve iki kontrollü hard negative.
4. Toplam 120 fonksiyon, 24 sorgu ve 2.856 tam qrel deterministik olarak üretilmiştir.
5. `equivalent=2`, `functionally_related=1`, `non_equivalent=0`, `unknown=null` şeması korunmuştur.
6. Genel ilgililik ve strict eşdeğerlik değerlendirmeleri aynı etiketlerden, farklı açık dönüşüm kurallarıyla hesaplanmıştır.
7. Train/dev/test ayrımı aile düzeyinde yapılmış; content hash, duplicate/equivalence group ve family ID sızıntıları doğrulanmıştır.
8. Güvenilir yerel fixture fonksiyonları için sözleşme, exception, yan etki ve hard-negative karşı örnek kontrolleri eklenmiştir.
9. Raw ve normalized AST motorları değiştirilmeden, her sorgunun tüm corpus'a karşı sıralandığı runner geliştirilmiştir.
10. P@1/3/5, R@1/3/5, MRR, NDCG@3/5, top-1 false positive ve top-5 false negative ölçümleri gerçek sıralamalardan hesaplanmıştır.
11. Dataset validator, fonksiyonel doğrulama, full-ranking ve eski artifact bütünlüğü için otomatik testler eklenmiştir.
12. Bütün aşamalar tek terminal komutunda birleştirilmiş ve sonuçlar dosyalara yazılmıştır.

Talep edilen veri ve AST değerlendirme görevlerinin tümü tamamlanmıştır. Embedding işleri bilinçli olarak bu çalışmanın dışında bırakılmıştır.

## 4. Oluşturulan ve değiştirilen dosyalar

### Kaynak kod

| Dosya | İşlev / değişiklik |
|---|---|
| `src/codematch/dataset.py` | Geriye uyumlu sözleşme, varsayım, yan etki ve exception alanları; mevcut JSONL validator korunmuştur. |
| `src/codematch/evaluation.py` | `general_relevance` ve `strict_equivalence`; dereceli/ikili NDCG; FP/FN sayımları. |
| `src/codematch/expanded_specs.py` | 24 aile, 120 açık Python implementasyonu, kontrat vakaları ve hard-negative karşı örnekleri. |
| `src/codematch/expanded_benchmark.py` | Dataset, source module, qrel, manifest ve split manifest üreticisi. |
| `src/codematch/functional_validation.py` | Hash doğrulamalı, yalnız güvenilir yerel fixture'lar için kontrollü fonksiyon çalıştırma. |
| `src/codematch/expanded_ast_experiment.py` | Tam corpus raw/normalized AST scoring, ranking, evaluation ve sonuç artifact üretimi. |
| `src/codematch/experiment02_expanded_pipeline.py` | Dataset'ten sonuç dosyasına tek komutlu uçtan uca orkestrasyon. |

### Dataset artifact'leri

`datasets/experiment_02/expanded_v1/` altında:

| Dosya | İçerik |
|---|---|
| `functions.py` | Çalıştırılabilir 120 benchmark fonksiyonu. |
| `corpus.jsonl` | Sürümlü 120 `FunctionRecord`. |
| `queries.jsonl` | Her aile için bir tane olmak üzere 24 sorgu. |
| `qrels.jsonl` | Kendisi hariç her sorgu-aday çifti için 2.856 etiket. |
| `contract_cases.jsonl` | Eşdeğerlik regresyon vakaları ve hard-negative karşı örnekleri. |
| `split_manifest.json` | Aile/grup düzeyinde train/dev/test atamaları ve hash listeleri. |
| `manifest.json` | Dataset kimliği, sayılar, label dağılımı ve artifact SHA-256 değerleri. |

### Sonuç artifact'leri

`results/experiment_02_expanded_v1/` altında:

| Dosya | İçerik |
|---|---|
| `raw_ast_full_rankings.jsonl` | 24 sorgu × 119 aday için ham AST skorları ve tam sıralama. |
| `normalized_ast_full_rankings.jsonl` | 24 sorgu × 119 aday için normalize AST skorları ve tam sıralama. |
| `experiment_results.json` | Metrikler, query-level ölçümler, FP/FN, hard-negative analizleri ve süreler. |
| `metrics.csv` | Dört yöntem/mod kombinasyonunun karşılaştırılabilir özeti. |
| `functional_validation.json` | 276 kontrollü çalışma vakasının ayrıntılı sonuçları. |
| `pipeline_run.json` | Uçtan uca aşamalar, durum ve süreler. |

### Test ve belgeler

| Dosya | Değişiklik |
|---|---|
| `tests/test_evaluation.py` | Strict/general farkı, binary/graded NDCG, unknown ve geçersiz mod testleri. |
| `tests/test_expanded_benchmark.py` | Ölçek, çeşitlilik, tam qrel, kontrat, fonksiyonel kontrol, full ranking ve Experiment 01 hash testleri. |
| `docs/EXPERIMENT_02_EXPANDED_DATASET_FINAL_REPORT.md` | Bu final rapor. |
| `docs/PROGRESS.md` | Gerçek sonuçlar ve tamamlanan işler. |
| `docs/PROJECT_BACKLOG.md` | Dataset/split işlerinin durumu ve embedding'e geçiş işleri. |
| `docs/EXPERIMENT_PLAN.md` | Gerçekleşen expanded-v1 protokolü ve sonraki model aşaması. |

## 5. Dataset tasarımı ve analizi

### Boyut ve çeşitlilik

| Özellik | Gerçek değer |
|---|---:|
| Fonksiyon | 120 |
| Fonksiyon ailesi | 24 |
| Kategori | 12 |
| Sorgu | 24 |
| Sorgu başına aday | 119 |
| Toplam qrel | 2.856 |
| Eşdeğer implementasyon | 72 |
| Hard-negative implementasyon | 48 |

Kategoriler: numeric operations, min/max, search, filtering, sorting, string processing, conversion, frequency, conditionals, collections, simple algorithms ve validation.

Her ailede bir sorgu fonksiyonu, iki başka eşdeğer implementasyon ve iki hard negative vardır. Aynı kategorinin diğer ailesindeki beş fonksiyon `functionally_related`, diğer on kategorideki fonksiyonlar `non_equivalent` olarak etiketlenmiştir.

### Etiket dağılımı

| Etiket | Relevance | Çift sayısı | Oran |
|---|---:|---:|---:|
| `equivalent` | 2 | 48 | %1,68 |
| `functionally_related` | 1 | 168 | %5,88 |
| `non_equivalent` | 0 | 2.640 | %92,44 |
| `unknown` | null | 0 | %0,00 |

Her sorgu için 2 strict pozitif, 7 ilişkili aday ve 110 eşdeğer olmayan aday vardır. Dengesiz dağılım gerçek retrieval koşuluna benzer bir aday havuzu sağlasa da sonuçların yalnız bu sentetik kontrollü benchmark'a ait olduğu unutulmamalıdır.

### Hard-negative kapsamı

Hard negative'ler şu hata türlerini içerir: operator/predicate farkı, yanıltıcı isim, return type farkı, empty-input davranışı, exception farkı, mutation/side effect, boundary farkı, ordering, duplicate handling, conflict precedence, indexing convention, case sensitivity, conversion direction ve benzer görünen farklı algoritmalar. Örneğin `sum_values_fast` adı toplama çağrıştırmasına rağmen gövdesi çarpım yapar.

Örnekler:

- `filter_even_comprehension` ↔ `filter_odd_values`: yalnız karşılaştırma operatörü değişir.
- `merge_dict_unpack` ↔ `merge_dict_left_wins`: yalnız conflict precedence değişir.
- `ascending_copy_sorted` ↔ `ascending_in_place`: çıktı aynı olabilir, fakat ikinci fonksiyon girdiyi değiştirir.
- `factorial_for` ↔ `factorial_positive_only`: `n=0` sınırında sonuç yerine exception oluşur.
- `find_first_index_for` ↔ `find_last_index`: duplicate bulunan listede farklı indeks döner.

### Train/dev/test ayrımı

| Split | Aile | Fonksiyon | Sorgu |
|---|---:|---:|---:|
| Train | 12 | 60 | 12 |
| Dev | 6 | 30 | 6 |
| Test | 6 | 30 | 6 |

Fonksiyon bazlı rastgele bölme yapılmamıştır. Beş üyeli ailenin tamamı tek split'tedir. Bu nedenle aynı family ID ve eşdeğerlik/duplicate group farklı split'lere taşınmaz. 50/25/25 dağılımı, 24 aile gibi küçük bir kontrollü sette dev ve test için yeterli aile bırakmak amacıyla seçilmiştir.

## 6. Etiket ve değerlendirme semantiği

### General relevance

- `equivalent` ve `functionally_related` pozitif kabul edilir.
- Precision, Recall ve MRR bu ikili pozitif tanımı kullanır.
- NDCG derecelidir: equivalent kazancı 2, related kazancı 1, non-equivalent kazancı 0'dır.
- Amaç: aynı işi veya yakın niyeti taşıyan faydalı adayları bulmak.

### Strict equivalence

- Yalnız `equivalent` pozitiftir.
- `functionally_related` ve `non_equivalent` negatiftir.
- NDCG ikili kazanç kullanır: yalnız equivalent 1'dir.
- Amaç: açık input/output/exception/side-effect sözleşmesi altında eşdeğer implementasyonu bulmak.

### Unknown politikası

`unknown` hiçbir modda pozitif veya negatif değildir ve rank tüketmeden metrik öncesinde çıkarılır. Expanded-v1 tam etiketli olduğu için gerçek qrel'lerde `unknown=0`dır. Bu davranış ayrıca otomatik testle doğrulanmıştır.

“Tam corpus ranking” ve “tam labeling” farklı kavramlardır. Bu sürüm ikisini de sağlar: motor 119 adayın tamamını skorlar ve 119 adayın tamamı qrel ile yargılanır. Önceki sanity dataset ise yalnız 13 kısmi yargıya sahip olduğu için judged-only değerlendirme kullanır.

## 7. Uçtan uca CodeMatch mimarisi ve yeniden üretim

Tek komut:

```powershell
$env:PYTHONPATH='src'
python -m codematch.experiment02_expanded_pipeline
```

Alt komutlar bağımsız da çalışır:

```powershell
python -m codematch.expanded_benchmark
python -m codematch.dataset datasets/experiment_02/expanded_v1
python -m codematch.functional_validation
python -m codematch.expanded_ast_experiment
python -m pytest -q
```

Pipeline'ın gerçek aşama sonucu:

| Aşama | Durum | Ölçülen süre |
|---|---|---:|
| Dataset + function extraction | passed | 0,2249 s |
| Dataset/leakage validation | passed | 0,1071 s |
| Kontrollü fonksiyonel doğrulama | passed | 0,1580 s |
| AST scoring + full ranking + evaluation | passed | 0,6752 s |
| Toplam pipeline | passed | 1,1652 s |

Bu süreler tek yerel koşunun wall-clock ölçümleridir; farklı makine, işletim sistemi ve cache durumlarında değişir. Model benchmark'ı değildir.

## 8. Fonksiyonel doğrulama

`functional_validation.py`, yalnız dataset manifestindeki SHA-256 ile eşleşen ve `trusted_local_fixture=true` taşıyan yerel generated source'u çalıştırır. Bu mekanizma güvenilmeyen kullanıcı veya internet kodunu çalıştırmak için tasarlanmamıştır.

| Kontrol | Gerçek sonuç |
|---|---:|
| Fonksiyon | 120 |
| Vakası bulunan fonksiyon | 120 |
| Eşdeğer kontrat kontrolü | 228 |
| Hard-negative karşı örneği | 48 |
| Toplam çalıştırılan vaka | 276 |
| Geçen | 276 |
| Başarısız | 0 |

Kontroller dönüş değeri ve tipini, beklenen exception türünü ve girdinin çalışma sonrasındaki durumunu kapsar. Örneğin in-place sorting, aynı liste sonucunu üretse bile mutation nedeniyle eşdeğer sayılmaz.

Bu testler seçilmiş input'larda regresyon ve karşı örnek kanıtıdır. Sonsuz veya çok büyük bir input alanındaki bütün girdiler için matematiksel eşdeğerlik ispatı değildir.

## 9. Deney sonuçları

### Tam corpus ranking metrikleri

| AST yöntemi | Mod | NDCG türü | P@1 | P@3 | P@5 | R@1 | R@3 | R@5 | MRR | NDCG@3 | NDCG@5 |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Raw | General | graded | 0,5833 | 0,5278 | 0,4000 | 0,0648 | 0,1759 | 0,2222 | 0,6599 | 0,2644 | 0,2680 |
| Raw | Strict | binary | 0,0417 | 0,0694 | 0,0583 | 0,0208 | 0,1042 | 0,1458 | 0,1693 | 0,0867 | 0,1076 |
| Normalized | General | graded | 0,5417 | 0,4306 | 0,3500 | 0,0602 | 0,1435 | 0,1944 | 0,6354 | 0,1858 | 0,2032 |
| Normalized | Strict | binary | 0,0000 | 0,0139 | 0,0250 | 0,0000 | 0,0208 | 0,0625 | 0,0801 | 0,0128 | 0,0337 |

### False-positive ve false-negative özeti

| Yöntem | Strict top-1 doğru | Strict top-1 FP | Top-5 dışında kalan equivalent | Hard-negative ortalama rank | Medyan rank |
|---|---:|---:|---:|---:|---:|
| Raw AST | 1/24 | 23/24 | 41/48 | 17,79 | 8,0 |
| Normalized AST | 0/24 | 24/24 | 45/48 | 25,23 | 8,5 |

Normalized AST'nin bu benchmark'ta raw AST'den daha düşük çıkması, “normalizasyon her zaman kötüdür” sonucunu desteklemez. İki baseline yalnız isim normalizasyonuyla ayrılmamaktadır: raw yöntem node-type sequence üzerinde `SequenceMatcher`, normalized yöntem ise label ve hierarchy koruyan ordered-tree Dice kullanır. Temsil ve benzerlik fonksiyonu birlikte değiştiği için saf bir normalization ablation değildir.

### Performans ölçümü

| İşlem | Süre |
|---|---:|
| Parse + normalize precompute | 0,0282 s |
| 2.856 raw karşılaştırma | 0,2527 s |
| Raw karşılaştırma başına | 0,00008849 s |
| 2.856 normalized karşılaştırma | 0,1895 s |
| Normalized karşılaştırma başına | 0,00006634 s |
| Evaluation | 0,0114 s |
| Experiment runner toplam | 0,6636 s |

Süreler tek koşudan gelir; p50/p95 veya kapsamlı performans benchmark'ı değildir.

### Experiment 01 kritik çiftleriyle regresyon karşılaştırması

Bu değerler eski 13 çiftlik runner tarafından tekrar hesaplanmış, eski sonuç dosyaları değiştirilmemiştir.

| Çift | Mevcut etiket | Raw | Normalized | Bulgusu |
|---|---|---:|---:|---|
| `add` / `subtract` | related, non-equivalent | 0,9412 | 0,9412 | Operatör farkına rağmen çok yüksek skor. |
| `sum_builtin` / `sum_loop` | equivalent | 0,5217 | 0,4783 | Aynı iş, farklı algoritmik yapı. |
| `linear_search` / `contains_value` | related, non-equivalent | 0,4746 | 0,4407 | İndeks ile bool return farkı. |
| `max_builtin` / `max_loop` | equivalent | 0,3750 | 0,3438 | Builtin çağrı ile loop arasında false-negative riski. |

## 10. Başarılı ve başarısız örnekler

### Başarılı strict top-1 örnek

Raw AST yalnız `valid_email_split` sorgusunda `valid_email_partition` eşdeğerini top-1 getirmiştir (`0,53968254`). İki fonksiyon aynı küçük doğrulama sözleşmesini farklı string API'leriyle uygular:

```python
def valid_email_split(text):
    if text.count('@') != 1:
        return False
    local, domain = text.split('@')
    return bool(local) and '.' in domain and not domain.startswith('.') and not domain.endswith('.')

def valid_email_partition(text):
    local, marker, domain = text.partition('@')
    if not marker or '@' in domain or not local:
        return False
    dot = domain.find('.')
    return dot > 0 and dot < len(domain) - 1
```

Bu tek başarı yüksek genel doğruluk kanıtı değildir; 24 sorgunun yalnız biridir.

### Yanlış pozitif: aynı AST iskeleti, farklı çağrı

`sum_values_builtin` sorgusunda raw AST top-1 adayı `any_truthy` olmuştur ve skor `1,0`dır:

```python
def sum_values_builtin(values):
    return sum(values)

def any_truthy(values):
    return any(values)
```

Raw yöntem yalnız node türü dizisini gördüğü için `sum` ve `any` çağrı adlarını ayırt etmez. Normalized yöntem çağrı adını korumuş, fakat ortak yapı nedeniyle yine `0,94117647` vermiştir. Return anlamı ve tipi farklıdır.

### Yanlış pozitif: predicate operator

```python
def filter_even_comprehension(values):
    return [value for value in values if value % 2 == 0]

def filter_odd_values(values):
    return [value for value in values if value % 2 != 0]
```

Raw skor `0,96551724` ve hard negative rank `1`dir. `==`/`!=` farkı işlevi tersine çevirir; ortak AST iskeleti skoru yüksek tutar.

### Yanlış pozitif: dictionary conflict precedence

```python
def merge_dict_unpack(left, right):
    return {**left, **right}

def merge_dict_left_wins(left, right):
    return {**right, **left}
```

Raw skor `1,0`, hard-negative rank `1`dir. Node-type sırası aynı görünür, fakat `{'a': 1}` ve `{'a': 2}` girdilerinde hangi sözlüğün kazandığı değişir.

### False negative: farklı algoritma

Eşdeğer builtin/loop çiftleri çoğu sorguda ilk beşin dışına düşmüştür. Eski sanity örneğinde `sum_builtin`/`sum_loop` normalized skor `0,4783`, `max_builtin`/`max_loop` ise `0,3438`dir. Bir çağrı düğümü ile döngü/assignment ağacı yapısal olarak farklıdır; sonuç sözleşmesinin aynı olması AST yakınlığını zorunlu kılmaz.

## 11. Test, doğrulama, sızıntı ve bütünlük

### Otomatik test sonucu

```text
.......................................                                  [100%]
39 passed in 1.51s
```

Başarısız test: `0`. Testlerin geçmesi gerçek dünyada yüksek retrieval doğruluğu kanıtı değildir; yalnız belirtilen yazılım ve fixture davranışlarının regresyon güvencesidir.

### Dataset validator sonucu

```text
functions=120, queries=24, qrels=2856, unknown_qrels=0
errors=0, warnings=0, VALID
```

Validator eksik ID, bozuk JSONL, geçersiz label/relevance, tekrar eden kayıt, eksik query/corpus referansı, manifest count/hash uyuşmazlığı ve split sızıntısını yakalar.

### Sızıntı kontrolleri

- Cross-split `family_id`: 0
- Cross-split `duplicate_group_id`: 0
- Cross-split exact `content_sha256`: 0
- Manifest warning: 0
- Query'nin kendi corpus kaydını ranking'e alma: 0
- Eksik qrel: 0
- Sorgu başına hem ranking hem label coverage: 119/119

### Experiment 01 bütünlüğü

| Artifact | SHA-256 |
|---|---|
| `datasets/experiment_01/functions.py` | `7332C8E17620F7C0EC2B757C9B7654765EF41761CC4FDA6A9A426E83F1BE372E` |
| `datasets/experiment_01/pairs.json` | `E0F23679E737335038B24803A4151A8BF91C7D232AC1658EEBAA46BD71B49F24` |
| `results/experiment_01.csv` | `A931F1621D33C0828F89BC5B1920A72C2454D36CFA2BAEBBC0AF082B88EBEEBD` |
| `results/experiment_01_report.md` | `5F9D8924D91482A03607D55FCA7D356ACDE8A36EEC2D2577BB6FAED477115EB9` |

Bu hash'ler otomatik testte sabitlenmiştir. Genişletilmiş dataset ayrı bir dizindedir; önceki deneyin veri veya sonuçları silinmemiştir.

## 12. Tespit edilen problemler ve CodeMatch'e katkı

### Problemler ve sınırlamalar

1. AST benzerliği semantik eşdeğerlik değildir. Operator, return type, exception, boundary ve yan etki farklarında yüksek skor görülebilir.
2. Farklı algoritmalar aynı işi yaptığı halde düşük yapısal skor alabilir.
3. Dataset kontrollü ve yerel olarak yazılmıştır; gerçek repository kodunun karmaşıklığını ve bağımlılıklarını temsil etmez.
4. Etiketler insan tarafından tasarlanan açık kontratlara dayanır; bağımsız çift annotator ve agreement ölçümü henüz yoktur.
5. Aynı kategorinin diğer ailesi “functionally related” kabul edilmiştir. Bu kategori tabanlı ilgi tanımı öneri retrieval'ı için kullanışlıdır, fakat strict modda zaten negatif sayılır.
6. Sonlu fonksiyon testleri eşdeğerliği ispatlamaz.
7. Kontrollü execution yalnız hash'li yerel fixture'lar içindir; genel amaçlı sandbox değildir.
8. 24 query istatistiksel confidence interval veya gerçek dünya genellemesi için küçüktür.
9. Raw/normalized baseline karşılaştırması saf normalization ablation değildir.
10. Embedding bulunmadığı için semantik retrieval hakkında sonuç çıkarılamaz.

### CodeMatch'e katkısı

- VS Code eklentisinin ileride çağırabileceği sohbetten bağımsız, terminal tabanlı araştırma motoru oluşmuştur.
- Embedding modelleri aynı query/corpus/qrel ve split manifest üzerinde adil karşılaştırılabilir.
- Strict ve general mod ayrımı, “yararlı öneri” ile “işlevsel eşdeğer” iddialarını karıştırmayı önler.
- Tam raw ranking artifact'leri sonraki modellerle paired query analizi ve bootstrap için temel sağlar.
- Hard-negative metadata, operator/I/O/side-effect özelliklerinin hibrit ranker katkısını ölçmeye uygundur.
- Hash manifestleri ve grup split'i, yanlışlıkla veri sızıntısı ve sessiz dataset değişimini azaltır.
- Eski sanity setin korunması baseline regresyonunu mümkün kılar.

## 13. Sonraki adımlar ve genel sonuç

### Embedding aşaması için tamamlanan hazırlıklar

- Sürümlü FunctionRecord/query/qrel sözleşmesi
- 120 fonksiyonluk, 24 sorgulu ve tam etiketli candidate pool
- Group-wise split ve leakage validator
- Strict/general ranking metrikleri
- Tam corpus runner ve ham per-query artifact'ler
- Hard-negative karşı örnekleri
- Eski AST baseline regresyonu
- Tek komutlu yeniden üretim

### Kalan işler — öncelik sırası

1. Modelden bağımsız `EmbeddingAdapter` arayüzü, batch encode ve embedding manifest/cache sözleşmesi eklenmelidir.
2. İlk model için revision, tokenizer, pooling, truncation, dtype ve normalization ayarları dondurulmalıdır. Planlanan ilk düşük maliyetli aday CodeT5+ 110M'dir; henüz çalıştırılmamıştır.
3. Fake adapter ile shape, determinism, batching, cache invalidation ve hata testleri yazılmalıdır.
4. İnternet/model artifact izni alındıktan sonra revision-pinned model indirilmeli; artifact hash kaydedilmelidir.
5. Embedding full-corpus ranking aynı 24×119 pool üzerinde çalıştırılmalı ve raw vektör/ranking artifact'leri saklanmalıdır.
6. Dev split dışında threshold veya hibrit ağırlık seçilmemeli; test split tuning'e dahil edilmemelidir.
7. Embedding-only, AST-only ve hibrit sonuçlar aynı strict/general protokolde karşılaştırılmalıdır.
8. Daha büyük, dış kaynaklı ve çift annotator'lü benchmark hazırlanmalıdır.
9. Güvenilmeyen gerçek kod üzerinde davranış testi istenirse önce ayrı process/network/memory/time limitli sandbox geliştirilmelidir.

### Genel sonuç

Bu aşamada güvenilir ve yeniden çalıştırılabilir dataset/değerlendirme altyapısı başarıyla kurulmuştur. CodeMatch kendi kaynak koduyla dataset üretmekte, AST skorlarını hesaplamakta, tüm corpus'u sıralamakta ve sonuçları otomatik kaydetmektedir. 120 fonksiyon, 2.856 tam qrel, 276 kontrollü çalışma vakası ve 39 geçen test elde edilmiştir.

Buna karşılık mevcut sistem yüksek doğruluklu semantik eşdeğerlik motoru değildir. Strict sonuçlar AST baseline'ın ciddi false-positive ve false-negative sorunları taşıdığını göstermektedir. Embedding modeli henüz çalıştırılmadığı için semantik karşılaştırma başarısı hakkında bir iddia yoktur. Bu çalışmanın gerçek kazanımı, sonraki embedding ve hibrit motorların hatasız, sızıntısız ve karşılaştırılabilir biçimde ölçülebileceği sağlam deney temelidir.
