# CodeMatch Proje Backlog'u

**Güncelleme:** 2026-11-02  
**Öncelik:** P0 kritik, P1 yüksek, P2 orta, P3 düşük.  
**Durum:** TODO, IN PROGRESS, BLOCKED, DONE.

## Phase 00 — Audit ve planlama

| ID | Başlık | Açıklama | Öncelik | Bağımlılıklar | Durum | Acceptance Criteria |
|---|---|---|---|---|---|---|
| AUD-001 | Repository envanteri | Parser, extractor, normalizer, similarity, runner, dataset, test ve sonuçları incele | P0 | — | DONE | Gerçek dosyalara dayalı bulgular `MASTER_PLAN` ve `ARCHITECTURE` içinde |
| AUD-002 | Deney 01 yeniden üretimi | Testleri ve runner'ı çalıştır | P0 | AUD-001 | DONE | 11/11 test; 13 skor yeniden üretildi |
| AUD-003 | FP/FN kök neden analizi | Operatör ve parent-mismatch etkisini açıkla | P0 | AUD-002 | DONE | Formül ve örneklerle belgelendi |
| DOC-001 | Zorunlu dokümantasyon | Dokuz Türkçe plan belgesini oluştur | P0 | AUD-001..003 | DONE | Tüm adlandırılmış dosyalar mevcut ve bağlantılar doğrulanmış |

## Phase 01 — Experiment 02

| ID | Başlık | Açıklama | Öncelik | Bağımlılıklar | Durum | Acceptance Criteria |
|---|---|---|---|---|---|---|
| DAT-001 | FunctionRecord şeması | Sürümlü JSONL/dataclass sözleşmesi ve SourceRef | P0 | DOC-001 | DONE | Şema doğrulama, round-trip ve version testleri geçer |
| DAT-002 | EXP-02 qrel şeması | Query, graded relevance, assumptions, group ID | P0 | DAT-001 | DONE | Unknown ile 0 ayrılır; invalid ID reddedilir |
| DAT-003 | Deney 01 importer | 20 fonksiyon ve 13 çifti yeni şemaya kayıpsız aktar | P0 | DAT-001, DAT-002 | DONE | Pair ID/etiket/skor baseline eşleşir |
| DAT-004 | Genişletilmiş pilot set | 12 kategori, 24 aile, 120 fonksiyon ve kontrollü hard-negative kayıtları | P0 | DAT-002 | DONE | Manifest 120 fonksiyon, 24 sorgu, 2.856 qrel ve 48 hard-negative karşı örneğini raporlar |
| DAT-005 | Group split + leakage audit | Task-family split, exact/near duplicate taraması | P0 | DAT-004 | DONE | 60/30/30 group split; family, duplicate group ve content hash sızıntısı 0 |
| EMB-001 | EmbeddingAdapter protokolü | Modelden bağımsız encode metadata sözleşmesi | P0 | DAT-001 | DONE | Fake adapter shape/cache/error testleri ve gerçek adapter contract testleri geçer |
| EMB-002 | CodeT5+ 110M adapter | Revision-pinned, batch'li, cache'li yerel inference | P0 | EMB-001 | DONE | 256 boyut, norm≈1, batch/single, pinned artifact ve CPU full-corpus koşusu geçti |
| EMB-003 | UniXcoder adapter | Resmi encoder-only masked-mean pooling | P0 | EMB-001 | TODO | Pooling mask testi, norm ve CPU smoke test geçer |
| EMB-004 | CodeXEmbed kapısı | Lisans, artifact ve custom-code incelemesi | P1 | EMB-001 | TODO | Dahil/haric kararı gerekçeli; dahilse revision/hash pinli |
| EXP-201 | Ortak experiment runner | AST ve embedding sonuçlarını aynı manifestte üret | P0 | DAT-003, EMB-002 | DONE | Aynı frozen pool'da AST/embedding all/train/dev/test JSON/JSONL/CSV üretildi |
| EXP-202 | Ranking metrikleri | P@K, R@K, MRR, NDCG, candidate recall | P0 | DAT-002 | DONE | Tie/empty/unknown için unit testler ve bilinen fixture sonucu |
| EXP-203 | Pair metrikleri | Precision/Recall/F1/FPR/AUPRC; dev threshold | P1 | DAT-002 | TODO | Test threshold değiştiremez; class mapping manifestte |
| EXP-204 | Robustness koşuları | Rename/comment/misleading-name/operator delta | P1 | DAT-004, EMB-002, EMB-003 | DONE | Beş koşullu 120-fonksiyon matrisi, full ranking ve gerçek CodeT5+ sonuçları üretildi |
| EXP-205 | Sistem benchmark'ı | Cold/warm latency, throughput, RSS/VRAM | P1 | EMB-002, EMB-003 | IN PROGRESS | CPU load/encode/search/RSS ölçüldü; tekrarlı p50/p95 ve ikinci model bekliyor |
| EXP-206 | EXP-02 final raporu | Aynı testte modeller, AST baseline ve hata analizi | P0 | EXP-201..205 | IN PROGRESS | CodeT5+ ve AST raporu tamam; ikinci model, bootstrap CI ve hibrit ablation bekliyor |

## Phase 02–03 — Hibrit motor ve benchmark

| ID | Başlık | Açıklama | Öncelik | Bağımlılıklar | Durum | Acceptance Criteria |
|---|---|---|---|---|---|---|
| HYB-001 | Operator features | Operator histogram/sequence ve uyumsuzluk sinyali | P1 | EXP-206 | DONE | Operator/API ablation ve hard-negative etkisi 2.856 pair üzerinde ölçüldü |
| HYB-002 | I/O ve side-effect özeti | Annotation/return/exception/mutation/IO özellikleri | P1 | DAT-001 | DONE | Unknown korunuyor; return/exception/mutation fixture testleri geçiyor |
| HYB-003 | Weighted ranker | Dev-only ağırlık seçimi | P1 | HYB-001, HYB-002 | DONE | Dört weighted yöntem dev-only grid ile seçildi; test tuning'e girmedi |
| HYB-004 | RRF ranker | Semantic ve structural listeleri birleştir | P1 | EXP-201 | DONE | RRF k=60 ile aynı Top-20 pool'da weighted yöntemlerle kıyaslandı |
| HYB-005 | DFG/CFG pilot | Hafif graph fingerprint vs GraphCodeBERT preprocessing | P2 | EXP-206 | TODO | Kalite ve preprocessing latency birlikte raporlanır |
| BEN-001 | Dataset annotation guide | Etiket/domain/exception/side-effect kuralları | P0 | DAT-004 | TODO | İki örnek annotator pilotu ve anlaşmazlık süreci |
| BEN-002 | Sürümlü benchmark v1 | Group split'li, leakage-denetimli set | P0 | BEN-001, DAT-005 | TODO | Dataset card, provenance ve immutable manifest |
| BEN-003 | Statistical analysis | Bootstrap CI, paired model karşılaştırması | P1 | BEN-002 | IN PROGRESS | Query-level bootstrap ve seed tamam; paired delta/permutation ve gerçek benchmark bekliyor |

## Phase 04–05 — İndeks ve Adaptive Library

| ID | Başlık | Açıklama | Öncelik | Bağımlılıklar | Durum | Acceptance Criteria |
|---|---|---|---|---|---|---|
| IDX-001 | Exact index oracle | NumPy cosine + SQLite metadata | P0 | EMB-001 | IN PROGRESS | Exact NumPy cosine ve deterministik ranking geçti; SQLite metadata katmanı bekliyor |
| IDX-002 | ANN benchmark | FAISS/HNSW/Qdrant aday karşılaştırması | P1 | IDX-001, BEN-002 | TODO | 100/1K/10K/100K Recall@K, latency, RAM/disk |
| IDX-003 | Incremental update | Upsert/delete/tombstone/model-version invalidation | P0 | IDX-001 | TODO | Add/edit/delete/idempotency/crash fixture geçer |
| LIB-001 | Library manifest | Source, revision, license, adapter/model/index sürümü | P0 | DAT-001 | TODO | Şema ve compatibility checker testleri |
| LIB-002 | Language detection | Repository dil envanteri ve destek seviyesi | P1 | LIB-001 | TODO | Detected/parse/index/compare ayrı raporlanır |
| LIB-003 | Source discovery policy | GitHub/dataset/package kaynak ve izin politikası | P0 | LIB-001 | TODO | Ağ erişimi ve lisans kapıları belgeli |
| LIB-004 | License gate | SPDX allow/deny/quarantine ve provenance | P0 | LIB-003 | TODO | Belirsiz/çatışan lisans publish'i engeller |
| LIB-005 | Quality filter | Parse, length, generated, wrapper, dependency özellikleri | P1 | LIB-003 | TODO | Stratified manual audit ile hata oranı raporu |
| LIB-006 | Deduplication | Exact ve near-duplicate pipeline | P1 | LIB-005 | TODO | Duplicate cluster manifesti; false merge audit'i |
| LIB-007 | Builder orchestration | Acquire→parse→filter→dedup→embed→index→publish | P0 | LIB-004..006, IDX-003 | TODO | İlk build, no-op ikinci build, delta update geçer |

## Phase 06–08 — Çok dil, IDE, güvenlik

| ID | Başlık | Açıklama | Öncelik | Bağımlılıklar | Durum | Acceptance Criteria |
|---|---|---|---|---|---|---|
| LNG-001 | LanguageAdapter protokolü | Capability flag'li adapter contract | P1 | DAT-001 | TODO | Python adapter conformance suite geçer |
| LNG-002 | İkinci dil pilotu | Java önerilir; veri/embedding/adapters | P2 | LNG-001, LIB-007 | TODO | Parse/index/query uçtan uca; destek sınırı açık |
| API-001 | Yerel servis API | Versioned, cancellable query/index endpoints | P1 | HYB-003/004, IDX-003 | TODO | Contract, timeout ve concurrency testleri |
| VSC-001 | Extension shell | Workspace activation, command/CodeLens | P2 | API-001 | TODO | Editörü bloklamadan örnek öneri gösterir |
| VSC-002 | Açıklama paneli | Bileşen skorları, source/license/compatibility | P1 | VSC-001 | TODO | Eşdeğerlik/çalışabilirlik garantisi dili içermez |
| SEC-001 | Threat model | Repo/model/dataset/sandbox/supply-chain tehditleri | P0 | LIB-003 | TODO | Varlık, aktör, trust boundary ve mitigation listesi |
| SEC-002 | Sandboxed execution | Network deny, timeout, CPU/RAM/process limit | P0 | SEC-001 | TODO | Kötü amaçlı fixture host'a erişemez; kill/recovery testleri |
| BEH-001 | Differential testing pilot | Output/exception/side-effect evidence | P2 | Frozen trusted fixture pilotu | DONE | Domain, return/type/exception/mutation ve counterexample artifact'leri kayıtlı; dış kod blocked |
| BEH-002 | Güvenli behavioral sandbox | Network deny, read-only FS, CPU/RAM/process limitleri | P0 | SEC-001, SEC-002 | TODO | Güvenilmeyen fixture host kaynaklarına erişemez; timeout/crash/recovery testleri geçer |
| BEH-003 | Behavioral benchmark adjudication | Qrel/case bağımsız inceleme ve gerçek repository holdout | P0 | BEN-001, BEN-002 | TODO | Cross-family uyuşmazlıklar çözülür; kör holdout ve annotator agreement raporlanır |
| BEH-004 | Behavioral performance benchmark | Spawn/load/execute p50/p95, throughput ve peak RSS | P1 | BEH-002 | TODO | Güvenlik politikası sabitken cold/warm ve kaynak kullanımı gerçek ölçülür |
| FIN-001 | Final reproducibility pack | Env lock, manifests, commands, artifact checksums | P0 | Tüm aşamalar | TODO | Temiz ortamda rapor yeniden üretim kılavuzu |

## Sıradaki iş

`SEC-001` + `SEC-002` + `BEH-002`: davranışsal worker'ı gerçek OS/container sandbox ile network, filesystem, process, CPU ve RAM sınırlarına al. Paralelde `BEN-001` + `BEN-002` + `BEH-003` ile lisans/provenance doğrulanmış, bağımsız etiketlenmiş gerçek repository holdout'u hazırla ve üç cross-family qrel uyuşmazlığını yeni dataset revision'ında adjudicate et. Frozen eski deneyler değiştirilmeyecektir.

## Experiment 06A sonrası işler (2026-11-24)

| ID | İş | Durum | Kabul kapısı |
|---|---|---|---|
| BEH-005 | Bağımsız pozitif sözleşme inceleme kaydı | IN PROGRESS | `positive_evidence_review.py` eklendi; 22 dar sonlu-domain çifti biçimsel doğrulandı, 227 sınırsız-domain çifti bağımsız insan incelemesi kuyruğunda |
| DAT-006 | Normalize kaynak split çakışmalarını yeni revision'da gider | DONE | `expanded_v2` (600 fonksiyon, 117 aile) connected-component split ile 4+1 çakışma ve 24 near-clone kümesi çözüldü; leakage=0, frozen `expanded_v1` korundu |
| BEH-006 | Sözleşme parser ve ayırt edici vaka kapsamını genişlet | DONE | 20 alan için `V2CaseFactory`, batch worker `behavioral_worker_v2`, 809 çift / 5.326 yürütülen vaka / 2.189 karşı örnek doğrulandı |
| ML-001 | Contrastive fine-tuning hazırlık kapısı | BLOCKED | 26 train / 8 dev formal-proof triplet üretildi; ancak çok-alanlı bağımsız insan onayı ve >=50 benzersiz eğitim ailesi sağlanana kadar `fine_tuning_ready=false` |

## Experiment 06B sonrası işler (2026-12-11)

| ID | İş | Durum | Kabul kapısı |
|---|---|---|---|
| REV-001 | 227 sınırsız-domain çiftinin bağımsız insan sözleşme incelemesi | TODO | Harici insan hakemleri kaynak hash bağlamalı `reviewer_type=independent_human` imzası üretir |
| EXT-001 | Gerçek açık kaynak (SPDX + commit-pinned) holdout alımı | TODO | Lisans/provenance doğrulamalı harici fonksiyonlar toplanır; yürütme için ayrı OS sandbox beklenir |
| ML-002 | CodeT5+ contrastive fine-tuning (Experiment 07) | READY | Experiment 06C (`expanded_v3`: 4.942 train / 1.111 dev çok dilli triplet, 0 sızıntı, `fine_tuning_ready=true`) tamamlandı; Google Colab T4 GPU LoRA eğitimi başlatılabilir, test split kapalı kalır |
| DAT-007 | Multi-language `LanguageAdapter` (Python/Java/C++) + `expanded_v3` Dataset & Baseline (Experiment 06C) | DONE | 4.530 fonksiyon (1.859 Py, 1.335 Java, 1.336 C++), 879 aile, 0 sızıntı, 4.942 train / 1.111 dev triplet, kilitli orijinal+maskeli baseline, 107/107 test; rapor: `docs/EXPERIMENT_06C_MULTILANG_DATASET_V3_FINAL_REPORT.md` |
