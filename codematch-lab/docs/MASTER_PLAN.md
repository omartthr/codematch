# CodeMatch Ana Geliştirme Planı

**Sürüm:** 1.0  
**Tarih:** 2026-10-29  
**Durum:** Phase 00 tamamlandı; uygulama için sıradaki kapı Experiment 02 altyapısıdır.

## 1. Amaç ve başarı tanımı

CodeMatch, yeni yazılan bir fonksiyon için aynı ya da ilişkili işi yapan adayları önce semantik vektör aramasıyla bulacak, ardından yapısal ve uygun olduğunda davranışsal kanıtlarla yeniden sıralayacaktır. Sistem bir benzerlik skorunu eşdeğerlik kanıtı olarak sunmayacak; skor, kanıt türü ve belirsizlik ayrı tutulacaktır.

İlk dil Python'dur. VS Code entegrasyonu, karşılaştırma motoru deneysel olarak yeterli ve tekrarlanabilir hale geldikten sonra yapılacaktır. Üç kaynak havuzu zorunludur:

1. **Core Reference Library:** sürümlenmiş, lisansı ve kalitesi denetlenmiş çekirdek havuz.
2. **Personal Repository Library:** kullanıcının yerel/GitHub repository'lerinden çıkarılan işlevler.
3. **Adaptive Language Library:** desteklenen fakat hazır havuzu olmayan dil için kontrollü biçimde oluşturulan havuz.

## 2. Phase 00 denetim özeti

Mevcut prototip küçük fakat tekrarlanabilirdir: 5 kaynak modülü, 4 test dosyasında 11 test, 20 Python fonksiyonu ve 13 etiketli çift vardır. `python -m pytest -q` ile 11 testin tamamı geçti; `python -m codematch.experiment` mevcut CSV ve rapor skorlarını yeniden üretti.

### Korunacak parçalar

- `parser.py`: Tree-sitter kurulumu, hatalı sözdizimi reddi, iç içe fonksiyon keşfi ve kararlı nitelikli kimlikler.
- `FunctionInfo` / `ParsedModule`: Common Function Representation için başlangıç noktası.
- `extractor.py`: açıklanabilir sayısal özellik baseline'ı.
- `normalizer.py`: değişmez `ASTNode`, yerel ad normalizasyonu ve operatör/literal koruma.
- `similarity.py`: Deney 01'in iki dondurulmuş baseline metriği.
- `experiment.py`, `pairs.json` ve sonuçlar: yeniden üretilebilir baseline zinciri.
- Testlerin invariant'ları: kimlikte 1, simetri, [0,1] sınırı, operatör farkının korunması ve parse hatası davranışı.

### Deney 01'in temel açıklaması

- Raw yöntem yalnızca AST node türü preorder dizisini `SequenceMatcher` ile karşılaştırır; isim, literal ve operatör metnini görmez.
- Normalize yöntem operatörü görür, fakat her düğümü eşit ağırlıklı Dice eşleşmesine katar. `add`/`subtract` örneğinde yalnızca tek operatör düğümü farklı olduğundan 16/17 düğüm eşleşir ve skor `2*16/(17+17)=0,9412` olur.
- `_matched_weight`, ebeveyn etiketi farklıysa alt ağacı doğrudan sıfırlar. `for`/`while`, statement/conditional-expression ve builtin/döngü gibi eşdeğer uygulama farkları bu nedenle büyük ceza alır.
- Normalizasyon yalnızca ad farkını gidermekle kalmaz; raw diziden farklı, hiyerarşi-duyarlı bir metriğe de geçer. Bu yüzden skor düşüşü yalnız “normalizasyonun etkisi” değildir; temsil ile metrik aynı anda değişmiştir. Deney 02'de bu iki faktör ayrı ablation olarak ölçülmelidir.
- Sınıf ortalamalarının sırası (`similar_but_not_equivalent=0,8161`, `equivalent=0,6605`, `different=0,4549`) bu 13 çiftte normalize AST skorunun tek başına güvenilir sıralayıcı olmadığını gösterir. Örnek sayısı küçük olduğu için genelleme iddiası değildir.

## 3. Hedef sistem akışı

```text
Kaynaklar -> Dil Adapter'ı -> Common Function Record -> Kalite/Lisans Kontrolü
         -> Embedding + Metadata -> Kalıcı İndeks

Yeni Fonksiyon -> Embedding Retrieval (Top-N) -----------+
              -> Yapısal Retrieval (opsiyonel paralel) --+-> Aday Birleştirme
                                                         -> AST/I-O/DFG Yeniden Sıralama
                                                         -> Güvenli Davranışsal Kanıt
                                                         -> Açıklamalı Öneriler
```

Ayrıntılı bileşenler ve veri sözleşmeleri [ARCHITECTURE.md](ARCHITECTURE.md) içindedir.

## 4. Aşama planı

### Phase 00 — Project Audit & Master Planning — DONE

**Amaç:** mevcut baseline'ı doğrulamak, kusur mekanizmalarını açıklamak ve sonraki deneyleri tasarlamak.  
**Görevler:** kaynak/test/veri/sonuç denetimi; Deney 01 yeniden çalıştırma; model araştırması; mimari, risk ve backlog belgeleri.  
**Gereksinimler/teknolojiler:** Python 3.11.9, Tree-sitter 0.25.x, pytest; birincil akademik ve resmi model kaynakları.  
**Bağımlılıklar:** yok.  
**Çıktı:** `docs/` altındaki dokuz belge.  
**Tamamlanma kriteri:** gerçek kaynaklara dayalı denetim, yeniden üretilmiş test/deney, uygulanabilir Experiment 02 protokolü.  
**Risk:** küçük veri kümesinden aşırı sonuç çıkarma; belgelerde açıkça sınırlandı.

### Phase 01 — Semantic Code Embedding Research

**Amaç:** aynı fonksiyon havuzunda code-to-code retrieval başarısını ve maliyetini ölçmek.  
**Görevler:** model adapter arayüzü; model/cache manifesti; deterministik batch inference; isim/literal/comment varyantları; genişletilmiş çift ve ranking veri kümesi; CodeT5+ 110M, UniXcoder ve koşullu CodeXEmbed karşılaştırması.  
**Gereksinimler/teknolojiler:** PyTorch, Transformers, NumPy; cosine similarity; CPU zorunlu destek, varsa GPU hızlandırma.  
**Bağımlılıklar:** EXP-02 veri şeması ve split dondurma; model lisans onayı.  
**Beklenen çıktı:** ham vektörler değil yeniden üretim manifesti, çift skorları, ranking sonuçları, latency/memory ölçümleri ve hata analizi.  
**Tamamlanma kriteri:** tüm modeller aynı test havuzunda, aynı sorgular ve metriklerle çalışmış; en az üç seed gereken bölümlerde belirsizlik raporlanmış; hiçbir model ölçülmeden “en iyi” ilan edilmemiştir.  
**Riskler:** amaç uyumsuzluğu, truncation, isim sızıntısı, model indirme ve `trust_remote_code`; azaltımlar deney planındadır.

### Phase 02 — Hybrid Functional Similarity Engine

**Amaç:** embedding aday üretimini açıklanabilir statik sinyallerle yeniden sıralamak.  
**Görevler:** operatör özelliği, imza/I-O uyumluluğu, yan etki özeti, AST alt skorları; weighted score ve Reciprocal Rank Fusion (RRF) ablation; kalibrasyon.  
**Gereksinimler/teknolojiler:** genişletilmiş Common Function Record, scikit-learn yalnız analiz için, ayrı tuning/test split.  
**Bağımlılıklar:** Phase 01'de seçilmiş embedding ve dondurulmuş baseline.  
**Beklenen çıktı:** Embedding Only, AST Only, Embedding+AST, +I/O, +DFG ve Full Hybrid karşılaştırması.  
**Tamamlanma kriteri:** test verisine bakılarak ağırlık seçilmemiş; ablation, hata analizi ve latency bütçesi raporlanmış.  
**Riskler:** küçük veride overfitting ve korelasyonlu sinyalleri iki kez sayma.

### Phase 03 — Evaluation & Benchmark Dataset

**Amaç:** etiket varsayımları açık, leakage-denetimli bir değerlendirme seti oluşturmak.  
**Görevler:** on kategori; dört etiket; task-family/group split; duplicate/near-duplicate kontrolü; çift sınıflandırma ve ranking setlerini ayırma; bootstrap confidence interval.  
**Gereksinimler/teknolojiler:** JSONL şema doğrulama, içerik hash'i, provenance ve annotator kaydı.  
**Bağımlılıklar:** Phase 01 pilot hata kümeleri.  
**Beklenen çıktı:** sürümlü dataset card, train/dev/test manifestleri ve adjudication kayıtları.  
**Tamamlanma kriteri:** test split'i geliştirme sırasında gizli/dondurulmuş; aynı problem ailesi split'ler arasında sızmıyor.  
**Riskler:** etiket öznelliği ve benchmark ezberleme.

### Phase 04 — Function Indexing & Retrieval

**Amaç:** 100–100.000+ fonksiyon aralığında gecikme/recall dengesi kurmak.  
**Görevler:** önce exact NumPy/SQLite oracle; FAISS/HNSW/Qdrant adayları; metadata filtreleri; incremental upsert/delete; indeks sürümleme.  
**Gereksinimler/teknolojiler:** SQLite, FAISS veya hnswlib; Qdrant yalnız operasyonel gerekçe varsa.  
**Bağımlılıklar:** sabit vektör sözleşmesi ve model sürümü.  
**Beklenen çıktı:** build time, p50/p95/p99 latency, RAM/disk, Recall@K ve incremental update maliyeti.  
**Tamamlanma kriteri:** yaklaşık indeks recall'ı exact oracle'a göre ölçülmüş; crash sonrası tutarlılık testi geçmiştir.  
**Riskler:** küçük ölçekte erken servis karmaşıklığı, stale embedding.

### Phase 05 — Adaptive Function Library Builder — ZORUNLU

**Amaç:** hazır havuzu bulunmayan destekli dil için lisanslı, izlenebilir ve yeniden kullanılabilir yerel kütüphane üretmek.  
**Görevler:** dil tespiti; kaynak keşfi; lisans allowlist/denylist; indirme manifesti; parser; kalite filtresi; exact/near dedup; embedding/metadata; atomik indeks yayınlama.  
**Gereksinimler/teknolojiler:** GitHub/CodeSearchNet/The Stack v2 araştırması; SPDX; content-addressed storage; kullanıcı onayı gerektiren ağ/özel repo akışları.  
**Bağımlılıklar:** Language Adapter, Index API, provenance şeması ve güvenlik politikası.  
**Beklenen çıktı:** `library_id`, dil, kaynak, commit/dataset sürümü, lisans, hash, model ve indeks sürümü bulunan kalıcı havuz.  
**Tamamlanma kriteri:** ikinci çalıştırmada değişmeyen kaynaklar tekrar işlenmiyor; her işlev kaynağına kadar izlenebiliyor; lisansı belirsiz kayıt yayınlanmıyor.  
**Riskler:** lisans uyumsuzluğu, veri zehirleme, kalitesiz/bağımlı kod ve depolama maliyeti.

### Phase 06 — Multi-Language Support

**Amaç:** çekirdeği yeniden yazmadan yeni dil eklemek.  
**Görevler:** `LanguageAdapter` protokolü; parser/bağlama/tip/yan etki yetenek bayrakları; Java pilotu, ardından Swift fizibilitesi; cross-language deney.  
**Gereksinimler/teknolojiler:** Tree-sitter grammar'ları, language-agnostic IR ve multilingual embedding.  
**Bağımlılıklar:** Python adapter ile doğrulanmış sözleşme.  
**Beklenen çıktı:** adapter conformance test suite.  
**Tamamlanma kriteri:** destek seviyesi (`detected`, `parse`, `index`, `compare`) açık; tespit “tam destek” anlamına gelmiyor.  
**Riskler:** tip, exception, async ve runtime semantiği farkları.

### Phase 07 — VS Code Extension

**Amaç:** güvenilir motoru kullanıcı akışına düşük gecikmeyle taşımak.  
**Görevler:** extension/yerel servis sınırı; workspace event ve debounce; CodeLens/komut tabanlı ilk UX; açıklama, kaynak ve lisans görünümü; iptal/timeout.  
**Gereksinimler/teknolojiler:** TypeScript, VS Code Extension API, versioned local RPC.  
**Bağımlılıklar:** retrieval API ve p95 latency hedefi.  
**Beklenen çıktı:** paketlenebilir extension ve örnek workspace entegrasyon testi.  
**Tamamlanma kriteri:** editörü bloke etmez; öneri “çalıştırılabilir/eşdeğer garanti” demez; özel kod varsayılan olarak yerelde kalır.  
**Riskler:** gürültülü öneriler, kaynak tüketimi ve API değişimleri.

### Phase 08 — Performance, Security & Final Evaluation

**Amaç:** akademik iddiaları, güvenliği ve operasyonel sınırları sonlandırmak.  
**Görevler:** sandboxed behavioral evaluation pilotu; threat model; resource limit; özel repo politikası; uçtan uca benchmark; reproducibility package.  
**Gereksinimler/teknolojiler:** OS/container isolation; CPU/RAM/time/network limit; statistical reporting.  
**Bağımlılıklar:** önceki tüm aşamalar.  
**Beklenen çıktı:** final rapor, tehdit modeli, performans matrisi ve sürümlü artifact listesi.  
**Tamamlanma kriteri:** ölçümler ortam bilgisiyle raporlanmış; güvenilmeyen kod host üzerinde doğrudan çalıştırılmıyor; bilinen limitler belgeli.  
**Riskler:** sandbox kaçışı, benchmark yanlılığı ve tekrar üretilemeyen dış veri.

## 5. Aşama kapıları

| Kapı | Geçiş koşulu |
|---|---|
| G0 → G1 | Phase 00 belgeleri ve Deney 01 yeniden üretimi tamam |
| G1 → G2 | EXP-02 veri/split manifesti dondurulmuş; en az iki model aynı protokolle ölçülmüş |
| G2 → G3 | Hibrit ablation, embedding-only baseline'a karşı raporlanmış |
| G3 → G4 | Dataset card, leakage denetimi ve etiket incelemesi tamam |
| G4 → G5 | Exact oracle ve yaklaşık indeks recall/latency ölçümü tamam |
| G5 → G6 | Adaptive builder provenance/lisans/incremental kriterleri geçiyor |
| G6 → G7 | En az iki adapter conformance suite'i geçiyor |
| G7 → G8 | Yerel API ve extension entegrasyonu kararlı, iptal edilebilir |

## 6. Plan sonu sorularına kısa yanıtlar

- **İlk model:** `Salesforce/codet5p-110m-embedding`; bu seçim bir kazanan ilanı değil, düşük maliyetli ilk baseline'dır.
- **Neden:** retrieval odaklı kontrastif ön eğitim, doğrudan 256 boyutlu L2-normalize embedding, 110M parametre ve BSD-3-Clause lisansı.
- **Yerelde çalışır mı:** CPU üzerinde teknik olarak evet; yaklaşık 441 MB ağırlık indirmesi gerekir. Gerçek gecikme/RAM cihaz üzerinde ölçülmelidir; mevcut donanım bilgisi okunamadı.
- **Code-to-code uygun mu:** iki kodu aynı encoder ile gömmek uygulanabilir bir hipotezdir; resmi sonuçların ağırlığı text-to-code olduğundan uygunluk EXP-02 ile kanıtlanacaktır.
- **AST birleşimi:** embedding Top-N aday üretir; AST ve I/O sinyalleri önce bağımsız reranker, sonra dev split'te ayarlanan weighted/RRF ablation olarak kullanılır.
- **İlk çiftler:** mevcut 13 çift değiştirilmeden sanity set olarak korunur; ad/comment/literal/operatör müdahaleleri, farklı algoritmalar ve hard negative'lerle genişletilir.
- **AST karşılaştırması:** aynı pair ID ve query/candidate pool üzerinde raw AST ve normalized AST sütunları dondurulmuş baseline olarak raporlanır.
- **Metrikler:** pair Precision/Recall/F1/FPR/AUROC/AUPRC; ranking Precision@K, Recall@K, MRR, NDCG@K; p50/p95 latency, throughput ve peak RAM.
- **İlk geliştirme görevi:** model kodundan önce `FunctionRecord` + EXP-02 JSONL şeması, grup-temelli split manifesti ve mevcut 13 çifti içeri aktaran doğrulayıcıyı yazmaktır.

Ayrıntılı bilimsel protokol [EXPERIMENT_PLAN.md](EXPERIMENT_PLAN.md), model gerekçeleri [EMBEDDING_MODEL_RESEARCH.md](EMBEDDING_MODEL_RESEARCH.md), görev sırası [PROJECT_BACKLOG.md](PROJECT_BACKLOG.md) içindedir.
