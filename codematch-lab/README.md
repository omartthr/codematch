# CodeMatch Lab — Experiment 01

Tree-sitter ile Python fonksiyonlarını ayrıştıran, sözdizim özelliklerini çıkaran ve iki açıklanabilir AST benzerlik yöntemiyle karşılaştıran küçük bir araştırma prototipi.

## Kurulum ve çalıştırma

Python 3.11 veya üstü gerekir. PowerShell örneği:

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
$env:PYTHONPATH = "src"
.venv\Scripts\python -m pytest
.venv\Scripts\python -m codematch.experiment
```

Sistem Python'unda bağımlılıklar kuruluysa `.venv\Scripts\python` yerine `python` kullanılabilir. Deney, `results/experiment_01.csv` ile Türkçe `results/experiment_01_report.md` dosyalarını yeniden üretir.

## Yöntemler

Yöntem A, tüm AST node türlerinin preorder dizisini `difflib.SequenceMatcher` ile karşılaştırır. Hızlı ve açıklanabilirdir; fakat isimleri, literal değerleri ve `+`/`-` gibi aynı node türü altında temsil edilen operatör metnini görmez.

Yöntem B, normalize edilmiş sıralı ağacı dinamik programlamalı bir çocuk hizalamasıyla karşılaştırır. Bir eşleşmenin sayılması için etiketin ve ebeveyn bağlamının eşleşmesi gerekir; böylece yalnızca node frekanslarını karşılaştırmaz. Dice biçiminde normalize edilen sonuç 0–1 aralığındadır.

Bu skorların hiçbiri işlevsel eşdeğerlik olasılığı değildir.

## Normalizasyon kapsamı ve sınırları

- Fonksiyonun kendi adı `FUNC`, parametreler ve yerel atama hedefleri görülme sırasına göre `VAR_0`, `VAR_1`, ... olur.
- Parametre/yerel değişken kullanımları aynı eşlemeyi izler.
- Operatörler, noktalama/hiyerarşi, literal değerleri ve yerel bağlama ait olmayan çağrı adları (`sum`, `max` gibi) korunur.
- İç fonksiyonlar ayrıca keşfedilir; nitelikli benzersiz kimlik (`outer.inner`, tekrarda `#2`) alır.
- Bu basit normalizasyon kapsam analizi, import alias çözümü, closure/gölgeleme modelleme, desen bağlama ve cebirsel sadeleştirme yapmaz. Karmaşık Python bağlama biçimleri ileride ayrı bir symbol-table geçişi gerektirir.

## Veri kümesi ve tekrarlanabilirlik

`datasets/experiment_01/functions.py` 20 fonksiyon, `pairs.json` ise 13 etiketli çift içerir. Etiketlerin geçerli olduğu girdi alanı, boş koleksiyon, hata ve yan etki varsayımları her çiftte açıkça kayıtlıdır. Rapor sabit metrik kodu ve bu verilerden üretilir; elle uydurulmuş skor içermez.

## Mimari

- `parser.py`: Tree-sitter kurulumu, hata kontrolü, fonksiyon keşfi
- `extractor.py`: sayılabilir fonksiyon özellikleri
- `normalizer.py`: raw ve normalize immutable AST
- `similarity.py`: iki benzerlik metriği
- `experiment.py`: veri yükleme, CSV ve rapor üretimi

AST; çalışma zamanı davranışını, yan etkileri, istisnaları ve kütüphane sözleşmelerini kanıtlayamaz. Bu prototip yalnızca sonraki CFG ve veri akışı deneyleri için bir baseline'dır.
