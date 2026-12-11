# CodeMatch Deney Planı

**Sürüm:** 1.0  
**Ana çalışma:** EXP-02 — Embedding-Based Functional Similarity  
**Ön kayıt ilkesi:** test sonuçlarına bakmadan veri manifesti, metrikler, model revision'ları ve acceptance criteria commit/hash ile dondurulur.

## 1. EXP-01 — AST baseline yeniden üretimi

| Alan | Tanım |
|---|---|
| Research Question | Mevcut raw ve normalized AST skorları yeniden üretilebilir mi; bilinen FP/FN mekanizması nedir? |
| Hypothesis | Aynı AST iskeletli farklı operatörler yüksek; farklı algoritmalı eşdeğerler düşük skor alacaktır. |
| Dataset | 20 fonksiyon, 13 etiketli çift (`datasets/experiment_01`) |
| Baseline | Raw preorder node types + SequenceMatcher; normalized ordered tree + Dice |
| Proposed Method | Yok; audit ve yeniden üretim |
| Metrics | Çift skorları, sınıf ortalamaları, test pass/fail |
| Procedure | `PYTHONPATH=src python -m pytest -q`; `python -m codematch.experiment` |
| Limitations | 13 seçili çift; ranking pool yok; class imbalance; confidence interval anlamsız derecede geniş olabilir |
| Acceptance | 11 test geçer ve 13 skor mevcut CSV ile eşleşir |

**Gerçek sonuç (2026-10-29):** 11/11 test geçti; 13 skor yeniden üretildi. Equivalent normalized mean 0,6605, related/non-equivalent 0,8161, different 0,4549.

## 2. EXP-02 — Araştırma soruları ve hipotezler

### RQ1 — Embedding, AST-only baseline'dan daha iyi retrieval yapıyor mu?

**H1:** embedding modelleri `sum_builtin/sum_loop`, `max_builtin/max_loop` ve `absolute_branch/absolute_expression` gibi farklı AST'li eşdeğerlerde Recall@K/MRR'ı artıracaktır.  
**Karşı risk:** lexical ipuçları nedeniyle hard-negative'ler de yükselebilir.

### RQ2 — Operatör hard-negative'leri ayrılıyor mu?

**H2:** code-aware embedding `add/subtract/multiply` ayrımını raw AST'den iyi yapar; fakat küçük fonksiyonlarda bağlam azlığı yüzünden hata devam edebilir.

### RQ3 — İsim ve comment müdahalelerine dayanıklılık nedir?

**H3:** semantic-preserving rename sonrası relevant sıralaması tamamen çökmemelidir; yanıltıcı isim relevant olmayan kodu belirgin biçimde yükseltiyorsa lexical shortcut vardır.

### RQ4 — Hangi model kalite/maliyet Pareto sınırındadır?

**H4:** daha büyük/güncel model kaliteyi artırabilir, fakat p95 latency ve RAM maliyeti taşınabilir IDE hedefi için baskın olabilir.

### RQ5 — AST yeniden sıralama embedding'e ek değer sağlıyor mu?

**H5:** operatör-duyarlı yapısal sinyal hard-negative FPR'ı azaltabilir; mevcut normalized AST ise farklı algoritmalı eşdeğerleri aşağı itebileceğinden katkı kategoriye bağlıdır.

## 3. Veri tasarımı

### 3.1 Sanity set

Mevcut 13 çift kimlik ve etiket değiştirilmeden korunur. Bu set regresyon ve hata örneğidir; nihai başarı beyanı için kullanılmaz.

### 3.2 Genişletilmiş fonksiyon kategorileri

| Kategori | Örnek/üretim biçimi | Beklenen etiket |
|---|---|---|
| Aynı kod, aynı isim | exact copy | Equivalent; duplicate flag |
| Aynı kod, farklı isim | alpha-renaming | Equivalent |
| Aynı işlev, farklı AST | branch vs expression | Equivalent |
| Aynı işlev, farklı algoritma | builtin vs loop/recursion | Equivalent (domain açık) |
| Aynı AST, farklı operator | `+`, `-`, `*`; `<`, `<=` | Non-equivalent / hard negative |
| Aynı I/O tipi, farklı işlev | sum vs max, abs vs parity | Non-equivalent |
| İlişkili niyet, farklı çıktı | index search vs contains | Functionally Related |
| Farklı control flow | for vs while | Equivalent veya Related; sözleşmeye bağlı |
| Yan etki farkı | pure return vs mutate/print | Non-equivalent |
| Exception farkı | sentinel vs raise | Non-equivalent |
| Belirsiz | dış API/sözleşme eksik | Unknown; primary metric dışı |

İlk pilot hedefi “en az N” gibi bilimsel gerekçesiz sayı değil, her kategori/task-family için yeterli sorgu ve hard-negative içeren dengeli kapsama ulaşmaktır. Uygulamadan önce dataset card gerçek sayıları raporlar; güç analizi veya bootstrap CI genişliği yetersizse veri artırılır.

### 3.3 Müdahale (intervention) seti

Her uygun temel fonksiyondan kontrollü varyantlar:

- `rename_parameters_locals`: semantik koruyan.
- `rename_function_misleading`: semantik koruyan, lexical cue bozucu.
- `remove_comments_docstrings`: semantik koruyan.
- `change_literal_boundary`: çoğunlukla semantik değiştiren hard negative.
- `change_operator`: semantik değiştiren hard negative.
- `reorder_independent_statements`: yalnız bağımsızlık manuel doğrulanırsa semantik koruyan.
- `builtin_to_loop`: manuel/domain doğrulamalı eşdeğer.

Her varyant `parent_id`, `transformation`, `semantic_intent`, `review_status` taşır. Otomatik transform “Equivalent” etiketi vermeye tek başına yetmez.

### 3.4 Ranking şeması

```json
{
  "query_id": "q:sum_builtin",
  "candidate_pool_id": "python-pilot-v1",
  "relevance": {
    "sum_loop": 2,
    "total_values": 2,
    "contains_value": 0
  },
  "assumptions": "finite numeric sequences ...",
  "group_id": "aggregation.sum"
}
```

NDCG için önerilen graded relevance: Equivalent=2, Functionally Related=1, Non-equivalent=0. Unknown qrel değerlendirmeye alınmaz; “0” sayılmaz.

### 3.5 Split ve leakage

- Split birimi tek fonksiyon değil `task_family/group_id`'dir.
- Bir temel fonksiyonun tüm rename/comment/operator varyantları aynı split'te kalır.
- Exact hash, normalized token hash ve near-duplicate fingerprint split'ler arası taranır.
- Dev split threshold/ağırlık seçimi içindir; test yalnız final koşuda açılır.
- Dış benchmark kullanılacaksa model pretraining sızıntısı olasıdır ve ayrı “external validity” sonucu olarak raporlanır.

## 4. Yöntemler ve dondurulmuş koşullar

| ID | Yöntem | Pooling/özellik |
|---|---|---|
| B0 | Random/tie-aware ranking | veri pipeline sanity baseline |
| B1 | Raw AST | mevcut node-type SequenceMatcher; kod değişmez |
| B2 | Normalized AST | mevcut ordered-tree Dice; kod değişmez |
| E1 | CodeT5+ 110M embedding | resmi 256-d output, L2 normalized |
| E2 | UniXcoder-base | resmi encoder-only masked-mean, L2 normalized |
| E3 | CodeXEmbed 400M_R | lisans/kaynak kapısı geçerse resmi encode yöntemi |
| H1 | E-best + B2 | dev'de weighted score |
| H2 | E-best + B1/B2 rank list | RRF; `k` dev'de |
| H3 | E-best + AST + operator + I/O | Phase 02, EXP-03 ablation |

Model revision, tokenizer revision, dtype, max length, truncation ve source preprocessing manifestte yer alır. E1/E2/E3 aynı fonksiyon metnini alır; model-spesifik prefix yalnız resmi model kartı gerektiriyorsa kaydedilir.

## 5. Metrikler

### Pair classification

- Precision, Recall, F1 ve False Positive Rate.
- AUROC yanında class imbalance için AUPRC.
- Threshold yalnız dev setinde seçilir; testte sabittir.
- `Functionally Related` için ya ayrı one-vs-rest analiz ya da pre-registered binary mapping; iki yaklaşım karıştırılmaz.
- Unknown primary denominator dışında, coverage olarak raporlanır.

### Ranking

- Precision@1/3/5 ve Recall@1/3/5/10.
- MRR: ilk relevant adayın sırası.
- NDCG@5/10: graded relevance.
- Candidate Recall@N: reranker öncesi tavan ölçümü.
- Query başına sonuç ve macro ortalama; çok adaylı family'lerin sonucu domine etmesi engellenir.

### Robustness

- Varyant öncesi/sonrası cosine ve rank delta.
- Relevant adayı Top-K dışına atma oranı.
- Misleading-name hard negative'in rank artışı.
- Kategoriye göre hata matrisi.

### Sistem

- Cold model load ve warm inference ayrı.
- Tek fonksiyon ve batch için p50/p95 latency, throughput.
- Peak RSS ve varsa peak VRAM.
- Vektör başına byte, indeks build time/disk.
- En az 1 warm-up ve yeterli tekrar; tekrar sayısı raporda gerçek değerle yazılır.

### Belirsizlik

- Query-level bootstrap %95 confidence interval.
- Aynı sorgularda modeller için paired bootstrap/permutation.
- Çoklu model/kategori kıyaslarında p-değeri tek başına karar değildir; effect size ve CI verilir.
- Küçük pilotta anlamlılık iddiası yerine belirsizlik genişliği raporlanır.

## 6. Uygulama prosedürü

1. `FunctionRecord`, qrel ve split JSONL şemalarını yaz; schema testlerini ekle.
2. Mevcut 20 fonksiyon/13 çifti kimlikleri korunarak içeri aktar.
3. Task-family ve kontrollü müdahale setini oluştur; iki aşamalı etiket incelemesi yap.
4. Split manifestini hash'le ve dondur.
5. B0/B1/B2 sonuçlarını yeni runner'da yeniden üret; eski CSV ile regresyon kontrolü yap.
6. E1 adapter'ını revision-pinned ve cache'li ekle; iki küçük fonksiyonla CPU smoke test yap.
7. Embedding norm, shape, determinism, batching ve truncation testleri ekle.
8. E1'i tüm dev/test protokolünde çalıştır; ham per-query ranking'i sakla.
9. Aynı adımları E2, sonra koşullu E3 için uygula.
10. Dev'de threshold ve hibrit ağırlık/RRF parametresi seç; test config'ini mühürle.
11. Testi her dondurulmuş config için bir kez çalıştır; metrik/CI/latency üret.
12. `add/subtract`, `sum`, `max`, rename ve misleading-name örnekleri için nitel hata analizi yaz.

## 7. Maliyet ve kaynak planı

- Model artifact'leri repository'ye commit edilmez; cache path ve SHA/revision manifestte tutulur.
- E1 yaklaşık 441 MB indirme ile başlar. E2 benzer sınıfta; E3 yaklaşık 868 MB weights ve daha fazla runtime RAM ister.
- GPU zorunlu değildir; CPU sonucu ürün hedefini temsil eder. Varsa GPU ayrı environment ID ile raporlanır.
- İnternet/model indirme olmadan B0–B2 ve schema testleri çalışmalıdır.
- Ücretli API ilk deneyde yoktur; mahremiyet ve tekrarlanabilirlik için yerel model önceliklidir.

## 8. Acceptance criteria

Başarı keyfî bir F1 eşiği değildir. EXP-02 tamamlanmış sayılırsa:

- Veri/split/model/config manifestleri ve provenance eksiksizdir.
- B1/B2 eski 13 skoru tolerans içinde yeniden üretir.
- En az E1 ve E2 aynı dondurulmuş query/pool üzerinde tamamlanır; E3'ün dahil/haric gerekçesi kaydedilir.
- Pair, ranking, robustness ve sistem metrikleri birlikte raporlanır.
- Her model için en az bir başarılı ve bir hatalı eşleşme incelenir.
- Test threshold/weight seçimi için kullanılmaz.
- Modelin AST baseline'dan kötü çıkması dahil negatif sonuç saklanır.
- Hiçbir cosine skoru işlevsel eşdeğerlik kanıtı olarak yorumlanmaz.

Model seçimi için Pareto değerlendirmesi yapılır: retrieval quality, hard-negative güvenliği, latency, memory, lisans ve uygulama karmaşıklığı. Bir model her eksende baskın değilse tek “kazanan” yerine kullanım profilleri raporlanır.

## 9. Gelecek deneyler

### EXP-03 — Hybrid Ablation

- **RQ:** AST/operator/I-O/DFG sinyalleri embedding üzerine anlamlı katkı yapıyor mu?
- **Koşullar:** Embedding Only; AST Only; E+AST; +I/O; +DFG; Full Hybrid.
- **Kabul:** her bileşenin marginal kalite ve latency etkisi aynı testte raporlanır.

### EXP-04 — Index Scale

- **RQ:** exact vs FAISS/HNSW/Qdrant recall-latency dengesi nedir?
- **Ölçek:** 100, 1K, 10K, 100K; daha büyük yalnız veri ve donanım uygunsa.
- **Kabul:** ANN Recall@K exact oracle'a göre raporlanır.

### EXP-05 — Behavioral Evidence Pilot

- **RQ:** güvenli differential/property-based testing statik ranking hatalarını azaltıyor mu?
- **Sınır:** yalnız sandbox ve izinli fixture; dış güvensiz kod host üzerinde çalışmaz.
- **Kabul:** domain/timeout/exception/side-effect ve counterexample'lar saklanır.

## 10. Gerçekleşen Experiment 02 expanded-v1 protokolü — 2026-10-31

Embedding öncesi veri/değerlendirme aşaması aşağıdaki sabit protokolle tamamlandı:

- Dataset: 120 Python fonksiyonu, 24 aile/sorgu, 12 kategori.
- Candidate pool: sorgu başına kendisi hariç 119 fonksiyon.
- Label coverage: 119/119; toplam 2.856 qrel.
- Split: family/duplicate/hash grupları bölünmeden 60 train, 30 dev, 30 test.
- AST baseline: mevcut `sequence_similarity` ve `structural_similarity`; yöntemler değiştirilmedi.
- Evaluation: general relevance için equivalent+related pozitif ve graded NDCG; strict equivalence için yalnız equivalent pozitif ve binary NDCG.
- Unknown: rank ve metriklerden çıkarılır; expanded-v1 içinde unknown yoktur.
- Artifact: raw/normalized full rankings, query-level metrikler, FP/FN, hard-negative rank'leri ve süreler saklanır.
- Functional evidence: 276 kontrollü fixture vakası; sonlu testler evrensel eşdeğerlik ispatı sayılmaz.

Tekrar çalıştırma komutu:

```powershell
$env:PYTHONPATH='src'
python -m codematch.experiment02_expanded_pipeline
```

Bu aşamada embedding modeli kullanılmamıştır. Sonraki koşu, `EMB-001` adapter sözleşmesi tamamlandıktan sonra aynı dondurulmuş corpus/query/qrel üzerinde embedding-only full ranking üretecektir. Dev split model/threshold/weight seçimi için kullanılabilir; test split tuning'e açılmayacaktır.

## 11. Gerçekleşen Experiment 03 CodeT5+ protokolü — 2026-11-01

İlk gerçek embedding deneyi tamamlandı:

- Model: `Salesforce/codet5p-110m-embedding`
- Revision: `d9f3a534af4252f04b10cd9f78e05037542d10f6`
- Device/dtype: CPU/float32
- Resmî çıktı: CLS hidden state → linear projection → model içi L2 normalization
- Input: orijinal `FunctionRecord.source_code`
- Maximum code length: 360 token; gerçekleşen truncation 0/120
- Batch size: 8
- Vektör: 120×256, finite, norm aralığı 0,99999994–1,00000012
- Candidate pool: her sorgu için kendisi hariç aynı 119 aday
- Search: exact cosine/dot product ve deterministic ID tie-break
- Cache: corpus hash + function ID hash + adapter fingerprint; vector artifact SHA-256 kayıtlı
- Tuning: threshold yok; test split hiçbir ayar seçimine girmedi

Gerçek sonuç:

| Scope/mod | P@1 | P@3 | P@5 | R@5 | MRR | NDCG@5 |
|---|---:|---:|---:|---:|---:|---:|
| All general | 1,0000 | 0,9722 | 0,8750 | 0,4861 | 1,0000 | 0,8847 |
| All strict | 0,7083 | 0,5556 | 0,3917 | 0,9792 | 0,8368 | 0,8598 |
| Dev strict | 0,8333 | 0,6111 | 0,4000 | 1,0000 | 0,9167 | 0,9240 |
| Test strict | 0,5000 | 0,5556 | 0,4000 | 1,0000 | 0,7222 | 0,8058 |

Pipeline komutu:

```powershell
$env:PYTHONPATH='src'
.\.venv\Scripts\python.exe -m codematch.experiment03_embedding_pipeline
```

Bu embedding-only koşul dondurulmuş baseline'dır. Bir sonraki deney operator/I-O/exception/side-effect sinyallerinin embedding üzerine dev-only ağırlık veya RRF ile katkısını ayrı ablation olarak ölçecektir. Test sonucu hibrit ayar seçiminde kullanılmayacaktır.

## 12. Gerçekleşen Experiment 04 robustness ve hybrid protokolü — 2026-11-01

- Frozen girdiler: expanded-v1 dataset, raw/normalized AST full ranking, Experiment 03 CodeT5+ cache ve pinned model revision.
- Robustness: original, function-name normalized, function+parameter normalized, misleading-name ve comments/docstrings-removed.
- Retrieval: frozen embedding exact cosine full ranking; candidate recall K={5,10,20,50}.
- Reranking: yalnız embedding Top-20 içinde weighted veya RRF; geri kalan full-corpus sıra korunur.
- Statik kanallar: operator/API, parameter/return/literal/mutation/exception I/O kanıtı ve branch/loop yapısı.
- Unknown: statik çıkarımın kesin olmadığı bileşen score toplamından çıkarılır ve manifestte sayılır; eşdeğerlik kanıtı sayılmaz.
- Weighted grid: embedding ağırlığı {0,50; 0,65; 0,80; 0,90}; yalnız dev strict MRR ile seçim, test tuning yok.
- RRF: k=60 önceden sabit; test sonucu üzerinden ayarlanmadı.
- Bootstrap: query-level, 2.000 örnek, seed 20261101, %95 percentile interval.

Ana sonuç: frozen embedding-only all-strict P@1=0,7083 ve MRR=0,8368; en iyi hibrit all-strict P@1=0,6250 ve MRR=0,7708. Testte embedding-only P@1=0,5000, en iyi weighted hibrit P@1=0,3333 oldu. Hibrit varsayılan olarak kabul edilmedi.

İsim dayanıklılığı sonucu: function-name normalization P@1'i 0,3750'a; function+parameter normalization 0,3333'e düşürdü. Comment/docstring koşulunda corpus'ta ilgili öğe olmadığı için kaynak değişmedi ve sonuç original ile aynıdır.

Tekrar çalıştırma:

```powershell
$env:PYTHONPATH='src'
$env:PYTHONIOENCODING='utf-8'
.\.venv\Scripts\python.exe -m codematch.experiment04_hybrid_pipeline
```

Sonraki deney aynı synthetic testte daha fazla grid aramak değildir. Önce lisanslı gerçek holdout, daha geniş family-grouped dev/test ve yönlü operand/data-flow özellikleri hazırlanacaktır. Test split ayar seçimine kapalı kalacaktır.

## 13. Gerçekleşen Experiment 05 Behavioral Compatibility Engine v1 — 2026-11-02

- Retrieval girdisi: Experiment 03'ün dondurulmuş gerçek CodeT5+ exact-cosine Top-10 sıralaması; yeni model inference yok.
- Execution scope: yalnız SHA/provenance doğrulanmış expanded-v1 fixture'ları; default-deny registry.
- Worker: kısa ömürlü ayrı Python process, JSON stdin/stdout, case-pair başına 2 saniye timeout.
- Karşılaştırma: exact type, return value, exception type, açık contract varsa message, input mutation ve final args/kwargs state.
- Durumlar: `compatible_on_tested_inputs`, `incompatible`, `insufficient_evidence`, `execution_blocked`, `execution_error`.
- Sonuç: 240 Top-10 adaydan 166 eligible; 51 compatible, 115 incompatible, 74 insufficient; 396 counterexample.
- Detection: reliable non-equivalent 115/118; hard-negative 47/47; behavioral precision 48/51.
- Güvenlik sınırı: process+timeout bir OS sandbox değildir; dış/personal/adaptive kod çalıştırılmaz.
- Metodoloji sınırı: curated family case'leri nedeniyle diagnostic benchmark; sonlu passing case evrensel equivalence kanıtı değildir.
- Performance: bu aşamada benchmark motoru ve latency metriği yoktur.

Tekrar çalıştırma:

```powershell
$env:PYTHONPATH='src'
$env:PYTHONIOENCODING='utf-8'
.\.venv\Scripts\python.exe -m codematch.behavioral_pipeline
```

Bir sonraki behavioral aşama, güvenilmeyen koda geçmeden önce OS/container sandbox ve bağımsız adjudicated holdout hazırlamaktır.

## Experiment 06A — Behavioral Training Data Reliability (2026-11-24)

SHA-pinned expanded-v1 fixture üzerinde contract-aware vaka üretimi, gerçek worker karşı örneği, qrel denetimi ve fail-closed contrastive export uygulanır. 8 pilot çiftte 91 vaka üretildi, 86'sı çalıştırıldı, 50 karşı örnek ve 4 split collision bulundu. Pozitif bağımsız review eksik olduğundan train/dev export boş kaldı. Sonuçlar `results/experiment_06a_behavioral_reliability_v1/` ve ayrıntılı raporda kayıtlıdır. Test split'i eğitim için kullanılmaz.

## Experiment 06B — Dataset v2 Expansion, Integrity, Behavioral Evidence & Contrastive Training Readiness (2026-12-11)

- **Hedef:** `expanded_v1` dosyalarını değiştirmeden `datasets/experiment_06b/expanded_v2/` revision'ını oluşturmak, 06A'daki 4 split çakışmasını (ve keşfedilen 5. alpha-renaming çakışmasını) çözmek, 20 alana yayılan ~600 fonksiyon / >=100 işlev ailesi üretmek, Behavioral Engine v1.5 entegrasyonu, pozitif kanıt inceleme katmanı ve donmuş CodeT5+ split-izole hard-negative mining ile contrastive eğitim hazırlığını ölçmek.
- **Gerçekleşen sonuç:** 600 fonksiyon (120 devralınan + 480 kontrollü sentetik; 0 doğrulanmış harici açık kaynak), 117 aile, 20 alan, 286 benzersiz algoritma stratejisi, 5 karantina kaydı. Connected-component split: train=417 (82 aile), dev=94 (18 aile), test=89 (17 aile); 7-yönlü sızıntı denetimi = **0 ihlal**.
- **Behavioral + Mining:** 809 çift, 5.502 üretilen / 5.326 yürütülen vaka, 2.189 doğrulanmış karşı örnek, 375 doğrulanmış negatif çift (323'ü donmuş CodeT5+ mining, 146'sı cross-family), 22 dar sonlu-domain biçimsel pozitif kanıt, 0 bağımsız insan onayı, 227 inceleme kuyruğu çifti.
- **Export ve hazırlık kapısı:** 26 train triplet (6 aile), 8 dev triplet (2 aile); test split tamamen dışlandı. `fine_tuning_ready=false` (bağımsız insan incelemesi ve çok-alanlı >=50 eğitim ailesi kapısı henüz karşılanmadı; fine-tuning yapılmadı).
- **Tekrar çalıştırma:** `PYTHONPATH=src python -m codematch.experiment06b_pipeline`
- **Ayrıntılı rapor:** `docs/EXPERIMENT_06B_DATASET_V2_FINAL_REPORT.md`

## Experiment 06C — Multi-Language Dataset v3 (`expanded_v3`), Split-Isolated Mining & Pre-Fine-Tuning Baseline (2026-12-11)

- **Hedef:** Python + Java + C++ çok dilli `LanguageAdapter` katmanını eklemek, gerçek açık lisanslı kaynakları (`THUDM/humaneval-x` Apache-2.0, `codeparrot/xlcost-text-to-code` CC-BY-SA-4.0) salt-okunur `expanded_v2` ile birleştirerek sıfır sızıntılı `expanded_v3` oluşturmak, split-izole donmuş CodeT5+ hard-negative mining ile Colab-hazır contrastive üçlüler üretmek ve kilitli `test` split üzerinde orijinal + fonksiyon adı maskeli başlangıç baseline'ını dondurmak.
- **Gerçekleşen sonuç:** 4.530 fonksiyon (1.859 Python, 1.335 Java, 1.336 C++), 879 aile (762 çok dilli), 5 karantina, 3.930 harici kayıt `blocked_unreviewed_external`. Split: `train=3.165` (613 aile), `dev=682` (134 aile), `test=683` (132 aile); 7-yönlü sızıntı = **0**.
- **Contrastive export:** 4.942 train triplet (4.450 cross-language, 492 within-language; 125 behavioral karşı örnekli, 13 biçimsel pozitif), 1.111 dev triplet; `fine_tuning_ready=true`.
- **Kilitli test baseline (Donmuş CodeT5+ 110M, 357 sorgu):** Orijinal `MRR@10=0,9624 / NDCG@10=0,9041 / R@5=0,8348` → Fonksiyon adı maskeli `MRR@10=0,7600 / NDCG@10=0,5415 / R@5=0,4471` (`HumanEval-X`: `MRR@10 0,9290 → 0,4841`).
- **Tekrar çalıştırma:** `PYTHONPATH=src python -m codematch.experiment06c_pipeline`
- **Ayrıntılı rapor:** `docs/EXPERIMENT_06C_MULTILANG_DATASET_V3_FINAL_REPORT.md`
