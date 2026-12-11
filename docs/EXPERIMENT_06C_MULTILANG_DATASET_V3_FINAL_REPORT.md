# Experiment 06C — Multi-Language Dataset v3 (`expanded_v3`), Split-Isolated Mining & Pre-Fine-Tuning Baseline Final Raporu

**Tarih:** 2026-12-11  
**Deney Kimliği:** `experiment_06c_multilang_dataset_v3`  
**Veri Kümesi Revision:** `expanded_v3` (`codematch_experiment_06c_expanded_v3`)  
**Seed:** `1506`  
**Durum:** `completed` (`fine_tuning_ready=true`, model ağırlıkları bu deneyde **değiştirilmedi**; fine-tuning Experiment 07 kapsamında Google Colab T4 GPU üzerinde yapılacaktır)

---

## 1. Executive Summary

Experiment 06B sonrası CodeMatch'in eğitim hazırlığı tek dil (Python) ve 26 train triplet (6 aile) ölçeğindeydi (`fine_tuning_ready=false`). Kullanıcı hedefi doğrultusunda CodeT5+ 110M modelinin hem **dil-içi (`Py↔Py`, `Java↔Java`, `C++↔C++`)** hem de **diller-arası (`Py↔Java`, `Py↔C++`, `Java↔C++`)** işlevsel eşdeğerliği öğrenebilmesi için Experiment 06C kapsamında gerçek, açık lisanslı, sıfır sızıntılı **Dataset v3 (`expanded_v3`)** oluşturuldu.

- **Toplam fonksiyon:** **4.530** (Python: **1.859**, C++: **1.336**, Java: **1.335**) — `expanded_v2`'ye göre 7,55× büyüme.
- **Toplam aile:** **879** (**762'si çok dilli** `Python + Java + C++` işlev ailesi).
- **Kaynaklar (tam provenance ve sabit commit SHA ile):**
  - `expanded_v2` (salt-okunur devralma): **600** Python fonksiyonu (117 aile)
  - `THUDM/humaneval-x` (`Apache-2.0`, commit `62c78627f3072a1454fa0cb0184737cafe5e4198`): **450** fonksiyon (162 görev)
  - `codeparrot/xlcost-text-to-code` (`CC-BY-SA-4.0`, commit `60c5c133f043a5cffe162f9de1c62b9d88f309cf`): **3.480** fonksiyon (600 3-dilli problem ailesi; **563'ü aynı dilde birden fazla yaklaşım içerir**)
- **Connected-component split (kaynak-tabakalı, seed=1506):**
  - `train`: **3.165 fonksiyon** (%69,87) / **613 aile**
  - `dev`: **682 fonksiyon** (%15,06) / **134 aile**
  - `test`: **683 fonksiyon** (%15,08) / **132 aile** (tamamen kilitli; mining ve export'ta hiç kullanılmadı)
- **7-yönlü çok dilli sızıntı denetimi:** **0 / 0 / 0 / 0 / 0 / 0 / 0 (`zero_leakage=true`)**.
- **Contrastive eğitim üçlüleri (sıfır yapay çoğaltma — her kanonik pozitif çift en fazla 1 kez):**
  - `train`: **4.942 triplet** (**4.450** cross-language, **492** within-language; **613** benzersiz aile; **125** Behavioral Engine v1.5 karşı örnekli negatif, **13** sonlu-domain biçimsel pozitif)
  - `dev`: **1.111 triplet** (**1.010** cross-language, **101** within-language; **134** benzersiz aile; **24** Behavioral Engine v1.5 karşı örnekli negatif)
- **Kritik bilimsel bulgu — Kilitli `test` split üzerinde Donmuş CodeT5+ 110M Baseline (Orijinal vs İsim-Maskeli):**
  - Orijinal fonksiyon adları varken donmuş CodeT5+ 110M genel `MRR@10 = 0,9624`, `NDCG@10 = 0,9041`, `Recall@5 = 0,8348` aldı.
  - Fonksiyon adları `func` ile maskelendiğinde (anti-cheating testi) genel `NDCG@10` **0,9041 → 0,5415 (-36,3 puan)**, `Recall@5` **0,8348 → 0,4471 (-38,8 puan)** ve `HumanEval-X` `MRR@10` **0,9290 → 0,4841 (-44,5 puan)** seviyesine çöktü.
  - Bu ölçüm, önceden eğitilmiş donmuş CodeT5+'ın işlev adlarına ağır biçimde bağımlı olduğunu ve Experiment 07'deki isim-maskeleme destekli LoRA contrastive eğitiminin gerçek dünya başarısı için kritik olduğunu kanıtlamaktadır.
- **Bütünlük ve testler:** Tüm **137/137** Experiment 01–06B frozen artifact SHA-256 değerleri değişmeden korundu; tam test paketi **107 passed in 40.60s** ile geçti.

---

## 2. Başlangıç Sistemi, Donanım Kısıtları ve Mimari Motivasyon

- **Yerel donanım profili (gerçek ölçüm):** 10 fiziksel / 12 mantıksal CPU çekirdeği, 7,7 GB toplam RAM (~1,1 GB kullanılabilir), `torch==2.15.0+cpu`, CUDA GPU yok. Bu nedenle 110M parametreli CodeT5+ modelinin LoRA fine-tuning aşaması (Experiment 07) ücretsiz Google Colab T4 GPU (15 GB VRAM) ortamına planlandı; veri hazırlama, parsing, sızıntı denetimi, hard-negative mining ve kilitli baseline testi ise tamamen yerel CodeMatch kaynak kodunda çalıştırıldı.
- **Çok dilli hedef:** Kullanıcının farklı programlama dillerinde yazılmış olsa dahi aynı algoritmik işi yapan fonksiyonları bulabilmesi için **Python + Java + C++** üçlüsü seçildi.

---

## 3. Çok Dilli `LanguageAdapter` Katmanı

Yeni modül: [`src/codematch/language_adapter.py`](file:///c:/Users/lenovo/OneDrive/Desktop/CodeMatch/src/codematch/language_adapter.py)

- **Kurulu ayrıştırıcılar:** `tree-sitter==0.25.2`, `tree-sitter-python==0.25.0`, `tree-sitter-java==0.23.5`, `tree-sitter-cpp==0.23.4`.
- **Yetenek bayrakları (`LanguageCapabilities`):**
  - `python`: `can_parse=True`, `can_extract_functions=True`, `can_normalize_ast=True`, `can_run_behavioral_worker=True`
  - `java`: `can_parse=True`, `can_extract_functions=True`, `can_normalize_ast=True`, `can_run_behavioral_worker=False`
  - `cpp`: `can_parse=True`, `can_extract_functions=True`, `can_normalize_ast=True`, `can_run_behavioral_worker=False`
- **Yerel kapsam alpha-normalizasyonu:** Yorum düğümleri atılır; fonksiyon adı, parametreler ve yerel değişken tanımlayıcıları sırayla `ID_0`, `ID_1`, ... olarak normalize edilerek `normalized_ast_sha256` ve AST etiket çoklu kümesi (`ast_label_multiset`) üretilir. Yalnızca değişken/fonksiyon adları değişmiş kopyalar her üç dilde de deterministik olarak yakalanır.
- Eski Python baseline modülleri (`parser.py`, `normalizer.py`) değiştirilmedi.

---

## 4. Kaynak Edinimi, Lisans Şeffaflığı ve Kalite Filtresi

Yeni modüller:
- [`src/codematch/multilang_acquire.py`](file:///c:/Users/lenovo/OneDrive/Desktop/CodeMatch/src/codematch/multilang_acquire.py)
- [`src/codematch/dataset_v3_builder.py`](file:///c:/Users/lenovo/OneDrive/Desktop/CodeMatch/src/codematch/dataset_v3_builder.py)

### 4.1 Sabitlenmiş Kaynaklar ve Lisans Katmanları

| Kaynak | Repo / Revision | Lisans (SPDX) | Lisans Katmanı | Ham Kayıt | Kabul Edilen |
|---|---|---|---:|---:|---:|
| `expanded_v2` | `datasets/experiment_06b/expanded_v2` (salt-okunur) | `LicenseRef-CodeMatch-Research-Fixture` (120) / `Controlled-Synthetic` (480) | `internal_research` | 600 | **600** |
| `THUDM/humaneval-x` | `62c78627f3072a1454fa0cb0184737cafe5e4198` | `Apache-2.0` | `permissive_external` | 492 | **450** |
| `codeparrot/xlcost-text-to-code` | `60c5c133f043a5cffe162f9de1c62b9d88f309cf` | `CC-BY-SA-4.0` | `copyleft_sharealike_external` | 32.848 | **3.480** |
| **Toplam** | — | 4 açık SPDX kimliği | 3 açık katman | **33.940** | **4.530** |

> [!NOTE]
> Ham indirilen dosyalar `.runtime_cache/external_sources/` altında tutulur (`.gitignore` kapsamında; GitHub'a gönderilmez). Lisans katmanı (`permissive_external`, `copyleft_sharealike_external`, `internal_research`) her JSONL kaydında açıkça ayrıldığı için ileride yalnızca permissive-lisanslı alt küme ile filtreleme tek satırda yapılabilir.

### 4.2 Katı Tree-sitter Kalite Kapıları (`quality_filter_report.json`)

XLCoST kodları önce `NEW_LINE` / `INDENT` / `DEDENT` simgelerinden temiz kaynak koda (`detokenize_xlcost_python`, `detokenize_xlcost_clike`) dönüştürüldü, ardından tüm harici kayıtlar şu kapılardan geçirildi:
1. Tree-sitter `root.has_error == False` (sözdizimi hatasız)
2. XLCoST için sürücü fonksiyonları (`main`, `driver`, `__init__`) çıkarıldıktan sonra **tam 1** çözüm fonksiyonu (yardımcı fonksiyonların ana algoritmayla yanlış eşleşmesini önlemek için)
3. En az 1 parametre (`len(parameters) >= 1`) ve en az 1 `return` ifadesi (`return_count >= 1`)
4. En az 15 AST düğümü ve 3 boş olmayan satır; en fazla 120 satır ve 4.000 karakter
5. Aynı aile ve aynı dil içinde `normalized_ast_sha256` tekrarsızlığı
6. XLCoST'ta yalnız **her 3 dilde birden (`Python + Java + C++`)** geçen problemlerden deterministik seçim (`max_xlcost_families=600`, `max_xlcost_variants_per_lang=3`; önce çok-yaklaşımlı 3-dilli aileler — **563/600** seçilen XLCoST ailesi aynı dilde de çoklu implementasyon içerir)

Reddedilen kayıt özetleri:
- **HumanEval-X:** `cpp` 3 syntax hatası; `python` 1 syntax hatası, 36 `too_small` (1-2 satırlık çok kısa çözümler); 2 tek-dil kalan görev düşürüldü → **162 görev, 450 fonksiyon**.
- **XLCoST (32.848 ham program → 3.497 temiz 3-dilli problem → 600 seçili aile / 3.480 fonksiyon):**
  - `python`: 499 syntax hatası, 3.034 tek-fonksiyon değil, 1.817 `return` yok, 349 çok kısa, 151 kısa başlık, 17 parametresiz, 31 aile-içi alpha-kopya.
  - `java`: 998 syntax hatası, 3.188 tek-fonksiyon değil, 1.776 `return` yok, 156 kısa başlık, 28 parametresiz, 25 aile-içi alpha-kopya.
  - `cpp`: 1.126 syntax hatası, 3.117 tek-fonksiyon değil, 1.845 `return` yok, 159 kısa başlık, 15 parametresiz, 25 aile-içi alpha-kopya.

### 4.3 Default-Deny Yürütme Güvenliği

- `blocked_unreviewed_external`: **3.930** (harici `humaneval_x` ve `xlcost_program_level` kayıtlarının %100'ü yürütmeden engelli; `can_run_behavioral_worker=False`)
- `blocked_quarantined`: **5** (`expanded_v2`'den devralınan 5 karantina kopya takma adı)
- `eligible_verified_local_fixture`: **595** (yalnızca doğrulanmış yerel Python fixture kayıtları)

---

## 5. Klon Kümeleme, Connected-Component Split ve 7-Yönlü Sızıntı Denetimi

Yeni modül: [`src/codematch/dataset_v3_integrity.py`](file:///c:/Users/lenovo/OneDrive/Desktop/CodeMatch/src/codematch/dataset_v3_integrity.py)

### 5.1 Klon ve Yakın-Klon Tespiti (`duplicate_clusters.jsonl`)

- `exact_duplicate_clusters`: **6**
- `alpha_normalized_ast_duplicate_clusters`: **16**
- `cross_family_near_clone_clusters` (aynı dil AST çoklu küme Dice ≥ 0,90): **203 küme** (**554 çift**)

Union-Find connected-component ayrımı; `family_id`, `duplicate_group_id`, `content_sha256`, `(language, normalized_ast_sha256)`, `near_clone_cluster_id` ve `canonical_title_key` bağlarının tamamını tek bileşende kilitledi ve kaynak bazında tabakalı %70/%15/%15 dağılım üretti:

| Split | Fonksiyon | Oran | Aile | Python | Java | C++ | `expanded_v2` | `humaneval_x` | `xlcost` |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `train` | **3.165** | %69,87 | 613 | 1.297 | 933 | 935 | 425 | 314 | 2.426 |
| `dev` | **682** | %15,06 | 134 | 285 | 195 | 202 | 88 | 66 | 528 |
| `test` | **683** | %15,08 | 132 | 277 | 207 | 199 | 87 | 70 | 526 |
| **Toplam** | **4.530** | %100,00 | **879** | **1.859** | **1.335** | **1.336** | **600** | **450** | **3.480** |

### 5.2 7-Yönlü Sızıntı Denetimi (`leakage_report.json`)

| Denetim | İhlal Sayısı |
|---|---:|
| `exact_duplicate_leakage` | **0** |
| `alpha_normalized_ast_leakage` | **0** |
| `cross_family_near_clone_leakage` | **0** |
| `family_leakage` | **0** |
| `duplicate_group_leakage` | **0** |
| `triplet_split_leakage` | **0** |
| `evaluation_query_leakage` | **0** |
| **Toplam** | **0 (`zero_leakage=true`)** |

---

## 6. Split-İzole Hard-Negative Mining ve Contrastive Triplet Export

Yeni modül: [`src/codematch/experiment06c_pipeline.py`](file:///c:/Users/lenovo/OneDrive/Desktop/CodeMatch/src/codematch/experiment06c_pipeline.py)

- **Katı izolasyon:** `train` mining yalnızca `train` (3.165 fonksiyon), `dev` mining yalnızca `dev` (682 fonksiyon) üzerinde donmuş `Salesforce/codet5p-110m-embedding` (`d9f3a534af4252f04b10cd9f78e05037542d10f6`) ile çalıştırıldı. `test` split'i mining aşamasında hiç indekslenmedi (`test_split_touched_during_mining=false`).
- **Yakın-klon koruması:** Farklı ailede olsa dahi aynı `near_clone_cluster_id` içindeki fonksiyonlar asla hard-negative olarak seçilmedi.
- **Experiment 06B kanıt birleştirme:** `expanded_v2` Python kayıtlarında Experiment 06B'nin gerçek Behavioral Engine v1.5 karşı örnekleri (`verified_negative_pairs.jsonl`) ve sonlu-domain biçimsel pozitif kanıtları (`verified_positive_pairs.jsonl`) salt-okunur okunarak aynı split içindeki çiftlere öncelikli olarak bağlandı (`train`: 192 aday eşleşti / 125 triplette kullanıldı; `dev`: 36 aday eşleşti / 24 triplette kullanıldı).
- **Sıfır yapay şişirme:** Her kanonik yönsüz pozitif çift `(min(a,b), max(a,b))` en fazla 1 triplet üretir; aile başına tavan `max_triplets_per_family=12` uygulanmıştır. Karantina ve `v2 hard_negative_1/2` kayıtları pozitif eşleşmeden kesin olarak dışlanmıştır.

### 6.1 Export Edilen Contrastive Veri Kümesi Özeti

| Metrik | `contrastive_train.jsonl` | `contrastive_dev.jsonl` |
|---|---:|---:|
| **Toplam triplet** | **4.942** | **1.111** |
| Dışlanan aday çift (tavan/duplikat) | 1.917 | 307 |
| Benzersiz aile | 613 | 134 |
| Benzersiz anchor / positive / hard-negative | 1.884 / 2.063 / 1.152 | 425 / 444 / 246 |
| **Cross-language triplet** | **4.450** (%90,0) | **1.010** (%90,9) |
| **Within-language triplet** | **492** (%10,0) | **101** (%9,1) |
| `cpp<->java` / `cpp<->python` / `java<->python` | 1.833 / 1.422 / 1.195 | 366 / 343 / 301 |
| `python<->python` / `cpp<->cpp` / `java<->java` | 332 / 83 / 77 | 78 / 15 / 8 |
| Pozitif kanıt: `external_parallel_problem_aligned` | 4.374 | 991 |
| Pozitif kanıt: `external_benchmark_unit_tested_parallel` | 289 | 60 |
| Pozitif kanıt: `controlled_synthetic_contract_aligned` | 266 | 60 |
| Pozitif kanıt: `formal_exhaustive_domain_proof` | 13 | 0 |
| Negatif kanıt: `behavioral_worker_counterexample_verified` | 125 | 24 |
| Negatif kanıt: `v2_declared_hard_negative_codet5p_ranked` | 68 | 14 |
| Negatif kanıt: `codet5p_frozen_hard_negative_distinct_family` | 4.749 | 1.073 |

---

## 7. Kilitli `test` Split Üzerinde Donmuş CodeT5+ 110M Baseline (Eğitim Öncesi Referans)

Mining ve contrastive export tamamen tamamlanıp diske yazıldıktan sonra, Experiment 07 ile adil "eğitim öncesi vs sonrası" karşılaştırması yapılabilmesi için donmuş `CodeT5+ 110M` modeli **yalnızca salt-okunur değerlendirme** amacıyla kilitli `test` split (683 fonksiyon, 357 değerlendirilen sorgu) üzerinde iki koşulda ölçüldü (`baseline_test_evaluation.json`):

1. **Orijinal Kaynak (`original_source`)**: Gerçek fonksiyon adları korunarak.
2. **Fonksiyon Adı Maskeli (`function_name_masked`)**: Her fonksiyonun kendi adı (öz-yinelemeli çağrıları dahil) `func` olarak maskelenerek (isim kopyacılığı olmadan gerçek algoritmik anlama ölçümü).

| Dil / Alt Küme | Sorgu | Orijinal MRR@10 | Maskeli MRR@10 | Δ MRR@10 | Orijinal NDCG@10 | Maskeli NDCG@10 | Δ NDCG@10 | Orijinal R@5 | Maskeli R@5 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **Genel (`overall`)** | 357 | 0,9624 | **0,7600** | **-0,2024** | 0,9041 | **0,5415** | **-0,3626** | 0,8348 | **0,4471** |
| Dil-içi (`within_language`) | 236 | 0,8791 | **0,6127** | **-0,2664** | 0,8915 | **0,6449** | **-0,2466** | 0,9322 | **0,7083** |
| Diller-arası (`cross_language`) | 340 | 0,9919 | **0,9307** | -0,0612 | 0,9424 | **0,7218** | **-0,2206** | 0,9031 | **0,6306** |
| Sorgu dili: Python | 127 | 0,9556 | **0,7124** | -0,2432 | 0,9177 | **0,5456** | -0,3721 | 0,8644 | **0,4703** |
| Sorgu dili: Java | 115 | 0,9739 | **0,8382** | -0,1357 | 0,8956 | **0,5566** | -0,3390 | 0,8202 | **0,4421** |
| Sorgu dili: C++ | 115 | 0,9582 | **0,7342** | -0,2240 | 0,8975 | **0,5218** | -0,3757 | 0,8166 | **0,4263** |
| Kaynak: `expanded_v2` (Py) | 17 | 0,8824 | **0,6980** | -0,1844 | 0,8926 | **0,7585** | -0,1341 | 1,0000 | **0,9216** |
| Kaynak: `humaneval_x` (3 dil) | 70 | 0,9290 | **0,4841** | **-0,4449** | 0,9380 | **0,4421** | **-0,4959** | 0,9571 | **0,4286** |
| Kaynak: `xlcost` (3 dil) | 270 | 0,9760 | **0,8354** | -0,1406 | 0,8960 | **0,5536** | -0,3424 | 0,7926 | **0,4220** |

**Yorum:** `HumanEval-X` görevlerinde isimler gizlendiğinde donmuş CodeT5+'ın `MRR@10` değeri **0,9290 → 0,4841**, `Recall@5` değeri ise **0,9571 → 0,4286** seviyesine düşmektedir. Bu sonuç, Experiment 04'te tek dil Python'da gözlenen "isim bağımlılığı" zafiyetinin çok dilli gerçek dünya kodlarında çok daha şiddetli olduğunu göstermekte ve Experiment 07 için doğrudan hedeflenebilir bir başarı metriği tanımlamaktadır.

---

## 8. Karşılaşılan Hatalar ve Çözümleri

1. **`expanded_v2` hard-negative rol filtresi hatası (kritik yakalama):** İlk pipeline koşusunda `role == "hard_negative"` kontrolü kullanılmıştı; gerçek `expanded_v2` verisinde hard-negative rolleri `hard_negative_1` ve `hard_negative_2` olarak kayıtlıydı. `role.startswith("hard_negative")` olarak düzeltildi ve tüm 234 `expanded_v2` hard-negative fonksiyonunun pozitif eşleşmelerden kesin dışlanması regresyon testiyle güvence altına alındı.
2. **Experiment 06B kanıt şema anahtar uyuşmazlığı:** `_load_v2_verified_evidence` ilk sürümde `function_ids`/`pair` anahtarlarını aradığı için `behavioral_verified_merged_count=0` vermişti. Gerçek 06B dosyalarındaki `query_function_id` / `candidate_function_id` alanları okunacak şekilde düzeltildi; 192 train ve 36 dev behavioral karşı örnek adayı (125 train + 24 dev triplette) ve 13 sonlu-domain biçimsel pozitif başarıyla bağlandı.
3. **CPU vektör kodlama darboğazı:** Sırasız `batch_size=8` kodlama her batch'i en uzun C++/Java fonksiyonuna (360 token) pad ederek 3.165 fonksiyon için ~20+ dakikaya uzuyordu. Uzunluğa göre sıralı batching (`_encode_split_length_bucketed_cached`) ve önbellek anahtarı uyumluluğu eklenerek süre büyük ölçüde düşürüldü; sonraki tam pipeline koşusu önbellekten 178,93 saniyede (maskeli test eval dahil; mining 4,72s) tamamlandı.
4. **Core `manifest.json` şema uyumu:** `validate_dataset` `manifest.json` içinde `"artifacts"` nesnesini zorunlu kıldığı için `corpus.jsonl`, `queries.jsonl`, `qrels.jsonl` SHA-256 değerleri eklendi ve `validate_dataset` 0 hata ile geçti.
5. **Birim testi imza düzeltmeleri:** `EmbeddingModelInfo` alanları ve `exact_cosine_scores` yerine normalize matris çarpımı (`validate_and_normalize_vectors` + `norm_vectors @ norm_vectors.T`) düzeltildi.

---

## 9. Sınırlamalar ve Metodolojik Riskler

- **Harici pozitif kanıtların davranışsal yürütülmemesi:** `humaneval_x` ve `xlcost_program_level` kaynakları default-deny politikası nedeniyle yerel makinede çalıştırılmamıştır; pozitif etiketleri benchmark birim-test hizalamasına (`external_benchmark_unit_tested_parallel`) ve GeeksforGeeks problem başlığı hizalamasına (`external_parallel_problem_aligned`) dayanır. Gürültü riski tek-fonksiyon + `return` + parametre kapılarıyla azaltılmıştır ancak %0 gürültü garanti edilemez.
- **Lisans karışımı:** `XLCoST` `CC-BY-SA-4.0` lisanslıdır; ticari/kapalı dağıtım kısıtlaması olan ortamlarda `license_tier == "permissive_external"` + `"internal_research"` filtresi kullanılmalıdır.
- **Cross-language başlık ötesi semantik kopyalar:** Farklı ifadelerle yazılmış aynı klasik algoritmaların (ör. farklı başlıklı iki Fibonacci problemi) train/test arasında yer alma olasılığı `leakage_report.json` içinde bilinen kapsanmayan benzerlik türü olarak açıkça raporlanmıştır.
- **Dil-içi vs diller-arası denge:** `train` tripletlerinin %90,0'ı cross-language, %10,0'ı within-language'dır (`Py↔Py: 332`, `C++↔C++: 83`, `Java↔Java: 77`). Experiment 07 eğitiminde within-language çiftler için örnekleme ağırlığı veya isim-maskeleme artırması uygulanması önerilir.

---

## 10. Üretilen Artifact'ler ve SHA-256 Değerleri

### 10.1 `datasets/experiment_06c/expanded_v3/`

| Dosya | Boyut | SHA-256 |
|---|---:|---|
| `corpus.jsonl` | 13,23 MB | `c1c21b51ff01f4d2b7f2f59213afc3c46c5ef29d92508b33b10e956a229b0c21` |
| `queries.jsonl` | 0,63 MB | `d895e195af62af6b2967df7c5799e9f042024679f6080b7a636c49413f1ec23d` |
| `qrels.jsonl` | 4,36 MB | `9b02b9b200be6b18e3e8b283058cbd9309c8464745169a3060d9cc912113a7ff` |
| `function_families.jsonl` | 0,45 MB | `180ad0ccab3f7b1916907b8639d9ceeb11c7d4009f8e374f951c34d4bc3ef236` |
| `source_manifest.jsonl` | 4,95 MB | `40098357fe253ae8ffac85d988fba79ecf5f63e7839284392a6c4e2cfdc38480` |
| `split_manifest.json` | 0,61 MB | `c7e3a3790b4e1927c38779a0297c40019ce2aca84d7b4ccfe766b0dac4ded832` |
| `quarantine.jsonl` | <0,01 MB | `5256b4b72f3ccca556c522c76190291031476f31e23d7a3ba4abf4803d148bac` |
| `quality_filter_report.json` | <0,01 MB | `25a0ecac2a2ba38f75e6c08be478f6ae58c931a4f9f53275c4cd924ed25203fa` |
| `manifest.json` | <0,01 MB | `5b787e6ea1dba84193e39613729d458a7ded345c256d0a1ee26586ae1e1947f5` |
| `dataset_manifest.json` | <0,01 MB | `6ac1dfe629995a2afeb34b73d23a66749ab73d5ea5bfb5d67d285f85953ebdb9` |

### 10.2 `results/experiment_06c_multilang_dataset_v3/` (`experiment_manifest.json`)

| Dosya | Boyut | SHA-256 |
|---|---:|---|
| `contrastive_train.jsonl` | 8,92 MB | `7985d423b6b248eea558bf3cbc66441f1fcc111f0e6e5c5ed1eab50adc8a916e` |
| `contrastive_dev.jsonl` | 2,06 MB | `1d1d1dedc49a68222e3d266fcbd568451a03a447df453b843d7e5fd011b965d0` |
| `excluded_pairs.jsonl` | 0,27 MB | `b313e38bde870d1c6e34a20e484733dce76c20db1fb6c41156666dc1ba669eab` |
| `duplicate_clusters.jsonl` | 0,09 MB | `d68bbe0578b9fd804be3fbd05541d2b69c4ad1652a3eb2d6a5be0618c6b14ab8` |
| `leakage_report.json` | <0,01 MB | `0115211a061aa111beaf5b43078bdf8de9eac7da717014392bc1988503346358` |
| `baseline_test_evaluation.json` | <0,01 MB | `6da6067fd64a62c1a63f15863d51c1729551ae3557738294edb6d5610a44c4c8` |
| `colab_training_manifest.json` | <0,01 MB | `70721cc96abe3b8718c0b6dae4e1b97cbbebf4d747f2be608a46b5223b71d1b6` |
| `metrics.json` | 0,01 MB | `82ebde9c9c5aae910553f472a086babd76d1ffbb671179c35b6f74cf65646187` |
| `pipeline_run.json` | <0,01 MB | `bd75132c8110d7499924fc6e0162a319e2f5f4b5b8eeb277838155a088581879` |
| `quality_filter_report.json` | <0,01 MB | `25a0ecac2a2ba38f75e6c08be478f6ae58c931a4f9f53275c4cd924ed25203fa` |
| `dataset_manifest.json` | <0,01 MB | `6ac1dfe629995a2afeb34b73d23a66749ab73d5ea5bfb5d67d285f85953ebdb9` |

---

## 11. Doğrulama, Regresyon ve Tekrarlanabilirlik Komutları

### Çalıştırılan Komutlar

```powershell
# 1. Sabitlenmiş açık lisanslı veri kümelerini indir (.runtime_cache/external_sources)
$env:PYTHONPATH = 'src'
.\.venv-recovery\Scripts\python.exe -m codematch.multilang_acquire

# 2. Experiment 06C tam pipeline (Dataset v3 + Mining + Triplet Export + Baseline Test Eval)
$env:PYTHONPATH = 'src'
.\.venv-recovery\Scripts\python.exe -m codematch.experiment06c_pipeline

# 3. Tüm otomatik test paketi (Experiment 01 -> 06C)
$env:PYTHONPATH = 'src'
.\.venv-recovery\Scripts\python.exe -m pytest -q
```

### Doğrulama Sonuçları

- **Otomatik testler:** **107 passed in 40.60s** (`100` mevcut test + `7` yeni Experiment 06C testi, `0` hata).
- **Önceki deneylerin değişmezliği:** Experiment 01–06B kapsamındaki **137/137** frozen artifact dosyasının tamamı SHA-256 karşılaştırmasından **`changed: 0, missing: 0`** ile geçti (`expanded_v1`, `expanded_v2`, tüm eski `results/` ve `models/` değişmedi).
- **Fine-tuning hazırlık kapısı:** `fine_tuning_ready=true`.

---

## 12. Sonraki Adım — Experiment 07 (Google Colab T4 GPU LoRA Contrastive Fine-Tuning)

`results/experiment_06c_multilang_dataset_v3/colab_training_manifest.json` ile hazır hale getirilen `contrastive_train.jsonl` (4.942 triplet) ve `contrastive_dev.jsonl` (1.111 triplet) dosyaları kullanılarak bir sonraki aşamada:
1. CodeMatch kaynak kodunda yeniden üretilebilir LoRA contrastive eğitim modülü + tek tıkla çalıştırılabilir Google Colab T4 GPU notebook'u (isim-maskeleme veri artırması + InfoNCE/MultipleNegativesRankingLoss + `dev` erken durdurma) hazırlanacaktır.
2. Kullanıcı Colab'da eğitimi çalıştırıp küçük (~10–25 MB) LoRA adaptör ağırlıklarını `models/` altına indirecektir.
3. Yerel ortamda kilitli `expanded_v3` `test` split (orijinal + fonksiyon adı maskeli) ve `expanded_v1`/`expanded_v2` üzerinde **Eğitim Öncesi vs Sonrası** bilimsel değerlendirme raporu (`EXPERIMENT_07_..._FINAL_REPORT.md`) üretilecektir.
