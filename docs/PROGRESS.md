# CodeMatch İlerleme Günlüğü

Bu dosya tahminleri değil yapılan işi ve gerçek ölçümleri kaydeder.

## 2026-12-11 — Experiment 06C: Multi-Language Dataset v3 (`expanded_v3`), Split-Isolated Mining & Pre-Fine-Tuning Baseline

### Tamamlanan işler

- Tree-sitter tabanlı çok dilli `LanguageAdapter` katmanı eklendi (`language_adapter.py`: Python, Java, C++; yetenek bayrakları, yerel kapsam alpha-normalizasyonu ve AST etiket çoklu kümesi).
- Sabit commit SHA ve SPDX lisans doğrulamalı kaynak indirme modülü eklendi (`multilang_acquire.py`): `THUDM/humaneval-x` (`Apache-2.0`, `62c78627...`) ve `codeparrot/xlcost-text-to-code` (`CC-BY-SA-4.0`, `60c5c133...`) yerel `.runtime_cache/external_sources/` altına indirildi.
- `expanded_v1`, `expanded_v2` ve tüm eski artifact'ler değiştirilmeden `datasets/experiment_06c/expanded_v3/` üretildi (`dataset_v3_builder.py`, `dataset_v3_integrity.py`): **4.530 fonksiyon** (1.859 Python, 1.335 Java, 1.336 C++), **879 işlev ailesi** (762'si 3-dilli), 2.367 query, 9.946 qrel, 5 karantina kaydı.
- Tüm 3.930 harici fonksiyon için default-deny yürütme engeli (`blocked_unreviewed_external`, `can_run_behavioral_worker=False`) korundu; lisans katmanları (`permissive_external`, `copyleft_sharealike_external`, `internal_research`) her kayıtta ayrıştırıldı.
- 6 exact, 16 alpha-AST ve 203 cross-family near-clone (554 çift) kümesi Union-Find connected-component splitter ile tek split'lerde toplandı: `train=3.165` (%69,87 / 613 aile), `dev=682` (%15,06 / 134 aile), `test=683` (%15,08 / 132 aile); 7-yönlü sızıntı denetimi = **0 ihlal**.
- Donmuş CodeT5+ 110M (`d9f3a534...`) ile `train` ve `dev` üzerinde split-izole hard-negative mining (yakın-klon dışlamalı, 06B behavioral karşı örnekleri birleştirmeli) ve sıfır-şişirmeli contrastive triplet export tamamlandı (`experiment06c_pipeline.py`): **`train=4.942 triplet`** (4.450 cross-language, 492 within-language; 125 behavioral karşı örnekli, 13 biçimsel pozitif), **`dev=1.111 triplet`** (1.010 cross-language, 101 within-language); `test` split mining/export'ta hiç kullanılmadı.
- Kilitli `test` split (357 sorgu) üzerinde donmuş CodeT5+ 110M salt-okunur baseline değerlendirmesi yapıldı (Orijinal vs Fonksiyon Adı Maskeli): Genel `MRR@10 = 0,9624 → 0,7600`, `NDCG@10 = 0,9041 → 0,5415`, `Recall@5 = 0,8348 → 0,4471`; `HumanEval-X` `MRR@10 = 0,9290 → 0,4841`, `Recall@5 = 0,9571 → 0,4286`.
- Eğitim hazırlığı kapısı: **`fine_tuning_ready=true`** (Google Colab T4 GPU LoRA eğitimi için `colab_training_manifest.json` hazır; fine-tuning henüz yapılmadı).
- Regresyon ve bütünlük: `pytest -q` **107 passed in 40.60s** (100 eski + 7 yeni 06C testi); önceden dondurulan **137/137** artifact SHA-256 doğrulandı (**0 değişen, 0 eksik**).

Ayrıntılı rapor: `docs/EXPERIMENT_06C_MULTILANG_DATASET_V3_FINAL_REPORT.md`  
Pipeline: `PYTHONPATH=src python -m codematch.experiment06c_pipeline`

## 2026-12-11 — Experiment 06B: Dataset v2 Expansion, Integrity, Behavioral Evidence & Contrastive Training Readiness

### Tamamlanan işler

- Frozen `expanded_v1` ve Experiment 01–06A artifact'lerine dokunulmadan yeni `datasets/experiment_06b/expanded_v2/` revision'ı deterministik olarak üretildi (`dataset_v2_builder.py`, `dataset_v2_schema.py`, `dataset_v2_legacy_bridge.py`, `dataset_v2_catalog_core.py`, `dataset_v2_catalog_advanced.py`).
- Experiment 06A'da tespit edilen 4 normalize-source split çakışması ve Tree-sitter alpha-normalizasyonu ile yeni keşfedilen 5. alpha-renaming çakışması (`unique_order_dict` / `unique_characters`) + 24 cross-family near-clone kümesi Union-Find connected-component splitter ile tek split bileşenlerinde toplandı (`dataset_v2_integrity.py`).
- 20 uygulama alanına yayılan **600 fonksiyon** (120 devralınan + 480 `controlled_synthetic`, 0 uydurma/harici açık kaynak), **117 işlev ailesi**, 286 benzersiz algoritma stratejisi, 117 query, 4.631 qrel ve 5 karantina kaydı oluşturuldu.
- Default-deny `DatasetV2FixtureRegistry` ve batch destekli kısa ömürlü subprocess worker (`behavioral_v2.py`, `behavioral_worker_v2.py`) ile Behavioral Engine v1.5 entegrasyonu kuruldu; OS sandbox iddiası yapılmadı.
- `positive_evidence_review.py` ile bağımsız insan incelemesi kuyruğu ve dar sonlu-domain tüketici biçimsel doğrulayıcı (`FiniteDomainFormalVerifier`) ayrıldı; LLM/otomatik onay insan incelemesi olarak etiketlenmedi.
- Donmuş CodeT5+ 110M (`d9f3a534af4252f04b10cd9f78e05037542d10f6`) ile yalnız `train` ve `dev` split'leri içinde izole hard-negative mining yapıldı (`hard_negative_mining.py`); `test` split'i hiç indekslenmedi.
- Anti-inflation ve fail-closed `contrastive_v2_exporter.py` ve uçtan uca `experiment06b_pipeline.py` ile `results/experiment_06b_dataset_v2_integrity/` altına 18 artifact ve SHA-256 manifesti üretildi.

### Gerçek ölçüm ve doğrulama sonuçları

- Dataset v2 doğrulama: `valid=True`, 0 hata, 0 uyarı; `split_leakage_count=0` (7-yönlü denetim).
- Split dağılımı: `train=417` (%69,5, 82 aile), `dev=94` (%15,7, 18 aile), `test=89` (%14,8, 17 aile).
- Behavioral yürütme: 809 test edilen çift (483 aile-içi + 326 CodeT5+ mining), 5.502 üretilen / 5.326 yürütülen vaka, 2.189 doğrulanmış karşı örnek, 249 uyumlu çift, 5 default-deny blocked (karantina), 0 worker hatası.
- Pozitif kanıt: **0** bağımsız insan onayı (`independently_reviewed_contract=False`), **22** dar sonlu-domain biçimsel doğrulamalı çift (`formal_exhaustive_domain_proof`), **227** sınırsız-domain çifti `positive_review_queue.jsonl` kuyruğunda.
- Negatif kanıt: **375** doğrulanmış negatif çift; bunların **323**'ü donmuş CodeT5+ mining (146 cross-family) tarafından bulundu ve gerçek worker karşı örneğiyle doğrulandı.
- Contrastive export: **26** train triplet (6 aile), **8** dev triplet (2 aile), 0 test triplet; `training_dataset_acceptance_rate=0,0743` (31/417).
- Eğitim hazırlığı: **`fine_tuning_ready=false`** (fine-tuning yapılmadı; 227 sınırsız-domain çifti için bağımsız insan incelemesi ve >=50 benzersiz eğitim ailesi bekleniyor).
- Regresyon ve bütünlük: tam `pytest` paketi **100 passed in 47.94s** (90 eski + 10 yeni 06B testi); önceden dondurulan **102/102** eski artifact SHA-256 doğrulandı (**0 değişen**).

Ayrıntılı rapor: `docs/EXPERIMENT_06B_DATASET_V2_FINAL_REPORT.md`  
Pipeline: `PYTHONPATH=src python -m codematch.experiment06b_pipeline`

## 2026-11-02 — Interactive Streamlit Recommendation Lab

### Tamamlanan işler

- Kullanıcının yazdığı tek bir Python fonksiyonunu çalıştırmadan doğrulayan ve ayrıştıran `codematch.recommendation` servisi eklendi.
- Sabitlenmiş gerçek CodeT5+ modeli, gerçek-model smoke testi ve Experiment 03'ün hash doğrulamalı 120 fonksiyonluk embedding cache'i bağlandı.
- Exact cosine full-corpus retrieval ile Experiment 04'te yalnız dev split üzerinde seçilen Top-20 hibrit reranking aynı servis içinde uygulandı.
- Top-K kod, embedding/AST/hibrit skorları ve dataset sözleşmelerini gösteren yerel Streamlit arayüzü eklendi.
- Fake adapter yalnız yeni yazılım birim testlerinde kullanıldı; gerçek kullanıcı smoke sonucuna karışmadı.
- Experiment 01–05 dataset ve sonuç artifact'leri değiştirilmedi.

### Gerçek doğrulama sonuçları

- Yeni recommendation testleri: **8 passed in 0.56s**.
- Tam pytest paketi: **82 passed in 24.42s**.
- Streamlit headless sağlık kontrolü: HTTP **200**, içerik `ok`.
- Gerçek kullanıcı sorgusu: `my_sum`; corpus=120; model boyutu=256; smoke test=`passed`; cache SHA-256 doğrulandı.
- Hibrit Top-5: `sum_values_for`, `sum_values_while`, `sum_values_fast`, `sum_values_builtin`, `sum_absolute_values`.
- Top-1 `sum_values_for` hibrit skoru 0,943157 ve embedding cosine 0,873683 olarak çalışma zamanında hesaplandı.
- `sum_values_fast` çarpma yaptığı halde üçüncü sıraya geldi; bu gerçek hard-negative, skorun eşdeğerlik kanıtı olmadığını tekrar gösterdi.

Çalıştırma: `.\run_streamlit.ps1`  
Kılavuz: `docs/STREAMLIT_DEMO.md`

### Behavioral motor arayüz entegrasyonu

- Frozen corpus kaynak koduyla eşleşen kayıtlı sorgular için Experiment 05 Behavioral Compatibility Engine v1 arayüze bağlandı.
- Serbest/düzenlenmiş kullanıcı kodu çalıştırılmıyor; yalnız default-deny registry tarafından kabul edilen `function_id` kısa ömürlü worker'a iletiliyor.
- Sorgunun kendi corpus kaydı adaylardan çıkarılıyor; embedding veya deneysel hibrit Top-K aday üretiminden sonra behavioral vaka üretimi, çalışma ve karşılaştırma yapılıyor.
- Arayüz `compatible_on_tested_inputs`, `incompatible`, `insufficient_evidence`, vaka sayıları, farklar ve karşı örnekleri ayrı gösteriyor.
- `sum_values_builtin` gerçek smoke testinde embedding Top-5 sırası `average_values_builtin`, `sum_values_for`, `max_values_builtin`, `min_values_builtin`, `sum_values_fast` oldu. Behavioral motor yalnız `sum_values_for` adayını 5/5 vakada uyumlu sınıflandırdı; diğer dört adayda karşı örnek buldu.
- Behavioral entegrasyon testleriyle birlikte tam pytest paketi: **86 passed in 29.64s**.
- Güncellenmiş Streamlit sağlık kontrolü: HTTP **200**, içerik `ok`.

## 2026-11-02 — Experiment 05 / Phase 1: Behavioral Compatibility Engine v1

### Tamamlanan işler

- Sürümlü behavioral case, execution result, comparison ve pair-result sözleşmeleri eklendi.
- Expanded-v1 fonksiyonları yalnız frozen path, revision, provenance, content hash ve `functions.py` SHA-256 doğrulamasıyla açan default-deny registry geliştirildi.
- JSON stdin/stdout kullanan kısa ömürlü worker; parent timeout/crash containment ve bağımsız query/candidate input kopyaları uygulandı.
- Exact return type, value, exception type, açık contract varsa mesaj, mutation ve observable input state karşılaştırması eklendi.
- Frozen Experiment 03 CodeT5+ Top-10 sıralaması behavioral pipeline'a bağlandı; embedding score ve behavioral status ayrı tutuldu.
- 59 önceki dataset/sonuç artifact'i koşu öncesi/sonrası hash ile doğrulandı; Experiments 01–04 değişmedi.

### Gerçek sonuç özeti

- Pipeline: `passed`; 24 query, 240 Top-10 aday, strict candidate recall@10=1,0000.
- 166 aday eligible/executed (%69,17); 51 `compatible_on_tested_inputs`, 115 `incompatible`, 74 `insufficient_evidence`.
- 762 vaka karşılaştırması, 396 counterexample; blocked=0, execution error=0.
- Reliable non-equivalent counterexample detection: 115/118 (%97,46).
- Hard-negative detection: 47/47 (%100); behavioral precision: 48/51 (%94,12); false acceptance=3, false rejection=0.
- Dataset validator: `VALID`; compileall başarılı.
- Behavioral testleri: **14 passed**. Modelden bağımsız regresyon: **72 passed, 2 deselected**.
- Tam paket: **73 passed, 1 setup error**. Windows Application Control, canlı CodeT5+ testinde PyTorch `shm.dll` yüklemesini engelledi; sandbox dışı tekrar da aynı sonucu verdi.

### Açık durum

- Worker OS sandbox değildir; dış/personal/adaptive kod default-deny kalır.
- Vaka seti benchmark family bilgisini kullandığı için sonuç diagnostic'tir, bağımsız kör benchmark değildir.
- Üç qrel/behavior uyuşmazlığı dataset etiket adjudication ihtiyacını gösterdi.
- Performance benchmark motoru bu görev kapsamında uygulanmadı.

Ayrıntılı rapor: `docs/EXPERIMENT_05_BEHAVIORAL_FINAL_REPORT.md`  
Pipeline: `python -m codematch.behavioral_pipeline`

## 2026-11-01 — Experiment 04: Embedding Robustness & Hybrid Functional Similarity

### Tamamlanan işler

- Experiment 02 dataset'i, Experiment 02 AST sonuçları ve Experiment 03 embedding artifact'leri SHA-256 ile donduruldu; eski deney dosyaları değiştirilmedi.
- Tree-sitter tabanlı function-name, function+parameter-name, misleading-name ve comment/docstring dönüşümleri eklendi. Recursive self-reference yeniden adlandırması ve yeniden parse/compile doğrulaması uygulandı.
- Operator/API, parametre imzası, dönüş kanıtı, literal, mutation/side-effect, exception ve branch/loop özellikleri çıkarıldı. Belirsiz kanıt `unknown` bırakıldı.
- Embedding Top-5/10/20/50 candidate recall ile Top-20 weighted/RRF reranking metrikleri ayrıldı.
- Weighted ağırlıklar yalnız 6 sorguluk dev split'te seçildi; test tuning'e girmedi.
- Query-level 2.000 örnekli, seed `20261101` bootstrap güven aralıkları üretildi.
- Gerçek CodeT5+ CPU pipeline'ı tamamlandı; fake adapter sonuçlara karışmadı.

### Gerçek sonuç özeti

- Dataset validator: `VALID`; 120 function, 24 query, 2.856 qrel, 0 unknown.
- Final test: **60 passed in 30.41s**, 0 failed.
- Original all-strict: P@1=0,7083; R@5=0,9792; MRR=0,8368; NDCG@5=0,8598.
- Function-name normalized all-strict: P@1=0,3750; R@5=0,8125; MRR=0,6171.
- Function+parameter normalized all-strict: P@1=0,3333; R@5=0,6667; MRR=0,5446.
- En iyi hibrit olan embedding+I/O weighted: all-strict P@1=0,6250; MRR=0,7708. Frozen embedding-only baseline'ını geçmedi.
- Strict equivalent candidate recall: Top-5=0,9792; Top-10/20/50=1,0000.
- Test strict embedding-only P@1=0,5000 ve MRR=0,7222; en iyi weighted hibrit P@1=0,3333 ve MRR=0,6111.
- Üç yeni 120-fonksiyon embedding koşusu: 18,9317 sn; 21,2228 sn; 22,3029 sn. Truncation 0.

### Açık durum

- Mevcut hibrit üretim varsayılanı yapılmayacak; ölçülen sonuç embedding-only'dan kötüdür.
- Comment/docstring koşulunda corpus'ta ilgili öğe olmadığı için 0/120 kaynak değişti.
- Gerçek repository holdout'u çalıştırılmadı; lisans/provenance ve bağımsız annotation hazır değildi.
- Sonraki öncelik, yönlü operator/operand ve data-flow kanıtı ile daha büyük gerçek holdout'tur.

Ayrıntılı rapor: `docs/EXPERIMENT_04_HYBRID_FINAL_REPORT.md`  
Pipeline: `python -m codematch.experiment04_hybrid_pipeline`

## 2026-10-31 — Experiment 02 Ayrıntılı Teknik Rapor ve Final Doğrulama

### Yapılan işler

- Experiment 02 dataset/evaluation kaynakları, artifact'leri ve testleri yeniden denetlendi.
- Etiket, family, duplicate-group, parametre ve split dağılımları doğrudan JSONL artifact'lerinden çıkarıldı.
- Experiment 01'in 13 çift skoru ile Experiment 02'nin sorgu bazlı AST ranking sonuçları karşılaştırıldı.
- Başarılı ve başarısız örnekler kaynak kodları ve teknik nedenleriyle analiz edildi.
- Veri üretimi, validator ve AST baseline evaluator beş sıcak çalıştırmayla zamanlandı.
- `docs/EXPERIMENT_02_DATASET_EXPANSION_REPORT.md` oluşturuldu.

### Son doğrulama

```powershell
$env:PYTHONPATH='src'
python -m compileall -q src tests
python -m codematch.dataset datasets\experiment_02
python -m pytest -q
python -m codematch.experiment02_evaluate
```

- Dataset validator: `VALID`; 20 function, 8 query, 13 qrel, 0 explicit unknown.
- Testler: **31 passed in 0.21s**, başarısız test yok.
- Raw AST judged-only: MRR=1,0000; P@1=1,0000; R@3=1,0000; NDCG@3=1,0000.
- Normalized AST judged-only: MRR=1,0000; P@1=1,0000; R@3=1,0000; NDCG@3=0,9661.
- Beş sıcak koşu medyanları: dataset üretimi 113,57 ms; validator 121,53 ms; AST evaluation 119,03 ms. Bu süreler yalnız küçük yerel altyapı işlemleridir, embedding/model benchmark'ı değildir.
- Experiment 01 CSV ve rapor hash'leri final koşuda değişmedi.

### Açık durum

- Dataset sayısal olarak genişletilmedi; tüm kayıtlar `sanity` split'indedir.
- Gerçek train/dev/test ayrımı ve tam corpus qrel kapsamı yoktur.
- Hiçbir embedding modeli çalıştırılmadı veya indirilmedi.
- Ayrıntılı sınırlamalar ve sonraki öncelikler yeni raporda kaydedildi.

## 2026-10-29 — Experiment 02: Dataset & Evaluation Infrastructure

### Yapılan işler

- Sürümlü `FunctionRecord`, `ParameterRecord`, `SourceReference`, `QueryRecord` ve `QrelRecord` sözleşmeleri oluşturuldu.
- `equivalent`, `functionally_related`, `non_equivalent` ve `unknown` etiketleri; sırasıyla 2, 1, 0 ve `null` graded relevance ile tanımlandı.
- Experiment 01'in 20 fonksiyonu, 8 benzersiz yönlü sorgusu ve 13 çifti deterministik `corpus.jsonl`, `queries.jsonl` ve `qrels.jsonl` artifact'lerine aktarıldı.
- Eski `similar_but_not_equivalent` → `functionally_related`, `different` → `non_equivalent` dönüşümü manifestte ve her qrel'de açıkça kaydedildi. `legacy_label` ve özgün `assumptions` metni değişmeden korundu.
- Katı JSONL okuyucu ve dataset doğrulayıcı eklendi. Bozuk JSON, boş satır, eksik/tekrarlı ID, geçersiz etiket-relevance, dangling/tutarsız referans, duplicate qrel ve self-qrel hataları kapsandı.
- `content_sha256`, `duplicate_group_id` ve `family_id` anahtarlarının split'ler arasında dağılmasını hata sayan sızıntı kontrolü eklendi.
- Manifest sayıları ve artifact SHA-256 değerleri doğrulama kapsamına alındı.
- Precision@K, Recall@K, MRR ve graded NDCG@K için dependency-free evaluation modülü yazıldı. Tie sırası candidate ID ile deterministik hale getirildi.
- `unknown` ve qrel'i olmayan adaylar varsayılan judged-only sanity değerlendirmesinde rank tüketmeden dışarıda tutuldu; pozitif yargısı olmayan sorgular macro metrikten çıkarılıp sayılıyor.
- Mevcut raw/normalized AST skorları yeni değerlendirme altyapısıyla ölçülerek ayrı Experiment 02 baseline artifact'i üretildi.
- Hiçbir embedding modeli indirilmedi, çalıştırılmadı, eğitilmedi veya fine-tune edilmedi.

### Oluşturulan/değiştirilen dosyalar

- `src/codematch/dataset.py`
- `src/codematch/experiment02_data.py`
- `src/codematch/evaluation.py`
- `src/codematch/experiment02_evaluate.py`
- `tests/test_dataset.py`
- `tests/test_experiment02_data.py`
- `tests/test_evaluation.py`
- `datasets/experiment_02/README.md`
- `datasets/experiment_02/corpus.jsonl`
- `datasets/experiment_02/queries.jsonl`
- `datasets/experiment_02/qrels.jsonl`
- `datasets/experiment_02/manifest.json`
- `results/experiment_02_ast_baselines.json`
- `docs/PROJECT_BACKLOG.md`
- `docs/PROGRESS.md`

### Çalıştırılan komutlar

```powershell
$env:PYTHONPATH='src'
python -m codematch.experiment02_data
python -m pytest -q
python -m codematch.experiment02_evaluate
```

### Gerçek sonuçlar

- Dataset: 20 function record, 8 query, 13 qrel, 0 explicit `unknown` qrel.
- Testler: **31 passed in 0.23s**.
- Değerlendirilen sorgu: 6; yalnız non-equivalent yargısı bulunan 2 sorgu `skipped_no_positive` olarak raporlandı.
- Raw AST judged-only sanity: MRR=1,0000; P@1=1,0000; P@3=0,6111; R@1=0,6944; R@3=1,0000; NDCG@3=1,0000.
- Normalized AST judged-only sanity: MRR=1,0000; P@1=1,0000; P@3=0,6111; R@1=0,6944; R@3=1,0000; NDCG@3=0,9661.
- Normalized NDCG düşüşü, `linear_search` sorgusunda graded relevance=1 olan `contains_value` adayının relevance=2 olan `linear_search_while` adayının üstüne çıkmasından kaynaklanır.
- Bu yüksek değerler yalnız 13 kısmi yargı üzerindeki altyapı sanity sonucudur; genel retrieval başarısı değildir.
- Experiment 01 dosyaları final doğrulama öncesi/sonrası aynı kaldı: CSV SHA-256 `A931F1621D33C0828F89BC5B1920A72C2454D36CFA2BAEBBC0AF082B88EBEEBD`, rapor SHA-256 `5F9D8924D91482A03607D55FCA7D356ACDE8A36EEC2D2577BB6FAED477115EB9`.

### Karşılaşılan problemler ve sınırlamalar

- Mevcut 13 çift yalnız kısmi qrel sağlar; corpus'taki etiketsiz adaylar negatif kabul edilemez. Bu nedenle `judged_only=True` açıkça kaydedildi.
- İki sorguda pozitif yargı yoktur; Recall/MRR/NDCG tanımlı bir başarı ölçümü üretmeyeceği için macro sonuçtan çıkarılır.
- Tüm aktarılan kayıtlar `sanity` split'indedir. Gerçek train/dev/test grup ataması genişletilmiş dataset oluşturulmadan yapılamaz.
- Exact duplicate hash, ad değişmiş near-duplicate'i yakalamaz; bu nedenle manuel/sürüm kontrollü `duplicate_group_id` de kullanılır.

### Sonraki görev

Embedding çalıştırmaya geçmeden önce planlanan `DAT-004` ve `DAT-005` tamamlandı. Sıradaki iş `EMB-001`: modelden bağımsız adapter/cache manifest sözleşmesi; ardından CodeT5+ 110M için revision pin, artifact hash, preprocessing/pooling, truncation ve CPU benchmark konfigürasyonunun dondurulmasıdır.

## 2026-10-31 — Experiment 02 Expanded Dataset & Evaluation Infrastructure

### Tamamlanan geliştirmeler

- Mevcut 20 fonksiyonlu sanity dataset ve 13 Experiment 01 çifti değiştirilmeden korundu.
- `FunctionRecord` input/output kontratı, varsayım, yan etki ve exception davranışı alanlarıyla geriye uyumlu genişletildi.
- 12 kategori, 24 aile ve 120 Python fonksiyonundan oluşan `expanded_v1` üretildi.
- 24 sorgunun kendisi hariç 119 adayın tamamı etiketlendi: toplam 2.856 qrel.
- Etiket dağılımı: 48 equivalent, 168 functionally related, 2.640 non-equivalent, 0 unknown.
- Split dağılımı: train 60, dev 30, test 30; family/duplicate/hash cross-split sızıntısı 0.
- 228 eşdeğer kontrat vakası ve 48 hard-negative karşı örneği dahil 276 kontrollü vaka çalıştırıldı; 276 geçti, 0 başarısız.
- Raw ve normalized AST ile yöntem başına 2.856 gerçek skor hesaplandı ve full ranking JSONL dosyaları üretildi.
- General relevance ve strict equivalence metrikleri ayrı; NDCG sırasıyla graded ve binary olarak uygulandı.
- Tek komutlu pipeline eklendi. Embedding modeli kullanılmadı.

### Gerçek AST sonuçları

| Yöntem | Mod | P@1 | R@5 | MRR | NDCG@5 |
|---|---|---:|---:|---:|---:|
| Raw AST | General | 0,5833 | 0,2222 | 0,6599 | 0,2680 |
| Raw AST | Strict | 0,0417 | 0,1458 | 0,1693 | 0,1076 |
| Normalized AST | General | 0,5417 | 0,1944 | 0,6354 | 0,2032 |
| Normalized AST | Strict | 0,0000 | 0,0625 | 0,0801 | 0,0337 |

Strict top-1 false-positive sayısı raw için 23/24, normalized için 24/24'tür. Bu sonuç AST baseline'ın semantik eşdeğerlik sonucu olarak kullanılamayacağını doğrular.

### Çalıştırılan komutlar ve doğrulama

```powershell
$env:PYTHONPATH='src'
python -m codematch.experiment02_expanded_pipeline
python -m codematch.dataset datasets/experiment_02/expanded_v1
python -m pytest -q
```

- Pipeline: passed, toplam 1,1652 s.
- Dataset: 120 function, 24 query, 2.856 qrel; error 0, warning 0.
- Pytest: **39 passed in 1.51s**.
- Experiment 01 source/data/result hash'leri otomatik testte korundu.
- Ayrıntılı rapor: `docs/EXPERIMENT_02_EXPANDED_DATASET_FINAL_REPORT.md`.

### Sonraki görev

`EMB-001` fake adapter testleriyle uygulanacak. Bu tamamlanmadan model indirilmeyecek. İlk gerçek embedding koşusu aynı 24×119 pool ve aynı strict/general değerlendirme politikası üzerinde çalışacak; AST artifact'leri yeniden etiketlenmeyecek.

## 2026-11-01 — Experiment 03: İlk Gerçek Embedding Retrieval

### Tamamlanan geliştirmeler

- Modelden bağımsız `EmbeddingAdapter`, finite/shape/L2 sözleşmesi ve exact cosine motoru eklendi.
- Dataset/model fingerprint'li, SHA-256 doğrulamalı NPZ embedding cache geliştirildi.
- Fake adapter yalnız sekiz yazılım testinde kullanıldı; deney sonucuna dahil edilmedi.
- `Salesforce/codet5p-110m-embedding` commit `d9f3a534af4252f04b10cd9f78e05037542d10f6` sabitlendi.
- 441.447.711 baytlık model snapshot'ı indirildi ve 11 artifact ayrı hash'lendi.
- `trust_remote_code=True` yalnız incelenen yerel snapshot için kullanıldı; iki custom-code dosyasında tehlikeli/dinamik çağrı bulunmadı.
- `HF_HOME` ve `HF_MODULES_CACHE` import öncesinde proje içindeki `.runtime_cache/huggingface` dizinine yönlendirildi.
- Gerçek CPU smoke testi 256 boyut, norm=1, finite ve batch/single farkı `6,71e-08` ile geçti.
- 120 fonksiyon 18,5371 saniyede gerçek embedding'e dönüştürüldü; truncation 0/120.
- 24 sorgu için 119 adayın tamamı exact cosine ile sıralandı; toplam 2.856 karşılaştırma.
- All/train/dev/test için general relevance ve strict equivalence sonuçları üretildi.
- Raw AST, Normalized AST ve CodeT5+ aynı pool üzerinde karşılaştırıldı.

### Gerçek sonuç özeti

| Yöntem | Mod | P@1 | R@5 | MRR | NDCG@5 | Strict top-1 |
|---|---|---:|---:|---:|---:|---:|
| Raw AST | General | 0,5833 | 0,2222 | 0,6599 | 0,2680 | — |
| Raw AST | Strict | 0,0417 | 0,1458 | 0,1693 | 0,1076 | 1/24 |
| Normalized AST | General | 0,5417 | 0,1944 | 0,6354 | 0,2032 | — |
| Normalized AST | Strict | 0,0000 | 0,0625 | 0,0801 | 0,0337 | 0/24 |
| CodeT5+ | General | 1,0000 | 0,4861 | 1,0000 | 0,8847 | — |
| CodeT5+ | Strict | 0,7083 | 0,9792 | 0,8368 | 0,8598 | 17/24 |

- Dev strict P@1: 0,8333; test strict P@1: 0,5000.
- Test split ayar veya threshold seçimi için kullanılmadı.
- Strict top-1 false positive: 7/24.
- Equivalent top-5 false negative: 1/48 (`sum_values_while`, rank 6).
- Ortalama cached search+sort latency: 1,2673 ms; p95: 1,5379 ms.
- İlk cache-miss pipeline: 41,8007 s.

### Test ve artifact sonucu

- Pytest: **51 passed in 23.94s**.
- Model weight SHA-256: `097d1bd8c5df11eb82aa5b750d208eee17d570babf94c77158279dc992c6829b`.
- Embedding cache SHA-256: `abdecca8632288c06f42359ab50aef2bddd4cc5e53e5fb264c370a9742f85789`.
- Experiment 01 ve frozen expanded-v1 hash kontrolleri geçti.
- Final rapor: `docs/EXPERIMENT_03_EMBEDDING_FINAL_REPORT.md`.

### Sonraki görev

Strict hataları hedeflemek için operator, exception/return ve side-effect özellikleri geliştirilecek; embedding-only sonucu dondurulmuş baseline olarak korunacak. Hibrit ağırlık/RRF seçimi yalnız dev split'te yapılacak. İkinci model olarak UniXcoder aynı frozen protokolde ayrıca değerlendirilecek.

## 2026-10-29 — Phase 00: Project Audit & Master Planning

### Yapılan işler

- `codematch-lab` repository içeriği envanterlendi. Çalışma dizininde `.git` bulunmadığı doğrulandı.
- Parser, extractor, normalizer, iki AST similarity metriği, experiment runner, dört test modülü, veri kümesi ve önceki sonuçlar kaynak koddan incelendi.
- Deney 01 çalıştırıldı; mevcut 13 çiftin CSV/Markdown sonuçları yeniden üretildi.
- Yanlış pozitif mekanizması formülle doğrulandı: 17 düğümlü aynı iskelette tek operator farkı, normalize Dice skorunu yalnız `1/17` etkileyerek 0,9412 bırakıyor.
- Yanlış negatif mekanizması doğrulandı: `_matched_weight` ebeveyn etiketi farklıysa alt ağaca 0 veriyor; farklı control-flow/builtin yapıları büyük kayıp alıyor.
- “Normalizasyon skoru düşürüyor” gözleminin confounded olduğu saptandı: raw yöntem node-type sequence, normalized yöntem label+hierarchy kullanıyor; temsil ve metrik aynı anda değişiyor.
- CodeBERT, GraphCodeBERT, UniXcoder, CodeT5/CodeT5+, CodeXEmbed için resmi yayın/repository/model kartları tarandı.
- Embedding-first + AST-supported hedef mimari, zorunlu Adaptive Function Library, EXP-02 protokolü, backlog, karar ve risk kayıtları hazırlandı.

### Değiştirilen/oluşturulan dosyalar

- `docs/MASTER_PLAN.md`
- `docs/ARCHITECTURE.md`
- `docs/RESEARCH_ROADMAP.md`
- `docs/EMBEDDING_MODEL_RESEARCH.md`
- `docs/EXPERIMENT_PLAN.md`
- `docs/TECHNICAL_DECISIONS.md`
- `docs/PROJECT_BACKLOG.md`
- `docs/RISKS_AND_LIMITATIONS.md`
- `docs/PROGRESS.md`
- `results/experiment_01.csv` ve `results/experiment_01_report.md`, mevcut runner tarafından yeniden yazıldı; skor içeriği yeniden üretildi.

Yeni embedding motoru, hybrid ranker veya büyük özellik eklenmedi.

### Çalıştırılan testler ve komutlar

```powershell
$env:PYTHONPATH='src'
python -m pytest -q
python -m codematch.experiment
```

### Gerçek ölçüm sonuçları

- Ortamda görülen Python: 3.11.9.
- Pytest: **11 passed in 1.17s**.
- Belge bütünlüğü kontrolünden sonraki ikinci pytest doğrulaması: **11 passed in 0.08s** (warm cache; performans kıyası değildir).
- Deney runner toplam süreç süresi (pytest ile aynı shell çağrısı dahil): 4,4s; bu değer yalnız araç wall time'ıdır, model benchmark değildir.
- 13/13 çift sonucu mevcut rapor değerleriyle yeniden üretildi.

| İlişki | n | Raw AST ortalama | Normalize AST ortalama |
|---|---:|---:|---:|
| Equivalent | 7 | 0,7580 | 0,6605 |
| Similar but not equivalent | 4 | 0,8246 | 0,8161 |
| Different | 2 | 0,5201 | 0,4549 |

Kritik örnekler:

| Çift | Etiket | Raw | Normalize | Gözlem |
|---|---|---:|---:|---|
| `add` / `subtract` | related, non-equivalent | 0,9412 | 0,9412 | false-positive riski |
| `sum_builtin` / `sum_loop` | equivalent | 0,5217 | 0,4783 | farklı algoritma false-negative riski |
| `linear_search` / `linear_search_while` | equivalent | 0,7708 | 0,3333 | parent/hierarchy cezası |
| `max_builtin` / `max_loop` | equivalent | 0,3750 | 0,3438 | builtin vs loop farkı |

### Karşılaşılan problemler

- Repository Git repository'si değil; `git status/log` ile geçmiş denetlenemedi.
- Sistem güvenlik politikası CPU/RAM/GPU sorgusuna erişimi reddetti; `nvidia-smi` de mevcut değildi. Bu nedenle model bellek/gecikme değerleri ölçülmüş yerel sonuç olarak yazılmadı.
- Terminal ilk attachment gösteriminde Türkçe metni mojibake olarak sundu; kaynak dosyalar `rg`/Python çalıştırmasında UTF-8 içerik ve Türkçe çıktı üretti. Yeni belgeler UTF-8 yazıldı.
- CodeT5+ resmi retrieval sonucu ağırlıkla text-to-code'dur; code-to-code uygunluğu henüz ölçülmedi.
- CodeXEmbed 400M model kartı CC-BY-NC-4.0; Experiment 02'ye katılımı lisans kapısına bağlıdır.

### Kararlar

- İlk düşük maliyetli adapter adayı `Salesforce/codet5p-110m-embedding`; kazanan model ilan edilmedi.
- Model B `microsoft/unixcoder-base`; Model C lisans/kaynak uygunsa `Salesforce/SFR-Embedding-Code-400M_R`.
- Mevcut AST metrikleri değiştirilmeyecek; baseline ID'leri olarak korunacak.
- Model implementasyonundan önce veri/split/manifest şemaları geliştirilecek.

### Sonraki görev

`DAT-001` + `DAT-002`: `FunctionRecord` ve EXP-02 query/qrel JSONL şemalarını, validator'ı ve unit testleri uygulamak. Ardından `DAT-003` ile mevcut 20 fonksiyon ve 13 çift yeni deney altyapısına aktarılacak. Bu görev tamamlanmadan model indirme veya hybrid engine geliştirme başlamayacak.

## 2026-11-24 — Experiment 06A

Behavioral v1.5 pilotunda 8 kayıtlı çift, 91 üretilen ve 86 yürütülen vaka incelendi; 6 çiftte 50 gerçek karşı örnek bulundu. Pozitif eğitim çifti 0, manuel inceleme 2, split normalize-kaynak çakışması 4 ve train triplet 0. Ayrıntı: `EXPERIMENT_06A_BEHAVIORAL_RELIABILITY_FINAL_REPORT.md`. Fine-tuning yapılmadı.
