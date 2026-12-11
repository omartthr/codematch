# CodeMatch Sistem Mimarisi

**Durum:** hedef mimari; yalnız mevcut AST baseline bileşenleri uygulanmıştır.  
**İlke:** retrieval, reranking ve equivalence evidence birbirinden ayrıdır.

## 1. Mevcut mimari

```mermaid
flowchart LR
    F[functions.py] --> P[parser.py / Tree-sitter]
    P --> I[FunctionInfo]
    I --> E[extractor.py]
    I --> N[normalizer.py]
    I --> R[Raw node-type sequence]
    N --> A[Normalized ASTNode]
    R --> S1[SequenceMatcher]
    A --> S2[Ordered tree alignment + Dice]
    J[pairs.json] --> X[experiment.py]
    E --> X
    S1 --> X
    S2 --> X
    X --> C[CSV]
    X --> M[Markdown rapor]
```

### Modül denetimi

| Bileşen | Güçlü yön | Sınır / borç | Karar |
|---|---|---|---|
| Parser | Güncel Tree-sitter API, syntax error kontrolü, nested function ve benzersiz kimlik | decorator/async/lambda ayrı temsil değil; kapsam çözümlemesi sınırlı | Koru, `PythonLanguageAdapter` arkasına al |
| Extractor | Basit, açıklanabilir özellikler | tip, operator histogramı, I/O ve side-effect yok | Genişlet, mevcut anahtarları baseline olarak dondur |
| Normalizer | Immutable ağaç; parametre/yerel ad eşleme; literal/operator korunur | comprehension, walrus, destructuring, global/nonlocal, pattern binding ve shadowing tam değil | Koru; symbol-table geçişini ayrı sürümle |
| Raw similarity | Hızlı, deterministik ve açıklanabilir | değer/isim/operator kör; edit benzerliği semantik değil | Baseline olarak dondur |
| Structural similarity | Hiyerarşi ve sıra duyarlı; simetrik | tek node eşit ağırlık; parent mismatch alt ağacı yok eder; pahalı recursive DP | Baseline olarak dondur, üretim reranker'ı sayma |
| Runner | Tek komutla CSV/rapor | config/seed/env/model manifesti yok; ranking metriği yok | Deney framework'üne evrilt |
| Dataset | Varsayım metni var | 13 çift, yalnız 2 “different”, ranking pool/split/provenance yok | Sanity set olarak koru, benchmark sayma |

## 2. Hedef katmanlar

```mermaid
flowchart TB
    subgraph Sources[Kaynak katmanı]
      CR[Core Reference]
      PR[Personal Repositories]
      AL[Adaptive Language Library]
    end
    subgraph Ingestion[Alım ve temsil]
      LD[Language Detector]
      LA[Language Adapter]
      CFR[Common Function Record]
      QG[Quality + License Gate]
      DD[Exact/Near Dedup]
    end
    subgraph Indexing[İndeksleme]
      EM[Embedding Adapter]
      VM[Vector Index]
      MM[SQLite Metadata]
      SM[Structural Index / Features]
    end
    subgraph Query[Sorgu ve kanıt]
      QR[Query Representation]
      ER[Semantic Top-N]
      SR[Optional Structural Top-N]
      FU[Candidate Fusion]
      RR[Static Re-ranker]
      BE[Sandboxed Behavioral Evidence]
      EX[Explanation + Confidence]
    end
    CR --> LD
    PR --> LD
    AL --> LD
    LD --> LA --> CFR --> QG --> DD
    DD --> EM --> VM
    DD --> MM
    DD --> SM
    QR --> EM --> ER
    QR --> SR
    VM --> ER
    SM --> SR
    ER --> FU
    SR --> FU
    FU --> RR --> BE --> EX
    MM --> RR
```

## 3. Common Function Record

Embedding motoru doğrudan Tree-sitter `Node` nesnesine bağlanmamalıdır; bu nesne process/serialization sınırına uygun değildir. Kalıcı ve sürümlü veri sözleşmesi önerisi:

```json
{
  "schema_version": "1.0",
  "function_id": "sha256:<canonical-record-hash>",
  "language": "python",
  "qualified_name": "package.module.Class.method",
  "source_code": "def ...",
  "normalized_code": null,
  "signature": {"parameters": [], "return_annotation": null},
  "source": {
    "kind": "core|personal|adaptive",
    "repository": null,
    "revision": null,
    "path": "module.py",
    "start_line": 1,
    "end_line": 5,
    "license_spdx": null
  },
  "static_features": {
    "ast_node_count": 0,
    "operators": {},
    "calls": [],
    "side_effect_flags": [],
    "input_contract": null,
    "output_contract": null
  },
  "content_hash": "sha256:...",
  "parser": {"name": "tree-sitter-python", "version": "0.25.x"}
}
```

Vektör kaydı ayrı tutulur:

```text
EmbeddingRecord(function_id, model_id, model_revision, tokenizer_revision,
                preprocessing_version, pooling, dimension, dtype,
                vector_hash, created_at)
```

Bu ayrım aynı fonksiyonu farklı modellerle yeniden gömmeyi, stale vektörleri bulmayı ve metadata'yı modelden bağımsız güncellemeyi sağlar.

## 4. Ana arayüzler

```python
class LanguageAdapter(Protocol):
    def parse_functions(self, source: str, origin: SourceRef) -> list[FunctionRecord]: ...
    def static_features(self, function: FunctionRecord) -> StaticFeatures: ...
    def capabilities(self) -> CapabilitySet: ...

class EmbeddingAdapter(Protocol):
    model_id: str
    dimension: int
    def encode(self, functions: list[FunctionRecord]) -> "ndarray": ...

class VectorIndex(Protocol):
    def upsert(self, records: list[EmbeddingRecord]) -> None: ...
    def search(self, vector: "ndarray", k: int, filters: dict) -> list[Hit]: ...

class Ranker(Protocol):
    def rank(self, query: FunctionRecord, candidates: list[Hit]) -> list[Recommendation]: ...
```

İlk uygulamada `ExactNumpyIndex` deney oracle'ı, `SQLiteMetadataStore` provenance kaynağı olur. FAISS/HNSW ancak exact sonuçlarla Recall@K ölçüldükten sonra eklenir.

## 5. Sorgu veri akışı

```mermaid
sequenceDiagram
    participant IDE as VS Code (gelecek)
    participant API as Local CodeMatch API
    participant PAR as Python Adapter
    participant EMB as Embedding Adapter
    participant IDX as Vector/Structural Index
    participant RER as Hybrid Re-ranker
    participant SAN as Sandbox (opsiyonel)
    IDE->>API: function source + workspace context
    API->>PAR: parse/validate
    PAR-->>API: FunctionRecord + static features
    API->>EMB: encode
    EMB-->>API: normalized vector
    API->>IDX: semantic Top-N (+ optional structural Top-N)
    IDX-->>API: candidate IDs and component scores
    API->>RER: query, candidates, metadata
    RER-->>API: reranked candidates + evidence
    opt safe and policy-approved
      API->>SAN: differential tests
      SAN-->>API: bounded behavioral evidence
    end
    API-->>IDE: recommendations, reasons, source, license, uncertainty
```

### Ranking sözleşmesi

- `semantic_score`, `ast_score`, `operator_score`, `io_compatibility`, `dataflow_score` ve `behavioral_evidence` ayrı alanlardır.
- Birleşik skor yalnız dev/tuning setinde seçilen sürümlü bir ranker tarafından üretilir.
- “Equivalent” çıktısı salt skordan türetilmez. Davranışsal kanıt bile yalnız sınanmış girdi alanı için raporlanır.
- Eksik sinyal `0` sayılmaz; `missing/not_applicable` olarak taşınır.

## 6. Adaptive Function Library Builder

```mermaid
stateDiagram-v2
    [*] --> DetectLanguage
    DetectLanguage --> CheckLibrary
    CheckLibrary --> Reuse: compatible library exists
    CheckLibrary --> Discover: missing or stale
    Discover --> LicenseGate
    LicenseGate --> Reject: unknown/denied
    LicenseGate --> Acquire: allowed
    Acquire --> Parse
    Parse --> QualityFilter
    QualityFilter --> Deduplicate
    Deduplicate --> Embed
    Embed --> BuildIndex
    BuildIndex --> Validate
    Validate --> Publish: atomic manifest switch
    Publish --> Reuse
    Reuse --> [*]
```

### Kalıcılık ve artımlılık

- `library_manifest.json`: kaynak URL/dataset, immutable revision, lisans politikası, adapter/model/index sürümleri ve kayıt sayıları.
- `content_hash`: değişmeyen dosyayı yeniden parse etmeme.
- `function_hash`: değişmeyen fonksiyonu yeniden embed etmeme.
- Yeni indeks geçici sürümde kurulur; doğrulama geçince atomik olarak aktif manifest değiştirilir.
- Silinen/değişen kayıtlar tombstone ile işaretlenir; yarım işlem aktif indeksi bozmaz.

### Kalite filtresi

Parse edilemeyen, aşırı kısa/uzun, generated/minified, yalnız wrapper, çözülmeyen proje-içi bağımlılığı yüksek, test/fixture kopyası veya lisansı belirsiz kod ayrı neden kodlarıyla reddedilir. Eşikler ölçülmeden kesinleştirilmez.

## 7. Güvenlik ve mahremiyet sınırları

- Personal Repository içeriği varsayılan olarak yerel model ve yerel indeksten çıkmaz.
- Harici kaynak alma ağ erişimi, lisans kararı ve kullanıcı politikasıyla açıkça sınırlandırılır.
- Model artifact'leri revision/hash ile sabitlenir; `trust_remote_code=True` gereken modeller izole inceleme ve pin olmadan çalıştırılmaz.
- Güvenilmeyen kaynak kodu parse etmek ile çalıştırmak farklı trust seviyeleridir; davranışsal çalışma yalnız network kapalı, kaynak limitli sandbox'ta yapılır.
- Log'lar varsayılan olarak kaynak kodu değil kimlik/hash ve ölçüm metadata'sı taşır.

## 8. Gözlemlenebilirlik ve sürümleme

Her sorgu deney/üretim kaydında şu sürümler yer alır: dataset, function schema, parser, preprocessing, model + revision, pooling, index, ranker ve config. Ölçümler `retrieval_ms`, `rerank_ms`, `total_ms`, aday sayısı ve cache hit bilgilerini içerir. Ham özel kod telemetriye girmez.

## 9. Mimari kabul ölçütleri

- Mevcut 11 test ve Deney 01 skorları geriye dönük baseline olarak korunur.
- Aynı manifest ve model cache'i ile deterministik CPU inference tolerans içinde aynı vektörü üretir.
- Her recommendation gerçek kaynak, revision/path, lisans ve bileşen skorlarına bağlanır.
- Dil tespiti ile destek seviyesi ayrı alanlardır.
- Adaptive builder tekrar çalıştığında değişmeyen içeriği işlememesi test edilir.
- Retrieval motoru ve ranker bağımsız ablation'a izin verir.

## 10. Behavioral Compatibility Engine v1

Experiment 05 ile ranking sonrasına ayrı bir kanıt katmanı eklenmiştir:

```text
Frozen Top-K hit
  → FixtureRegistry (default deny, identity/provenance/SHA)
  → BehavioralCaseFactory (explicit domain + deterministic cases)
  → BehavioralRunner (short-lived JSON worker + timeout)
  → BehavioralCompatibilityEngine (value/type/exception/mutation)
  → status + counterexample artifacts
```

`embedding_similarity` retrieval sinyalidir; `behavioral_status` yürütme kanıtıdır. Birleşik veya örtük “equivalence yüzdesi” üretilmez. Passing vakalar yalnız `compatible_on_tested_inputs` olarak sunulur.

Worker caller-controlled source, module path veya callable kabul etmez. Yalnız registry ID çözer. Frozen fixture byte hash'i ve provenance uyuşmadan yüklenmez. Query/candidate input'ları ayrı decode edilerek mutation izolasyonu sağlanır. JSON value contract'i desteklenmeyen object tiplerini reddeder; pickle/eval kullanılmaz.

Bu v1 mimarisi güvenlik sandbox'ı değildir. Trusted benchmark dışındaki bütün kod yürütmesi, network/filesystem/process/CPU/RAM izolasyonlu ayrı sandbox katmanı tamamlanana kadar blocked kalır.

## Behavioral Engine v1.5 veri hazırlama katmanı

```text
Frozen contract cases + declared input contracts
  -> deterministic generator + per-case shared-domain status
  -> v1 default-deny registry / short-lived worker
  -> v1 behavioral comparison
  -> evidence-based label validator (behavior != training eligibility)
  -> family/source/split leakage audit
  -> fail-closed contrastive JSONL export
```

Bu katman `experiment06a_reliability_pipeline.py` ile terminalden çalışır. V1 worker ve web doğrulama yolu korunur. Dış kaynak kodu çalıştırma izni eklenmedi.

## 11. Dataset v2 (expanded_v2) ve Experiment 06B Eğitim Hazırlığı Mimarisi

Experiment 06B ile eski `expanded_v1` ve v1/v1.5 artifact'leri dondurulmuş kalarak yeni `expanded_v2` veri hattı eklenmiştir:

```text
Legacy expanded_v1 (read-only bridge) + Controlled Synthetic Catalogs (20 domains, 117 families, 600 fns)
  -> dataset_v2_integrity.py (exact / normalized / alpha-AST / near-clone clustering)
  -> Union-Find connected-component splitter (train/dev/test + 7-way leakage audit)
  -> dataset_v2_builder.py -> datasets/experiment_06b/expanded_v2/
  -> DatasetV2FixtureRegistry (default-deny, manifest SHA-256, quarantine block)
  -> BehavioralRunnerV2 / behavioral_worker_v2.py (batched short-lived subprocess, non-OS-sandbox)
  -> positive_evidence_review.py (FiniteDomainFormalVerifier vs human review queue)
  -> hard_negative_mining.py (frozen CodeT5+ 110M, strict train/dev-only isolation; test never indexed)
  -> contrastive_v2_exporter.py (anti-inflation fail-closed triplets + fine_tuning_ready gate)
```

- `family_id` ve `semantic_task` açıkça ayrılmıştır; qrel kayıtları ile behavioral evidence ayrı dosyalardadır.
- `FiniteDomainFormalVerifier` yalnızca sınırlı ve sonlu beyan edilmiş domain'lerde %100 tüketici gerçek worker doğrulaması yapar; `independently_reviewed_contract=False` bayrağını insan onayıyla karıştırmaz.
- Karantinadaki 5 eski duplikasyon takma adı default-deny registry tarafından yürütmeden engellenir.

## 12. Çok Dilli `LanguageAdapter` ve Dataset v3 (`expanded_v3`) Mimarisi (Experiment 06C)

Experiment 06C ile CodeMatch tek dilden çok dilli (`Python + Java + C++`) ayrıştırma, normalizasyon ve eğitim hazırlığı mimarisine genişletilmiştir:

```text
Pinned Sources (expanded_v2 read-only + THUDM/humaneval-x [Apache-2.0] + codeparrot/xlcost [CC-BY-SA-4.0])
  -> multilang_acquire.py (SHA-256 pinned cache in .runtime_cache/external_sources/)
  -> language_adapter.py (Tree-sitter Python / Java / C++ extraction + local-scope alpha-AST digest)
  -> dataset_v3_builder.py (detokenizer + strict quality filter + default-deny external policy)
  -> dataset_v3_integrity.py (exact / alpha-AST / cross-family near-clone + stratified Union-Find split + 7-way audit)
  -> datasets/experiment_06c/expanded_v3/ (4.530 functions, 879 families, 0 leakage)
  -> experiment06c_pipeline.py (length-bucketed frozen CodeT5+ split-isolated mining + 06B evidence merge + locked test original & name-masked baseline)
  -> results/experiment_06c_multilang_dataset_v3/ (contrastive_train/dev.jsonl + colab_training_manifest.json)
```

- Harici açık kaynak kodları (`blocked_unreviewed_external`) ve Java/C++ kayıtları (`can_run_behavioral_worker=False`) hiçbir koşulda yerel behavioral worker'da çalıştırılmaz.
- Kilitli `test` split'i mining ve triplet export'tan tamamen izoledir; yalnızca salt-okunur eğitim öncesi/sonrası (orijinal ve fonksiyon adı maskeli) değerlendirmede kullanılır.
