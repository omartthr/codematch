# CodeMatch Teknik Karar Kaydı

**Tarih:** 2026-10-29  
**Durumlar:** `ACCEPTED`, `PROVISIONAL`, `RESEARCHING`, `REJECTED`. Provisional karar deneyle değişebilir.

## Kararlaştırılmış kararlar

### TD-001 — İlk dil Python — ACCEPTED

**Karar:** parser, dataset ve Experiment 02 önce Python'da geliştirilecek.  
**Gerekçe:** mevcut baseline ve testler Python/Tree-sitter üzerinde çalışıyor; araştırma değişkenlerini azaltır.  
**Alternatif:** aynı anda çok dil; erken aşamada veri ve semantik karmaşıklığı artırdığı için reddedildi.  
**Sonuç:** çekirdek API dil-agnostic, ilk adapter Python olacaktır.

### TD-002 — Embedding-first, AST-supported — ACCEPTED

**Karar:** embedding ana candidate retrieval kanalı; AST/statik sinyaller açıklama ve reranking desteğidir. Structural retrieval paralel ablation olarak araştırılır.  
**Gerekçe:** Deney 01 farklı algoritmalı eşdeğerlerde düşük, aynı iskeletli farklı işlevlerde yüksek skor verdi.  
**Alternatif:** yalnız AST; mevcut sonuçlarla yeterli değil. Yalnız LLM pair judgement; maliyet, mahremiyet, tekrarlanabilirlik ve ölçek nedeniyle temel mimari değil.

### TD-003 — Deney 01 baseline'ı dondur — ACCEPTED

**Karar:** `sequence_similarity` ve `structural_similarity` davranışı değiştirilmez; iyileştirmeler yeni metric ID alır.  
**Gerekçe:** geriye dönük karşılaştırma ve akademik dürüstlük.  
**Alternatif:** mevcut fonksiyonları sessizce düzeltmek; eski sonucu geçersiz kılacağı için reddedildi.

### TD-004 — Kalıcı Common Function Record — ACCEPTED

**Karar:** parser'a özgü `Node` yerine sürümlü, serializable record embedding/index sınırıdır.  
**Gerekçe:** çok dil, cache, provenance ve model tekrarları.  
**Alternatif:** Tree-sitter Node'u tüm sisteme taşımak; process ve kalıcılık sınırını ihlal eder.

### TD-005 — Üç ayrı kütüphane kaynağı — ACCEPTED

**Karar:** Core, Personal ve Adaptive kaynak türü her kayıtta korunur.  
**Gerekçe:** provenance, mahremiyet, lisans ve kalite politikaları farklıdır.  
**Alternatif:** tek birleşik havuz; kaynak kaybı nedeniyle reddedildi.

### TD-006 — Adaptive Function Library zorunlu — ACCEPTED

**Karar:** desteklenen dil için uygun havuz yoksa kontrollü builder kurar; manifest ile yeniden kullanır.  
**Gerekçe:** ürün yalnız kişisel repository'ye bağımlı kalmamalı.  
**Alternatif:** manuel/opsiyonel kütüphane; gereksinimi karşılamaz.

### TD-007 — Yerel inference öncelikli — ACCEPTED

**Karar:** ilk deney ve varsayılan kişisel kod akışı yerel modeldir.  
**Gerekçe:** mahremiyet, tekrarlanabilirlik ve API maliyeti.  
**Alternatif:** zorunlu uzak API; temel mimari olarak reddedildi, gelecekte explicit opt-in adapter olabilir.

### TD-008 — Retrieval ve equivalence ayrımı — ACCEPTED

**Karar:** similarity skoru “eşdeğerlik olasılığı” olarak sunulmaz; kanıt türleri ayrı alanlardır.  
**Gerekçe:** AST ve embedding davranış kanıtı değildir.  
**Alternatif:** tek yüzde güven; kalibrasyonsuz ve yanıltıcı.

### TD-009 — Güvenilmeyen kodu host üzerinde çalıştırma — REJECTED

**Karar:** dış kod doğrudan yürütülmez.  
**Gerekçe:** RCE, veri sızıntısı ve kaynak tüketimi.  
**Alternatif:** sandbox + network deny + resource limit, yalnız Phase 08/pilot.

## Geçici uygulama kararları

### TD-010 — İlk embedding: CodeT5+ 110M — ACCEPTED

**Karar:** ilk adapter `Salesforce/codet5p-110m-embedding`.  
**Gerekçe:** 110M, 256-d normalize output, retrieval objective, BSD-3-Clause ve yerel çalışma.  
**Alternatifler:** UniXcoder Model B; CodeXEmbed 400M Model C; CodeBERT/GraphCodeBERT tarihsel baseline.  
**Deney kanıtı (2026-11-01):** Commit `d9f3a534af4252f04b10cd9f78e05037542d10f6`, BSD-3-Clause, CPU/float32 ve 256 boyutla gerçek full-corpus koşusu tamamlandı. All strict P@1=0,7083, MRR=0,8368; test strict P@1=0,5000. Bu kabul “nihai model” kararı değildir; yalnız ilk gerçek embedding baseline'ını dondurur.

### TD-011 — Exact NumPy + SQLite ile başla — PROVISIONAL

**Karar:** küçük deneyde exact cosine oracle ve SQLite metadata.  
**Gerekçe:** indeks approximation etkisini modelden ayırır.  
**Alternatifler:** FAISS/HNSW/Qdrant; Phase 04'te ölçek ölçümü sonrası.  
**Çıkış koşulu:** 10K/100K benchmark.

### TD-012 — Cosine/dot product — ACCEPTED

**Karar:** L2-normalize vektörde dot product (=cosine) kullan.  
**Gerekçe:** resmi CodeT5+/UniXcoder akışları ve exact/ANN desteği.  
**Alternatifler:** Euclidean, learned metric/cross-encoder.  
**Deney kanıtı (2026-11-01):** Gerçek model normları 1,0; 120 vektörde norm aralığı 0,99999994–1,00000012 ve finite kontrolü geçti. Exact dot product/cosine ranking cache'den deterministik yeniden üretildi.

### TD-020 — Pinned custom model code — ACCEPTED

**Karar:** CodeT5+ için `trust_remote_code=True` yalnız tam commit SHA ile sabitlenmiş, yerel artifact hash'leri doğrulanmış ve özel kodu incelenmiş snapshot üzerinde kullanılabilir.  
**Gerekçe:** Model config'i özel `AutoConfig`/`AutoModel` sınıfları gerektirir. İncelenen iki dosya yalnız Transformers config'i ile T5 encoder + projection + `F.normalize` tanımlar; filesystem, network, subprocess, `eval` veya `exec` çağrısı bulunmadı.  
**Sınır:** Onay yalnız `d9f3a534af4252f04b10cd9f78e05037542d10f6` revision'ı içindir. Revision/hash değişirse yükleme engellenir ve güvenlik incelemesi tekrarlanır.

### TD-013 — Weighted score ve RRF'yi karşılaştır — RESEARCHING

**Karar:** henüz birleşik skor ağırlığı seçilmedi.  
**Gerekçe:** skor ölçekleri farklı, keyfî ağırlık uygun değil.  
**Alternatifler:** weighted sum, RRF, constraint-aware ve yeterli veri varsa learning-to-rank.  
**Karar verisi:** EXP-03 dev/test ablation.

## Araştırılan kararlar

### TD-014 — Model C'nin lisans/kaynak kabulü — RESEARCHING

CodeXEmbed 400M'nin CC-BY-NC-4.0 şartları akademik pilot için değerlendirilecek; ticari/dağıtılabilir ürün varsayımı yapılmayacaktır. Dahil edilmezse gerekçe deney manifestinde kalır.

### TD-015 — Name-normalized embedding kanalı — RESEARCHING

Orijinal kod birincil girdidir. Normalized-code embedding ayrı kanal/ablation olabilir; isim bilgisini kalıcı olarak silmek açıklayıcı semantik sinyali kaybedebilir.

### TD-016 — Vector backend — RESEARCHING

- FAISS: yerel, yüksek performans; Windows dağıtımı ve persistence incelenecek.
- hnswlib: hafif yerel ANN; filtreleme/kalıcılık sınırlı olabilir.
- Qdrant: filtre/persistence güçlü; servis operasyon maliyeti var.
- SQLite extension: dağıtım basitliği; ölçek/portability ölçülmeli.

Karar yalnız benchmark ve deployment gereksinimiyle verilir.

### TD-017 — DFG/CFG temsili — RESEARCHING

GraphCodeBERT-benzeri DFG preprocessing veya daha hafif fingerprint karşılaştırılacak. Parser maliyeti, dil kapsaması ve incremental cache belirleyicidir.

### TD-018 — Fine-tuning — RESEARCHING

Zero-shot sonuçlar ve veri yeterliliği görülmeden fine-tuning yoktur. Başlatılırsa train-only contrastive süreç, untouched group test ve base model karşılaştırması zorunludur.

### TD-019 — VS Code sunum yüzeyi — RESEARCHING

İlk UX için komut/CodeLens, daha sonra inline completion değerlendirilecek. Güvenilirlik ve latency ölçülmeden otomatik inline öneri seçilmeyecek.

### TD-021 — Behavioral evidence ayrı ve domain-sınırlı kanaldır — ACCEPTED

**Karar:** Behavioral sonuç embedding/AST skoruna dönüştürülmez; `compatible_on_tested_inputs`, `incompatible`, `insufficient_evidence`, `execution_blocked` veya `execution_error` olarak ayrı taşınır.  
**Gerekçe:** Sonlu test vakaları evrensel eşdeğerlik ispatlamaz. Embedding benzerliği de çalışma davranışı değildir.  
**Deney kanıtı (2026-11-02):** Frozen Top-10'daki 166 eligible adaydan 115'inde 396 somut counterexample bulundu; yüksek embedding skorlu sum/average ve max/min çiftleri incompatible oldu.  
**Alternatif:** score fusion ile tek equivalence yüzdesi; kanıt türlerini gizlediği için reddedildi.

### TD-022 — Behavioral execution default-deny trusted-fixture pilotudur — ACCEPTED

**Karar:** v1 yalnız kimlik, provenance ve SHA-256 ile sabitlenmiş expanded-v1 fixture'larını kısa ömürlü worker'da çalıştırır. Caller source/module/callable alamaz; dış/personal/adaptive kod blocked kalır.  
**Gerekçe:** Process boundary ve timeout hata containment sağlar fakat OS sandbox değildir. Network/filesystem/process/CPU/RAM izolasyonu olmadan güvenilmeyen kod çalıştırmak TD-009'u ihlal eder.  
**Sınır:** Registry fixture byte'ları değişirse yükleme fail olur. Güvenilmeyen koda ancak SEC-001/SEC-002 ve BEH-002 tamamlanınca geçilebilir.  
**Alternatif:** Her repository fonksiyonunu doğrudan host Python'da çalıştırmak; RCE ve veri sızıntısı nedeniyle reddedildi.

## Karar verme ilkeleri

- Karar, ölçülmüş sonuç ile tahmini ayırır.
- Model/checkpoint/pooling birlikte teknik seçenektir; yalnız model ailesi adı yeterli değildir.
- Lisans ve mahremiyet kalite metriği kadar karar girdisidir.
- Test seti karar ayarlamak için kullanılmaz.
- Değişen karar yeni tarih, kanıt ve etkilenen artifact'lerle bu dosyada güncellenir.

### TD-023 — Eğitim pozitifliği için bağımsız sözleşme incelemesi — ACCEPTED (2026-11-24)

`compatible_on_tested_inputs` tek başına pozitif değildir. Curated qrel/case ortak üretimi bağımsız onay sayılmaz. Bu nedenle Experiment 06A'da iki uyumlu çift manuel incelemeye kaldı; pozitif export sıfırdır.

### TD-024 — Normalize kaynak split çakışmasında export fail-closed — ACCEPTED (2026-11-24)

Expanded-v1 aile manifesti ayrık olsa da 4 normalize AST kaynak çakışması train/dev/test arasında gözlendi. Eski dataset değiştirilmez; yeni revision'da gruplanana kadar triplet export edilmez. Negatif worker karşı örnekleri araştırma kanıtı olarak korunur.

### TD-025 — Connected-component split ve Tree-sitter alpha-AST klon denetimi — ACCEPTED (2026-12-11)

**Karar:** `expanded_v2` split ayrımı yalnız `family_id` yerine `family_id`, `duplicate_group_id`, `content_sha256`, `normalized_source_sha256`, `alpha_normalized_ast_sha256`, cross-family near-clone (>=0,90) ve harici repo provenance bağları üzerinden Union-Find connected component'larıyla yapılır.  
**Gerekçe:** Experiment 06A'daki 4 çakışmaya ek olarak Tree-sitter alpha-normalizasyonu 5. bir gizli çakışma (`unique_order_dict` / `unique_characters`) ve 24 cross-family near-clone kümesi yakaladı. Zincirleme bağları tek bileşende tutmak 7-yönlü sızıntı denetiminde 0 ihlal sağladı.

### TD-026 — Dar sonlu-domain biçimsel doğrulama ile bağımsız insan incelemesinin ayrımı — ACCEPTED (2026-12-11)

**Karar:** `positive_evidence_review.py` iki ayrı doğrulanmış pozitif kanıt türünü açıkça ayırır: (1) harici kaynak hash'li `independent_human_review` (`independently_reviewed_contract=True`) ve (2) sonlu beyan edilmiş domain'lerde %100 tüketici gerçek worker yürütmesine dayalı `formal_exhaustive_domain_proof` (`independently_reviewed_contract=False`).  
**Gerekçe:** LLM/otomatik ajanlar insan hakemi gibi gösterilemez; sınırsız domain'lerde geçen sonlu testler matematiksel eşdeğerlik değildir. Bu nedenle 227 sınırsız-domain çifti inceleme kuyruğunda tutulmuş, yalnız 22 sonlu-domain çifti biçimsel kanıt almış ve `fine_tuning_ready=false` olarak kalmıştır.

### TD-027 — Split-izole donmuş CodeT5+ hard-negative mining — ACCEPTED (2026-12-11)

**Karar:** Hard-negative mining sırasında donmuş CodeT5+ 110M ağırlıkları değiştirilmez; train mining yalnız train split'ini, dev mining yalnız dev split'ini indeksler; test split'i kesinlikle indekslenmez ve dışa aktarılmaz. Adaylar ancak Behavioral Engine v1.5 ortak-domain worker karşı örneği üretirse hard-negative kabul edilir.

### TD-028 — Çok dilli `LanguageAdapter` yetenek ayrımı ve harici kod yürütme engeli — ACCEPTED (2026-12-11)

**Karar:** `language_adapter.py` Python, Java ve C++ için Tree-sitter ayrıştırma ve yerel kapsam alpha-normalizasyonu sağlar; ancak `can_run_behavioral_worker` yalnızca doğrulanmış yerel Python fixture'ları için `True`, Java/C++ ve tüm harici açık kaynak kayıtları (`THUDM/humaneval-x`, `codeparrot/xlcost-text-to-code`) için `False` / `blocked_unreviewed_external` olarak kilitlenir.  
**Gerekçe:** Harici kodları parse etmek ile yerel makinede çalıştırmak farklı güven seviyeleridir; lisans katmanları (`permissive_external`, `copyleft_sharealike_external`, `internal_research`) her kayıtta açıkça ayrılır.

### TD-029 — Anti-cheating (fonksiyon adı maskeli) çok dilli değerlendirme protokolü — ACCEPTED (2026-12-11)

**Karar:** Kilitli `expanded_v3` `test` split değerlendirmesi hem orijinal kaynak kodda hem de fonksiyon adının `func` olarak maskelendiği koşulda paralel raporlanır.  
**Deney kanıtı (2026-12-11):** Donmuş CodeT5+ 110M orijinal isimlerle `NDCG@10=0,9041` (`HumanEval-X MRR@10=0,9290`) alırken, fonksiyon adları maskelendiğinde `NDCG@10=0,5415` (`HumanEval-X MRR@10=0,4841`) seviyesine düşmüştür. Bu iki ölçüm birlikte Experiment 07 LoRA eğitiminin gerçek algoritmik kazanımını doğrulayacaktır.
