# CodeMatch Experiment 04 — Embedding Dayanıklılığı ve Hibrit Fonksiyonel Benzerlik Nihai Raporu

**Tarih:** 2026-11-01  
**Deney kimliği:** `experiment_04_hybrid_v1`  
**Durum:** Tamamlandı; gerçek CodeT5+ modeli kullanıldı, fake adapter sonuçlara karışmadı.  
**Ana sonuç:** İsim ablasyonları CodeT5+ retrieval kalitesinin isimlere önemli ölçüde bağımlı olduğunu gösterdi. Denenen statik hibritler bu 120 fonksiyonluk sentetik benchmark'ta frozen embedding-only baseline'ını geçemedi.

## 1. Amaç, kapsam ve araştırma soruları

Bu çalışma Experiment 03'te dondurulan embedding-only sonucu değiştirmeden şu soruları ölçer:

1. Fonksiyon ve parametre adları kaldırıldığında veya yanıltıcı adlarla değiştirildiğinde CodeT5+ sıralaması ne kadar dayanıklıdır?
2. Operatör/API, imza, dönüş kanıtı, literal, mutation/side-effect, exception ve kontrol akışı özellikleri embedding adaylarını daha doğru sıralayabilir mi?
3. Retrieval aşamasının aday recall'ı ile reranking aşamasının precision'ı birbirinden ayrıldığında hata hangi aşamadadır?
4. Weighted fusion ile Reciprocal Rank Fusion (RRF) aynı frozen aday havuzunda nasıl davranır?

Bu deney semantik eşdeğerlik ispatı üretmez. Embedding cosine, AST skoru ve statik özellikler yalnız sıralama kanıtlarıdır. Etiketler Experiment 02'nin açık girdi sözleşmeleri ve varsayımları altında değerlendirilmiştir.

## 2. Dondurulan girdiler ve yeniden üretilebilirlik

Experiment 01, 02 ve 03 dosyaları değiştirilmedi. Pipeline başlamadan önce aşağıdaki girdiler hash ile doğrulandı:

- Dataset: `codematch_experiment_02_expanded_v1`; 120 fonksiyon, 24 sorgu, sorgu başına 119 aday.
- `corpus.jsonl`: `16f1811531a24919a7339886666fef91f38e7aacda2d66facc728a0c2c838a64`
- `queries.jsonl`: `60063268b3de6400d0effeb4aa708c0aea65099c781b5f86edafc143c7243f36`
- `qrels.jsonl`: `382da3e334353fd7c32be1bd374b05b75e4a70b11ca50b9c84e921e48d17001a`
- Raw AST full ranking: `1400e62915f1fa076683c771693b81642eb9c0bffa3254f99e22075ddcb57b59`
- Normalized AST full ranking: `4ce3cc2fa2efc166333fa90d456572f6796a544374bd0c038a43b80c4fc2fd9a`
- Experiment 03 embedding cache: `abdecca8632288c06f42359ab50aef2bddd4cc5e53e5fb264c370a9742f85789`
- Model: `Salesforce/codet5p-110m-embedding`
- Sabit revision: `d9f3a534af4252f04b10cd9f78e05037542d10f6`

Model yalnız doğrulanmış yerel snapshot'tan yüklendi. `HF_HOME` ve `HF_MODULES_CACHE`, Transformers import edilmeden önce proje içindeki `.runtime_cache/huggingface` dizinine yönlendirildi. Experiment 03'te onaylanan pinned custom-code güvenlik kararı korundu.

Gerçek CPU smoke testi tekrar geçti:

| Kontrol | Gerçek sonuç |
|---|---:|
| Batch şekli | 2 × 256 |
| Single şekli | 2 × 256 |
| Batch normları | 1.0, 1.0 |
| Single normları | 1.0, 1.0 |
| En büyük batch/single mutlak fark | `6.7055e-08` |
| Tolerans | `1e-05` |
| Finite | Evet |
| Fake adapter | Hayır |

## 3. Yapılan geliştirmeler

### 3.1 Tree-sitter kaynak dönüşümleri

`source_transform.py`, Tree-sitter düğümlerinin byte aralıklarına edit uygular; sonuç yeniden parse ve `compile` edilir. Beş koşul üretildi:

1. `original`: kaynak değişmez.
2. `function_name_normalized`: fonksiyon adı `FUNC` yapılır.
3. `function_and_parameters_normalized`: ad `FUNC`, parametreler `ARG_0`, `ARG_1`, ... yapılır.
4. `misleading_function_name`: her fonksiyona farklı semantik aileyi çağrıştıran deterministik bir ad verilir.
5. `comments_docstrings_removed`: yorum ve docstring kaldırılır.

Recursive fonksiyonlarda self-reference da yeni adla değiştirilir. Parametre renaming, attribute adı ve keyword-argument etiketi gibi bağlayıcı olmayan identifier'ları değiştirmez. Dönüşümler genel eşdeğerlik ispatı değildir; kontrollü testler normal çağrı davranışını ve recursive çağrıyı doğrular. Docstring kaldırma, `__doc__` introspection davranışını değiştirir; bu gözlem açıkça kapsam dışı tutulmuştur.

Expanded-v1 kaynaklarında yorum/docstring bulunmadığından son koşulda **0/120** fonksiyon değişti. Bu koşul yalnız nötr kontrol oldu. Diğer üç dönüşümde 120/120 fonksiyon değişti.

### 3.2 Statik fonksiyonel kanıt

`static_features.py` Python AST üzerinden şunları çıkarır:

- operatör kimliği;
- çağrılan function/API adları;
- parametre sayısı ve vararg bilgisi;
- sözdizimden güvenle görülebilen dönüş türü;
- literal/sabit kimlikleri;
- mutating method, item/attribute assignment, `global`/`nonlocal` göstergeleri;
- açık `raise` ile görülen exception türleri;
- branch ve loop sayısı.

Call sonucu gibi sözdizimden kesin türü çıkarılamayan dönüşler `unknown` kalır. Benzer şekilde exception türü belirlenemiyorsa bilinmeyen olarak saklanır. 2.856 query–candidate karşılaştırmasında toplam 2.536 bilinmeyen bileşen gözlendi. Bilinmeyen kanıt `eşit` sayılmadı; bilinen bileşenlerin ortalamasına dahil edilmedi.

### 3.3 Retrieval ve reranking ayrımı

Retrieval, Experiment 03'teki exact cosine full-corpus sıralamasıdır. Hibrit yöntemler embedding'in ilk 20 adayını yeniden sıralar ve kalan 99 adayın sırasını korur. Böylece:

- `candidate_recall.csv`: doğru adayların Top-5/10/20/50 içinde bulunup bulunmadığını ölçer;
- `hybrid_metrics.csv`: reranking sonrası P@1/3/5, R@1/3/5, MRR ve NDCG@3/5'i ölçer.

### 3.4 Weighted ve RRF hibritler

Karşılaştırılan yöntemler:

- embedding only;
- raw AST only;
- normalized AST only;
- embedding + AST;
- embedding + operator/API;
- embedding + I/O/side-effect;
- full hybrid;
- son dört birleşimin weighted ve RRF sürümleri.

Weighted yöntemlerde embedding ağırlığı `{0.50, 0.65, 0.80, 0.90}` grid'inden yalnız **dev split** üzerinde seçildi. Birincil ölçüt strict MRR; tie-break sırası strict P@1, general NDCG@5 ve configuration ID'dir. Dört yöntemde de dev seçimi 0.90 embedding ağırlığını seçti. Test split hiçbir ağırlık seçimine girmedi. RRF için önceden sabit `k=60` kullanıldı ve test üzerinden ayar yapılmadı.

## 4. Dataset ve split özeti

| Alan | Değer |
|---|---:|
| Fonksiyon | 120 |
| Aile / sorgu | 24 |
| Kategori | 12 |
| Qrel | 2.856 |
| Equivalent qrel | 48 |
| Functionally related qrel | 168 |
| Non-equivalent qrel | 2.640 |
| Unknown qrel | 0 |
| Hard-negative | 48 |
| Train / dev / test fonksiyon | 60 / 30 / 30 |
| Train / dev / test sorgu | 12 / 6 / 6 |

Family, declared duplicate group ve exact content hash split sınırlarını geçmez. Experiment 04 yeni split üretmedi; frozen split'i kullandı.

## 5. İsim dayanıklılığı sonuçları

### 5.1 All-scope strict equivalence

| Varyant | P@1 | R@5 | MRR | NDCG@5 | Eşdeğer ort. rank | Hard-neg. ort. rank |
|---|---:|---:|---:|---:|---:|---:|
| Original | 0.7083 | 0.9792 | 0.8368 | 0.8598 | 2.1875 | 4.3750 |
| Function name normalized | 0.3750 | 0.8125 | 0.6171 | 0.6478 | 3.5417 | 5.0833 |
| Function + parameter names normalized | 0.3333 | 0.6667 | 0.5446 | 0.5367 | 6.0208 | 10.3125 |
| Misleading function name | 0.4583 | 0.8125 | 0.6657 | 0.6618 | 3.3125 | 3.6458 |
| Comments/docstrings removed | 0.7083 | 0.9792 | 0.8368 | 0.8598 | 2.1875 | 4.3750 |

İsim normalizasyonu P@1'i 0.7083'ten 0.3750'a düşürdü. Parametre adlarını da kaldırmak P@1'i 0.3333'e ve R@5'i 0.6667'ye indirdi. Bu ölçüm, modelin yalnız davranışsal yapıya dayanmadığını; identifier bilgisinden güçlü biçimde yararlandığını gösterir. Yanıltıcı ad koşulu da baseline'dan kötüydü. Yorum/docstring koşulunun aynı çıkması dayanıklılık başarısı değildir; corpus'ta kaldırılacak öğe yoktur.

### 5.2 Test-split strict equivalence

| Varyant | P@1 | R@5 | MRR | NDCG@5 |
|---|---:|---:|---:|---:|
| Original | 0.5000 | 1.0000 | 0.7222 | 0.8058 |
| Function name normalized | 0.1667 | 0.7500 | 0.5000 | 0.5280 |
| Function + parameter names normalized | 0.1667 | 0.6667 | 0.4335 | 0.4725 |
| Misleading function name | 0.3333 | 0.7500 | 0.5516 | 0.5497 |
| Comments/docstrings removed | 0.5000 | 1.0000 | 0.7222 | 0.8058 |

Test yalnız altı sorgudan oluşur. Bu nedenle tek sorgu P@1'i 0.1667 değiştirir; sonuç genellenebilir yüksek kesinlik kanıtı değildir.

## 6. Retrieval candidate recall

| Mod | K | Macro candidate recall | En az bir pozitif içeren sorgu |
|---|---:|---:|---:|
| Strict equivalence | 5 | 0.9792 | 1.0000 |
| Strict equivalence | 10 | 1.0000 | 1.0000 |
| Strict equivalence | 20 | 1.0000 | 1.0000 |
| Strict equivalence | 50 | 1.0000 | 1.0000 |
| General relevance | 5 | 0.4861 | 1.0000 |
| General relevance | 10 | 0.7454 | 1.0000 |
| General relevance | 20 | 0.8519 | 1.0000 |
| General relevance | 50 | 0.9537 | 1.0000 |

Strict eşdeğerlerin tamamı Top-10'da bulunduğu için Top-20 reranker'ın erişemediği strict pozitif yoktur. Buna rağmen hibrit kalite düştü; bu deneyde ana sorun aday retrieval recall değil, statik kanıtın adayların göreli sırasını bozmasıdır. General relevance'da Top-20 recall 0.8519 olduğundan reranker, dışarıda kalan related adayları geri getiremez.

## 7. Hibrit deney sonuçları

### 7.1 All-scope strict equivalence

| Yöntem | P@1 | R@5 | MRR | NDCG@5 | Strict top-1 hata |
|---|---:|---:|---:|---:|---:|
| Embedding only | **0.7083** | **0.9792** | **0.8368** | **0.8598** | **7** |
| Raw AST only | 0.0417 | 0.1458 | 0.1693 | 0.1076 | 23 |
| Normalized AST only | 0.0000 | 0.0625 | 0.0801 | 0.0337 | 24 |
| Embedding + AST weighted | 0.4583 | 0.8958 | 0.6403 | 0.6997 | 13 |
| Embedding + AST RRF | 0.1667 | 0.5417 | 0.4191 | 0.3829 | 20 |
| Embedding + operator/API weighted | 0.5833 | 0.9375 | 0.7306 | 0.7652 | 10 |
| Embedding + operator/API RRF | 0.3750 | 0.7917 | 0.5845 | 0.6047 | 15 |
| Embedding + I/O/side-effect weighted | 0.6250 | 0.9583 | 0.7708 | 0.8107 | 9 |
| Embedding + I/O/side-effect RRF | 0.5000 | 0.7500 | 0.6441 | 0.5990 | 12 |
| Full hybrid weighted | 0.5833 | 0.8958 | 0.7306 | 0.7541 | 10 |
| Full hybrid RRF | 0.3333 | 0.5417 | 0.4869 | 0.4206 | 16 |

En iyi hibrit `embedding + I/O/side-effect weighted` oldu; fakat P@1'de 0.7083 → 0.6250 ve MRR'da 0.8368 → 0.7708 düşüş yaşadı. Weighted yöntemler RRF'den daha iyi olsa da embedding-only baseline'ı geçmedi.

### 7.2 Test-split strict equivalence

| Yöntem | P@1 | R@5 | MRR | NDCG@5 |
|---|---:|---:|---:|---:|
| Embedding only | **0.5000** | **1.0000** | **0.7222** | **0.8058** |
| Embedding + AST weighted | 0.1667 | 0.9167 | 0.4639 | 0.6026 |
| Embedding + operator/API weighted | 0.3333 | 0.9167 | 0.5750 | 0.6537 |
| Embedding + I/O/side-effect weighted | 0.3333 | 0.9167 | 0.6111 | 0.7062 |
| Full hybrid weighted | 0.3333 | 0.9167 | 0.5556 | 0.6582 |
| Full hybrid RRF | 0.0000 | 0.5833 | 0.2639 | 0.3178 |

Test sonucu açık biçimde negatiftir. Hibrit yöntem üretim varsayılanı yapılmamalıdır.

### 7.3 General relevance

Embedding-only all-scope general sonuç P@1=1.0000, P@3=0.9722, P@5=0.8750, R@5=0.4861, MRR=1.0000 ve NDCG@5=0.8847'dir. Full hybrid weighted P@1=1.0000 ve R@5=0.4861'i korusa da P@3=0.9583'e düştü. I/O weighted P@1=0.9583'e düştü. Dolayısıyla general relevance açısından da net kazanç yoktur.

## 8. Bootstrap güven aralıkları

Query-level bootstrap; seed `20261101`, 2.000 örnek ve %95 percentile interval ile çalıştı.

| Yöntem / scope | Strict P@1 (%95 CI) | Strict MRR (%95 CI) |
|---|---:|---:|
| Embedding / all | 0.7083 [0.5000, 0.8750] | 0.8368 [0.7292, 0.9306] |
| I/O weighted / all | 0.6250 [0.4167, 0.8333] | 0.7708 [0.6458, 0.8889] |
| Full weighted / all | 0.5833 [0.3750, 0.7917] | 0.7306 [0.5965, 0.8590] |
| Embedding / test | 0.5000 [0.1667, 0.8333] | 0.7222 [0.5000, 0.9167] |
| I/O weighted / test | 0.3333 [0.0000, 0.6667] | 0.6111 [0.3889, 0.8333] |
| Full weighted / test | 0.3333 [0.0000, 0.6667] | 0.5556 [0.3056, 0.8056] |

Aralıklar geniş ve örtüşmektedir. Bu veriyle “embedding hibritten istatistiksel olarak üstündür” şeklinde güçlü bir popülasyon iddiası da kurulamaz; ölçülen benchmark sonucunda hibritin daha iyi olmadığı söylenebilir.

## 9. Başarılı ve başarısız örnekler

### 9.1 Hibritin düzelttiği tek first-equivalent örneği

`sum_values` sorgusunda embedding-only ilk sıraya related `average_values_builtin` getirdi; ilk equivalent `sum_values_for` rank 2 idi. I/O weighted reranker `sum_values_for` fonksiyonunu rank 1'e taşıdı:

```python
def sum_values_builtin(values):
    return sum(values)

def sum_values_for(values):
    total = 0
    for value in values:
        total += value
    return total
```

Her ikisinin bir parametresi, mutation/exception göstergesi olmaması ve aynı sözleşmesi statik kanıtla uyumludur. Ancak bu iyileşme all-scope'ta yalnız bir sorguda gerçekleşti.

### 9.2 Even/odd hard-negative gerilemesi

Embedding-only `filter_even_for` fonksiyonunu doğru olarak rank 1'e koydu. I/O weighted yöntem operator yönünü yeterince temsil edemedi ve `filter_odd_values` hard-negative'ini rank 1'e taşıdı; ilk equivalent rank 2 oldu:

```python
def filter_even_for(values):
    result = []
    for value in values:
        if value % 2 == 0:
            result.append(value)
    return result

def filter_odd_values(values):
    return [value for value in values if value % 2 != 0]
```

I/O/side-effect özellikleri her iki fonksiyonu da “liste döndüren, dış girdiyi mutate etmeyen, exception göstermeyen filtre” olarak yakın görür. Kritik `== 0` / `!= 0` farkı bu kanalda ayırt edici değildir. Operator/API kanalı bu ayrımı görse de 0.10 ağırlık ve kaba Jaccard sinyali genel sıralamayı iyileştirmeye yetmedi.

### 9.3 Sağ-kazanır / sol-kazanır dictionary hatası

Embedding-only ve tüm seçili weighted yöntemler `merge_dict_right` sorgusunda `merge_dict_left_wins` fonksiyonunu top-1 getirdi:

```python
def merge_dict_update(left, right):
    result = left.copy()
    result.update(right)
    return result

def merge_dict_left_wins(left, right):
    return {**right, **left}
```

İki fonksiyon aynı parametre sayısına ve aynı genel çıktı biçimine sahiptir. Ancak overwrite önceliği AST'de operand sırasına bağlıdır. Mevcut özellikler veri akışı/operand provenance modellemediği için bu semantik farkı yakalayamadı.

### 9.4 Case-sensitive palindrome hatası

`palindrome_exact` sorgusunda `palindrome_casefold` rank 1, ilk equivalent `palindrome_all_pairs` rank 3 oldu. `casefold()` çağrısı API özelliğinde görünse de mevcut similarity, “fazladan normalize etme” işlemini yönlü bir kontrat ihlali olarak cezalandırmaz. Bu hata, API varlığı ile API'nin semantik etkisinin aynı şey olmadığını gösterir.

## 10. Hard-negative ve query-delta analizi

Embedding-only için 48 hard-negative'in ortalama rank'i 4.3750, Top-5'teki sayısı 37'dir. I/O weighted ortalama rank'i 4.0625'e düşürdü ve Top-5 sayısını 36 yaptı; yani küçük Top-5 adet azalmasına rağmen hard-negative'ler ortalamada daha yukarı geldi. Full weighted için ortalama 3.7083 ve Top-5 sayısı 40'tır; belirgin kötüleşmedir.

Embedding-only'a göre first-equivalent reciprocal-rank değişimi:

| Yöntem | İyileşen | Gerileyen | Değişmeyen |
|---|---:|---:|---:|
| Embedding + AST weighted | 0 | 12 | 12 |
| Embedding + operator/API weighted | 0 | 7 | 17 |
| Embedding + I/O/side-effect weighted | 1 | 5 | 18 |
| Full hybrid weighted | 0 | 8 | 16 |
| Full hybrid RRF | 0 | 16 | 8 |

## 11. Performans ölçümleri

120 fonksiyonun gerçek CPU embedding cache-miss maliyetleri:

| Varyant | Süre (sn) | Batch | Max token | Truncation |
|---|---:|---:|---:|---:|
| Original (Experiment 03) | 18.5371 | 15 | 91 | 0 |
| Function name normalized | 18.9317 | 15 | 88 | 0 |
| Function + parameter normalized | 21.2228 | 15 | 92 | 0 |
| Misleading function name | 22.3029 | 15 | 93 | 0 |
| Comments/docstrings removed | 0 ek maliyet; original cache yeniden kullanıldı | — | — | — |

Statik feature extraction ve 2.856 pair scoring toplam 0.1209 sn sürdü. Top-20 weighted rerank query başına ölçülen ortalama süreler 0.0589–0.2273 ms; RRF 0.1028–0.1708 ms aralığındadır. Bunlar bu küçük in-memory corpus ve tek koşu ölçümleridir; ölçek benchmark'ı değildir.

Son pipeline gerçek encode koşusu 92.2709 sn sürdü. En son hash-kontrollü cache-hit doğrulama koşusu 25.9751 sn sürdü; beş varyantın tamamında `cache_reused=true` ve güncel encode süresi 0 olarak kaydedildi. Bu sürenin büyük bölümü model load/smoke ve pipeline overhead'idir.

## 12. Test ve doğrulama

Çalıştırılan ana komutlar:

```powershell
# Başlangıç baseline
.\.venv\Scripts\python.exe -m pytest -q --disable-warnings --tb=short

# Experiment 04 gerçek model pipeline
$env:PYTHONPATH='src'
$env:PYTHONIOENCODING='utf-8'
.\.venv\Scripts\python.exe -m codematch.experiment04_hybrid_pipeline

# Final veri doğrulama
.\.venv\Scripts\python.exe -m codematch.dataset datasets\experiment_02\expanded_v1

# Final test
.\.venv\Scripts\python.exe -m pytest -q --disable-warnings --tb=short
```

Gerçek sonuçlar:

- Başlangıç: **51 passed in 32.14s**.
- Yeni Experiment 04 birim testleri: **9 passed in 0.26s**.
- Ara tam paket: **60 passed in 31.79s**.
- Final tam paket: **60 passed in 30.41s**, 0 failed. Aynı paket bir önceki sıcak koşuda 24.53s sürdü; bu süreler kalite metriği değildir.
- Dataset validator: **VALID**; 120 function, 24 query, 2.856 qrel, 0 unknown.
- Pipeline: **passed**; real model true, fake adapter false.
- Frozen dataset, AST ve Experiment 03 hash kontrolleri: geçti.

Bir doğrulama denemesinde `python -m codematch.dataset validate <path>` kullanıldı ve CLI alt-komut kabul etmediği için argüman hatası verdi. Doğru komut `python -m codematch.dataset <path>` ile tekrarlandı ve `VALID` döndü. Bu olay bir test veya dataset hatası değildir, fakat raporda gizlenmemiştir.

## 13. Oluşturulan ve değiştirilen dosyalar

### Kaynak kod ve test

| Dosya | İşlev |
|---|---|
| `src/codematch/source_transform.py` | Tree-sitter isim/parametre/comment dönüşümleri ve syntax doğrulama |
| `src/codematch/static_features.py` | Konservatif statik fonksiyonel özellikler ve similarity kanalları |
| `src/codematch/hybrid_retrieval.py` | Candidate recall, Top-K weighted rerank, RRF, dev-only seçim, bootstrap |
| `src/codematch/experiment04_hybrid_pipeline.py` | Dondurma → smoke → ablation → retrieval → rerank → evaluation uçtan uca CLI |
| `tests/test_experiment04.py` | Dokuz yeni transformation/static/reranking testi |

### Sonuç artifact'leri

Ana dizin: `results/experiment_04_hybrid_v1/`

| Dosya | İçerik |
|---|---|
| `baseline_freeze_manifest.json` | Dataset, AST ve Experiment 03 frozen hash'leri |
| `real_model_smoke_test.json` | 256 boyut/norm/batch-single gerçek CPU doğrulaması |
| `transformation_manifest.json` | Değişen fonksiyon sayısı ve varyant corpus hash'leri |
| `transformed_sources/*.jsonl` | 5 koşulun tekrar üretilebilir exact kaynakları |
| `cache/*/embeddings.npz` + `manifest.json` | Üç değişmiş corpus için model/revision/hash/zaman bağlı cache |
| `name_ablation_rankings.jsonl` | 5 varyant × 24 sorgu full sıralama ve skor |
| `name_ablation_metrics.csv` | Scope/mod bazlı robustness metrikleri |
| `name_ablation_analysis.json` | Eşdeğer ve hard-negative rank özetleri |
| `static_feature_manifest.jsonl` | 120 fonksiyonun statik özellikleri |
| `candidate_recall.csv` | Top-5/10/20/50 retrieval recall |
| `dev_weight_selection.json` | Dört weighted yöntemin dev trial ve seçilen ağırlıkları |
| `hybrid_rankings.jsonl` | 11 yöntemin full sıralamaları |
| `hybrid_metrics.csv` | All/train/dev/test × general/strict metrikleri |
| `hybrid_error_analysis.json` | Hard-negative ve per-query iyileşme/gerileme |
| `bootstrap_confidence_intervals.json` | Deterministik query-bootstrap sonuçları |
| `experiment_results.json` | Bütün deney manifesti ve ayrıntılı sonuçlar |
| `pipeline_run.json` | Uçtan uca durum, süre ve artifact yolları |

Belgeler: bu rapor, `docs/PROGRESS.md`, `docs/PROJECT_BACKLOG.md` ve `docs/EXPERIMENT_PLAN.md` güncellendi.

## 14. Tespit edilen problemler ve sınırlamalar

1. Identifier bağımlılığı yüksektir; function+parameter normalizasyonunda strict P@1 yarıdan fazla düştü.
2. Statik set/Jaccard sinyalleri yönlü semantiği modellemez: `==`/`!=`, operand sırası ve right-wins/left-wins etkisi zayıftır.
3. I/O sinyali birçok fonksiyon için bilinmeyendir; 2.856 pair'de 2.536 unknown component oluştu.
4. RRF, zayıf kanallara weighted yöntemden fazla sıra etkisi verdi ve ciddi gerileme yarattı.
5. Dev yalnız 6 sorgudur; bütün weighted grid'lerin 0.90 seçmesi kararlı optimum kanıtı değildir.
6. Test yalnız 6 sorgudur ve bootstrap aralıkları geniştir.
7. Dataset sentetiktir. Lisans/provenance ve bağımsız insan annotation'ı doğrulanmış gerçek-world holdout bulunmadığından oluşturulmadı; hiçbir holdout metriği uydurulmadı.
8. Comment/docstring robustness koşulu veri içinde bu öğeler bulunmadığı için bilgilendirici değildir.
9. Runtime ölçümleri 120 fonksiyonluk in-memory corpus içindir; IDE ölçeği, ANN ve çoklu süreç davranışını temsil etmez.

## 15. CodeMatch'e katkısı

Bu çalışma CodeMatch içinde, sohbetten bağımsız çalışan şu uçtan uca hattı sağlar:

```text
Frozen Dataset + Model
        ↓
Tree-sitter Robustness Transform
        ↓
CodeT5+ Embedding Retrieval (Top-K)
        ↓
Static Functional Evidence
        ↓
Weighted veya RRF Reranking
        ↓
General/Strict Evaluation + Bootstrap + JSON/CSV
```

Modüller CLI'dan çağrılabilir; VS Code eklentisi gelecekte aynı retrieval/reranking fonksiyonlarını yerel servis üzerinden kullanabilir. Candidate recall ile reranking metriklerinin ayrılması, ileride ANN indeks hatası ile ranker hatasını ayırmaya yardımcı olur. `unknown` kanıt politikası, eksik statik bilginin yanlış eşdeğerlik garantisine dönüşmesini engeller.

## 16. Sonraki adımlar

Öncelik sırası:

1. **Gerçek holdout:** lisans/provenance doğrulanmış, bağımsız insan annotation'lı ve leakage-denetimli gerçek repository fonksiyonları eklemek.
2. **Yönlü semantik özellikler:** operand sırası, comparison polarity, return provenance, mutation target ve exception-path özelliklerini ayrı kanallar olarak tasarlamak.
3. **Daha büyük dev/test:** 6 sorguluk split yerine family-grouped daha geniş benchmark ile ağırlık kararlılığını ölçmek.
4. **Paired istatistik:** bootstrap delta CI ve permutation/randomization testi eklemek; yalnız ayrı ayrı CI vermekle yetinmemek.
5. **İkinci embedding baseline:** UniXcoder'ı aynı frozen protokolde, test tuning olmadan çalıştırmak.
6. **Aday-K ablation:** Top-10/20/50 reranking kalite/gecikme dengesi; ağırlıklar yine yalnız dev'de seçilmelidir.
7. **Açıklanabilirlik:** her öneride embedding, AST, operator/API, I/O ve unknown coverage bileşenlerini göstermek.
8. **Ölçek:** exact oracle'a karşı ANN recall/latency ve warm/cold cache benchmark'ı.

## 17. Genel sonuç

Experiment 04 teknik olarak tamamlandı: frozen artifact koruması, gerçek CodeT5+ robustness koşuları, statik kanıt çıkarımı, retrieval/reranking ayrımı, dev-only weighted seçim, RRF, ayrıntılı ranking dosyaları, bootstrap CI ve otomatik testler CodeMatch'in kendi Python modülleri içinde çalışmaktadır.

Bilimsel sonuç pozitifi zorlamamaktadır: mevcut embedding-only baseline bu benchmark'ta bütün hibritlerden daha iyidir. Ayrıca isim ablasyonu modelin fonksiyon ve parametre adlarına ciddi bağımlılığını ortaya koymuştur. Dolayısıyla mevcut sistem “işlevsel eşdeğerliği güvenilir biçimde kanıtlayan motor” değildir. En doğru mevcut tanım, sentetik benchmark'ta güçlü general retrieval üreten fakat strict hard-negative ve identifier robustness sorunları bulunan, araştırma amaçlı bir aday sıralama motorudur.
