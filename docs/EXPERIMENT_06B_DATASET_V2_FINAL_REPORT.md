# Experiment 06B — Dataset v2 Expansion, Integrity, Behavioral Evidence & Contrastive Training Readiness

**Tarih:** 2026-12-11  
**Deney Kimliği:** `experiment_06b_dataset_v2_integrity`  
**Veri Kümesi Revision:** `expanded_v2` (`codematch_experiment_06b_expanded_v2`)  
**Fine-Tuning Hazırlık Durumu:** `fine_tuning_ready = false` *(CodeT5+ modeli fine-tune edilmedi)*  
**Genel Durum:** `completed` (veri kümesi genişletme, bütünlük, davranışsal yürütme, sonlu-domain biçimsel doğrulama, donmuş CodeT5+ hard-negative mining ve contrastive export tamamlandı; çok-alanlı bağımsız insan incelemesi bekleniyor)

---

## 1. Executive Summary

Experiment 06B kapsamında CodeMatch'in frozen `expanded_v1` (120 fonksiyon, 24 aile) veri kümesine ve Experiment 01–06A artifact'lerine hiç dokunulmadan yeni, ayrı ve deterministik **`datasets/experiment_06b/expanded_v2/`** revision'ı oluşturuldu. Yeni veri kümesi 20 uygulama alanına yayılan **600 fonksiyon** (120 devralınan + 480 `controlled_synthetic`; 0 doğrulanmış harici açık kaynak), **117 benzersiz işlev ailesi** ve **286 benzersiz algoritma stratejisi** içerir.

Experiment 06A'da tespit edilen **4 normalize kaynak split çakışması** incelenmiş, ek olarak Tree-sitter alpha-normalizasyonu ile 5. gizli bir alpha-renaming çakışması (`unique_order_dict` / `unique_characters`) ve 24 cross-family near-clone kümesi tespit edilmiştir. Union-Find connected-component split stratejisi ile bu kümeler tek split bileşenlerinde toplanmış ve 7-yönlü sızıntı denetiminde **0 split sızıntısı** (`split_leakage_count = 0`) doğrulanmıştır (`train = 417` / 82 aile, `dev = 94` / 18 aile, `test = 89` / 17 aile).

Default-deny `DatasetV2FixtureRegistry` ve batch destekli kısa ömürlü subprocess worker (`behavioral_worker_v2.py`) ile **809 fonksiyon çifti** üzerinde **5.502 vaka** üretilmiş, **5.326 vaka** yürütülmüş ve **2.189 gerçek ortak-domain karşı örnek** kaydedilmiştir. Donmuş `Salesforce/codet5p-110m-embedding` (`d9f3a534af4252f04b10cd9f78e05037542d10f6`) modeliyle yalnız `train` ve `dev` split'leri içinde izole hard-negative mining yapılarak **323** CodeT5+ kaynaklı (146'sı cross-family) olmak üzere toplam **375 doğrulanmış negatif çift** elde edilmiştir.

Pozitif tarafta **hiçbir LLM/otomatik değerlendirme bağımsız insan onayı olarak işaretlenmemiştir** (`manually_reviewed_positive_count = 0`). 227 sınırsız-domain uyumlu çift `positive_review_queue.jsonl` inceleme kuyruğunda bırakılmış; buna karşılık dar ve kesin sonlu domain'e sahip 10 ailede 22 çift gerçek worker ile %100 tüketici olarak doğrulanarak ayrı `formal_exhaustive_domain_proof` kanıtı üretilmiştir. Bu kanıtlardan sıfır sızıntıyla **26 train** (6 aile) ve **8 dev** (2 aile) contrastive triplet dışa aktarılmış; ancak çok-alanlı bağımsız insan incelemesi ve `>= 50` eğitim ailesi şartı karşılanmadığından **`fine_tuning_ready = false`** olarak raporlanmıştır. Tüm regresyon testleri (**100 passed**) ve dondurulmuş **102/102** eski artifact SHA-256 doğrulaması (**0 değişen**) başarıyla geçmiştir.

---

## 2. Başlangıç Sistemi ve Veri Kümesi

Göreve başlanırken repository audit edildi ve başlangıç referansı doğrulandı:

* **Önceki Deneyler:** Experiment 01–05 ve Experiment 06A kaynak modülleri, veri kümeleri, embedding cache'leri ve raporları mevcuttu.
* **Experiment 06A Başlangıç Referansı (`expanded_v1`):**
  * 120 fonksiyon, 24 işlev ailesi, 24 query, 2.856 qrel
  * 8 incelenmiş çift, 91 üretilen vaka, 86 çalıştırılan vaka, 50 gerçek karşı örnek
  * 6 negatif çift, 2 manuel inceleme bekleyen pozitif aday, 0 pozitif eğitim çifti, 0 contrastive triplet
  * 4 normalize kaynak split çakışması
* **Başlangıç Regresyonu:** `.venv-recovery\Scripts\python.exe -m pytest -q` ile başlangıçta **90 passed** (88 non-model + 2 gerçek CodeT5+ model testi) doğrulandı.
* **Başlangıç SHA-256 Anlık Görüntüsü:** `datasets/`, `results/` ve `models/` altındaki toplam **102 mevcut dosya** göreve başlamadan önce SHA-256 ile kaydedildi.

---

## 3. Experiment 06A'dan Devralınan Sorunlar

1. **Dört Normalize Kaynak Split Çakışması:** `expanded_v1` aile düzeyinde ayrık olsa da farklı ailelerdeki hard-negative ve equivalent fonksiyonlar arasında aynı gövdeli fonksiyonlar train/dev/test sınırını aşıyordu.
2. **Gizli Alpha-Renaming ve Near-Clone Körlüğü:** Experiment 06A'nın `normalized_source_hash` fonksiyonu yalnızca `def` adını normalize ediyordu; parametre/yerel değişken adları değiştiğinde (`values` → `text`) oluşan alpha-renamed kopyaları yakalamıyordu.
3. **Sıfır Pozitif Eğitim Kanıtı ve İnceleme Altyapısı Eksikliği:** `compatible_on_tested_inputs` için yapılandırılmış inceleme kuyruğu, harici insan hakem doğrulaması ve dar sonlu-domain biçimsel doğrulayıcısı yoktu.
4. **Sınırlı Ölçek ve Tekil Subprocess Maliyeti:** 24 aile / 120 fonksiyon, contrastive fine-tuning ve alan çeşitliliği için yetersizdi; ayrıca vaka başına ayrı Windows subprocess açmak 86 vakada ~40 sn sürüyordu.
5. **Hard-Negative Mining Eksikliği:** Donmuş CodeT5+ embedding alanından semantik olarak yakın ancak davranışsal olarak farklı cross-family hard-negative seçen split-izole bir hat yoktu.

---

## 4. Dataset v2 Mimarisi

Yeni veri kümesi ayrı revision olarak **`datasets/experiment_06b/expanded_v2/`** altında oluşturuldu. Eski `codematch.dataset.load_validated_dataset` ve `validate_dataset` arayüzleriyle tam geriye dönük uyumlu kalırken v2 alanlarını yapılandırılmış ek dosyalarda taşır:

| Dosya | Açıklama |
|---|---|
| `functions.py` | 600 fonksiyonun deterministik, denetlenebilir Python kaynak modülü |
| `corpus.jsonl` | `FunctionRecord` uyumlu + v2 metadata (`semantic_task`, `algorithm_strategy`, `domain_kind`, `source_type`, `repository_provenance`, `normalized_source_sha256`, `alpha_normalized_ast_sha256`, `review_status`, `execution_eligibility`, `dataset_revision`) |
| `queries.jsonl` | Her işlev ailesinin `equivalent_1` çapası için 117 `QueryRecord` |
| `qrels.jsonl` | Behavioral kanıttan ayrı tutulan 4.631 `QrelRecord` (tam aile-içi + tam alan-içi + seeded cross-domain) |
| `contracts.jsonl` | 600 fonksiyon için yapılandırılmış input/output/exception/mutation ve sonlu-domain sözleşmeleri |
| `contract_cases.jsonl` | Her fonksiyon için normal/boundary/exception veya hard-negative karşı örnek vakaları |
| `function_families.jsonl` | 117 ailenin alan, split, algoritma stratejileri ve sonlu-domain özeti |
| `source_manifest.jsonl` | 600 fonksiyonun kaynak türü, SPDX lisansı, provenance ve üçlü SHA-256 özeti |
| `review_records.jsonl` | Başlangıç `unreviewed` pozitif aday çift kayıtları |
| `split_manifest.json` | Connected-component split haritası, 06A çakışma çözümü ve sızıntı raporu |
| `quarantine.jsonl` | Karantinaya alınan 5 eski duplikasyon takma adı kaydı |
| `dataset_manifest.json` & `manifest.json` | Sayımlar, alan/split dağılımları ve tüm artifact SHA-256 doğrulama özetleri |

---

## 5. Eski Veri Bütünlüğünün Korunması

* `datasets/experiment_01/`, `datasets/experiment_02/expanded_v1/`, `results/experiment_01..06a*` ve `models/` dizinlerindeki **hiçbir dosya değiştirilmedi**.
* Experiment 01–06A Python modüllerinin davranışı ve imzaları bozulmadı; v2 bileşenleri ayrı, temiz modüller olarak eklendi.
* Görev sonunda başlangıçta kaydedilen **102/102** dondurulmuş dosyanın SHA-256 özetleri yeniden hesaplandı: **102 unchanged, 0 changed, 0 missing**.

---

## 6. Dört Split Çakışmasının Kök Nedenleri (ve Keşfedilen 5. Gizli Çakışma)

`codematch.dataset_v2_integrity.audit_expanded_v1_collisions` ile `expanded_v1` kaynakları, AST düğümleri ve Tree-sitter alpha-normalizasyonu incelendi:

| # | Çift | Eski Aileler | Eski Splitler | Kök Neden & Sınıflandırma | `expanded_v2` Çözümü |
|---|---|---|---|---|---|
| 1 | `any_occurrence` vs `contains_target` | `search.count_occurrences` / `search.first_index` | `train` / `dev` | `shared_implementation_function_name_only_duplicate` (`return target in values`; gövde birebir aynı) | Connected component `cc:6f2b6bd1654a` içinde `dev`'de birleştirildi; `any_occurrence` karantinaya alındı |
| 2 | `reverse_text` vs `reversed_text_value` | `string.normalize_whitespace` / `string.palindrome_exact` | `train` / `test` | `shared_implementation_function_name_only_duplicate` (`return text[::-1]`; gövde birebir aynı) | Connected component `cc:3f636260740e` içinde `test`'te birleştirildi; `reversed_text_value` karantinaya alındı |
| 3 | `min_instead_of_max` vs `min_values_builtin` | `minmax.max_values` / `minmax.min_values` | `train` / `test` | `shared_implementation_function_name_only_duplicate` (`min(values)` hard-negative olarak karşı aileden kopyalanmış) | Connected component `cc:2902f5556ed0` içinde `train`'de birleştirildi; `min_instead_of_max` karantinaya alındı |
| 4 | `max_instead_of_min` vs `max_values_builtin` | `minmax.min_values` / `minmax.max_values` | `test` / `train` | `shared_implementation_function_name_only_duplicate` (`max(values)` hard-negative olarak karşı aileden kopyalanmış) | Connected component `cc:2902f5556ed0` içinde `train`'de birleştirildi; `max_instead_of_min` karantinaya alındı |
| 5 *(Yeni Bulgu)* | `unique_order_dict` vs `unique_characters` | `sorting.unique_preserve_order` / `frequency.character_counts` | `dev` / `train` | `alpha_renamed_duplicate` (`return list(dict.fromkeys(VAR_0))`; 06A hash'inin kaçırdığı parametre yeniden adlandırması) | Connected component `cc:5d0b75588c4a` içinde `train`'de birleştirildi; `unique_characters` karantinaya alındı |

Bu incelemede **false-positive hash collision** gözlenmedi; 5 çiftin tamamı gerçekten aynı gövde veya alpha-eşdeğer gövdeye sahiptir.

---

## 7. Veri Genişletme Stratejisi

Genişletme sürecinde nicelik değil **algoritmik çeşitlilik, sözleşme açıklığı ve doğrulanabilir karşı örnek kalitesi** esas alındı:

* `expanded_v1`'den **24 aile / 120 fonksiyon** okuma-amaçlı köprü (`dataset_v2_legacy_bridge.py`) ile v2 şemasına aktarıldı.
* 20 alanın tamamında **93 yeni kontrollü sentetik işlev ailesi (480 yeni fonksiyon)** geliştirildi (`dataset_v2_catalog_core.py` ve `dataset_v2_catalog_advanced.py`).
* Yeni eklenen 480 fonksiyon arasında **0 exact duplicate**, **0 yeni normalized collision** ve **0 yeni alpha-renamed collision** vardır.
* Aile büyüklükleri yapay olarak tek bir sayıya zorlanmadı; aile başına 3–4 farklı algoritmik implementasyon (ortalama **3,1282 implementasyon/aile**) ve 2 davranışsal hard-negative (toplam 5–6 fonksiyon/aile) oluşturuldu.

---

## 8. Yeni Fonksiyonların Kaynakları

Kural 3 ve Kural 9 gereği sahte açık kaynak repository, uydurma commit SHA veya belirsiz lisans üretilmedi:

| Kaynak Türü (`source_type`) | Fonksiyon Sayısı | Lisans (`license_spdx`) | Açıklama |
|---|---:|---|---|
| `carried_from_expanded_v1` | 120 | `LicenseRef-CodeMatch-Research-Fixture` | `datasets/experiment_02/expanded_v1/functions.py` üzerinden SHA-bağlı devir |
| `controlled_synthetic` | 480 | `LicenseRef-CodeMatch-Controlled-Synthetic` | `dataset_v2_catalog_core.py` ve `dataset_v2_catalog_advanced.py` içinde açık sözleşmelerle üretilen özgün algoritmik varyasyonlar |
| `verified_open_source` | **0** | — | Çevrimdışı yürütme ortamında doğrulanabilir harici repo klonlama/lisans/OS-sandbox denetimi yapılmadığı için dürüstçe 0 bırakıldı |

Harici açık kaynak alımı için `validate_source_provenance` ve `validate_license_spdx` doğrulama kapıları kodda uygulanmış ve otomatik birim testleriyle (40 karakterlik commit SHA, SPDX beyaz liste, eksik metadata reddi) test edilmiştir.

---

## 9. İşlev Ailesi Tasarımı

Toplam **117 işlev ailesi** (24 devralınan + 93 yeni) 20 alanın tamamına dengeli biçimde dağıtıldı (alan başına 5–8 aile):

* Her ailede en az 2, çoğunlukla 3–4 farklı algoritma stratejisi bulunur (ör. `binary_search_iterative` / `binary_search_recursive` / `early_stop_linear_scan` / `half_open_bisect`; `bfs_queue` / `dfs_stack` / `dfs_recursive` / `frontier_set_expansion`; `dynamic_programming_kadane` / `prefix_min_difference` / `nested_bruteforce`).
* Her ailede en az 2 gerçek karşı örnekli hard-negative vardır (boundary hatası, off-by-one, yön terslenmesi, tip farkı, yan etki/in-place mutation, exception yerine sentinel, tie-breaking hatası, yanlış istatistiksel payda vb.).
* 10 aile kesin sonlu beyan edilmiş domain'e sahiptir (`parsing.hex_digit_value` [22], `parsing.ascii_digit_to_int` [10], `parsing.roman_symbol_value` [7], `comb.small_catalan_0_to_10` [11], `date.days_in_month` [24], `date.month_to_quarter` [12], `date.is_weekend_weekday` [7], `enc.nibble_to_hex_char` [16], `util.score_to_letter_grade` [101], `util.digit_to_english_word` [10]).

---

## 10. Semantic Task ve Algorithm Strategy Ayrımı

* **`family_id`:** Fonksiyonun benchmark içinde hangi sorgu ailesine karşı değerlendirildiğini gösterir.
* **`semantic_task`:** Fonksiyonun gerçekte ne iş yaptığını gösterir. Eşdeğer implementasyonlarda `semantic_task == family_id`, hard-negative kayıtlarda ise `semantic_task != family_id` olarak tutulur (ör. `min_instead_of_max` için `family_id = minmax.max_values`, `semantic_task = minmax.min_values`; `sum_values_fast` için `semantic_task = numeric.product_values`).
* Bu ayrım sayesinde toplam **234 family-label / semantic-task ayrışması** açıkça belgelenmiştir; hiçbir fonksiyon yalnızca adına göre etiketlenmemiştir.
* **`algorithm_strategy`:** Veri kümesinde **286 benzersiz algoritma stratejisi** etiketi kayıtlıdır (ör. `builtin_aggregation`, `two_pointer`, `sliding_window`, `dynamic_programming_kadane`, `kahn_indegree_peeling`, `dfs_three_color_recursive`, `binary_exponentiation`, `three_reversals`, `horner_shift_loop`).

---

## 11. Sözleşme Tasarımı

Her fonksiyonun `contracts.jsonl` içinde makine tarafından okunabilen 6 temel sözleşme bileşeni vardır:

1. `domain_kind`: Yapılandırılmış girdi tipi/kısıtı (`int_list`, `int_list_nonempty`, `two_sorted_int_lists`, `square_int_matrix`, `graph_adj_and_two_nodes`, `binary_tree_dict`, `finite_month_and_leap`, vb.).
2. `input_contract`: İnsan tarafından okunabilir girdi alanı ve ön koşullar.
3. `output_contract`: Beklenen dönüş türü, semantiği ve uç durum davranışı.
4. `assumptions`: Sıralama, büyük/küçük harf duyarlılığı, sayısal aritmetik varsayımları.
5. `exception_contract`: Geçersiz/sınır girdilerde beklenen exception tipi (ör. `ValueError`, `KeyError`).
6. `mutation_contract`: Çağırana ait argümanların değiştirilip değiştirilmeyeceği (yan etki hard-negative'lerinde açıkça mutasyon belirtilir).

---

## 12. Positive Evidence Review

`src/codematch/positive_evidence_review.py` ile pozitif kanıtlar üç sıkı katmana ayrıldı:

1. **Bağımsız İnsan İncelemesi (`independent_human_review`):** Harici hakem kaydı gerektirir; kaynak kod SHA-256 hash eşleşmesi doğrulanır ve `codex`/`llm`/`gpt`/`claude`/`gemini`/`auto` kimlikleri kod düzeyinde reddedilir. Bu deneyde bağımsız insan incelemesi yürütülmediği için **`manually_reviewed_positive_count = 0`** ve tüm kayıtlarda **`independently_reviewed_contract = false`** olarak korunmuştur.
2. **Dar Sonlu-Domain Biçimsel Doğrulama (`formal_exhaustive_domain_proof`):** `FiniteDomainFormalVerifier`, yalnızca `ContractSpec.is_finite_domain == True` olan 10 ailede beyan edilmiş domain'in **%100'ünü** gerçek `behavioral_worker_v2` sürecinde tüketici olarak çalıştırır. Toplam **22 çift** (tüm 10 sonlu-domain ailesinin tüm implementasyon çiftleri) %100 domain kapsama ve 0 fark ile biçimsel olarak doğrulandı. Bu kanıt türü `independently_reviewed_contract = false` tutularak insan incelemesinden açıkça ayrıldı.
3. **İnceleme Kuyruğu (`positive_review_queue.jsonl`):** Sınırsız domain'lerde tüm davranışsal testlerden geçen **227 çift** (`compatible_on_tested_inputs`) otomatik pozitif kabul edilmedi; `review_decision = "needs_additional_evidence"` statüsüyle insan inceleme kuyruğuna alındı.

---

## 13. Behavioral Engine Entegrasyonu

* **`DatasetV2FixtureRegistry` (`behavioral_v2.py`):** Yalnız sabit `datasets/experiment_06b/expanded_v2/functions.py` yolunu kabul eder, `dataset_manifest.json` SHA-256 ve kayıt bazlı `content_sha256` kontrolü yapar. Karantinadaki 5 fonksiyonu (`any_occurrence`, `reversed_text_value`, `min_instead_of_max`, `max_instead_of_min`, `unique_characters`) ve onaylanmamış harici kodları **default-deny** olarak reddeder.
* **`BehavioralRunnerV2` & `behavioral_worker_v2.py`:** Kısa ömürlü subprocess sınırında `batch_size = 64` ve `timeout_seconds = 8.0` ile çalışır; batch hatası/timeout durumunda tekil vaka izolasyonuna düşer. Worker içinde AST `Import`/`ImportFrom`/`Global`/`Nonlocal`/`ClassDef`/`AsyncFunctionDef` düğümleri yasaktır ve yalnız saf `_SAFE_BUILTINS_V2` açıktır. Worker **OS sandbox olarak tanımlanmaz** (`worker_is_os_sandbox = false`).
* **Ölçülen Yürütme:** 483 aile-içi çift + 326 CodeT5+ mining çifti = **809 çift**, **5.502 üretilen vaka**, **5.326 yürütülen vaka**, **5 blocked çift** (tamamı karantinadaki 5 eski takma ad), **0 worker hatası**, **0 timeout**. Behavioral + formal doğrulama süresi: **51,868 sn**.

---

## 14. Gerçek Karşı Örnekler

Toplam **2.189 doğrulanmış ortak-domain karşı örnek** (`valid_shared_domain` üzerinde gerçek `return_value`, `return_type`, `exception_type`, `execution_status` veya `input_mutation` farkı) `behavioral_evidence.jsonl` ve `verified_negative_pairs.jsonl` dosyalarına kaydedildi. Gerçek worker gözlemlerinden örnekler:

| Sorgu Fonksiyonu | Aday Fonksiyon | Gerçek Girdi | Gözlemlenen Fark Türü |
|---|---|---|---|
| `sum_values_builtin` | `sum_values_fast` | `[2, 3]` | `return_value` (`5` vs `6`) |
| `ascending_copy_sorted` | `ascending_in_place` | `[3, 1, 2]` | `input_mutation`, `observable_input_state` |
| `leaf_count_rec` | `tree_count_rec` | `{val:1, left:{val:2}, right:{val:3}}` | `return_value` (`2` vs `3`) |
| `max_values_builtin` | `min_values_builtin` | `[3, 1, 7, 7]` | `return_value` (`7` vs `1`) |
| `cumulative_max_for` | `max_values_for` | `[3, 1, 4, 2]` | `return_type` (`list` vs `int`) |
| `average_values_builtin` | `sum_values_builtin` | `[2, 4, 6]` | `return_type` (`float` vs `int`) |
| `score_grade_branches` | `score_grade_strict` | `90` | `return_value` (`'A'` vs `'B'`) |
| `catalan_dp` | `catalan_shifted_plus_one` | `2` | `return_value` (`2` vs `5`) |

---

## 15. CodeT5+ ile Hard-Negative Mining

* **Model:** Dondurulmuş `Salesforce/codet5p-110m-embedding`, commit `d9f3a534af4252f04b10cd9f78e05037542d10f6`, CPU / `float32`, 256 boyut, `smoke_test_passed = true`, `codet5p_fine_tuned = false`.
* **Sıkı Split İzolasyonu:**
  * `train` mining yalnız `split == "train"` içindeki **417** fonksiyonu indeksledi; 271 sözleşme-uyumlu komşu aday çiftini worker'da test etti ve **270 doğrulanmış hard-negative** (bunların **128**'i cross-family) buldu.
  * `dev` mining yalnız `split == "dev"` içindeki **94** fonksiyonu indeksledi; 55 aday çiftini worker'da test etti ve **53 doğrulanmış hard-negative** (bunların **18**'i cross-family) buldu.
  * **`test` split'i (89 fonksiyon) hiçbir aşamada indekslenmedi, kodlanmadı ve mining havuzuna alınmadı.**
* **Öne Çıkan Gerçek Cross-Family Hard-Negative'ler (Train Split):**
  * `leaf_count_rec` vs `tree_count_rec`: `cosine = 0,939369` (Rank 1) — `return_value` farkı
  * `max_values_builtin` vs `min_values_builtin`: `cosine = 0,898242` (Rank 1) — `return_value` farkı
  * `tree_count_rec` vs `internal_node_count_rec`: `cosine = 0,886349` (Rank 2) — `return_value` farkı
  * `tree_count_rec` vs `tree_sum_rec`: `cosine = 0,865230` (Rank 3) — `return_value` farkı
  * `cumulative_max_for` vs `max_values_for`: `cosine = 0,857122` (Rank 3) — `return_type` farkı
  * `average_values_builtin` vs `sum_values_builtin`: `cosine = 0,842646` (Rank 1) — `return_type` farkı

Bu sonuçlar, dondurulmuş CodeT5+ modelinin semantik olarak neredeyse özdeş gördüğü (`cos > 0,84–0,94`) fakat davranışsal olarak tamamen farklı olan yüksek kaliteli hard-negative çiftlerin gerçek worker kanıtıyla otomatik çıkarılabildiğini gösterdi.

---

## 16. Duplicate ve Near-Clone Analizi

`detect_duplicate_and_near_clone_clusters` (Tree-sitter normalize AST Dice `>= 0,90` ön filtre + tam sıralı ağaç hizalama `structural_similarity >= 0,90`) sonuçları:

* **Exact duplicate kümesi:** `0`
* **Normalized-source collision kümesi (`def` adı hariç özdeş AST):** `4` (tamamı `expanded_v1`'den miras kalan 4 çakışma)
* **Alpha-renamed duplicate kümesi (parametre/yerel ad hariç özdeş Tree-sitter AST):** `5` (yukarıdaki 4 + `unique_order_dict` / `unique_characters`)
* **Cross-family near-clone kümesi (`>= 0,90`):** `24` küme, `31` çift
* Tüm bu kümeler `duplicate_clusters.jsonl` içinde kaydedildi ve split ataması sırasında tek connected component içinde kilitlendi.

---

## 17. Train/Dev/Test Split Oluşturma

`build_connected_component_splits` (`seed = 1506`, hedef `70 / 15 / 15`), `family_id`, `duplicate_group_id`, `content_sha256`, `normalized_source_sha256`, `alpha_normalized_ast_sha256`, `near_clone_cluster` ve harici provenance bağlarının tamamı üzerinden Union-Find connected component'larını kurdu:

| Split | Fonksiyon Sayısı | Oran | Aile Sayısı | Sonlu-Domain Aile Sayısı |
|---|---:|---:|---:|---:|
| `train` | 417 | %69,50 | 82 | 6 |
| `dev` | 94 | %15,67 | 18 | 2 |
| `test` | 89 | %14,83 | 17 | 2 |
| **Toplam** | **600** | **%100,00** | **117** | **10** |

Zincirleme bağlantıları bulunan **12 çok-aileli connected component** oluştu (ör. `cc:2902f5556ed0` [`minmax.max_values`, `minmax.min_values`] → `train`; `cc:6f2b6bd1654a` [`search.count_occurrences`, `search.first_index`, `search.lower_bound_index`] → `dev`; `cc:3f636260740e` [`string.normalize_whitespace`, `string.palindrome_exact`, `text.camel_to_snake`] → `test`; `cc:5d0b75588c4a` [10 bağlantılı aile, 51 fonksiyon] → `train`).

---

## 18. Leakage Denetimi

7-yönlü `audit_v2_leakage` denetimi hem split sonrası hem de contrastive triplet export sonrasında çalıştırıldı (`results/experiment_06b_dataset_v2_integrity/leakage_report.json`):

| Denetim Kategorisi | İhlal Sayısı |
|---|---:|
| Exact duplicate leakage | **0** |
| Normalized-source leakage | **0** |
| Alpha-renamed duplicate leakage | **0** |
| Near-clone leakage (`>= 0,90`) | **0** |
| Family leakage | **0** |
| External repository provenance leakage | **0** |
| Triplet split / test-set leakage | **0** |
| Evaluation query leakage (dev/test query in train) | **0** |
| **Toplam Sızıntı** | **0** |

**Kapsam Dışı Kalan Sınırlamalar (Açık Beyan):**
1. Sözdizimsel near-clone eşiği `0,90` altındaki farklı kontrol akışlı Type-4 eşdeğerlikler sözdizimsel kümeleme ile değil `family_id` bağlarıyla gruplanır.
2. Donmuş CodeT5+ modelinin kendi ön-eğitim (pre-training) korpusunda standart algoritmalarla olası örtüşmesi yalnız ağırlıklardan doğrudan denetlenemez.

---

## 19. Contrastive Veri Kümesi Üretimi

`contrastive_v2_exporter.py` fail-closed kapısı ile üretilen kayıtlar:

* **`contrastive_train.jsonl`:** **26 triplet** (6 benzersiz aile, 6 benzersiz anchor, 13 benzersiz positive, 12 benzersiz hard-negative).
* **`contrastive_dev.jsonl`:** **8 triplet** (2 benzersiz aile: `comb.small_catalan_0_to_10`, `date.is_weekend_weekday`).
* **Test Split Dışlama:** `test` split'indeki 2 sonlu-domain ailesinin biçimsel pozitif çiftleri (`days_in_month`, `hex_digit_value`) `excluded_pairs.jsonl` içine `test_split_excluded_from_training` gerekçesiyle ayrıldı; eğitime aktarılmadı.
* **Anti-Inflation Koruması:** Kanonik `(frozenset({anchor, positive}), negative)` anahtarıyla ters yönlü `(P, A, N)` tekrar şişirmesi engellendi.
* **Gerçek Export Edilen Triplet Örneği (`contrastive_train.jsonl` satır 1):**
  * Anchor: `exp06b:python:ascii_digit_ord` (`parsing.ascii_digit_to_int`)
  * Positive: `exp06b:python:ascii_digit_builtin` (`positive_evidence_id = frmpos:1b0200dc6bf69515b0`, `positive_evidence_type = formal_exhaustive_domain_proof`, `independently_reviewed_contract = false`)
  * Hard Negative: `exp06b:python:ascii_digit_raw_ord` (`negative_evidence_id = negcx:44e849e61ecbb0ffef`, `codet5p_cosine_similarity = 0,898451`)

---

## 20. Gerçek Deney Metrikleri

Tüm değerler `results/experiment_06b_dataset_v2_integrity/metrics.json` dosyasından doğrudan alınmıştır:

### Dataset Metrikleri

| Metrik | Değer | Payda / Tanım |
|---|---:|---|
| Toplam fonksiyon | 600 | `expanded_v2` corpus |
| Yeni eklenen fonksiyon | 480 | `controlled_synthetic` |
| Mevcut (devralınan) fonksiyon | 120 | `carried_from_expanded_v1` |
| Benzersiz işlev ailesi | 117 | 20 alan geneli |
| Ortalama implementasyon / aile | 3,1282 | 366 eşdeğer implementasyon / 117 aile |
| Benzersiz algoritma stratejisi | 286 | `algorithm_strategy` tekil değer sayısı |
| Controlled synthetic fonksiyon | 480 | 480 / 600 (%80,0) |
| Verified external fonksiyon | 0 | 0 / 600 (%0,0) |
| Karantinadaki fonksiyon | 5 | 5 eski duplikasyon takma adı |
| Exact duplicate kümesi | 0 | `content_sha256` |
| Near-clone kümesi / çifti | 24 / 31 | Cross-family Tree-sitter AST `>= 0,90` |

### Integrity Metrikleri

| Metrik | Değer | Tanım |
|---|---:|---|
| Split leakage count | **0** | 7-yönlü denetim toplamı |
| Normalized-source collision count | 4 | Miras 4 çakışma (tek split içinde) |
| Alpha-renamed collision count | 5 | 4 + 1 miras alpha-çakışma (tek split içinde) |
| Source provenance violations | 0 | 600 fonksiyon denetimi |
| License verification failures | 0 | 600 fonksiyon SPDX denetimi |
| Unreviewed contracts | 227 | İnceleme kuyruğundaki sınırsız-domain çiftleri |
| Family-label disagreements | 234 | `family_id != semantic_task` (açık hard-negative kaydı) |

### Behavioral Metrikleri

| Metrik | Değer | Tanım |
|---|---:|---|
| Tested pair count | 809 | 483 aile-içi + 326 CodeT5+ mining |
| Generated case count | 5.502 | Aile + probe + formal + mining |
| Executed case count | 5.326 | Gerçek worker subprocess yürütmesi |
| Verified counterexample count | 2.189 | Shared-domain worker farkı |
| `compatible_on_tested_inputs` pair count | 249 | 22 sonlu-domain + 227 sınırsız-domain |
| Manually reviewed positive count | **0** | Harici insan hakemi imzalı çift |
| Formally verified positive count | **22** | %100 tüketici sonlu-domain worker ispatı |
| Insufficient evidence count | 0 | 809 çift içinde |
| Execution blocked count | 5 | Default-deny karantina engeli |
| Worker error count | 0 | Crash / timeout / format hatası |

### Training Readiness Metrikleri

| Metrik | Değer | Payda / Tanım |
|---|---:|---|
| Verified positive pair count | 22 | Tamamı `formal_exhaustive_domain_proof` |
| Verified negative pair count | 375 | 323 CodeT5+ mining (146 cross-family) + 52 aile-içi |
| Train triplet count | 26 | 6 benzersiz anchor, 13 positive, 12 hard-negative |
| Dev triplet count | 8 | 2 benzersiz aile |
| Unique training family count | 6 | 6 / 82 train ailesi (%7,3) |
| Training-eligible code count | 31 | Train triplet'lerde yer alan tekil fonksiyon |
| Training dataset acceptance rate | **0,0743** (%7,43) | 31 / 417 train fonksiyonu |
| `fine_tuning_ready` | **`false`** | Kapı koşulları karşılanmadı |

---

## 21. Veri Kümesi Çeşitlilik Analizi

20 uygulama alanının tamamı 5–8 aile ve 25–43 fonksiyon ile dengeli biçimde temsil edilmektedir:

| Alan | Aile | Fonksiyon | Alan | Aile | Fonksiyon |
|---|---:|---:|---|---:|---:|
| `numerical_operations` | 8 | 43 | `parsing_and_validation` | 7 | 36 |
| `filtering_and_aggregation` | 7 | 35 | `searching` | 6 | 33 |
| `combinatorial_algorithms` | 6 | 31 | `sorting` | 6 | 31 |
| `string_processing` | 6 | 31 | `utility_algorithms` | 6 | 31 |
| `dictionary_operations` | 6 | 30 | `encoding_and_decoding` | 6 | 30 |
| `matrix_and_array_operations` | 6 | 30 | `sequence_transformations` | 6 | 30 |
| `list_manipulation` | 5 | 27 | `basic_graph_algorithms` | 5 | 26 |
| `set_operations` | 5 | 26 | `data_cleaning` | 5 | 25 |
| `date_and_time_transformations` | 5 | 25 | `statistical_operations` | 5 | 25 |
| `text_normalization` | 6 | 30 | `tree_traversal` | 5 | 25 |

---

## 22. Kaynak ve Lisans Doğrulama Sonuçları

* `source_audit.jsonl` dosyasında 600/600 fonksiyonun `provenance_valid = true`, `license_status = "verified"`, `content_sha256` doğrulaması eksiksiz geçti (`source_provenance_violations = 0`, `license_verification_failures = 0`).
* 595 fonksiyon `eligible_verified_local_fixture`, karantinadaki 5 eski duplikasyon takma adı `blocked_quarantined` olarak işaretlendi.
* Gerçek harici açık kaynak fonksiyonu (`verified_open_source`) bu çevrimdışı koşuda **0**'dır; hiçbir sahte GitHub URL'si veya uydurma lisans eklenmemiştir.

---

## 23. Artifact Listesi ve Hash Değerleri

### Dataset v2 (`datasets/experiment_06b/expanded_v2/`)

| Artifact | SHA-256 |
|---|---|
| `functions.py` | `4469f0c02e3a44dd3fefc672ad532dbd48c1557105f6087e10ae23122bc93ecb` |
| `corpus.jsonl` | `1687f7142501211037a1dc1eddab5361302bac1555b8a8c09437dfb680acc07b` |
| `queries.jsonl` | `d8a157aeb514bd9488b1e65d3f44224e7c1b66629649a39c98edb1655d06bda7` |
| `qrels.jsonl` | `fa5a54f1a4036a4e748d2d8b75abce9e4dcb1e31e127bbf95c63d1091e3764c7` |
| `contracts.jsonl` | `7b7b19ff743247e0baed00ebc10db9989f866467288821e32107435fe508a81c` |
| `contract_cases.jsonl` | `27db8f83be1abe1ac35c8ee1a260709f9d51ab341fc97744ef4b45b3082f697e` |
| `function_families.jsonl` | `a3a3f18e17950b51d2905fcc67ffb127c0f2dc364d1312d848bca6a22fd0e270` |
| `source_manifest.jsonl` | `826a79c9c6c49f95eed6e89fcf7e0536e044413a7024ad440b644cdb273a274f` |
| `review_records.jsonl` | `dbe480fa9f3d4cb6b552396162c527b97ee1f5d9029873d0b078d632cb39195a` |
| `split_manifest.json` | `8e6d37c1b65bd62a30efa08b5d58ef8b73f45df56b533913a7fff662926f25b3` |
| `quarantine.jsonl` | `c860a28ef1a52695177184baa65ce57c3886b3e59127b78382c9868f81c24412` |

### Experiment 06B Sonuç Artifact'leri (`results/experiment_06b_dataset_v2_integrity/`)

| Artifact | SHA-256 |
|---|---|
| `dataset_manifest.json` | `49fa0abd688507b44fe35d151a45823670c4f129f702ee6d8157ba48154f1cf3` |
| `function_inventory.jsonl` | `3290e16311d8bdb5f9a0dfa5c58e6d9b9d607bbea1920d5ef427bcd8fa13048a` |
| `family_inventory.jsonl` | `a3a3f18e17950b51d2905fcc67ffb127c0f2dc364d1312d848bca6a22fd0e270` |
| `source_audit.jsonl` | `4377603647e13feb8413370e6cbfd901801703a19d9d5db952d3902966ce71e0` |
| `duplicate_clusters.jsonl` | `a7c01a00a31e420f6c2bd3fbe332c34b1242528f84d94fece6c72437b712cc42` |
| `split_manifest.json` | `8e6d37c1b65bd62a30efa08b5d58ef8b73f45df56b533913a7fff662926f25b3` |
| `leakage_report.json` | `bdf9491ee2d254ed4f5c12bedc2aa4229fc64ae47b8911d342c044e98894cab8` |
| `behavioral_evidence.jsonl` | `ac5e5ca75b5a587c0c7295fcc974ec55d4ce3bfda3a07e1570676f699c02a968` |
| `positive_review_queue.jsonl` | `6119b45bce2d941c25cef8361421a9e36bba9c6cb079f0ea9cd214431f8d77da` |
| `verified_positive_pairs.jsonl` | `a4246e21e2d15bc126a59e6ee1d2c64d46127050ae05b50fb7982accf2df84c3` |
| `verified_negative_pairs.jsonl` | `cf01f6a9adbc704cfd899cc56aa3cdd13892c056b91f303f172a2f4da6a86caf` |
| `contrastive_train.jsonl` | `ecfacf386d9140e2e15275708d3d044f0fd5be30cf2ac3fe5ce9a6b7a83b50dd` |
| `contrastive_dev.jsonl` | `e4daaa731ad0ccf23c0a34aeb01b35b9f485b74e97474320ab1374226728f3a8` |
| `excluded_pairs.jsonl` | `0ec398d8be1c924c5303e4cf85817fbfdf1cc69c95791bde17f82c104f355060` |
| `quarantine.jsonl` | `c860a28ef1a52695177184baa65ce57c3886b3e59127b78382c9868f81c24412` |
| `metrics.json` | `64460da6dcebc6c3e006103c49833d50ed02277bec2fc1c2a2b9c4b3e6be3ab6` |

Ek olarak `experiment_manifest.json` ve `pipeline_run.json` aynı dizinde üretilmiştir. Determinizm, `test_deterministic_v2_generation` ile aynı seed (`1506`) altında tüm veri artifact'lerinde birebir SHA-256 eşleşmesiyle doğrulandı.

---

## 24. Yeni Kaynak Kod Modülleri

1. `src/codematch/dataset_v2_schema.py` — Dataset v2 sözleşme, kaynak, lisans ve dizin doğrulayıcısı
2. `src/codematch/dataset_v2_legacy_bridge.py` — `expanded_v1` 24 aile / 120 fonksiyon okuma-amaçlı köprüsü
3. `src/codematch/dataset_v2_catalog_core.py` — Alan 1–10 kontrollü sentetik aile kataloğu
4. `src/codematch/dataset_v2_catalog_advanced.py` — Alan 11–20 + 10 sonlu-domain aile kataloğu
5. `src/codematch/dataset_v2_integrity.py` — Çakışma denetimi, klon/near-clone kümeleme, Union-Find split ve 7-yönlü sızıntı denetimi
6. `src/codematch/dataset_v2_builder.py` — Deterministik `expanded_v2` üreticisi
7. `src/codematch/behavioral_v2.py` — Default-deny v2 registry, batch runner ve sözleşme-farkındalıklı vaka üreticisi
8. `src/codematch/behavioral_worker_v2.py` — Kısa ömürlü JSON subprocess worker (v2)
9. `src/codematch/positive_evidence_review.py` — İnsan inceleme doğrulama, inceleme kuyruğu ve `FiniteDomainFormalVerifier`
10. `src/codematch/hard_negative_mining.py` — Donmuş CodeT5+ split-izole hard-negative mining
11. `src/codematch/contrastive_v2_exporter.py` — Anti-inflation fail-closed contrastive exporter ve hazırlık kapısı
12. `src/codematch/experiment06b_pipeline.py` — Uçtan uca terminalden tekrar çalıştırılabilir Experiment 06B pipeline'ı
13. `tests/test_experiment06b.py` — 10 kapsamlı Experiment 06B test fonksiyonu

---

## 25. Çalıştırılan Terminal Komutları

Tüm deneyler ve doğrulamalar `codematch-lab` dizininde `.venv-recovery` ortamıyla çalıştırıldı:

```powershell
$env:PYTHONPATH='src'
.\.venv-recovery\Scripts\python.exe -m pytest -m "not model" -q
.\.venv-recovery\Scripts\python.exe -m pytest tests/test_codet5p_real.py -v
.\.venv-recovery\Scripts\python.exe -m codematch.dataset_v2_builder
.\.venv-recovery\Scripts\python.exe -m codematch.experiment06b_pipeline
.\.venv-recovery\Scripts\python.exe -m compileall -q src tests
.\.venv-recovery\Scripts\python.exe -m pytest tests/test_experiment06b.py -v
.\.venv-recovery\Scripts\python.exe -m pytest -q
```

---

## 26. Otomatik Test Sonuçları

* **Odak Test Paketi (`tests/test_experiment06b.py`):** **10 passed in 9.85s** (legacy immutability, v2 şema ve 600 tekil kimlik, deterministik üretim SHA-256 eşleşmesi, 4+1 çakışma denetimi, zincirleme connected-component split, lisans/provenance/sözleşme doğrulama, bağımsız insan incelemesi sahtecilik engeli, gerçek subprocess worker + karantina bloğu + sonlu-domain tüketici ispatı, test split dışlama + anti-inflation triplet ihracı, sonuç artifact SHA-256 doğrulaması).
* **Tam Test Paketi (`pytest -q`):** **100 passed in 47.94s** (0 failed, 0 skipped).
* **`compileall`:** Hata yok (exit code 0).

---

## 27. Önceki Deneylerin Regresyon Sonuçları

* Experiment 01–06A'ya ait **90 mevcut test** (gerçek CodeT5+ 110M model smoke testi ve frozen cache doğrulaması dahil) tek bir değişiklik yapılmadan **90/90 geçti**.
* Görev öncesi hash listesine alınan `datasets/`, `results/` ve `models/` altındaki **102/102** dosyanın tamamı görev sonunda birebir aynı SHA-256 değerini verdi (**0 değişen, 0 eksik**).

---

## 28. Karşılaşılan Hatalar ve Çözümleri

1. **İç İçe Yardımcı Fonksiyonların (`helper`) Top-Level Sanılması:** `parse_python` iç fonksiyonları da (`binary_search_recursive.helper` gibi) döndürdüğünden ilk `dataset_v2_builder` koşusu `KeyError: 'helper'` verdi; `top_level_functions = [fn for fn in parsed.functions if "." not in fn.identifier]` filtresiyle çözüldü.
2. **Simetrik Counterexample Girdileri:** İlk katalog doğrulamasında `second_smallest_distinct([1, 3, 5])` (3==3) ve `anti_diag_sum([[1, 2], [3, 4]])` (5==5) çakıştı; girdi değerleri `[1, 2, 4, 9]` ve `[[1, 2], [9, 4]]` olarak güncellenerek gerçek davranış ayrışması doğrulandı.
3. **Behavioral v1 Sözleşme Sıkılığı (`ExpectedOutcome`, `VALID_CASE_CATEGORIES` ve String Dict Anahtarları):** `behavioral_contracts.py` içinde `return_value_present=True`, belirli kategori adları ve `dict` anahtarlarının kesin `str` olması zorunlu tutulduğundan `behavioral_v2.py` kategorileri hizalandı ve tamsayı anahtar döndüren iki sözlük ailesi (`dict.invert_unique_mapping` ve `dict.group_strings_by_first_char`) v1/v1.5 sözleşmesiyle tam uyumlu string-anahtarlı tasarıma geçirildi.
4. **Exporter Sıralamasında `None` Cosine Skoru:** İlk tam pipeline koşusunda `codet5p_cosine_similarity` alanı `None` olan aile-içi negatiflerde `float(None)` `TypeError` üretti; `_cos_score()` yardımcısıyla düzeltilip pipeline önbellekli vektörlerle sıfır hatayla yeniden çalıştırıldı.

---

## 29. Eksik Kalan Geliştirmeler

* **`REV-001` — Bağımsız İnsan İncelemesi (`not_started`):** `positive_review_queue.jsonl` içindeki 227 sınırsız-domain çifti henüz harici insan hakemleri tarafından imzalanmadı.
* **`EXT-001` — Gerçek Açık Kaynak Kod Alımı (`not_started`):** Doğrulanabilir commit/SPDX'li gerçek açık kaynak fonksiyonlar çevrimdışı koşul nedeniyle henüz eklenmedi (`verified_external_function_count = 0`).
* **`SEC-002 / BEH-002` — Gerçek OS/Container Sandbox (`not_started`):** `behavioral_worker_v2.py` süreç sınırı ve timeout sağlar ancak OS sandbox değildir.
* **`ML-002` — CodeT5+ Fine-Tuning (`blocked`):** Yeterli çok-alanlı doğrulanmış pozitif eğitim verisi hazır olmadığından başlatılmadı.

---

## 30. Fine-Tuning Hazırlık Değerlendirmesi

**Karar: `fine_tuning_ready = false`**

Kod düzeyindeki engelleyici nedenler (`metrics.json`):
1. `insufficient_train_triplets:26_below_100`
2. `insufficient_unique_training_families:6_below_50`
3. `no_independent_human_reviewed_unbounded_domain_positives:only_narrow_finite_domain_formal_proofs_available`

Her ne kadar veri kümesi 600 fonksiyona, 117 aileye, 20 alana, 0 split sızıntısına ve 375 doğrulanmış hard-negative çifte ulaşmış olsa da; pozitif eğitim kanıtları yalnızca 10 dar sonlu-domain ailesinden (train'de 6 aile, 26 triplet) gelmektedir. Bu dar dağılımla CodeT5+ 110M'yi fine-tune etmek aşırı öğrenmeye (overfitting) ve genel alan performans kaybına yol açacaktır.

---

## 31. Sonraki Geliştirme Önerileri

1. **Bağımsız İnsan İnceleme Oturumu (`REV-001`):** `positive_review_queue.jsonl` içindeki 227 sınırsız-domain çiftini bağımsız hakemlerle inceleyip `verify_external_human_review` uyumlu imzalı `review_records` üretmek — bu adım tamamlandığında train triplet sayısı mevcut 323 CodeT5+ hard-negative ile otomatik olarak yüzlerce yüksek kaliteli çok-alanlı örneğe çıkacaktır.
2. **Gerçek Açık Kaynak Holdout (`EXT-001`):** Ağ erişimi açık bir denetim oturumunda MIT/BSD/Apache-2.0 lisanslı gerçek Python projelerinden commit-pinned harici fonksiyonlar toplayıp ayrı bir `external_holdout` değerlendirme seti kurmak.
3. **Gerçek OS/Container Sandbox (`BEH-002`):** Harici kodları davranışsal olarak çalıştırmadan önce ağ kapalı, salt-okunur dosya sistemli ve bellek/CPU limitli gerçek sandbox katmanı eklemek.
4. **Experiment 07 (Contrastive Fine-Tuning):** Ancak `fine_tuning_ready = true` olduğunda, `test` split'ini kapalı tutarak train/dev üzerinde contrastive fine-tuning yapmak ve donmuş CodeT5+ baseline'ı ile `test` üzerinde karşılaştırmak.

---

## 32. Genel Sonuç

Experiment 06B, CodeMatch'in veri altyapısını **120 fonksiyon / 24 aile / 4 split sızıntısı** düzeyinden **600 fonksiyon / 117 aile / 20 alan / 0 split sızıntısı / 375 doğrulanmış hard-negative (323 CodeT5+ mining) / 22 biçimsel sonlu-domain pozitif kanıtı** düzeyine taşımıştır. Önceki tüm deneyler ve 102/102 frozen artifact korunmuş, 100/100 otomatik test geçmiştir. Bilimsel dürüstlük gereği bağımsız insan incelemesi uydurulmamış, 227 sınırsız-domain çifti inceleme kuyruğunda tutulmuş ve `fine_tuning_ready = false` kapısı korunmuştur.
