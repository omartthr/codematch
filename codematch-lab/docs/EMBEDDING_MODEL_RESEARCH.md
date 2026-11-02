# Code Embedding Model Araştırması

**Araştırma tarihi:** 2026-10-29  
**Kapsam:** hazır modellerin Python function-to-function retrieval için sıfır-atış (zero-shot) pilotu.  
**Uyarı:** tabloda yazan yayın sonuçları CodeMatch sonucu değildir. Model kalitesi yalnız Experiment 02 tamamlanınca karşılaştırılacaktır.

## 1. Seçim ölçütleri

1. Aynı modelle bağımsız fonksiyon vektörü üretilebilmesi (bi-encoder/indexlenebilirlik).
2. Code-to-code ya da yakın retrieval/clone objective kanıtı.
3. Python ve ileride çok dil desteği.
4. Yerel CPU çalıştırma ve makul artifact boyutu.
5. Açık lisans, model revision pinleme ve tekrarlanabilir pooling.
6. Latency, bellek, bağlam uzunluğu ve preprocessing maliyetinin ölçülebilmesi.

## 2. Aday karşılaştırması

| Model/checkpoint | Eğitim amacı ve dil | Vektör | Boyut / yerel maliyet | Lisans | Code-to-code değerlendirmesi |
|---|---|---:|---|---|---|
| `microsoft/codebert-base` | RoBERTa-base; CodeSearchNet NL–PL üzerinde MLM + replaced-token detection; Python, Java, JS, PHP, Ruby, Go | Resmi tek sentence vector sözleşmesi yok; pooling seçilmelidir | ~125M, 768 hidden; FP32 ağırlık kabaca 0,5 GB | MIT repo | Güçlü tarihsel baseline; base checkpoint doğrudan cosine retrieval için optimize edilmemiştir, fine-tune/pooling karıştırıcı değişkendir |
| `microsoft/graphcodebert-base` | Token + data-flow ilişkileri; edge prediction, node alignment ve graph-guided attention; 6 dil | Genellikle 768 hidden + seçilen pooling | ~125M; modele ek olarak parser/DFG maliyeti | MIT repo | Clone detection için resmi fine-tune pipeline'ı var; base checkpoint + DFG olmadan “Graph” faydası varsayılamaz |
| `microsoft/unixcoder-base` | Unified encoder/decoder; NL–PL; code search için resmi masked-mean sentence embedding; 6 dil (`base-nine`: 9) | 768 (RoBERTa-base hidden), mean pooling | 125M sınıfı; CPU mümkün, GPU batch için yararlı | MIT repo | Bağımsız embedding ve cosine akışı açık; code search/representation için güçlü Model B, fakat CodeMatch code-to-code sonucu yine ölçülmelidir |
| `Salesforce/codet5-base` | Identifier-aware span denoising, bimodal dual generation; encoder-decoder; CodeSearchNet 6 dil + ek C/C# | Doğrudan retrieval projection yok; pooling tasarım kararı | 220M, 768 hidden; daha yüksek inference maliyeti | BSD-3-Clause | Araştırma ailesi için önemli; ilk retrieval pilotunda embedding-specific CodeT5+ varken önceliği düşük |
| `Salesforce/codet5p-110m-embedding` | CodeT5+ encoder; unimodal+bimodal, contrastive learning ve text-code matching | **256**, projection sonrası L2-normalized | **110M; model dosyası yaklaşık 441 MB**; CPU mümkün | BSD-3-Clause | **Model A / ilk öneri.** Doğrudan embedding üretir; resmi benchmark ağırlıkla text-to-code olduğundan function-to-function transferi deneysel sorudur |
| `Salesforce/SFR-Embedding-Code-400M_R` (CodeXEmbed) | 12 dil ve code-to-code dahil çok görevli kontrastif retrieval | Model card/API ile doğrulanacak; tek revision pinlenecek | 400M; safetensors yaklaşık 868 MB; CPU daha yavaş, GPU tercih edilir | **CC-BY-NC-4.0** | Güncel ve doğrudan code-to-code objective nedeniyle değerli Model C; non-commercial kısıt ve daha yüksek maliyet teknik karar kapısı gerektirir |

Boyut/RAM değerleri gerçek benchmark değildir. FP32/FP16/quantization, framework ve batch'e göre peak RAM değişir. Mevcut makinenin CPU/RAM/GPU bilgisine erişim reddedildi; bu nedenle yerel uygunluk Experiment 02'nin ilk smoke benchmark'ında ölçülmelidir.

## 3. Model bazında değerlendirme

### 3.1 CodeBERT

**Avantaj:** yaygın ve yeniden üretilebilir tarihsel baseline; altı dil; resmi repo ve CodeXGLUE bağlantısı.  
**Sınırlama:** MLM/RTD ön eğitimi sentence-level code-to-code cosine geometrisini doğrudan hedeflemez. CLS/mean pooling ve fine-tune sonucu belirgin biçimde değiştirebilir.  
**Rol:** Model A değil; kaynak yeterliyse “generic encoder baseline”. Raw base ile clone-fine-tuned varyant aynı satırda sunulmamalıdır.

### 3.2 GraphCodeBERT

**Avantaj:** data flow'u ön eğitime ve downstream pipeline'a taşır; resmi clone detection görevi iki kodu semantic-equivalence sınıflandırır.  
**Sınırlama:** DFG çıkarımı dil bağımlı ve maliyetlidir; resmi clone fine-tuning örneği 4×V100 kullanır. Pair classifier, milyonlarca aday için doğrudan indekslenebilir bi-encoder değildir.  
**Rol:** Phase 02 statik/data-flow karşılaştırması ve fine-tuned clone baseline; ilk minimal embedding deneyi için zorunlu değil.

### 3.3 UniXcoder

**Avantaj:** resmi yardımcı sınıf encoder-only modda token embedding'lerini masked mean ile sentence embedding'e dönüştürür; cosine zero-shot retrieval örneği vardır. `base` altı, `base-nine` dokuz dili destekler.  
**Sınırlama:** yayımlanmış popüler sonuçların çoğu NL→code search'tür; code-to-code CodeMatch etiketleri farklı dağılımdadır.  
**Rol:** Model B; CodeT5+ sonucunun tek aileye özgü olmadığını sınar. İlk pilotta `base` seçilir, checkpoint karıştırılmaz.

### 3.4 CodeT5 ve CodeT5+

**CodeT5:** identifier-aware encoder-decoder araştırma baseline'ıdır; kendi başına sabit embedding API'si tanımlamaz.  
**CodeT5+ 110M embedding:** 220M modelin encoder'ı ve 256 boyutlu projection katmanıdır; çıktısı normalize edilir. Resmi CodeSearchNet text-to-code tablosunda retrieval amacı doğrulanmıştır, ancak bu sonuç CodeMatch code-to-code başarısına taşınamaz.  
**Bakım notu:** resmi Salesforce CodeT5 repository'si 25 Haziran 2026'da arşivlenmiş ve salt-okunur durumdadır. Deney belirli revision/dependency sürümlerini sabitlemeli; gelecekte bakım sürdüğü varsayılmamalıdır.  
**Rol:** Model A ve ilk uygulama önerisi; düşük boyut indeks RAM'ini de azaltır.

### 3.5 CodeXEmbed 400M

**Avantaj:** çalışma açıkça code-to-code, text-to-code, code-to-text ve hibrit retrieval görevlerini tek contrastive çerçevede ele alır; 12 dil.  
**Sınırlama:** 400M bile diğer pilotlardan büyük; model kartı araştırma/non-commercial lisanslıdır. Ürünleşme halinde yeniden lisans değerlendirmesi gerekir. Custom code varsa revision pin ve kaynak incelemesi zorunludur.  
**Rol:** kaynak ve lisans kapısı geçerse güncel Model C/üst baseline; ilk çalışan pipeline'ın ön koşulu değildir.

## 4. İlk deney önerisi

### Önerilen sıra

1. **CodeT5+ 110M Embedding:** adapter, cache, metrics ve artifact zincirini en düşük karmaşıklıkla doğrula.
2. **UniXcoder-base:** farklı model ailesi ve 768-d mean pooling ile aynı protokolü karşılaştır.
3. **CodeXEmbed-400M_R:** lisans kabul edilirse güncel code-to-code adayını ekle.
4. CodeBERT/GraphCodeBERT: zaman ve hesap bütçesine göre tarihsel/graf baseline; özel fine-tuning ayrı deney ID'si alır.

### Neden ilk seçim CodeT5+ 110M?

- Embedding için özel checkpoint ve açık projection/pooling sözleşmesi vardır.
- 256 boyutlu L2-normalize vektör cosine/dot-product indeksine doğrudan uygundur.
- 110M parametre ve yaklaşık 441 MB artifact, 400M+ modellere göre pilot riskini düşürür.
- BSD-3-Clause lisansı araştırma ve ilerideki kullanım açısından non-commercial modele göre daha az kısıtlayıcıdır.
- Buna karşın code-to-code uygunluğu **iddia değil araştırma hipotezidir**; yanıltıcı isim, farklı algoritma ve hard-negative setlerinde ölçülecektir.

## 5. Yerel çalışma gereksinimleri

### Planlama tahmini — ölçülmemiş

| Koşul | CodeT5+ 110M | UniXcoder-base | CodeXEmbed 400M |
|---|---|---|---|
| Model indirme | ~441 MB | yaklaşık 0,5 GB sınıfı | ~868 MB weights |
| FP32 yalnız ağırlık alt sınırı | ~0,44 GB | ~0,50 GB | ~1,6 GB teorik; yayınlanan safetensors daha küçük dtype kullanabilir |
| Önerilen sistem RAM | ≥8 GB pilot; ≥16 GB rahat batch | ≥8 GB pilot; ≥16 GB rahat batch | ≥16 GB; CPU'da küçük batch |
| GPU | zorunlu değil | zorunlu değil | zorunlu değil, fakat pratik latency için yararlı |
| İlk batch | CPU: 1–8 | CPU: 1–8 | CPU: 1–4 |

Gerçek smoke test şu değerleri kaydeder: OS, CPU modeli/çekirdek, RAM, GPU/VRAM, Python/PyTorch/Transformers sürümü, dtype, thread sayısı, batch, token uzunluğu, warm-up, p50/p95 latency, functions/s ve peak RSS/VRAM. İlk indirme/cache süresi inference latency'ye katılmaz; ayrıca raporlanır.

## 6. Pooling ve preprocessing protokolü

- CodeT5+: resmi `AutoModel` custom implementation çıktısı; revision pin; L2 norm doğrulama testi.
- UniXcoder: resmi encoder-only tokenization ve padding-mask mean pooling; sonra L2 normalization.
- CodeBERT: kullanılırsa CLS ve masked mean ayrı ablation; sonuçlar birleştirilmez.
- Kaynak kod ilk koşulda yorumlar ve orijinal isimlerle girer. Name-normalized veya comments-removed kod ayrı müdahale koşuludur.
- Maksimum token aşımı ve truncation oranı her örnekte saklanır.
- Tüm model girdileri ve preprocess sürümü hash'lenir; vektörlerin tamamını Git'e koymak zorunlu değildir.

## 7. AST ile birleştirme

İlk hibrit deneyde embedding ve AST aynı anda tek formüle gömülmez:

1. Embedding tüm havuzdan Top-N getirir.
2. Mevcut raw/normalized AST skorları Top-N için hesaplanır.
3. `Embedding Only` ve `AST Only` dondurulmuş baseline olarak raporlanır.
4. `Weighted`: `w_e * semantic + w_a * ast + w_o * operator + ...`; ağırlıklar yalnız dev setinde seçilir.
5. `RRF`: skor ölçeğinden bağımsız rank birleşimi ayrı koşuldur.
6. Structural retrieval paralel kanalı daha sonra candidate recall ablation'ında denenir.

Operatör uyumsuzluğu hard constraint yapılmadan önce yanlış negatif etkisi ölçülür; Python operator overloading nedeniyle `+` ve başka işlemler salt sembolden her zaman aynı semantiğe sahip değildir.

## 8. Kaynaklar

Erişim tarihi 2026-10-29. Birincil yayın veya resmi proje/model kartları kullanılmıştır.

- CodeBERT: [Feng vd., EMNLP 2020](https://aclanthology.org/2020.findings-emnlp.139/) ve [resmi Microsoft repository](https://github.com/microsoft/CodeBERT).
- GraphCodeBERT: [Guo vd., ICLR 2021](https://openreview.net/forum?id=jLoC4ez43PZ), [resmi clone detection pipeline](https://github.com/microsoft/CodeBERT/tree/master/GraphCodeBERT/clonedetection).
- UniXcoder: [Guo vd., ACL 2022](https://aclanthology.org/2022.acl-long.499/) ve [resmi kullanım/zero-shot örnekleri](https://github.com/microsoft/CodeBERT/tree/master/UniXcoder).
- CodeT5: [Wang vd., EMNLP 2021](https://aclanthology.org/2021.emnlp-main.685/) ve [resmi repository](https://github.com/salesforce/CodeT5).
- CodeT5+: [Wang vd., EMNLP 2023](https://aclanthology.org/2023.emnlp-main.68/), [resmi retrieval talimatı](https://github.com/salesforce/CodeT5/tree/main/CodeT5+) ve [110M model kartı](https://huggingface.co/Salesforce/codet5p-110m-embedding).
- CodeXEmbed: [Liu vd., COLM 2025 / arXiv](https://arxiv.org/abs/2411.12644) ve [400M model kartı](https://huggingface.co/Salesforce/SFR-Embedding-Code-400M_R).
- CodeXGLUE task tanımları: [resmi Microsoft repository](https://github.com/microsoft/CodeXGLUE).

## 9. Karar özeti

İlk model `Salesforce/codet5p-110m-embedding` olacaktır. Bu karar “en başarılı model” kararı değil, **ilk ölçülebilir ve yerel retrieval baseline'ı** kararıdır. Nihai model; untouched test MRR/NDCG/Recall@K, hard-negative FPR, isim müdahalesi robustness'ı, p95 latency, peak memory, lisans ve indeks boyutu birlikte değerlendirilmeden seçilmeyecektir.
