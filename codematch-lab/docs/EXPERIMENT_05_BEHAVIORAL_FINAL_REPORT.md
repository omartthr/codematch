# CodeMatch Experiment 05 / Phase 1
## Behavioral Compatibility Engine v1 — Ayrıntılı Teknik Rapor

**Tarih:** 2026-11-02  
**Deney kimliği:** `experiment_05_behavioral_v1`  
**Sonuç dizini:** `results/experiment_05_behavioral_v1/`  
**Durum:** Pipeline başarılı; modelden bağımsız test paketi başarılı; tam test paketindeki bir canlı model testi Windows Application Control tarafından engellendi.

## 1. Yönetici özeti

Bu çalışmada CodeMatch'in embedding ile bulduğu adayların gerçekten aynı davranışı gösterip göstermediğini, sınırlı ve açıkça tanımlanmış girdiler üzerinde çalışan bir **davranışsal uyumluluk motoru** geliştirildi. Kararlar Codex tarafından elle verilmedi. Vaka üretimi, fixture yükleme, iki fonksiyonun ayrı girdilerle çalıştırılması, sonuçların karşılaştırılması, sınıflandırma ve metrik üretimi CodeMatch'in kendi Python modülleri tarafından yapıldı.

Uçtan uca akış şöyledir:

```text
Frozen expanded-v1 dataset
  → Frozen CodeT5+ Top-10 adayları
  → trust/domain/arity uygunluk kapısı
  → kısa ömürlü JSON worker process
  → return/type/exception/mutation karşılaştırması
  → behavioral sınıflandırma
  → JSONL counterexample ve metrik dosyaları
```

24 sorgu için frozen embedding Top-10'daki 240 aday incelendi. Bunların 166'sı tanımlı v1 input domain'i, arity ve trust koşullarını sağladığı için çalıştırıldı; 74 aday `insufficient_evidence` olarak kaldı. 166 güvenilir sınıflandırmadan 51'i `compatible_on_tested_inputs`, 115'i `incompatible` oldu. 762 vaka karşılaştırmasında 396 karşı örnek gözlendi. Etiketlere göre güvenilir non-equivalent adayların 115/118'i yakalandı (%97,46); 47/47 hard-negative yakalandı. Etiketlere göre üç false acceptance, sıfır false rejection oluştu. Ölçülen behavioral precision %94,12'dir.

Bu sonuçlar evrensel fonksiyon eşdeğerliği kanıtı değildir. `compatible_on_tested_inputs`, yalnızca raporlanan input domain'i ve çalıştırılan sonlu vakalar için uyumluluk anlamına gelir.

## 2. Amaç, kapsam ve kapsam dışı işler

### Tamamlanan amaçlar

- Sürümlü behavioral case, execution result, comparison ve pair result sözleşmeleri oluşturuldu.
- Frozen expanded-v1 fixture'ları default-deny registry ile kimlik, provenance ve SHA-256 üzerinden sınırlandı.
- Query ve candidate aynı worker isteğinde fakat birbirinden bağımsız decode edilmiş girdi kopyalarıyla çalıştırıldı.
- Return value, tam Python tipi, exception tipi, isteğe bağlı exception message şartı, input mutation ve son observable input state karşılaştırıldı.
- Timeout ve process crash ana süreçten izole edildi.
- Frozen Experiment 03 CodeT5+ Top-10 sıralaması davranışsal kapıya bağlandı; embedding score ile behavioral status ayrı alanlarda tutuldu.
- Tüm gerçek sonuçlar CodeMatch tarafından JSON/JSONL dosyalarına yazıldı.
- Experiments 01–04 dataset ve sonuç artifact'lerinin 59 dosyalık SHA-256 snapshot'ı koşu öncesi ve sonrası karşılaştırıldı; değişiklik saptanmadı.

### Bilinçli olarak yapılmayan işler

- Yeni embedding inference çalıştırılmadı. Experiment 03'ün dondurulmuş gerçek CodeT5+ sıralaması kullanıldı.
- Performance benchmark motoru geliştirilmedi; latency/throughput iddiası üretilmedi.
- Güvenilmeyen personal/adaptive/external repository kodu çalıştırılmadı.
- Worker bir OS/container sandbox olarak sunulmadı. Network, filesystem, child-process ve CPU/RAM izolasyonu henüz yoktur.
- Sonlu vakalardan evrensel eşdeğerlik sonucu çıkarılmadı.

## 3. Oluşturulan ve değiştirilen dosyalar

### Kaynak kod

| Dosya | Görev |
|---|---|
| `src/codematch/behavioral_contracts.py` | Vaka, provenance, beklenen çıktı, execution result, comparison ve pair-result dataclass'ları; güvenli tagged-JSON value codec'i |
| `src/codematch/behavioral_registry.py` | Default-deny fixture registry; frozen artifact kimlik/hash/provenance kontrolü; kod-tanımlı test fixture'ları |
| `src/codematch/behavioral_worker.py` | Registry ID kabul eden, JSON stdin/stdout kullanan kısa ömürlü worker |
| `src/codematch/behavioral_runner.py` | Worker process supervisor; timeout, crash, bozuk yanıt ve policy kontrolü |
| `src/codematch/behavioral_comparison.py` | Return/type/exception/mutation karşılaştırması ve beş durumlu sınıflandırma |
| `src/codematch/behavioral_cases.py` | Frozen contract case'lerden deterministik, domain-aware behavioral vaka üretimi |
| `src/codematch/behavioral_pipeline.py` | Frozen Top-10 → eligibility → execution → evaluation → artifact üretimi |
| `tests/test_behavioral_engine.py` | Behavioral contract, güvenlik, timeout, crash, mutation, sayı politikası ve gerçek fixture regresyon testleri |

### Sonuç artifact'leri

| Dosya | İçerik |
|---|---|
| `results/experiment_05_behavioral_v1/baseline_freeze_manifest.json` | Dataset, Experiment 02/03 ve önceki 59 artifact'in hash snapshot'ı |
| `behavioral_cases.jsonl` | Çalıştırılabilir çiftlere bağlanan vaka kayıtları, domain/category/provenance |
| `execution_results.jsonl` | Query ve candidate çalışma gözlemleri |
| `behavioral_results.jsonl` | Her Top-10 adayının retrieval ve behavioral sonucu |
| `counterexamples.jsonl` | Tekrar üretilebilir girdi, iki gözlem ve fark nedenleri |
| `metrics.json` | Aggregate metrikler ve payda tanımları |
| `security_policy.json` | Çalıştırma ve karşılaştırma politikası, güvenlik sınırları |
| `experiment_results.json` | Deney manifesti, vaka dağılımı, metrik ve sınırlamalar |
| `pipeline_run.json` | Uçtan uca durum, çıktı yolları ve performans ölçümünün bilinçli olarak yapılmadığı bilgisi |

### Dokümantasyon

- `docs/EXPERIMENT_05_BEHAVIORAL_FINAL_REPORT.md`
- `docs/PROGRESS.md`
- `docs/PROJECT_BACKLOG.md`
- `docs/EXPERIMENT_PLAN.md`
- `docs/ARCHITECTURE.md`
- `docs/TECHNICAL_DECISIONS.md`

## 4. Veri ve vaka stratejisi

### Kullanılan frozen veri

| Alan | Gerçek değer |
|---|---:|
| Fonksiyon | 120 |
| Sorgu/family | 24 |
| Sorgu başına full-corpus aday | 119 |
| Qrel | 2.856 |
| Equivalent | 48 |
| Functionally related | 168 |
| Non-equivalent | 2.640 |
| Train/dev/test fonksiyon | 60 / 30 / 30 |
| Unknown qrel | 0 |

Dataset validator sonucu `VALID` oldu. Expanded-v1'de unknown bulunmamasına rağmen mevcut schema ve evaluation politikası unknown değerini desteklemeye devam eder.

### Behavioral vaka üretimi

Vaka üreticisi frozen `contract_cases.jsonl` kayıtlarını family bazında deterministik olarak birleştirir ve yinelenen vakaları kaldırır. 24 family için 110 benzersiz family vakası oluştu.

| Kategori | Benzersiz vaka |
|---|---:|
| Normal input | 49 |
| Empty input | 17 |
| Duplicate values | 14 |
| Negative values | 8 |
| Exception-triggering | 7 |
| Single element | 7 |
| Mutation-sensitive | 5 |
| Boundary input | 3 |

Top-10 adayları farklı sayıda family vakasını paylaşabildiği için toplam gerçek behavioral karşılaştırma sayısı 762'dir. Vaka girdileri, expected outcome, input domain, kategori, policy, provenance ve trust durumu kayıtlıdır.

### Eligibility

Bir aday ancak şu koşulların tamamında çalıştırılır:

1. Query ve candidate registry'de doğrulanmış yerel fixture olmalıdır.
2. Her iki fonksiyon tanımlı v1 domain grubunda olmalıdır.
3. Domain ve positional arity uyumlu olmalıdır.
4. En az bir in-domain vaka bulunmalıdır.

240 adaydan 166'sı eligible oldu; eligibility oranı %69,17'dir. Kalan 74 aday farklı/ifade edilmemiş domain nedeniyle çalıştırılmadı ve `insufficient_evidence` oldu. Bu adaylar `incompatible` sayılmadı.

### Leakage uyarısı

Contract case artifact'i benchmark family bilgisi kullanılarak hazırlanmıştır. Qrel etiketleri behavioral tahmine kopyalanmaz ve yalnız tahminlerden sonra metrik hesaplamak için okunur; buna rağmen vaka tasarımı benchmark'ı bildiği için bu koşu bağımsız, kör bir değerlendirme değil **diagnostic benchmark** niteliğindedir.

## 5. Davranışsal sözleşme ve karşılaştırma kuralları

### Sonuç alanları

Her fonksiyon çalışması aşağıdakileri kaydeder:

- `return_value` ve exact `return_type`, veya exception type/message;
- args/kwargs before ve after;
- mutation flag;
- timeout, execution error ve worker environment;
- vaka ve fonksiyon kimliği.

### Karşılaştırma politikası

| Konu | Politika |
|---|---|
| Tip | Exact type; `True == 1` olsa bile `bool` ve `int` uyumsuz |
| Finite float | `rel_tol=1e-9`, `abs_tol=1e-12` |
| NaN | Yalnız iki taraf da NaN ise uyumlu |
| Infinity | Yalnız aynı işaretli sonsuzluklar uyumlu |
| Exception | Exception class eşit olmalı |
| Exception mesajı | Varsayılan olarak diagnostic; contract açık substring isterse bağlayıcı |
| Mutation | Mutation flag ve args/kwargs son hali karşılaştırılır |
| Dict/list/tuple | Desteklenen güvenli JSON value contract'i altında yapısal karşılaştırma |

### Pair durumları

- `compatible_on_tested_inputs`: bütün in-domain vakalar uyumlu geçti.
- `incompatible`: en az bir gerçek counterexample bulundu.
- `insufficient_evidence`: uygun vaka/domain yok.
- `execution_blocked`: trust/policy kapısı yürütmeyi reddetti.
- `execution_error`: timeout, crash, protocol veya çalışma hatası güvenilir karşılaştırmayı engelledi.

## 6. Çalıştırma ve güvenlik mimarisi

Motor default-deny çalışır. JSON isteği source code, module path veya callable kabul etmez; yalnız registry kimliği kabul eder. Input transport'unda pickle, `eval` veya caller-controlled `exec` yoktur. Frozen `functions.py`, yalnız exact SHA-256 doğrulaması ve AST kontrolü geçtikten sonra, kısıtlı builtin setiyle worker içinde derlenir. Bu mekanizma genel amaçlı kaynak çalıştırıcı değildir.

Query ve candidate için args/kwargs ayrı decode edilir. Böylece query'nin mutation'ı candidate girdisini kirletemez. Her case-pair için kısa ömürlü child process ve 2 saniye timeout kullanılır. Worker crash'i parent pipeline'ı çökertmez.

Registry'de 120 production fixture ve test fixture'larıyla toplam 136 kayıt vardır. Untrusted test fixture'ı ve `os.system` gibi registry dışı bir kimlik testlerde doğru biçimde blocked oldu.

### Güvenlik sınırı

Bu v1 worker **OS sandbox değildir**. Process boundary ve timeout; filesystem, ağ, subprocess veya kaynak limitlerini tek başına sağlamaz. Bu nedenle yalnız SHA-pinned local benchmark fixture'ları çalıştırılmış; dış, kişisel ve adaptive kod default-deny olarak bırakılmıştır. Gerçek güvenilmeyen kod için network-deny, read-only filesystem, process/CPU/RAM limitli container/OS sandbox zorunludur.

## 7. Uçtan uca gerçek çalıştırma

```powershell
cd C:\Users\lenovo\OneDrive\Desktop\CodeMatch\codematch-lab
$env:PYTHONPATH='src'
$env:PYTHONIOENCODING='utf-8'
.\.venv\Scripts\python.exe -m codematch.behavioral_pipeline
```

Bu komut CodeMatch koduyla şu zinciri tamamladı:

```text
Dataset → Function loading → Frozen embedding Top-10 ranking
→ Behavioral cases → Worker execution → Comparison
→ Classification → Counterexamples → Metrics/result files
```

`pipeline_run.json` durumu `passed` olarak kaydetti. `baseline_freeze_manifest.json`, koşu sonrasında önceki 59 artifact'in değişmediğini `previous_artifacts_unchanged_after_run: true` ile doğruladı.

Geliştirme sırasındaki ilk denemede Windows metin okumasının newline normalization davranışı, `functions.py` byte hash'iyle uyuşmayarak 166 adayın tamamını execution error yapmıştı. Registry hash'i metin yerine doğrudan byte üzerinden hesaplayacak biçimde düzeltildi ve pipeline'a “en az bir güvenilir sınıflandırma yoksa fail” kabul kapısı eklendi. Final artifact'lerde execution error sayısı sıfırdır.

## 8. Gerçek deney sonuçları

### Retrieval ve behavioral özet

| Metrik | Sonuç |
|---|---:|
| Query | 24 |
| Frozen Top-10 aday | 240 |
| Strict-equivalent candidate recall@10 | 1,0000 |
| Eligible/executed aday | 166 |
| Eligibility rate | 0,6917 |
| Reliable classified | 166 |
| Compatible on tested inputs | 51 |
| Incompatible | 115 |
| Insufficient evidence | 74 |
| Blocked | 0 |
| Execution error | 0 |
| Behavioral case comparison | 762 |
| Failed case/counterexample | 396 |

### Qrel ile sonradan yapılan değerlendirme

| Metrik | Pay/payda | Sonuç |
|---|---:|---:|
| Counterexample detection | 115 / 118 reliable non-equivalent | 0,9746 |
| Hard-negative detection | 47 / 47 reliable hard-negative | 1,0000 |
| Behavioral precision | 48 equivalent / 51 compatible prediction | 0,9412 |
| False acceptance | 3 | — |
| False rejection | 0 | — |

Blocked, insufficient ve execution-error kayıtları compatibility negative sayılmadı; precision ve false accept/reject paydalarına alınmadı. Bu metrikler diagnostic synthetic benchmark içindir ve gerçek dünya doğruluğu iddiası değildir.

## 9. Önemli hard-negative ve counterexample sonuçları

| Query → candidate | Embedding rank | Cosine | Vaka | Başarısız | Behavioral sonuç |
|---|---:|---:|---:|---:|---|
| sum → average | 1 | 0,84264624 | 5 | 5 | incompatible |
| max → min | 1 | 0,89824188 | 4 | 3 | incompatible |
| even filter → odd filter | 2 | 0,82888681 | 5 | 4 | incompatible |
| sorted copy → in-place sort | 4 | 0,81140929 | 5 | 3 | incompatible |
| first index → last index | 3 | 0,89151591 | 4 | 1 | incompatible |
| dict right-wins → left-wins | 1 | 0,81326210 | 4 | 2 | incompatible |
| case-sensitive palindrome → casefold | 1 | 0,80805445 | 4 | 1 | incompatible |
| average/raise → average/or-zero | 3 | 0,80331886 | 4 | 1 | incompatible |
| factorial/non-negative → positive-only | 3 | 0,85177875 | 4 | 1 | incompatible |

Bu tablo embedding benzerliğinin davranışsal eşdeğerlik olmadığını doğrudan gösterir. Örneğin sum/average çifti embedding sıralamasında birinci ve cosine skoru 0,8426 iken bütün beş davranış vakasında ayrışmıştır.

## 10. Başarılı örnekler

`factorial_for`, `factorial_while` ile dört vakanın tamamında uyumludur: negatif girdide ikisi de `ValueError`, 0 için 1, 4 için 24 ve 5 için 120 döndürür. Sonuç `compatible_on_tested_inputs` olmuştur. Aynı family'deki recursive eşdeğer de dört vakayı geçmiştir.

Bu sonuç “tüm olası integer'larda eşdeğer” anlamına gelmez. Yalnızca raporlanan domain ve dört vaka altında counterexample bulunmadığını söyler.

## 11. Başarısız örnekler ve teknik nedenler

### Sum ve average

```python
def sum_values_builtin(values):
    return sum(values)

def average_values_builtin(values):
    if not values:
        raise ValueError('empty values')
    return sum(values) / len(values)
```

İki fonksiyon benzer token ve API'lere sahiptir; ancak boş girdide return/exception davranışı, dolu girdide değer ve çoğu durumda return type ayrışır. Engine beş vakanın beşinde de counterexample kaydetti.

### Copy ve in-place mutation

```python
def ascending_copy_sorted(values):
    return sorted(values)

def ascending_in_place(values):
    values.sort()
    return values
```

Return value aynı görünse bile ikinci fonksiyon input listesini değiştirir. `[1, 3, 2]` ve `[3, 1, 2]` gibi girdilerde `input_mutation` ve `observable_input_state` farkları kaydedildi. Toplam counterexample'ların dördünde mutation/state farkı vardı.

### Exception contract

`factorial_positive_only(0)` `ValueError('non-positive n')` üretirken query 1 döndürür. Engine bunu `execution_status` ve `candidate_contract_violation` farklarıyla incompatible işaretledi. Yalnız mesaj farkı varsayılan olarak incompatibility yaratmaz; exception type/status farkı yaratır.

## 12. False acceptance ve false rejection analizi

Qrel'e göre üç false acceptance vardır:

1. `max_values` query → `max_instead_of_min`
2. `min_values` query → `min_instead_of_max`
3. `first_index` query → `first_occurrence_index`

İlk iki candidate adı karşı-family müdahaleyi anlatır, fakat fonksiyon gövdesi query davranışını gerçekten uygular. Örneğin `max_instead_of_min` boş girdide query ile aynı exception'ı verir ve dolu girdide `max(values)` döndürür. `first_occurrence_index` de query ile aynı biçimde ilk eşleşmeyi, yoksa `-1` değerini döndürür. Bu nedenle behavioral motorun kabulü gözlenen davranış açısından tutarlıdır; “false acceptance” adı qrel family etiketine göredir. Bu bulgu expanded-v1 qrel üretiminin family tabanlı çapraz eşleştirmelerde semantik tutarsızlık taşıyabildiğini gösterir.

False rejection sayısı sıfırdır. Ancak vaka seti family bilgisiyle hazırlanmış olduğundan bu değer bağımsız genelleme kanıtı değildir.

## 13. Test ve doğrulama

### Çalıştırılan komutlar

```powershell
.\.venv\Scripts\python.exe -m pytest tests\test_behavioral_engine.py -q --disable-warnings --tb=short
$env:PYTHONPATH='src'
.\.venv\Scripts\python.exe -m codematch.dataset datasets\experiment_02\expanded_v1
.\.venv\Scripts\python.exe -m compileall -q src tests
.\.venv\Scripts\python.exe -m pytest -m "not model" -q --disable-warnings --tb=short
.\.venv\Scripts\python.exe -m pytest -q --disable-warnings --tb=short
```

### Gerçek test sonuçları

| Kontrol | Sonuç |
|---|---|
| Behavioral test dosyası | **14 passed in 8.23s** |
| Modelden bağımsız regresyon | **72 passed, 2 deselected in 10.56s** |
| Tam test paketi | **73 passed, 1 error in 18.00s** |
| Dataset validator | `VALID`; 120 function, 24 query, 2.856 qrel, 0 unknown |
| Compileall | Başarılı, çıkış kodu 0 |
| Önceki artifact bütünlüğü | 59/59 hash değişmedi |

Tam paket hatası test assertion'ı değildir. Windows Application Control, canlı model fixture'ı kurulurken `.venv\Lib\site-packages\torch\lib\shm.dll` dosyasını `WinError 4551` ile engelledi. Sandbox dışı tekrar da aynı politika engeline takıldı. Diğer canlı model artifact/hash testi geçti; final toplam bu nedenle 73 pass + 1 setup error oldu. Experiment 05 pipeline yeni model inference yapmadığı ve frozen Experiment 03 ranking'ini doğruladığı için behavioral sonuçlar tamamlandı; yine de tam test paketi “tamamı geçti” şeklinde raporlanmamıştır.

### Test kapsamı

Testler equal/different return, bool/int type ayrımı, exception tipi ve mesaj politikası, mutation/no-mutation, input kopya izolasyonu, empty/boundary, NaN/infinity, timeout, worker crash, untrusted/disallowed callable, missing/out-of-domain, deterministik serialization, eski frozen artifact'ler, deterministik case factory ve gerçek sum/average counterexample'ını kapsar.

## 14. Embedding Top-10 entegrasyonu

Candidate retrieval, Experiment 03'te gerçek CodeT5+ ile üretilip dondurulan exact-cosine sıralamadan gelir. Experiment 05 sırasında model inference yapılmadı (`model_inference_executed: false`). Her pair kaydı şu alanları ayrı tutar:

- `embedding_rank`
- `embedding_similarity`
- `behavioral_status`
- `tested_case_count`
- `failed_case_count`
- counterexample'lar

Behavioral status embedding score'a eklenip tek, açıklaması belirsiz bir yüzdeye dönüştürülmedi. Frozen Top-10 bütün strict-equivalent qrel'leri kapsadı; candidate recall@10 1,0000'dır. Bu retrieval başarısı behavioral equivalence doğruluğu değildir.

## 15. Tespit edilen problemler

### Algoritma

- Sonlu vakalar yalnız sınanan girdilerde kanıt verir; branch veya değer uzayı coverage garantisi yoktur.
- Input domain eşleştirmesi v1'de elle tanımlı family map'ine dayanır.
- Supported output contract temel Python değerleriyle sınırlıdır; object identity, iterator/generator, stdout/stderr, dosya/ağ etkisi ve global state kapsam dışıdır.
- Her vaka için yeni process güvenli hata containment sağlar, fakat ölçek açısından pahalıdır; bu deney performans benchmark'ı değildir.

### Dataset

- Contract case'ler family bilgisiyle yazıldığı için leakage riski vardır.
- Üç qrel/behavior uyuşmazlığı family tabanlı etiket üretiminin gerçek semantiği her zaman temsil etmediğini gösterir.
- Expanded-v1 sentetik ve küçük bir benchmark'tır; gerçek repository bağımlılıkları, class state ve I/O davranışları yoktur.
- Unknown qrel desteği vardır fakat bu sürümde unknown örneği yoktur.

### Değerlendirme

- Behavioral precision'ın paydası yalnız reliable classified adaylardır; 74 insufficient aday kapsam dışıdır.
- Hard-negative %100 sonucu curated counterexample'ların gücünü gösterir, gerçek dünya genellemesini göstermez.
- Qrel ile gözlenen davranış çeliştiğinde metrik, motoru hatalı gösterebilir; bağımsız annotation/adjudication gerekir.

### Güvenlik

- Worker OS sandbox değildir.
- Network deny, filesystem jail, process/CPU/RAM limitleri yoktur.
- Bu nedenle dış kod desteği bilinçli olarak blocked bırakılmıştır.

## 16. CodeMatch'e katkısı

Bu çalışma retrieval ile equivalence kararını mimari olarak ayırdı. Embedding hızlı candidate generation sağlar; behavioral engine ise yalnız izinli adaylarda somut counterexample üretebilir. Gelecekte VS Code tarafı aynı motorun yapılandırılmış sonucunu kullanarak şu ayrımı gösterebilir:

- semantik olarak benzer aday;
- sınanan girdilerde uyumlu aday;
- somut karşı örnek bulunan aday;
- yürütülemeyen veya kanıtı yetersiz aday.

Counterexample artifact'leri açıklanabilir öneri, regresyon testi üretimi ve hybrid reranking araştırması için kullanılabilir. Bununla birlikte behavioral evidence ayrı bir kanal olarak korunmalı; embedding score'a sessizce gömülmemelidir.

## 17. Performance benchmark engine için hazırlık durumu

Bu görevde performance benchmark motoru istenmedi ve uygulanmadı. `pipeline_run.json` bunu `performance_timing_intentionally_omitted: true`, `experiment_results.json` ise `performance_benchmark_engine_implemented: false` olarak kaydeder.

Gelecekteki ayrı çalışmada en az şu ölçümler gerekir:

1. worker spawn ve fixture load süresi;
2. vaka başına cold/warm execution;
3. timeout ve crash recovery overhead'i;
4. farklı batch/persistent-worker tasarımlarında throughput;
5. peak RSS, CPU time ve sandbox overhead'i;
6. güvenlik ile performans arasındaki trade-off.

Bu raporda görülen terminal wall-time'ları benchmark sonucu olarak kullanılmamıştır.

## 18. Sonraki adımlar

Öncelik sırası:

1. **SEC-001/SEC-002:** gerçek threat model; network-deny, read-only filesystem, CPU/RAM/process limitli OS/container sandbox.
2. **BEN-001/BEN-002:** bağımsız annotator ve adjudication ile gerçek repository holdout; behavioral vakaları qrel family tasarımından ayırma.
3. Cross-family qrel tutarsızlıklarını inceleyip dataset minor revision yayımlama; frozen eski sürümü değiştirmeme.
4. Property-based input generator ve branch/value-domain coverage ölçümü ekleme.
5. Stdout/stderr, global state, iterator ve açıkça izinli I/O contract'lerini sürümlü biçimde genişletme.
6. Behavioral kanalı hybrid reranking'e yalnız dev split'te, ayrı ablation olarak ekleme; test tuning'e açılmamalıdır.
7. Ayrı performance benchmark engine ile latency/throughput/resource ölçümü.

## 19. Genel sonuç

Experiment 05 / Phase 1 hedefi gerçekleştirildi: CodeMatch artık frozen embedding Top-10 adaylarını kendi Python çalışma zamanında, default-deny trusted fixture politikası altında çalıştırabiliyor; return, exact type, exception ve mutation davranışını karşılaştırabiliyor; sonucu beş açık durumdan biriyle sınıflandırıyor ve somut counterexample'ları yeniden üretilebilir JSONL olarak saklıyor.

Final koşuda 166 eligible adayın tamamı güvenilir biçimde sınıflandırıldı; execution error ve blocked aday olmadı. 47 hard-negative'in tamamı ve reliable non-equivalent adayların 115/118'i counterexample ile yakalandı. Üç “false acceptance” incelemesi, motor hatasından çok family-tabanlı qrel etiketlemesinde semantik tutarsızlık olabileceğini ortaya çıkardı.

Henüz başarılmayan kısım güvenilmeyen gerçek repository kodunun güvenli çalıştırılması ve bağımsız kör benchmark'tır. Worker timeout ve process izolasyonuna sahip olsa da OS sandbox değildir. Ayrıca tam test paketi Windows Application Control'un PyTorch DLL engeli yüzünden 73 pass + 1 setup error ile sonuçlanmıştır; bu durum saklanmamış ve başarı olarak sunulmamıştır.

Sonuç olarak sistem, embedding benzerliğini davranışsal eşdeğerlik diye sunmak yerine sınırlı fakat somut yürütme kanıtı ekleyen, yeniden çalıştırılabilir bir araştırma motoru seviyesine ulaşmıştır.
