# CodeMatch — Experiment 03: İlk Gerçek Embedding Tabanlı Semantik Retrieval Final Raporu

**Tarih:** 1 Kasım 2026  
**Model:** `Salesforce/codet5p-110m-embedding`  
**Sabit revision:** `d9f3a534af4252f04b10cd9f78e05037542d10f6`  
**Dataset:** `codematch_experiment_02_expanded_v1`  
**Çalışma biçimi:** Yerel CPU, float32, exact cosine full-corpus ranking  
**Sonuç:** Gerçek model başarıyla çalıştırıldı; fake adapter deney sonucunda kullanılmadı.

## 1. Gerçekten uygulanan geliştirmeler

Experiment 03 yalnız adapter tasarımıyla bırakılmamış, gerçek CodeT5+ modeli indirilip yerel CPU üzerinde çalıştırılmıştır. CodeMatch artık aşağıdaki akışı sohbetten bağımsız olarak kendi Python modülleriyle çalıştırır:

```text
Frozen expanded-v1 dataset
  -> pinned model/artifact verification
  -> real CPU smoke test
  -> 120 real embeddings
  -> hash-bound vector cache
  -> exact cosine against 119 candidates/query
  -> deterministic ranking
  -> general + strict evaluation
  -> Raw AST / Normalized AST / Embedding comparison
  -> JSONL / JSON / CSV artifacts
```

Tamamlanan işler:

1. Modelden bağımsız `EmbeddingAdapter` sözleşmesi geliştirildi.
2. Batch ve tek kod encode, boyut/finite/norm kontrolleri ve açık hata modeli eklendi.
3. Dataset hash'i, function ID sırası ve adapter fingerprint'ine bağlı cache geliştirildi.
4. Fake adapter yalnız yazılım testlerinde kullanıldı.
5. CodeT5+ 110M sabit commit ile indirildi ve artifact'leri SHA-256 ile kaydedildi.
6. `HF_HOME` ve `HF_MODULES_CACHE`, ilgili kütüphaneler import edilmeden önce proje içindeki yazılabilir dizine yönlendirildi.
7. İki custom-code dosyası statik ve insan incelemesinden geçirildi.
8. Gerçek CPU smoke testi boyut, norm, finite ve batch/single tutarlılığını doğruladı.
9. Smoke testi geçmeden full-corpus deney başlatılmadı.
10. 120 fonksiyon için gerçek 256 boyutlu vektörler üretildi ve cache'lendi.
11. 24 sorgu × 119 aday = 2.856 exact cosine skoru hesaplandı.
12. General relevance ve strict equivalence değerlendirmeleri all/train/dev/test için ayrı hesaplandı.
13. Raw AST, Normalized AST ve CodeT5+ aynı corpus/qrel üzerinde karşılaştırıldı.
14. Özel operatör, boundary, exception, yan etki ve yanıltıcı isim örnekleri ayrıca ölçüldü.
15. Eski Experiment 01 ve Experiment 02 artifact'leri korunarak bütün testler çalıştırıldı.

## 2. Oluşturulan ve değiştirilen dosyalar

### Kaynak kod

| Dosya | İşlev |
|---|---|
| `src/codematch/embedding.py` | Adapter arayüzü, model metadata, L2 doğrulama, exact cosine ve test-only fake adapter. |
| `src/codematch/embedding_cache.py` | Dataset/model fingerprint'li NPZ cache, manifest ve hash doğrulaması. |
| `src/codematch/model_assets.py` | Sabit model snapshot'ı, artifact SHA-256 ve custom-code güvenlik incelemesi. |
| `src/codematch/codet5p_adapter.py` | Gerçek CodeT5+ 110M CPU adapter'ı ve zorunlu smoke testi. |
| `src/codematch/embedding_experiment.py` | Full-corpus cosine ranking, split evaluation, AST kıyası ve hata analizi. |
| `src/codematch/experiment03_embedding_pipeline.py` | Tek komutlu gerçek model pipeline'ı; cache ortamını import öncesi ayarlar. |
| `requirements-embedding.txt` | Gerçek deneyde kullanılan sabit Python paket sürümleri. |

### Testler

| Dosya | Kapsam |
|---|---|
| `tests/test_embedding.py` | Fake adapter ile boyut, finite, norm, batch, cosine ve cache invalidation testleri. |
| `tests/test_codet5p_real.py` | Gerçek model smoke, revision/hash/güvenlik, frozen dataset, cache/ranking ve self-exclusion. |
| `pytest.ini` | Gerçek model gerektiren test marker kaydı. |

### Sonuç dosyaları

`results/experiment_03_embedding_v1/` altında:

| Dosya | İçerik |
|---|---|
| `embedding_rankings.jsonl` | 24 sorgunun 119 adaylık gerçek cosine sıralaması. |
| `embedding_metrics.csv` | Embedding all/train/dev/test general ve strict metrikleri. |
| `embedding_experiment_results.json` | Tüm ölçümler, query-level metrikler, FP/FN ve süreler. |
| `model_manifest.json` | Model commit'i, artifact hash'leri, ayarlar, environment ve güvenlik kararı. |
| `embedding_pipeline_run.json` | Uçtan uca pipeline aşamaları ve gerçek süreler. |
| `ast_vs_embedding_comparison.csv` | Üç yöntemin aynı protokolde all/train/dev/test sonuçları. |
| `real_model_smoke_test.json` | Gerçek model boyut/norm/batch-single kanıtı. |
| `special_pair_analysis.json` | On iki özel çiftin AST ve embedding skorları. |
| `cache/embeddings.npz` | 120 gerçek float32 embedding vektörü. |
| `cache/embedding_cache_manifest.json` | Cache key, model bilgisi, vector hash ve ilk encode ölçümü. |

## 3. Kullanılan embedding modeli ve ayarları

| Ayar | Gerçek değer |
|---|---|
| Model ID | `Salesforce/codet5p-110m-embedding` |
| Revision | `d9f3a534af4252f04b10cd9f78e05037542d10f6` |
| Lisans | BSD-3-Clause |
| Encoder | 12 katman, `d_model=768`, 12 attention head |
| Embedding boyutu | 256 |
| Pooling | İlk/CLS token hidden state → öğrenilmiş linear projection |
| Model normalization | `torch.nn.functional.normalize(..., dim=-1)` |
| CodeMatch normalization | L2 norm doğrulaması ve yeniden normalizasyon |
| Tokenizer | Snapshot içindeki CodeT5/Roberta tokenizer artifact'leri |
| Input | Değiştirilmemiş `FunctionRecord.source_code` |
| Maksimum uzunluk | 360 token |
| Padding | Batch içi dinamik padding |
| Truncation | Açık `truncation=True`; gerçekleşen 0/120 |
| Batch size | 8 |
| Dtype | float32 |
| Device | CPU |
| Similarity | L2-normalize vektörlerde exact dot product = cosine |
| Threshold | Kullanılmadı |
| Test tuning | Yapılmadı |

Paket sürümleri:

- Python 3.11.9
- NumPy 2.4.6
- PyTorch 2.15.0+cpu
- Transformers 4.57.6
- Hugging Face Hub 0.36.2

Resmî model kartı ve CodeT5+ repository'si 256 boyutlu normalize embedding kullanımını göstermektedir. Deneyde modelin kendi `forward` çıktısı kullanılmış; ayrıca elle mean pooling veya farklı bir katman seçilmemiştir.

## 4. Modelin çalıştırılması, cache ve güvenlik kararı

### Cache ortamı

Kullanıcı profilindeki izin verilmeyen cache tekrar kullanılmamıştır:

```text
HF_HOME=<project>/.runtime_cache/huggingface
HF_MODULES_CACHE=<project>/.runtime_cache/huggingface/modules
```

Bu değişkenler `transformers` ve `huggingface_hub` import edilmeden önce ayarlanır. İlk denemede görülen `C:\Users\lenovo\.cache\huggingface` izin hatası bu düzenlemeyle giderilmiştir.

### Sabit model artifact'leri

- Toplam model snapshot boyutu: 441.447.711 bayt
- `pytorch_model.bin`: 439.257.889 bayt
- Ağırlık SHA-256: `097d1bd8c5df11eb82aa5b750d208eee17d570babf94c77158279dc992c6829b`
- `modeling_codet5p_embedding.py`: `6a1995630dd52775e1eebd40e4e36e39e4b2d445ea24852f41e1aea0cb52754e`
- `configuration_codet5p_embedding.py`: `8ab6299d4890dfc1ed2ef21f55e01387713d97b0b320f502785e36b2e32c15ef`

### `trust_remote_code=True` kararı

Model config'i `AutoConfig` ve `AutoModel` için özel Python dosyaları tanımladığı için resmî yükleme yolu `trust_remote_code=True` gerektirir. Risk şu sınırlarla kabul edilmiştir:

1. `main` kullanılmamış, tam commit SHA sabitlenmiştir.
2. Kod ağdan çalışma zamanında değil, doğrulanmış yerel snapshot'tan yüklenmiştir.
3. İki özel kod dosyasının hash'i manifestte kayıtlıdır.
4. AST tabanlı statik inceleme ve insan incelemesinde filesystem, network, subprocess, `eval`, `exec` veya dinamik çağrı bulunmamıştır.
5. İncelenen modeling kodu T5 encoder, linear projection ve `F.normalize` uygular.
6. Güvenlik onayı yalnız bu revision içindir; başka commit'e otomatik taşınmaz.

### Embedding cache

Cache anahtarı şu bileşenleri içerir:

- Dataset ID
- `corpus.jsonl` SHA-256
- Sıralı function ID listesi SHA-256
- Model/adapter fingerprint'i
- Revision, dimension, dtype, pooling, preprocessing ve normalization metadata'sı

Gerçek vektör dosyası SHA-256:

```text
abdecca8632288c06f42359ab50aef2bddd4cc5e53e5fb264c370a9742f85789
```

İlk deney `cache_hit=false` ile 120 vektörü gerçekten üretmiştir. Cache round-trip ve değiştirilmiş dataset/model revision invalidation testleri geçmiştir.

## 5. Gerçek CPU smoke testi ve embedding örnekleri

Full-corpus deneyinden önce smoke testi zorunlu kapı olarak çalıştırılmıştır.

| Kontrol | Sonuç |
|---|---|
| Gerçek model | Evet |
| Fake adapter | Hayır |
| Batch shape | `(2, 256)` |
| Single shape | `(2, 256)` |
| Batch normları | `[1.0, 1.0]` |
| Single normları | `[1.0, 1.0]` |
| Finite | Evet |
| Batch/single maksimum mutlak fark | `6,7055e-08` |
| Kabul eşiği | `1e-05` |
| Smoke add/subtract cosine | `0,79218769` |
| Sonuç | Passed |

Gerçek cache'den iki vektörün ilk sekiz bileşeni:

```text
sum_values_builtin norm=1.0
[-0.08141001, 0.05895242, -0.03450183, 0.03980503,
 -0.01022092, 0.06721926, -0.07702053, -0.00372022]

sum_values_for norm=1.0
[-0.07561817, 0.03765196, -0.01209401, 0.03548774,
 -0.02352555, 0.03204311, -0.06461452, -0.01182281]
```

Bu bileşenler insan tarafından yazılmış skorlar değildir; `embeddings.npz` içindeki gerçek float32 model çıktılarıdır.

## 6. AST ile embedding karşılaştırması

### Tüm 24 sorgu — General relevance

| Yöntem | P@1 | P@3 | P@5 | R@1 | R@3 | R@5 | MRR | NDCG@3 | NDCG@5 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Raw AST | 0,5833 | 0,5278 | 0,4000 | 0,0648 | 0,1759 | 0,2222 | 0,6599 | 0,2644 | 0,2680 |
| Normalized AST | 0,5417 | 0,4306 | 0,3500 | 0,0602 | 0,1435 | 0,1944 | 0,6354 | 0,1858 | 0,2032 |
| CodeT5+ Embedding | **1,0000** | **0,9722** | **0,8750** | **0,1111** | **0,3241** | **0,4861** | **1,0000** | **0,8622** | **0,8847** |

### Tüm 24 sorgu — Strict equivalence

| Yöntem | P@1 | P@3 | P@5 | R@1 | R@3 | R@5 | MRR | NDCG@3 | NDCG@5 | Top-1 başarı |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Raw AST | 0,0417 | 0,0694 | 0,0583 | 0,0208 | 0,1042 | 0,1458 | 0,1693 | 0,0867 | 0,1076 | 1/24 |
| Normalized AST | 0,0000 | 0,0139 | 0,0250 | 0,0000 | 0,0208 | 0,0625 | 0,0801 | 0,0128 | 0,0337 | 0/24 |
| CodeT5+ Embedding | **0,7083** | **0,5556** | **0,3917** | **0,3542** | **0,8333** | **0,9792** | **0,8368** | **0,7850** | **0,8598** | **17/24** |

Embedding bu kontrollü benchmark'ta her temel retrieval metriğinde iki AST baseline'ı geçmiştir. Bu sonuç yalnız expanded-v1 için geçerlidir; modelin genel amaçlı semantik eşdeğerlik çözdüğünü kanıtlamaz.

## 7. General relevance ve strict equivalence — dev/test sonuçları

### Dev split — 6 sorgu

| Mod | P@1 | P@3 | P@5 | R@5 | MRR | NDCG@5 | Strict top-1 |
|---|---:|---:|---:|---:|---:|---:|---:|
| General | 1,0000 | 0,9444 | 0,8000 | 0,4444 | 1,0000 | 0,8924 | — |
| Strict | 0,8333 | 0,6111 | 0,4000 | 1,0000 | 0,9167 | 0,9240 | 5/6 |

### Test split — 6 sorgu

| Mod | P@1 | P@3 | P@5 | R@5 | MRR | NDCG@5 | Strict top-1 |
|---|---:|---:|---:|---:|---:|---:|---:|
| General | 1,0000 | 1,0000 | 0,9667 | 0,5370 | 1,0000 | 0,8876 | — |
| Strict | 0,5000 | 0,5556 | 0,4000 | 1,0000 | 0,7222 | 0,8058 | 3/6 |

Test split'i model, max length, threshold, ağırlık veya başka bir ayar seçmek için kullanılmamıştır. Model ve preprocessing önceden sabitlenmiş, ranking threshold olmadan yapılmıştır. Dev/test örnek sayısı yalnız altı olduğu için farklar geniş belirsizlik taşır.

## 8. Başarılı ve başarısız fonksiyon eşleşmeleri

### Başarılı örnekler

- `find_first_index_for` → `find_first_index_while`: top-1 equivalent, cosine `0,94762409`.
- `ascending_copy_sorted` → `ascending_copy_sort`: top-1 equivalent, cosine `0,95044029`.
- `character_counts_get` → `character_counts_keys`: top-1 equivalent, cosine `0,93545800`.
- `factorial_for` → `factorial_while`: top-1 equivalent, cosine `0,92945778`.
- `fibonacci_for` → `fibonacci_while`: top-1 equivalent, cosine `0,92832863`.
- `balanced_parentheses_stack` → `balanced_parentheses_counter`: top-1 equivalent, cosine `0,88971889`.

AST'nin düşük verdiği farklı algoritma örneklerinde embedding daha kullanışlı bir sinyal üretmiştir:

| Çift | Embedding | Raw AST | Normalized AST |
|---|---:|---:|---:|
| `sum_builtin` / `sum_loop` | 0,6879 | 0,5217 | 0,4783 |
| `max_builtin` / `max_loop` | 0,6524 | 0,3750 | 0,3438 |

### Başarısız strict top-1 örnekleri

Yedi sorguda top-1 equivalent değildir:

- `sum_values_builtin` → `average_values_builtin`, cosine `0,84264624`.
- `average_values_builtin` → `sum_values_builtin`, cosine `0,84264624`.
- `max_values_builtin` → `min_values_builtin`, cosine `0,89824188`.
- `min_values_builtin` → `max_values_builtin`, cosine `0,89824188`.
- `palindrome_reverse` → `palindrome_casefold`, cosine `0,80805445`.
- `union_order_dict` → `intersection_order`, cosine `0,79623747`.
- `merge_dict_unpack` → `merge_dict_left_wins`, cosine `0,81326210`.

İlk dört hata aynı kategorideki zıt veya yakın işlemlerdir. Son üç hata case sensitivity, set operation ve conflict precedence gibi ince sözleşme farklarıdır.

## 9. False-positive, false-negative ve özel hata analizi

### Genel sayılar

| Ölçüm | CodeT5+ |
|---|---:|
| Strict top-1 başarı | 17/24 |
| Strict top-1 false positive | 7/24 |
| Top-5 dışında kalan equivalent | 1/48 |

Tek top-5 false negative:

- `sum_values_while`, `sum_values_builtin` sorgusunda rank 6, cosine `0,73161638`.

### Özel çiftler

| Vaka | Çift | Embedding | Raw AST | Normalized AST | Embedding rank |
|---|---|---:|---:|---:|---:|
| Toplama/çıkarma | `add` / `subtract` | 0,8002 | 0,9412 | 0,9412 | probe |
| Sum builtin/loop | `sum_builtin` / `sum_loop` | 0,6879 | 0,5217 | 0,4783 | probe |
| Max builtin/loop | `max_builtin` / `max_loop` | 0,6524 | 0,3750 | 0,3438 | probe |
| Even/odd filter | `filter_even_comprehension` / `filter_odd_values` | 0,8289 | 0,9655 | 0,9655 | 2 |
| Copy/in-place sort | `ascending_copy_sorted` / `ascending_in_place` | 0,8114 | 0,7368 | 0,5789 | 4 |
| First/last index | `find_first_index_for` / `find_last_index` | 0,8915 | 0,7723 | 0,6931 | 3 |
| Aynı davranış/farklı isim | `add` / `add_renamed` | 0,6437 | 1,0000 | 1,0000 | probe |
| Yanıltıcı isim | `sum_values_builtin` / `sum_values_fast` | 0,7455 | 0,5217 | 0,4783 | 5 |
| Aynı AST/farklı çağrı | `sum_values_builtin` / `any_truthy` | 0,4629 | 1,0000 | 0,9412 | 44 |
| Exception farkı | `average_values_builtin` / `average_values_or_zero` | 0,8033 | 0,8205 | 0,8205 | 3 |
| Boundary farkı | `factorial_for` / `factorial_positive_only` | 0,8518 | 0,9828 | 0,8966 | 3 |

Embedding'in daha iyi olduğu durumlar:

- Aynı basit AST fakat farklı çağrı adında `sum`/`any` çiftini belirgin ayırmıştır (`0,4629` vs raw `1,0`).
- Builtin/loop eşdeğerlerinde AST'den daha yüksek semantik yakınlık üretmiştir.
- Genel ve strict full-ranking metrikleri AST'den çok daha yüksektir.

Embedding'in kötü veya riskli olduğu durumlar:

- First/last index, even/odd, in-place/copy, exception ve boundary farkları hâlâ yüksek cosine alır.
- Yanıltıcı `sum_values_fast` ismi, çarpım gövdesine rağmen cosine değerini yüksek tutabilir.
- Aynı davranış/farklı isim örneğinde AST tam yapısal eşleşme verirken embedding `0,6437` üretmiştir.
- `max` ve `min` karşıt işlemlerinin top-1 birbirini getirmesi operatör/niyet ayrımının çözülmediğini gösterir.

Cosine skoru işlevsel eşdeğerlik olasılığı değildir ve yüzde güven olarak sunulmamalıdır.

## 10. Çalıştırma süreleri ve donanım

### Ortam

| Özellik | Değer |
|---|---|
| İşletim sistemi | Windows 10 build 26300, 64-bit |
| CPU tanımı | Intel64 Family 6 Model 154 Stepping 4 |
| Fiziksel / mantıksal CPU | 10 / 12 |
| Fiziksel bellek | 8.301.043.712 bayt (~7,73 GiB) |
| CUDA | Kullanılamıyor |
| Kullanılan cihaz | CPU |
| Manifest anındaki process RSS | 679.378.944 bayt (~647,9 MiB) |

### Ölçülen süreler

| İşlem | Süre |
|---|---:|
| 11 model artifact hash doğrulaması | 1,4267 s |
| Model-load pipeline aşaması | 17,6233 s |
| Adapter'ın ölçtüğü model load | 1,0202 s |
| Gerçek smoke aşaması | 0,5341 s |
| 120 embedding encode | 18,5371 s |
| 15 batch model inference | 18,5356 s |
| 20 Experiment 01 probe encode | 2,7439 s |
| Full embedding/ranking/evaluation aşaması | 22,0251 s |
| İlk cache-miss pipeline toplam | 41,8007 s |

Model-load pipeline aşaması Python/Torch/Transformers import maliyetini de içerdiği için adapter'ın yalnız `from_pretrained` ölçümünden büyüktür.

### Search latency

Embedding önceden cache'deyken exact cosine + deterministic sort:

| Ölçüm | Saniye |
|---|---:|
| Ortalama | 0,0012673 |
| Medyan | 0,0011908 |
| p95 | 0,0015379 |
| Minimum | 0,0011202 |
| Maksimum | 0,0024502 |

Bu latency 119 adaylı küçük exact pool içindir; 10K/100K ölçek için ANN/index benchmark gerekir.

## 11. Test sonuçları ve yeniden üretim

Final test sonucu:

```text
...................................................                      [100%]
51 passed in 23.94s
```

Test edilen başlıca noktalar:

- Embedding boyutu, dtype, finite değer ve L2 norm
- Single/batch tutarlılığı
- Zero vector, NaN ve yanlış shape reddi
- Exact cosine ve deterministic ranking
- Cache round-trip, vector SHA-256 ve invalidation
- Model revision ve artifact takibi
- Custom-code güvenlik incelemesi
- Gerçek CPU smoke testi
- Dataset artifact hash kontrolü
- Full ranking'de 119 aday ve self-match exclusion
- Cached vektörden ranking'in bire bir yeniden üretimi
- Önceki Experiment 01 artifact hash'leri
- Experiment 02 dataset, split ve değerlendirme testleri

Kurulum ve yeniden çalıştırma:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-embedding.txt
$env:PYTHONPATH='src'
.\.venv\Scripts\python.exe -m codematch.experiment03_embedding_pipeline
.\.venv\Scripts\python.exe -m pytest -q
```

Snapshot ilk kez yoksa kontrollü indirme:

```powershell
.\.venv\Scripts\python.exe -m codematch.experiment03_embedding_pipeline --allow-download
```

İndirme her durumda sabit revision ile yapılır. Snapshot varken pipeline local-only model yükler.

## 12. Sınırlamalar ve dataset bias

1. Dataset yalnız 120 kontrollü, kısa Python fonksiyonundan oluşur.
2. Fonksiyonlar 24 şablonlanmış aile içinde el ile tasarlanmıştır; gerçek repository dağılımını temsil etmez.
3. Aynı ailedeki fonksiyonlar benzer adlandırma ve token kalıpları taşır; embedding başarısını artırabilir.
4. General relevance aynı kategoriye ait farklı kontratları pozitif sayar; bu tanım ürün kullanımına göre değişebilir.
5. Dev ve test yalnız altışar sorgudur; confidence interval olmadan küçük farklar genellenemez.
6. Model CodeT5+ retrieval eğitimi almıştır, fakat code-to-code strict equivalence ispatı için eğitilmemiştir.
7. Exception, mutation, duplicate, ordering ve boundary davranışları statik embedding'de açık yürütme kanıtı değildir.
8. Vektörler function body yanında fonksiyon adını da içerir; yanıltıcı adlar bias oluşturabilir.
9. Maksimum 360 token bu dataset'te truncation üretmemiştir; uzun gerçek fonksiyonlarda sonuç farklı olabilir.
10. Yalnız CPU/float32 koşusu yapılmıştır; başka dtype/device için determinism ve performans ayrıca ölçülmelidir.
11. Bu deney zero-shot'tır; fine-tuning yapılmamıştır.
12. Tek model denenmiştir; UniXcoder veya başka bağımsız model karşılaştırması yoktur.
13. Gerçek model custom code gerektirir; revision değişikliği yeni güvenlik incelemesi gerektirir.
14. Testlerin geçmesi gerçek dünyada %70 strict doğruluk garantisi değildir.

## 13. Bir sonraki geliştirme için öneriler

Öncelik sırası:

1. Expanded dataset'i dış kaynaklı, lisanslı ve bağımsız çift annotator'lü gerçek kodla büyüt.
2. Aynı isimlerin etkisini ölçmek için name-normalized embedding ablation'ı ekle; mevcut orijinal-input sonucu değiştirme.
3. Operator, return type, exception ve side-effect özelliklerini ayrı statik kanallar olarak çıkar.
4. Embedding-only baseline'ı dondur; AST/operator/I-O reranking ağırlıklarını yalnız dev split'te seç.
5. Weighted score ve RRF'yi ayrı koşullar olarak karşılaştır; testte ağırlık ayarlama.
6. UniXcoder gibi ikinci modeli aynı frozen dataset/protokolde çalıştır.
7. Query-level bootstrap confidence interval ekle.
8. 1K/10K/100K corpus'ta exact oracle ile FAISS/HNSW ANN Recall@K ve latency benchmark yap.
9. Uzun fonksiyonlar için truncation ve chunking ablation'ı yap.
10. Güvenilmeyen kod için davranış testi planlanacaksa önce process/network/resource sandbox geliştir.

Fine-tuning için henüz yeterli veri yoktur. Mevcut 12 train sorgusuyla fine-tuning yüksek leakage/overfit riski taşır; bu aşamada önerilmez.

## 14. Sistemin gerçekten ne kadar ilerlediği

Experiment 03 sonunda CodeMatch ilk kez gerçek, yerel ve cache'li bir neural code embedding motoruna sahiptir. Sistem, Codex veya başka bir sohbet modeli olmadan terminalden:

- sabit modeli doğrular,
- Python fonksiyonlarını gerçek vektörlere dönüştürür,
- cosine similarity hesaplar,
- tüm adayları deterministik sıralar,
- general ve strict metrikleri üretir,
- AST baseline'larla aynı deney protokolünde karşılaştırır,
- sonuçları tekrarlanabilir artifact'lere kaydeder.

Kontrollü benchmark'ta CodeT5+ AST baseline'lardan belirgin biçimde daha başarılıdır: strict top-1 başarı 1/24 raw AST ve 0/24 normalized AST'den 17/24'e çıkmıştır. Buna rağmen 7 strict top-1 hata, karşıt `max/min` işlemleri, side effect, boundary ve exception çiftlerindeki yüksek cosine değerleri sistemin henüz güvenilir işlevsel eşdeğerlik karar vericisi olmadığını gösterir.

Mevcut gerçek durum şudur:

- **Başarıldı:** gerçek semantik retrieval baseline, full ranking, cache, split evaluation ve AST karşılaştırması.
- **Başarılmadı:** davranışsal eşdeğerlik ispatı, gerçek dünya genellemesi, hibrit reranking ve ölçekli indeks.
- **Doğru ürün dili:** “semantik olarak yakın aday” sunulabilir; “işlevsel olarak kesin eşdeğer” garantisi verilemez.

## Resmî teknik kaynaklar

- [Salesforce CodeT5+ 110M embedding model kartı](https://huggingface.co/Salesforce/codet5p-110m-embedding)
- [Sabit revision modeling kodu](https://huggingface.co/Salesforce/codet5p-110m-embedding/blob/d9f3a534af4252f04b10cd9f78e05037542d10f6/modeling_codet5p_embedding.py)
- [Salesforce CodeT5+ resmî repository ve retrieval talimatı](https://github.com/salesforce/CodeT5/tree/main/CodeT5%2B)
