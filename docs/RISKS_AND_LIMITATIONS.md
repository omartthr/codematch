# CodeMatch Riskler ve Sınırlamalar

**Güncelleme:** 2026-10-29  
**Ölçek:** Olasılık/Etki = Düşük, Orta, Yüksek. Risk sahibi ilk aşamada proje geliştiricisidir; ileride role göre atanır.

## 1. Teknik ve model riskleri

| ID | Risk | Olasılık | Etki | Azaltım | Kalan sınırlama / tetikleyici |
|---|---|---:|---:|---|---|
| R-T01 | Embedding syntax/isim shortcut öğrenir | Yüksek | Yüksek | Rename, comment removal, misleading-name intervention; hard negatives | Zero-shot model yine lexical olabilir; large rank delta tetikleyici |
| R-T02 | Aynı işlev farklı algoritmada uzak kalır | Yüksek | Yüksek | Farklı algoritma kategorisi; semantic + structural parallel recall; fine-tune ancak kanıt sonrası | Hazır model task distribution uyumsuzluğu |
| R-T03 | Aynı AST farklı operator yüksek skor alır | Gerçekleşti | Yüksek | Operator feature/rerank; `add/subtract/multiply` regresyon seti | Operator overloading hard constraint'i riskli yapar |
| R-T04 | Truncation kritik davranışı atar | Orta | Yüksek | Token/truncation flag; length-stratified metric; chunk/head-tail araştırması | Chunk aggregation semantiği kaybedebilir |
| R-T05 | Pooling/checkpoint yanlış karşılaştırılır | Orta | Yüksek | Model+revision+pooling manifest; resmi pooling baseline | Fine-tuned checkpoint ile base sonuçları doğrudan kıyaslanamaz |
| R-T06 | Model/non-determinism tekrarlanabilirliği bozar | Orta | Orta | eval mode, seed, deterministic config, tolerance test, env lock | Farklı hardware/kernel küçük fark üretebilir |
| R-T07 | Graph/DFG preprocessing pahalı ve kırılgan | Orta | Orta | Cache, capability flag, latency ablation | Dil grammar ve data-flow çözümleme farkları |
| R-T08 | Tek birleşik skor yanlış güven üretir | Yüksek | Yüksek | Bileşen skorları ve missing state; calibration; açıklama | Skor eşdeğerlik kanıtı değildir |
| R-T09 | ANN relevant adayı kaçırır | Orta | Yüksek | Exact oracle'a göre Recall@K; index parametre benchmark | Çok büyük ölçekte exact oracle örneklem gerektirebilir |
| R-T10 | Stale embedding/index | Orta | Yüksek | content/model/preprocess version; tombstone ve atomik manifest | Harici source revision değişebilir |

## 2. Akademik ve veri riskleri

| ID | Risk | Olasılık | Etki | Azaltım | Kalan sınırlama / tetikleyici |
|---|---|---:|---:|---|---|
| R-A01 | 13 çift üzerinden genelleme | Yüksek | Yüksek | Sanity set olarak adlandır; geniş query/candidate benchmark | İlk pilot yine küçük olabilir; CI raporlanır |
| R-A02 | Etiket belirsizliği/domain bağımlılığı | Yüksek | Yüksek | Varsayım, input domain, exception/side-effect; Unknown etiketi; adjudication | Evrensel program equivalence çözülemez |
| R-A03 | Duplicate/near-duplicate leakage | Yüksek | Yüksek | Task-family group split, exact/near dedup audit | Pretraining leakage tamamen bilinemez |
| R-A04 | Negatif örnekler fazla kolay | Yüksek | Yüksek | Operator/literal/same-I-O hard negatives | Hard negative dağılımı gerçek IDE kullanımını tam temsil etmeyebilir |
| R-A05 | Test setine göre threshold/ağırlık | Orta | Yüksek | Dondurulmuş dev/test manifest; bir final test koşusu | Küçük dev overfit olabilir |
| R-A06 | Çoklu karşılaştırma ve seçici raporlama | Orta | Yüksek | Ön kayıt, tüm koşulları saklama, CI/effect size | Exploratory analizler ayrı etiketlenmelidir |
| R-A07 | Pair metriğini retrieval başarısı sanma | Yüksek | Yüksek | MRR/NDCG/Recall@K ve gerçek candidate pool | Pool kompozisyonu metriği etkiler |
| R-A08 | Benchmark pretraining içinde | Orta | Orta | Kaynak/tarih kaydı, yerel yeni intervention seti | Kapalı training corpus için doğrulama olanaksız olabilir |
| R-A09 | Dengesiz kategori sonuçları gizler | Orta | Orta | Macro ve kategori bazlı metrik; per-query bootstrap | Çok küçük kategori CI'ı geniş olur |

## 3. Lisans ve provenance riskleri

| ID | Risk | Olasılık | Etki | Azaltım | Kalan sınırlama / tetikleyici |
|---|---|---:|---:|---|---|
| R-L01 | Model lisansı ürün hedefiyle uyumsuz | Orta | Yüksek | SPDX/model card kaydı; CodeXEmbed non-commercial kapısı | Lisans yorumu hukuk tavsiyesi değildir |
| R-L02 | Dataset lisansı kod lisansını örtmez | Yüksek | Yüksek | Her function için gerçek source/revision/license; karantina | Dosya ve repo lisansı çatışabilir |
| R-L03 | Kaynak attribution kaybolur | Orta | Yüksek | FunctionRecord SourceRef ve immutable manifest | Repo silinebilir; metadata yerelde korunur |
| R-L04 | Generated embedding yeniden dağıtım hakkı belirsiz | Orta | Orta | Artifact dağıtımını lisans politikasına bağla; yalnız manifest paylaşımı seçeneği | Ülkeye/projeye göre hukuki yorum gerekebilir |
| R-L05 | Dependency/license drift | Orta | Orta | lockfile, SBOM ve periyodik scan | Transitive package güncellemeleri |

## 4. Mahremiyet ve güvenlik riskleri

| ID | Risk | Olasılık | Etki | Azaltım | Kalan sınırlama / tetikleyici |
|---|---|---:|---:|---|---|
| R-S01 | Özel repository kodu dışarı çıkar | Orta | Çok yüksek | Yerel varsayılan; remote opt-in; log redaction; egress kontrol | Kullanıcı yanlış yapılandırması |
| R-S02 | Güvenilmeyen kod yürütme/RCE | Yüksek (yürütülürse) | Çok yüksek | Host üzerinde çalıştırma yok; sandbox, network deny, resource limit | Sandbox kaçışı sıfır risk değildir |
| R-S03 | Parser denial-of-service | Orta | Yüksek | Dosya/node/time limit; process isolation | Crafted grammar/parser açığı |
| R-S04 | Model `trust_remote_code` supply-chain | Orta | Çok yüksek | Revision/hash pin, kaynak inceleme, isolated install, safetensors tercihi | Upstream hesap ihlali |
| R-S05 | GitHub token/secret sızıntısı | Orta | Çok yüksek | Least scope, OS secret store, secret scan, URL/log redaction | Kaynak kod içinde gömülü secret |
| R-S06 | Malicious repository path/symlink | Orta | Yüksek | Canonical path boundary, no traversal, symlink policy | Platform farkları |
| R-S07 | Data poisoning/backdoor | Orta | Yüksek | Source trust score, signed/hash manifest, anomaly/manual sample | Geniş açık kaynakta tamamen önlenemez |
| R-S08 | Prompt injection benzeri yorum metni | Orta | Orta | Core retrieval LLM kullanmaz; comments intervention; UI'da untrusted text | Gelecek LLM açıklayıcı eklenirse ayrı sınır gerekir |

## 5. Ölçek, performans ve ürün riskleri

| ID | Risk | Olasılık | Etki | Azaltım | Kalan sınırlama / tetikleyici |
|---|---|---:|---:|---|---|
| R-P01 | CPU latency IDE için yüksek | Orta | Yüksek | Küçük model, cache, batching, background index, cancellation | İlk sorgu/model load gecikmesi |
| R-P02 | RAM/disk adaptive library ile büyür | Yüksek | Orta | 256-d vectors, quantization araştırması, retention/compaction | 100K+ ve çok model vektörleri |
| R-P03 | İlk kurulum uzun/ağır | Yüksek | Orta | Progress/resume, immutable cache, starter core library | Ağ ve kaynak hızına bağlı |
| R-P04 | Gürültülü öneri kullanıcı güvenini düşürür | Yüksek | Yüksek | Conservative Top-K/abstention, explanations, dismiss feedback | Offline metric kullanıcı değerini tam ölçmez |
| R-P05 | Önerilen kod doğrudan çalışmaz | Yüksek | Yüksek | Dependency/I-O/license compatibility ve açık uyarı | Statik analiz tüm çevreyi bilemez |
| R-P06 | Windows/Linux dağıtım farkları | Orta | Orta | CI matrix, backend abstraction | FAISS/GPU wheel bulunabilirliği |
| R-P07 | Dış API/dataset kaybolur | Orta | Orta | Revision pin, cache, mirrors allowed by license, offline baseline | Yeniden dağıtım kısıtları |

## 6. Bilinen mevcut sınırlamalar

- Parser yalnız Python ve `function_definition` odaklıdır; lambda ayrı fonksiyon değildir.
- Parameter extraction karmaşık type annotation ve binding biçimlerinde tam symbol table değildir.
- Normalizer comprehension target, destructuring, `with ... as`, `except ... as`, walrus, pattern binding, `global/nonlocal` ve closure gölgelemesini eksiksiz modellemez.
- Raw similarity değer/operator/isim bilgisi taşımaz.
- Structural similarity parent mismatch'te alt ağacı kaybeder ve tüm node'ları eşit ağırlıklar.
- Mevcut feature extractor yalnız counts verir; I/O, type, exception, dependency ve side effect yoktur.
- Dataset 20 fonksiyon/13 çift; “different” yalnız 2 çifttir ve ranking pool yoktur.
- Mevcut testler metric doğruluğu için temel invariant'ları sınar; performance, Unicode edge cases ve kapsam bağlamaları sınırlıdır.
- Repository'de Git metadata bulunmadığından değişiklik geçmişi/commit provenance doğrulanamamıştır.
- Cihaz CPU/RAM/GPU bilgisine erişim reddedilmiş; yerel model uygunluğu henüz gerçek benchmark değildir.

## 7. Risk gözden geçirme kapıları

- Her model eklemeden önce lisans ve remote-code incelemesi.
- Her dataset sürümünde leakage/provenance audit.
- Her index/model/preprocess değişiminde stale-record migration testi.
- Behavioral execution açılmadan önce threat model ve sandbox adversarial test.
- VS Code beta öncesi mahremiyet varsayılanları ve yanlış-güven dil incelemesi.
