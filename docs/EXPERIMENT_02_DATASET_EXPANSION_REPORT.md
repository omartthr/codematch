# CodeMatch — Experiment 02 Dataset ve Değerlendirme Altyapısı Teknik Raporu

**Rapor tarihi:** 31 Ekim 2026  
**Proje:** CodeMatch  
**Çalışma aşaması:** Experiment 02 — Dataset & Evaluation Infrastructure  
**Dataset kimliği:** `codematch_experiment_02_sanity_v1`  
**Rapor kapsamı:** Experiment 01 verisinin retrieval şemasına aktarılması, doğrulama, veri sızıntısı kontrolleri, ranking metrikleri ve mevcut AST baseline'larının yeni değerlendirme altyapısında ölçülmesi.

## Yönetici özeti

Bu aşamada CodeMatch için embedding modelinden bağımsız, yeniden kullanılabilir bir code-to-code retrieval veri ve değerlendirme altyapısı geliştirilmiştir. Experiment 01'deki 20 Python fonksiyonu ve 13 yönlü karşılaştırma korunarak `corpus.jsonl`, `queries.jsonl` ve `qrels.jsonl` biçimine aktarılmıştır. Fonksiyon kayıtları kaynak kodu, parametre, kaynak konumu, aile/duplicate grubu ve içerik hash'i gibi alanlarla sürümlenmiştir.

Dataset doğrulayıcı; bozuk JSONL, eksik veya yinelenen kimlik, geçersiz etiket, tutarsız referans, self-qrel, artifact hash uyuşmazlığı ve split'ler arası duplicate/family sızıntısını denetlemektedir. Precision@K, Recall@K, MRR ve graded NDCG@K metrikleri uygulanmıştır. `unknown` ve yargılanmamış adayların küçük ve kısmen etiketlenmiş sanity setinde negatif kabul edilmemesi açık bir politika olarak kodlanmıştır.

Son doğrulamada 31 testin tamamı geçmiştir. Bununla birlikte bu sonuç, sistemin gerçek dünyada doğru semantik kod araması yaptığı anlamına gelmez. Veri kümesi sayısal olarak büyütülmemiştir; 20 fonksiyon ve 13 qrel korunmuştur. Tüm kayıtlar `sanity` split'indedir; gerçek train/dev/test ayrımı henüz yoktur. Hiçbir embedding modeli indirilmemiş, çalıştırılmamış, eğitilmemiş veya fine-tune edilmemiştir. Bu rapordaki skorlar yalnız AST tabanlı sözdizimsel baseline sonuçlarıdır.

## 1. Yapılan İşlemler

### 1.1 Görevlerin tamamlanma durumu

| No | Talep edilen görev | Durum | Gerçekleştirilen işlem / açıklama |
|---:|---|---|---|
| 1 | Experiment 01 fonksiyonlarını ve etiketlerini koruyan `FunctionRecord` şeması | **Tamamlandı** | `FunctionRecord`, `ParameterRecord` ve `SourceReference` dataclass'ları oluşturuldu; JSON round-trip doğrulandı. |
| 2 | Benzersiz ID, dil, kaynak kodu, parametre, kaynak ve metadata alanları | **Tamamlandı** | Her fonksiyon kararlı `function_id`, `language`, `source_code`, parametre listesi, dosya/satır kaynağı, split, family, duplicate group, SHA-256 ve statik özellikler taşır. |
| 3 | `queries.jsonl`, `corpus.jsonl`, `qrels.jsonl` | **Tamamlandı** | 20 corpus kaydı, 8 benzersiz yönlü sorgu ve 13 qrel deterministik olarak üretilmektedir. |
| 4 | Dört etiket ve açık varsayım altında eşdeğerlik | **Tamamlandı** | `equivalent`, `functionally_related`, `non_equivalent`, `unknown` desteklenir. Her qrel için boş olmayan `assumptions` zorunludur. Mevcut veride explicit `unknown` örneği yoktur. |
| 5 | Mevcut 13 çifti sessiz etiket değişikliği yapmadan aktarma | **Tamamlandı** | Eski etiket `legacy_label`, eski çift `legacy_pair`, varsayım metni aynen saklandı. Dönüşüm hem qrel metadata'sında hem manifestte açıkça yazıldı. |
| 6 | Dataset doğrulayıcı | **Tamamlandı** | Hatalı JSONL, boş satır, eksik/yinelenen ID, geçersiz label/relevance, dangling/tutarsız referans, duplicate qrel, self-qrel, manifest count/hash hataları yakalanır. |
| 7 | P@K, R@K, MRR, NDCG ve testler; `unknown` politikası | **Tamamlandı** | Dependency-free metrik modülü ve otomatik testler eklendi. `unknown` hiçbir zaman pozitif/negatif veya rank tüketen aday değildir. |
| 8 | Duplicate ve function-family leakage kontrolü | **Altyapı tamamlandı; gerçek split bekliyor** | `content_sha256`, `duplicate_group_id` ve `family_id` birden fazla split'e yayılırsa doğrulama hatası oluşur. Ancak tüm mevcut kayıtlar `sanity` olduğundan gerçek train/dev/test ataması henüz yapılamadı. |
| 9 | Experiment 01 sonuçlarını değiştirmeme | **Tamamlandı ve doğrulandı** | Final koşudan önce/sonra CSV ve rapor SHA-256 değerleri aynı kaldı. |
| 10 | Testleri çalıştırma ve `PROGRESS.md` güncelleme | **Tamamlandı** | Son koşuda 31 test geçti; ilerleme kaydı ve bu ayrıntılı rapor güncellendi. |

### 1.2 Etiket aktarımı

Experiment 01 ve Experiment 02 etiket adları farklı amaçlara göre açıkça eşlenmiştir:

| Experiment 01 özgün etiketi | Experiment 02 etiketi | Relevance | Yorum |
|---|---|---:|---|
| `equivalent` | `equivalent` | 2 | Yalnız qrel'de yazılı girdi alanı ve varsayımlar altında eşdeğer kabul edilir. |
| `similar_but_not_equivalent` | `functionally_related` | 1 | İşlevsel ilişki vardır; eşdeğerlik veya doğrudan ikame edilebilirlik iddiası yoktur. |
| `different` | `non_equivalent` | 0 | Belirtilen koşullarda eşdeğer değildir. |
| — | `unknown` | `null` | Kanıt yetersizdir; mevcut 13 qrel içinde örneği yoktur. |

Bu aktarım eski dosyaları değiştirmez. Her qrel, `legacy_label` ve `metadata.label_mapping` alanlarıyla dönüşümü denetlenebilir hale getirir.

### 1.3 Değerlendirme politikası

Mevcut corpus 20 fonksiyon içerirken yalnız 13 yönlü çift yargılanmıştır. Etiketsiz bütün corpus adaylarını otomatik olarak negatif kabul etmek bilimsel açıdan yanlış olacağından varsayılan değerlendirme `judged_only=True` çalışır:

1. Explicit `unknown` qrel'ler değerlendirmeden çıkarılır.
2. Qrel'i olmayan adaylar da çıkarılır; negatif sayılmaz.
3. Precision/Recall/MRR için relevance > 0, yani hem `equivalent` hem `functionally_related`, ilgili aday kabul edilir.
4. NDCG, `equivalent=2` ile `functionally_related=1` arasındaki derece farkını korur.
5. Hiç pozitif yargısı bulunmayan sorgular macro metriklere girmez; `skipped_no_positive` ile sayılır.

Bu karar kısmi sanity seti üzerinde altyapıyı sınamak içindir. Tam corpus retrieval başarısını veya eşdeğerlik sınıflandırma başarısını göstermez.

## 2. Oluşturulan ve Değiştirilen Dosyalar

### 2.1 Kaynak kodu

| Dosya | İşlevi | Yapılan değişiklik |
|---|---|---|
| `src/codematch/dataset.py` | Veri sözleşmesi, JSONL I/O ve doğrulama | Function/query/qrel şemaları; label/relevance sözleşmesi; katı JSONL parser; referans, ID, manifest ve leakage kontrolleri; CLI validator eklendi. |
| `src/codematch/experiment02_data.py` | Experiment 01 → Experiment 02 importer | 20 fonksiyonu, 8 sorguyu ve 13 qrel'i deterministik üretir; family ve duplicate gruplarını atar; source/artifact hash'li manifest yazar. |
| `src/codematch/evaluation.py` | Ranking değerlendirme modülü | Deterministik skor sıralama; Precision@K, Recall@K, MRR, graded NDCG@K; unknown/unjudged filtreleme ve macro raporlama eklendi. |
| `src/codematch/experiment02_evaluate.py` | AST baseline runner | Dondurulmuş Experiment 01 raw/normalized AST skorlarını yeni qrel ve metrik altyapısından geçirir. |

### 2.2 Testler

| Dosya | Kapsam |
|---|---|
| `tests/test_dataset.py` | Record round-trip, malformed JSONL, missing/duplicate ID, invalid label, dangling reference, family/duplicate/content split leakage. |
| `tests/test_experiment02_data.py` | 20/8/13 aktarımı, özgün etiket ve varsayımların korunması, deterministik artifact üretimi, manifest tamper kontrolü, family/duplicate grupları ve AST runner entegrasyonu. |
| `tests/test_evaluation.py` | Deterministik tie-break, P@K/R@K/MRR/NDCG, unknown/unjudged dışlama, pozitif içermeyen sorgu ve duplicate ranking/qrel reddi. |

Mevcut `tests/test_parser.py`, `tests/test_extractor.py`, `tests/test_normalizer.py` ve `tests/test_similarity.py` korunmuş ve final test koşusuna dahil edilmiştir.

### 2.3 Dataset artifact'leri

| Dosya | İçerik |
|---|---|
| `datasets/experiment_02/corpus.jsonl` | 20 `FunctionRecord`; kod, parametre, source, split, family, duplicate grubu ve metadata. |
| `datasets/experiment_02/queries.jsonl` | 8 query kaydı; corpus'taki query fonksiyonuna referans verir. |
| `datasets/experiment_02/qrels.jsonl` | 13 yönlü qrel; yeni/eski etiket, relevance, varsayım ve özgün çift bilgisi. |
| `datasets/experiment_02/manifest.json` | Dataset ID, şema sürümü, sayılar, label mapping, politikalar ve kaynak/artifact SHA-256 değerleri. |
| `datasets/experiment_02/README.md` | Şema, etiketler, judged-only değerlendirme, unknown ve leakage politikalarının kullanım belgesi. |

### 2.4 Sonuç ve dokümantasyon

| Dosya | İşlevi / değişiklik |
|---|---|
| `results/experiment_02_ast_baselines.json` | Raw ve normalized AST ranking metrikleri ile sorgu bazlı sonuçlar. |
| `docs/PROJECT_BACKLOG.md` | DAT-001/002/003 ve EXP-202 `DONE`; geniş dataset'e bağlı DAT-005 `IN PROGRESS` olarak güncellendi. |
| `docs/PROGRESS.md` | Yapılan işler, gerçek ölçümler, sınırlamalar ve sonraki görev kaydedildi. |
| `docs/EXPERIMENT_02_DATASET_EXPANSION_REPORT.md` | Bu bağımsız ayrıntılı teknik rapor. |

Experiment 01'in `datasets/experiment_01/*` ve `results/experiment_01.*` içerikleri değiştirilmemiştir.

## 3. Dataset Analizi

### 3.1 Temel büyüklükler

| Ölçü | Değer |
|---|---:|
| Toplam fonksiyon | 20 |
| Toplam benzersiz sorgu | 8 |
| Toplam yönlü qrel | 13 |
| Explicit `unknown` qrel | 0 |
| Bir parametreli fonksiyon | 13 |
| İki parametreli fonksiyon | 7 |
| Dil | Python |
| Dataset split'i | Yalnız `sanity` |

Bu çalışma dataset'i **sayısal olarak genişletmemiştir**. Experiment 01'deki 20 fonksiyon ve 13 çift daha zengin, doğrulanabilir ve retrieval-uyumlu bir şemaya taşınmıştır. “Expansion” bu aşamada veri altyapısı ve metadata genişlemesidir; yeni fonksiyon örnekleri eklenmemiştir.

### 3.2 Etiket dağılımı

| Etiket | Qrel sayısı | Oran |
|---|---:|---:|
| `equivalent` | 7 | %53,85 |
| `functionally_related` | 4 | %30,77 |
| `non_equivalent` | 2 | %15,38 |
| `unknown` | 0 | %0,00 |
| **Toplam** | **13** | **%100,00** |

Veri, özellikle negatif sınıf açısından küçüktür. İki `non_equivalent` örneği de (`first_or_none/is_even`, `factorial/greet`) görece kolay negatiflerdir. Bu nedenle bu dataset, gerçek dünya false-positive oranını ölçmek için yeterli değildir.

### 3.3 Fonksiyon ailesi dağılımı

| Family ID | Fonksiyon sayısı | Örnekler |
|---|---:|---|
| `aggregation.sum` | 5 | `sum_builtin`, kopya/ad varyantları, `sum_loop` |
| `arithmetic.binary` | 4 | `add`, `add_renamed`, `subtract`, `multiply` |
| `search.membership` | 3 | `linear_search`, while varyantı, `contains_value` |
| `aggregation.max` | 2 | `max_builtin`, `max_loop` |
| `numeric.absolute` | 2 | branch ve expression varyantları |
| `collection.first` | 1 | `first_or_none` |
| `numeric.parity` | 1 | `is_even` |
| `numeric.factorial` | 1 | `factorial` |
| `string.greeting` | 1 | `greet` |

Bilinen near-duplicate grupları:

- `near_duplicate.sum_builtin_call`: 4 fonksiyon.
- `near_duplicate.add_expression`: 2 fonksiyon.

### 3.4 Hard-negative örnekleri

“Hard negative” burada **işlevsel eşdeğerlik açısından negatif veya daha düşük dereceli**, fakat sözdizimsel olarak çok benzer örnek anlamındadır.

| Sorgu / aday | Etiket | Raw AST | Normalize AST | Neden zor? |
|---|---|---:|---:|---|
| `add` / `subtract` | functionally related, eşdeğer değil | 0,9412 | 0,9412 | Yalnız `+` ve `-` operatörü farklı; geri kalan 16/17 düğüm eşleşir. |
| `add` / `multiply` | functionally related, eşdeğer değil | 0,9412 | 0,9412 | Aynı kısa binary-expression iskeleti, farklı işlem. |
| `subtract` / `multiply` | functionally related, eşdeğer değil | 0,9412 | 0,9412 | Yapı hemen hemen aynı, operatör farklı. |
| `linear_search` / `contains_value` | functionally related | 0,4746 | 0,4407 | İkisi de arama yapar; biri indeks veya -1, diğeri boolean döndürür. |

Önemli değerlendirme ayrıntısı: İlk üç operatör örneği eşdeğerlik sınıflandırmasında negatif kabul edilmelidir; ancak mevcut retrieval sözleşmesinde `functionally_related` relevance=1 olduğu için P@K/R@K/MRR açısından relevant sayılır. Yalnız NDCG bunları `equivalent` adaylardan daha düşük derecelendirir. Bu karar, yüksek ranking metriklerinin eşdeğerlik başarısı olarak yorumlanmaması gerektiğini gösterir.

### 3.5 Train/dev/test durumu

| Split | Fonksiyon | Sorgu | Durum |
|---|---:|---:|---|
| `train` | 0 | 0 | Oluşturulmadı |
| `dev` | 0 | 0 | Oluşturulmadı |
| `test` | 0 | 0 | Oluşturulmadı |
| `sanity` | 20 | 8 | Mevcut tanısal set |

Train/dev/test ayrımının yapılmaması bilinçli bir sınırlamadır. Yalnız 20 fonksiyonu bölmek, her split'te anlamlı family ve hard-negative kapsamı bırakmayacaktır. Üstelik aynı aile ve near-duplicate kayıtlar farklı split'lere konamaz. Önce veri sayısının ve görev ailesi çeşitliliğinin artırılması gerekir.

Sızıntı önleme mekanizması hazırdır: aynı `content_sha256`, `duplicate_group_id` veya `family_id` birden fazla split'te görünürse validator dataset'i geçersiz sayar. Mevcut sanity setinde cross-split leakage yoktur; çünkü yalnız tek split vardır. Bu durum gerçek bir leakage dayanıklılık başarısı değil, kontrol kodunun hazır olduğu anlamına gelir.

## 4. Deney Sonuçları

### 4.1 Experiment 01 — çift skorları

Experiment 01 iki sözdizimsel baseline kullanır:

- **Raw AST:** preorder AST node type dizisi ve `SequenceMatcher`.
- **Normalized AST:** yerel isimleri normalize eden ordered tree alignment ve Dice skoru.

Bu skorlar semantik eşdeğerlik olasılığı değildir.

| Fonksiyon A | Fonksiyon B | Özgün etiket | Raw AST | Normalize AST |
|---|---|---|---:|---:|
| `sum_builtin` | `sum_builtin_copy` | equivalent | 1,0000 | 1,0000 |
| `add` | `add_renamed` | equivalent | 1,0000 | 1,0000 |
| `sum_builtin` | `total_values` | equivalent | 1,0000 | 1,0000 |
| `sum_builtin` | `sum_loop` | equivalent | 0,5217 | 0,4783 |
| `add` | `subtract` | similar_but_not_equivalent | 0,9412 | 0,9412 |
| `add` | `multiply` | similar_but_not_equivalent | 0,9412 | 0,9412 |
| `linear_search` | `linear_search_while` | equivalent | 0,7708 | 0,3333 |
| `linear_search` | `contains_value` | similar_but_not_equivalent | 0,4746 | 0,4407 |
| `max_builtin` | `max_loop` | equivalent | 0,3750 | 0,3438 |
| `absolute_branch` | `absolute_expression` | equivalent | 0,6383 | 0,4681 |
| `first_or_none` | `is_even` | different | 0,6190 | 0,5238 |
| `factorial` | `greet` | different | 0,4211 | 0,3860 |
| `subtract` | `multiply` | similar_but_not_equivalent | 0,9412 | 0,9412 |

Sınıf ortalamaları:

| Özgün sınıf | n | Raw AST ortalama | Normalize AST ortalama |
|---|---:|---:|---:|
| Equivalent | 7 | 0,7580 | 0,6605 |
| Similar but not equivalent | 4 | 0,8246 | 0,8161 |
| Different | 2 | 0,5201 | 0,4549 |

`similar_but_not_equivalent` sınıfının normalize ortalamasının equivalent sınıfından yüksek olması, mevcut AST skorunun tek başına eşdeğerlik sıralayıcısı olarak güvenilir olmadığını gösterir. Örnek sayısı çok küçük olduğundan bu gözlem daha geniş popülasyona genellenemez.

### 4.2 Experiment 02 — judged-only AST ranking sonuçları

Experiment 02 yeni bir similarity algoritması çalıştırmamıştır. Experiment 01'in aynı 13 çift skoru, query/corpus/qrel ve ranking metrikleriyle yeniden değerlendirilmiştir.

| Yöntem | Sorgu | Değerlendirilen | Pozitifsiz atlanan | MRR | P@1 | P@3 | R@1 | R@3 | NDCG@3 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Raw AST | 8 | 6 | 2 | 1,0000 | 1,0000 | 0,6111 | 0,6944 | 1,0000 | 1,0000 |
| Normalized AST | 8 | 6 | 2 | 1,0000 | 1,0000 | 0,6111 | 0,6944 | 1,0000 | 0,9661 |

Bu tablodaki yüksek değerler dikkatle yorumlanmalıdır:

- Aday havuzu yalnız qrel'i bulunan adaylara filtrelenmiştir.
- Altı değerlendirilen sorgunun dördünde yalnız bir veya iki yargılanmış pozitif vardır.
- `functionally_related` P/R/MRR için relevant sayılır.
- `first_or_none` ve `factorial` sorgularında yalnız negatif aday bulunduğu için bu iki sorgu macro metric'ten çıkarılmıştır.
- Dolayısıyla MRR=1,0 gerçek 20-fonksiyon corpus'unda doğru adayın ilk sırada bulunacağını kanıtlamaz.

Normalized AST NDCG@3 değerinin 0,9661'e düşmesinin nedeni `linear_search` sorgusudur. Normalize skor, relevance=1 olan `contains_value` adayını 0,4407 ile relevance=2 olan `linear_search_while` adayının 0,3333 skorunun üstüne koymuştur. Bu sorgunun NDCG@3 değeri 0,7967'dir.

### 4.3 Önceki deneyle karşılaştırma

| Boyut | Experiment 01 | Experiment 02 altyapı aşaması |
|---|---|---|
| Fonksiyon/çift | 20 / 13 | Aynı 20 / aynı 13 qrel |
| Temsil | Raw ve normalized AST | Aynı AST skorları; yeni query/corpus/qrel şeması |
| Ölçüm | Pair score ve sınıf ortalaması | P@K, R@K, MRR, NDCG + sorgu kapsamı |
| Split | Yok | `sanity`; train/dev/test yok |
| Leakage kontrolü | Yok | Hash/duplicate/family cross-split kontrolü |
| Unknown politikası | Yok | Explicit unknown ve unjudged dışlanır |
| Embedding | Yok | Yok |

Experiment 02'nin bu aşamadaki katkısı daha yüksek benzerlik skoru üretmek değil, sonraki modellerin aynı ve denetlenebilir protokolde ölçülmesini sağlamaktır.

### 4.4 Süre ölçümleri

Aşağıdaki ölçümler aynı yerel ortamda beş sıcak çalıştırmanın PowerShell wall-clock süreleridir. Her çalıştırma yeni bir Python process'i başlattığı için process başlangıç maliyeti dahildir. Bunlar küçük dataset altyapısı için tanısal sürelerdir; büyük ölçek performans benchmark'ı veya embedding inference ölçümü değildir.

| Komut | Tekrar | Min (ms) | Medyan (ms) | Maks (ms) |
|---|---:|---:|---:|---:|
| `python -m codematch.experiment02_data` | 5 | 108,56 | 113,57 | 229,19 |
| `python -m codematch.dataset datasets/experiment_02` | 5 | 97,75 | 121,53 | 123,93 |
| `python -m codematch.experiment02_evaluate` | 5 | 115,35 | 119,03 | 137,58 |

Ölçüm ortamı:

- Python 3.11.9
- pytest 9.1.1
- tree-sitter 0.25.2
- tree-sitter-python 0.25.0

CPU modeli, RAM ve GPU bilgisi önceki sistem güvenlik kısıtları nedeniyle güvenilir biçimde okunamadığından bu raporda tahmin edilmemiştir.

## 5. Başarılı ve Başarısız Örnekler

### 5.1 Başarılı fakat kolay: `add` ve `add_renamed`

```python
def add(a, b):
    return a + b

def add_renamed(x, y):
    return x + y
```

Raw ve normalized AST skorları 1,0000'dır. Normalize temsil parametre adlarını kararlı yer tutuculara dönüştürdüğü için ad değişikliği sorun oluşturmaz. Bu doğru eşleşmedir; ancak iki kod aynı algoritma ve aynı yapıya sahip near-duplicate olduğundan semantik retrieval için zor bir örnek değildir.

### 5.2 Raw AST sıralamasında başarılı: iki linear search uygulaması

```python
def linear_search(values, target):
    for index, value in enumerate(values):
        if value == target:
            return index
    return -1

def linear_search_while(items, needle):
    index = 0
    while index < len(items):
        if items[index] == needle:
            return index
        index += 1
    return -1
```

Raw AST skoru 0,7708 olup aynı sorgunun ilişkili fakat eşdeğer olmayan `contains_value` adayının 0,4746 skorundan yüksektir. Raw ranking bu iki yargılanmış aday arasında relevance=2 adayı önce getirir.

### 5.3 Başarısız graded sıralama: normalized linear search

```python
def contains_value(values, target):
    return target in values
```

Normalized skorlar:

- `linear_search` → `linear_search_while`: 0,3333, relevance=2.
- `linear_search` → `contains_value`: 0,4407, relevance=1.

Ordered tree alignment, `for` ve `while` yapılarının farklı ebeveyn/alt ağaçlarını ağır cezalandırır. Kısa membership ifadesi daha az işlevsel bilgi taşımasına rağmen ortak küçük parçalar nedeniyle daha yüksek normalize skor alır. Sonuç, eşdeğer adayın ilişkili adayın altına düşmesi ve query NDCG@3'ün 0,7967 olmasıdır.

### 5.4 Eşdeğerlik açısından false-positive riski: operator değişimi

```python
def add(a, b):
    return a + b

def subtract(a, b):
    return a - b
```

Her iki AST skoru 0,9412'dir. Normalize ağaç operatörü korusa da 17 düğümden yalnız birinin farklı olması Dice skorunu yeterince düşürmez. Bu nedenle yüksek AST skoru işlevsel eşdeğerlik kanıtı değildir. Mevcut retrieval qrel'i bu adayı relevance=1 saydığı için P@K açısından “ilgili” kabul eder; buna rağmen doğrudan alternatif implementasyon olarak ikame edilemez.

### 5.5 Eşdeğer fakat düşük skorlu: builtin ve loop

```python
def max_builtin(values):
    return max(values)

def max_loop(values):
    largest = values[0]
    for value in values[1:]:
        if value > largest:
            largest = value
    return largest
```

Raw skor 0,3750, normalize skor 0,3438'dir. Veride belirtilen koşullar altında iki fonksiyon eşdeğer kabul edilmesine rağmen çağrı tabanlı ve döngü tabanlı AST yapıları farklıdır. Judged-only ranking'de bu sorgunun yalnız bir pozitif adayı bulunduğundan aday otomatik olarak birinci görünür; bu durum AST'nin adayı gerçek corpus içinde başarıyla bulduğunu kanıtlamaz.

Benzer durum `sum_builtin/sum_loop` için raw=0,5217 ve normalized=0,4783 skorlarında görülür.

## 6. Test ve Doğrulama

### 6.1 Çalıştırılan temel komutlar

```powershell
$env:PYTHONPATH='src'
python -m compileall -q src tests
python -m codematch.experiment02_data
python -m codematch.dataset datasets\experiment_02
python -m pytest -q
python -m codematch.experiment02_evaluate
```

### 6.2 Son sonuçlar

| Kontrol | Sonuç |
|---|---|
| Python compile kontrolü | Başarılı |
| Dataset validator | `VALID` |
| Function record | 20 |
| Query | 8 |
| Qrel | 13 |
| Explicit unknown | 0 |
| Geçen test | 31 |
| Başarısız test | 0 |
| Pytest süresi | 0,21 saniye |

Pytest süresi test framework'ünün bildirdiği süredir; bilimsel sistem performans ölçümü değildir.

### 6.3 Doğrulama kapsamı

Otomatik testlerle şu durumlar doğrulandı:

- FunctionRecord serialization/deserialization round-trip.
- Bozuk JSON ve boş JSONL satırı reddi.
- Eksik ID ve yinelenen ID reddi.
- Geçersiz etiket ve label/relevance uyuşmazlığı reddi.
- Eksik query/function/corpus referansı reddi.
- Query'nin function family/split metadata'sıyla tutarlılığı.
- Duplicate query–candidate yargısı ve self-qrel reddi.
- Aynı içerik hash'inin train/test'e sızmasının tespiti.
- Aynı declared duplicate grubunun split'lere dağılmasının tespiti.
- Aynı function family'nin split'lere dağılmasının tespiti.
- Manifest count ve artifact SHA-256 tamper tespiti.
- Deterministik dataset üretimi.
- Deterministik tie-break ve ranking metrikleri.
- `unknown` ve unjudged adayların judged-only listeden çıkarılması.
- Pozitif qrel'i olmayan sorguların raporlanıp macro metric'ten çıkarılması.

### 6.4 Experiment 01 bütünlüğü

Final doğrulama öncesi ve sonrası hash'ler aynı kalmıştır:

| Artifact | SHA-256 | Değişti mi? |
|---|---|---|
| `results/experiment_01.csv` | `A931F1621D33C0828F89BC5B1920A72C2454D36CFA2BAEBBC0AF082B88EBEEBD` | Hayır |
| `results/experiment_01_report.md` | `5F9D8924D91482A03607D55FCA7D356ACDE8A36EEC2D2577BB6FAED477115EB9` | Hayır |

## 7. Tespit Edilen Problemler

### 7.1 Algoritma sorunları

1. **AST skoru semantik değildir.** Yapı benzerliği aynı davranışı garanti etmez.
2. **Operatör farkı yeterince cezalandırılmıyor.** `add/subtract/multiply` 0,9412 skorlarında kalıyor.
3. **Farklı algoritmalar ağır cezalandırılıyor.** Builtin, loop, branch ve expression varyantları düşük skor alıyor.
4. **Parent mismatch alt ağacı kaybettiriyor.** `for/while` gibi control-flow farkları normalized skoru beklenenden fazla düşürüyor.
5. **Raw ve normalized yöntem doğrudan tek değişkenli ablation değildir.** Hem temsil hem karşılaştırma metriği değiştiği için skor farkı yalnız normalizasyon etkisi olarak yorumlanamaz.

### 7.2 Dataset sorunları

1. **Veri çok küçük:** 20 fonksiyon ve 13 qrel.
2. **Sınıf dengesi zayıf:** yalnız iki non-equivalent qrel ve bunlar kolay negatif.
3. **Explicit unknown örneği yok:** şema/test desteği var, gerçek veri örneği yok.
4. **Train/dev/test yok:** ağırlık, threshold veya model seçimi yapılamaz.
5. **Kısmi yargı:** corpus'taki çoğu query–candidate ilişkisi etiketsizdir.
6. **Yönlü qrel:** ters yön otomatik olarak etiketlenmemiştir; eşdeğerlik simetrik olsa bile retrieval sorgu tasarımı yönlüdür.
7. **Family atamaları manuel:** doğru kontrol sağlar, fakat geniş dataset'te annotation ve sürümleme maliyeti oluşturur.
8. **Near-duplicate tespiti kısmen manuel:** byte hash, ad değişmiş kodu bulmaz; `duplicate_group_id` elle belirlenmiştir.

### 7.3 Değerlendirme sorunları

1. **Judged-only bias:** yalnız önceden yargılanmış küçük havuz değerlendirildiği için metrikler iyimserdir.
2. **Functionally related relevant sayılıyor:** P/R/MRR, eşdeğerlik ve ilişkililiği ayırmaz; NDCG ayırır.
3. **Pozitifsiz sorgular atlanıyor:** iki negatif-only sorgu macro metriklere katkı yapmıyor; false-positive davranışı ranking tablosunda görünmüyor.
4. **P@K paydası K:** yargılanmış aday sayısı K'dan az olduğunda P@3/P@5 üst sınırı düşer; bu standart tanım olsa da küçük havuzda yorum zorlaşır.
5. **Confidence interval yok:** altı değerlendirilen sorguyla istatistiksel belirsizlik anlamlı biçimde ölçülememiştir.
6. **Gerçek corpus retrieval çalıştırılmadı:** AST skorları yalnız mevcut 13 çifte hesaplanmıştır.

### 7.4 Tamamlanmayan işler

- Yeni fonksiyonlarla gerçek dataset genişletme.
- Grup düzeyinde train/dev/test split manifesti.
- Tam veya pooling tabanlı qrel üretimi.
- Embedding adapter, model cache ve inference.
- CodeT5+, UniXcoder veya CodeXEmbed sonucu.
- Fine-tuning.
- Hybrid AST+embedding reranking.
- Güvenli davranışsal eşdeğerlik testi.
- 1K/10K/100K ölçek benchmark'ı.

## 8. CodeMatch'e Katkısı

Bu aşamanın ana katkısı yeni bir benzerlik algoritması değil, sonraki algoritmaları güvenilir biçimde karşılaştıracak deney omurgasıdır.

### 8.1 Semantik embedding karşılaştırması

Her embedding adapter aynı `FunctionRecord.source_code` girdisini ve aynı query/corpus/qrel kimliklerini kullanabilir. Böylece CodeT5+, UniXcoder ve diğer modeller aynı aday havuzunda ölçülür; model değişirken dataset tanımı değişmez.

### 8.2 Tekrarlanabilirlik

Manifest, kaynak ve artifact hash'lerini kaydeder. Model aşamasında model ID/revision, tokenizer, pooling, truncation, dtype ve environment alanları eklenerek bir sonuç hangi veriden ve ayardan üretildiğiyle izlenebilir hale gelecektir.

### 8.3 Leakage önleme

İsim değiştirilmiş kopyaların veya aynı görev ailesinin train ve test'e dağılması, modelin işlev öğrenmeden near-duplicate ezberleyerek yüksek skor almasına neden olabilir. Mevcut content/duplicate/family kontrolleri bu riski split oluşturulurken otomatik engelleyecektir.

### 8.4 Hibrit öneri motoru

Graded qrel yapısı, eşdeğer aday ile yalnız ilişkili adayı ayırır. Gelecekte şu sinyaller aynı evaluation API'siyle ablation olarak karşılaştırılabilir:

- Embedding Only
- AST Only
- Embedding + AST
- Embedding + operator özellikleri
- Embedding + I/O uyumluluğu
- Embedding + data/control flow
- Full Hybrid

### 8.5 Açıklanabilirlik ve kaynak takibi

Fonksiyon kayıtlarındaki source path, satır aralığı, family, duplicate group ve statik özellikler ileride IDE önerisinin “neden önerildiğini” ve hangi kaynaktan geldiğini açıklamak için kullanılabilir.

## 9. Sonraki Adımlar

Öncelik sırası aşağıdaki gibi olmalıdır:

### P0 — Gerçek dataset genişletme

1. Aynı işlev/farklı algoritma, aynı AST/farklı operator, exception farkı, side-effect farkı ve yanıltıcı isim kategorilerinde yeni Python fonksiyonları ekle.
2. Kolay negatif yerine özellikle hard-negative sayısını artır.
3. `unknown` sınıfına gerçek, kanıtı yetersiz örnekler ekle.
4. Her qrel için domain, exception, yan etki ve output sözleşmesini gözden geçir.
5. En az iki aşamalı annotation/adjudication süreci oluştur.

### P0 — Grup düzeyinde split

1. Function family ve duplicate cluster'ı bölünmez grup kabul et.
2. Grupları train/dev/test'e ata; sınıf ve kategori dağılımını raporla.
3. Split manifestini hash'le ve dondur.
4. Validator ile content/duplicate/family leakage olmadığını doğrula.
5. Test split'ini threshold veya model seçimi sırasında kullanma.

### P0 — Embedding adapter sözleşmesi

1. `EmbeddingAdapter` arayüzü ve sahte adapter testleri.
2. Model ID/revision, tokenizer revision, pooling, preprocessing, max token, truncation, dtype ve vector dimension manifesti.
3. Vektör shape, finite değer, norm, batch determinism ve cache invalidation testleri.
4. Model artifact hash'i ve `trust_remote_code` güvenlik politikası.

### P1 — İlk gerçek embedding koşusu

1. İlk düşük maliyetli baseline olarak planlanan CodeT5+ 110M embedding modelini revision-pinned biçimde yerelde çalıştır.
2. Önce iki/üç fonksiyonla CPU smoke test; ardından genişletilmiş dev/test protokolü.
3. Cold load ve warm inference sürelerini ayrı ölç.
4. Pair ve ranking metriklerini AST ile aynı qrel üzerinde raporla.
5. Rename, comment removal, misleading name ve operator müdahalelerini ayrıca değerlendir.

### P1 — İkinci model ve karşılaştırma

1. UniXcoder-base'i resmi encoder-only mean pooling ile ekle.
2. Aynı source/preprocessing koşulunu koru.
3. CodeXEmbed 400M ancak lisans ve kaynak gereksinimleri kabul edilirse Model C olsun.
4. Hiçbir modeli ölçülmeden “en iyi” ilan etme.

### P2 — Hibrit reranking

Embedding candidate recall ölçülmeden hibrit ağırlık seçilmemelidir. Candidate retrieval yeterliyse AST/operator/I-O sinyalleri dev split'te weighted score ve RRF ile denenmeli; test split yalnız final karşılaştırmada kullanılmalıdır.

## 10. Genel Sonuç

Bu geliştirme aşamasında CodeMatch'in Experiment 01 prototipinden tekrar kullanılabilir bir retrieval araştırma altyapısına geçişi tamamlanmıştır. Fonksiyonlar sürümlü ve kaynak izlenebilir kayıtlar haline gelmiş; query/corpus/qrel ayrımı kurulmuş; dört etiket ve graded relevance tanımlanmış; veri bütünlüğü, referans tutarlılığı ve split leakage kontrolleri otomatikleştirilmiş; temel ranking metrikleri uygulanmış ve test edilmiştir.

Gerçek olarak başarılanlar:

- 20 fonksiyon ve 13 özgün qrel kayıpsız aktarıldı.
- 31 otomatik test geçti, başarısız test yok.
- Dataset validator `VALID` sonucu verdi.
- Experiment 01 sonuç artifact'lerinin değişmediği hash ile doğrulandı.
- AST baseline'ları aynı ve açık değerlendirme sözleşmesinde ölçüldü.
- Bilinen normalized AST graded sıralama hatası görünür hale getirildi.

Henüz başarılamayanlar:

- Veri sayısı ve görev çeşitliliği genişletilmedi.
- Train/dev/test ayrımı yapılmadı.
- Tam corpus üzerinde güvenilir retrieval değerlendirmesi yapılmadı.
- Embedding tabanlı semantik karşılaştırma çalıştırılmadı.
- AST ile embedding birleştirilmedi.
- İşlevsel eşdeğerlik davranışsal olarak kanıtlanmadı.

Bu nedenle mevcut CodeMatch sistemi “yüksek doğruluklu semantik kod arama motoru” değildir. Mevcut durum; iyi tanımlanmış, doğrulanabilir ve genişletilmeye hazır bir dataset/evaluation altyapısı ile sınırlı bir AST sanity baseline'ıdır. Sonraki bilimsel değer, veri kümesinin family-aware biçimde genişletilmesi ve hazır embedding modellerinin bu sabit protokol üzerinde gerçek ölçümlerle karşılaştırılmasıyla oluşacaktır.
