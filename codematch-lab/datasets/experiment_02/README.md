# Experiment 02 — Dataset & Evaluation Infrastructure

Bu dizin embedding içermez. Experiment 01'in 20 fonksiyonu ve 13 yönlü karşılaştırması, code-to-code retrieval deneylerinde yeniden kullanılabilecek sürümlü JSONL kayıtlarına dönüştürülmüştür.

## Dosyalar

- `corpus.jsonl`: her satır bir `FunctionRecord`; benzersiz `function_id`, dil, ad, tam kaynak kodu, parametreler, kaynak konumu, split, family/duplicate grupları, içerik hash'i ve statik metadata.
- `queries.jsonl`: sorgu kimliği ile corpus'taki kaynak fonksiyon arasındaki bağlantı. Kaynak kod tek kopya olarak corpus'tan okunur.
- `qrels.jsonl`: yönlü query–candidate yargısı, yeni etiket, graded relevance, özgün Experiment 01 etiketi ve varsayım metni.
- `manifest.json`: kaynak/artifact SHA-256 değerleri, sayılar, label mapping ve split politikası.

Dosyalar şu komutla deterministik olarak yeniden üretilir:

```powershell
$env:PYTHONPATH = "src"
python -m codematch.experiment02_data
python -m codematch.dataset datasets/experiment_02
```

## Etiket sözleşmesi

| Experiment 02 etiketi | Relevance | Anlam |
|---|---:|---|
| `equivalent` | 2 | Yalnız kayıttaki girdi alanı ve varsayımlar altında eşdeğer |
| `functionally_related` | 1 | İşlevsel olarak ilişkili fakat eşdeğer/ikame edilebilir değil |
| `non_equivalent` | 0 | Belirtilen koşullarda eşdeğer değil |
| `unknown` | `null` | Kanıt yetersiz; pozitif veya negatif sayılmaz |

Experiment 01 dönüşümü açıktır:

- `equivalent` → `equivalent`
- `similar_but_not_equivalent` → `functionally_related`
- `different` → `non_equivalent`

Özgün değer her qrel'in `legacy_label` alanında, özgün varsayım ise `assumptions` alanında aynen korunur. Etiket dönüşümü mevcut Deney 01 dosyalarını değiştirmez.

## Değerlendirme politikası

Mevcut sanity havuzu yalnız kısmen yargılanmıştır. Varsayılan `judged_only=True` koşulunda:

1. `unknown` yargılar değerlendirme listesinden çıkarılır; rank tüketmez ve negatif sayılmaz.
2. Qrel'i bulunmayan adaylar da çıkarılır; negatif varsayılmaz.
3. Precision/Recall/MRR için relevance > 0 olan `equivalent` ve `functionally_related` ilgili (relevant) sayılır.
4. NDCG, iki pozitif sınıfı relevance 2 ve 1 ile dereceli olarak ayırır.
5. Pozitif yargısı olmayan sorgular macro metriklerden çıkarılır ve `skipped_no_positive` alanında raporlanır.
6. Precision@K standart olarak `K` paydasını kullanır; değerlendirilen aday sayısı K'dan küçükse erişilebilecek en yüksek değer 1'den küçük olabilir.

Bu politika yalnız kısmi sanity seti içindir. Geniş benchmark ya tam yargılanmış bir pool sağlamalı ya da pooling yöntemini önceden kaydetmelidir. Judged-only sonuçlar genel retrieval başarısı olarak yorumlanamaz.

## Sızıntı kontrolü

Her FunctionRecord şu üç grup anahtarını taşır:

- `content_sha256`: byte-eş kaynak kodunu yakalar.
- `duplicate_group_id`: ad değişikliği gibi bilinen near-duplicate'leri bir arada tutar.
- `family_id`: aynı görev/işlev ailesinin farklı algoritmalarını ve hard-negative'lerini bir arada tutar.

Doğrulayıcı bu anahtarlardan herhangi birinin birden fazla split'e dağılmasını hata sayar. Mevcut aktarılan kayıtların tamamı `sanity` split'indedir; bunlar ileride train/dev/test arasında bölünmeyecektir. Genişletilmiş dataset, grup düzeyinde split edilmelidir.

## Doğrulama

`codematch.dataset.validate_dataset` şu hataları yakalar:

- bozuk/boş satırlı veya object olmayan JSONL;
- eksik ya da yinelenen kayıt kimlikleri;
- geçersiz etiket/relevance eşleşmesi;
- query/corpus/qrel arasında bulunmayan veya tutarsız referanslar;
- yinelenen query–candidate yargıları ve self-qrel;
- exact duplicate, declared duplicate group veya family split sızıntısı;
- manifest count ya da artifact hash uyumsuzluğu.

`results/experiment_02_ast_baselines.json`, mevcut Deney 01 skorlarının bu değerlendirme sözleşmesinden geçirilmiş sanity çıktısıdır. Deney 01'in CSV ve raporu değiştirilmez.
