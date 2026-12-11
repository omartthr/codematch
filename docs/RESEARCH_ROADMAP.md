# CodeMatch Araştırma Yol Haritası

**Tarih:** 2026-10-29  
**Kural:** araştırma sorusu, uygulama değişikliğinden önce kaydedilir; sonuç ile beklenti ayrı raporlanır.

## Öncelik 0 — Ölçüm ve veri geçerliliği

### R0.1 Etiket ontolojisi ve girdi alanı

- **Neden?** “Eşdeğerlik” girdi tipi, exception, yan etki ve sayısal ayrıntılara bağlıdır.
- **Problem:** aynı görünen fonksiyonlar yalnız belirli bir domain'de eşdeğer olabilir.
- **Uygulama:** `Equivalent`, `Functionally Related`, `Non-equivalent`, `Unknown` etiketleri; domain, precondition, output/exception/side-effect sözleşmesi.
- **Test:** bağımsız ikinci inceleme, anlaşmazlık kaydı ve örnek bazlı adjudication.

### R0.2 Leakage ve duplicate denetimi

- **Neden?** near-duplicate kod, retrieval ölçümünü yapay biçimde yükseltir.
- **Problem:** aynı problem/şablon farklı split'lere sızabilir.
- **Uygulama:** exact hash, token MinHash/AST fingerprint ve task-family group split.
- **Test:** split'ler arası exact duplicate sıfır; near-duplicate adayları manuel audit tablosu.

### R0.3 Ranking ile pair classification ayrımı

- **Neden?** IDE gerçek kullanımında bir havuzdan Top-K öneri gerekir.
- **Problem:** 13 seçili çiftte iyi skor, büyük havuzda doğru adayı bulmayı garanti etmez.
- **Uygulama:** pair set yanında query→relevant IDs→candidate pool şeması.
- **Test:** aynı temsil için hem F1/AUPRC hem MRR/NDCG/Recall@K raporu.

## Öncelik 1 — Code embeddings ve semantic retrieval

### R1.1 Hazır embedding modelinin code-to-code aktarımı

- **Neden?** CodeT5+ gibi modellerin resmi retrieval değerlendirmesi ağırlıkla text-to-code'dur.
- **Problem:** aynı encoder ile iki kodu gömmek mümkün olsa da fonksiyonel yakınlık garanti değildir.
- **Uygulama:** CodeT5+ 110M, UniXcoder-base ve kaynak/lisans uygunsa CodeXEmbed-400M adapter'ları.
- **Test:** aynı dondurulmuş Python setinde pair/ranking metrikleri, bootstrap CI ve latency.

### R1.2 Pooling ve checkpoint seçimi

- **Neden?** “Model adı” tek başına embedding tanımlamaz.
- **Problem:** CLS, masked mean ve projection farklı geometriler üretir; base checkpoint task'a uyumsuz olabilir.
- **Uygulama:** resmi pooling ilk baseline; CodeBERT/GraphCodeBERT için masked mean ve varsa clone-tuned checkpoint ayrı koşul.
- **Test:** aynı checkpointte pooling ablation; norm dağılımı ve retrieval metriği.

### R1.3 İsim, comment ve literal bağımlılığı

- **Neden?** model işlev yerine yanıltıcı lexical ipuçlarını öğrenebilir.
- **Problem:** renamed eşdeğerlerde düşüş, yanıltıcı isimli negatiflerde artış.
- **Uygulama:** semantic-preserving rename/comment removal ile semantic-changing operator/literal müdahaleleri.
- **Test:** skor delta dağılımı; paired bootstrap/permutation testi; hard-negative hata analizi.

### R1.4 Truncation ve uzun fonksiyonlar

- **Neden?** model bağlam limiti fonksiyonun kritik kısmını atabilir.
- **Problem:** head-only truncation return/exception davranışını kaçırabilir.
- **Uygulama:** token uzunluğu raporu; head-tail/chunk pooling seçenekleri araştırması.
- **Test:** uzunluk dilimlerine göre Recall@K ve latency; truncation flag'i olan/olmayan karşılaştırma.

### R1.5 Fine-tuning gereksinimi

- **Neden?** sıfırdan eğitim gereksiz; ancak zero-shot yetersiz olabilir.
- **Problem:** küçük özel setle fine-tune aşırı uyum ve leakage yaratabilir.
- **Uygulama:** önce zero-shot; sonra yalnız train split'te contrastive fine-tuning fizibilitesi.
- **Test:** untouched test, task-family split ve zero-shot karşılaştırması; maliyet/iyileşme oranı.

## Öncelik 2 — Hibrit yeniden sıralama

### R2.1 Operatör duyarlı yapısal özellik

- **Neden?** mevcut Dice, bir operatör farkına yalnız 1/17 ceza verir.
- **Problem:** aynı AST iskeletli hard negative'ler üst sırada kalır.
- **Uygulama:** operator histogram/sequence ve semantik kategori (`arithmetic`, `comparison`, `boolean`) özellikleri.
- **Test:** `add/subtract/multiply` hard-negative kümesinde FPR ve genel NDCG etkisi.

### R2.2 AST retrieval paralelliği

- **Neden?** embedding kaçırdığı adayı yapısal kanal bulabilir.
- **Problem:** yalnız semantic Top-N sonrası rerank, recall tavanını düşürür.
- **Uygulama:** semantic Top-N ve structural Top-M union; RRF karşılaştırması.
- **Test:** candidate recall oracle; ek latency ve unique relevant candidate kazancı.

### R2.3 I/O ve sözleşme uyumluluğu

- **Neden?** `linear_search` ve `contains_value` ilişkili fakat output anlamı farklıdır.
- **Problem:** semantik niyet benzerliği doğrudan ikame edilebilirlik değildir.
- **Uygulama:** parametre/return annotation, return-shape, exception ve side-effect özeti.
- **Test:** uyumlu/uyumsuz alt kümelerde precision ve yanlış eleme oranı.

### R2.4 Data flow ve control flow

- **Neden?** syntax farklılıkları altında değer bağımlılıklarını yakalayabilir.
- **Problem:** çıkarım maliyeti ve dil bağımlılığı yüksektir.
- **Uygulama:** Python pilot DFG/CFG özeti; graph edit yerine önce küçük fingerprint.
- **Test:** embedding+AST üzerine ablation; özellikle farklı algoritma kategorisi.

### R2.5 Rank fusion ve kalibrasyon

- **Neden?** skor ölçekleri karşılaştırılabilir değildir.
- **Problem:** keyfî ağırlıklar test setine overfit olabilir.
- **Uygulama:** weighted sum, RRF ve constraint-aware reranking; yalnız dev set ayarı.
- **Test:** untouched test NDCG/MRR, Expected Calibration Error yalnız anlamlı olasılık üretilirse.

## Öncelik 3 — Davranışsal kanıt

### R3.1 Differential testing

- **Neden?** statik benzerlik davranışı kanıtlamaz.
- **Problem:** girdi üretimi ve güvenilmeyen kod yürütme.
- **Uygulama:** önce yalnız proje-içi güvenilir fixture'lar; sonra sandbox, timeout ve network deny.
- **Test:** output, exception type ve side-effect trace karşılaştırması; sınanan domain raporu.

### R3.2 Property-based ve metamorphic testing

- **Neden?** örnek girdiler edge case'leri kaçırır.
- **Problem:** geçerli girdi stratejisi üretmek zordur.
- **Uygulama:** Hypothesis stratejileri ve domain'e özgü metamorphic relations.
- **Test:** mutation score ve bulunan counterexample sayısı; flakiness tekrarları.

## Öncelik 4 — İndeksleme ve ölçek

### R4.1 Exact ve approximate nearest neighbor

- **Neden?** ANN hız kazandırırken relevant aday kaçırabilir.
- **Problem:** indeks etkisini model kalitesiyle karıştırma.
- **Uygulama:** exact cosine oracle; FAISS/HNSW/Qdrant adayları.
- **Test:** 100/1K/10K/100K ölçekte oracle'a göre Recall@K, p50/p95/p99, RAM/disk.

### R4.2 Incremental consistency

- **Neden?** edit edilen repository'nin tamamı yeniden gömülmemeli.
- **Problem:** stale/tombstone kayıtları yanlış öneri üretir.
- **Uygulama:** content hash, model/preprocess version ve atomik manifest.
- **Test:** add/edit/delete, crash recovery ve idempotency senaryoları.

## Öncelik 5 — Adaptive Function Library

### R5.1 Kaynak ve lisans politikası

- **Neden?** işlevin bulunabilir olması yeniden dağıtıma izin verildiği anlamına gelmez.
- **Problem:** repository ve dosya lisansı çatışabilir; dataset lisansı kaynak kod lisansını değiştirmez.
- **Uygulama:** SPDX, provenance, allowlist ve hukuk incelemesi gereken karantina.
- **Test:** lisanssız/çelişkili fixture'ların yayın kapısından geçmemesi.

### R5.2 Kalite ve bağımlılık ölçümü

- **Neden?** büyük dış veri otomatik olarak yararlı değildir.
- **Problem:** generated, wrapper, eksik ve proje-bağımlı fonksiyonlar.
- **Uygulama:** parse başarısı, bağımsızlık, uzunluk, dependency ve duplication özellikleri.
- **Test:** stratified manuel örnekleme; filtre precision/recall tahmini.

### R5.3 Dil bazlı otomatik kurulum

- **Neden?** zorunlu adaptive library ikinci kullanımda tekrar kurulmamalıdır.
- **Problem:** sürüm ve kaynak değişiklikleri.
- **Uygulama:** immutable source revisions, manifest ve incremental update.
- **Test:** ilk build, no-op ikinci build ve delta update zaman/maliyet ölçümü.

## Öncelik 6 — Çok dil, IDE ve güvenlik

### R6.1 Common IR'nin taşınabilirliği

- **Neden?** Python varsayımlarını Java/Swift'e taşımak semantik hata üretir.
- **Problem:** overload, generics, nullability, async ve exception farkları.
- **Uygulama:** yetenek bayraklı `LanguageAdapter`; eksik bilgiyi explicit unknown tutma.
- **Test:** adapter conformance suite ve cross-language labeled pilot.

### R6.2 Human-in-the-loop öneri kalitesi

- **Neden?** yüksek offline metrik kullanıcı yararı demek değildir.
- **Problem:** gürültü ve automation bias.
- **Uygulama:** açıklamalı CodeLens/komut, dismiss/accept sinyali ve mahremiyet-korumalı telemetry opt-in.
- **Test:** küçük kullanıcı çalışması; task completion, acceptance ve yanlış güven gözlemi.

### R6.3 Threat model

- **Neden?** dış kod, model artifact'i ve repository metni saldırı yüzeyidir.
- **Problem:** supply chain, parser DoS, sandbox escape ve secret leakage.
- **Uygulama:** pin/hash, boyut/zaman sınırı, network deny, secret scanning ve least privilege.
- **Test:** kötü amaçlı fixture, zip bomb/çok büyük dosya, timeout ve log redaction testleri.

## Araştırma sırası ve durdurma koşulları

1. R0 tamamlanmadan model karşılaştırma sonucu yayımlanmaz.
2. R1 zero-shot sonuçları olmadan fine-tuning başlatılmaz.
3. Candidate recall yetersizse reranker ağırlığıyla sorun gizlenmez; retrieval kanalı düzeltilir.
4. Adaptive library lisans/provenance kapısı olmadan dış veri toplamaz.
5. Güvenli sandbox hazır olmadan güvenilmeyen fonksiyon yürütülmez.
6. Her aşamada negatif sonuç da `PROGRESS.md` ve deney artifact'lerinde korunur.
