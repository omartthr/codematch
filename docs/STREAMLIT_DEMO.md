# CodeMatch Streamlit Öneri Laboratuvarı

Bu yerel arayüz, kullanıcının yazdığı tek bir Python fonksiyonunu CodeMatch'in kendi
çalışma zamanı modülleriyle 120 fonksiyonluk `expanded_v1` corpus'una karşı sıralar.
Kayıtlı benchmark fonksiyonu modunda Top-K adayları ayrıca Experiment 05 Behavioral
Compatibility Engine v1 ile kontrollü test girdilerinde karşılaştırır.
Codex veya başka bir sohbet sistemi çalışma zamanına katılmaz.

## Kurulum

Proje kökünde PowerShell ile:

```powershell
cd C:\Users\lenovo\OneDrive\Desktop\CodeMatch\codematch-lab
.\.venv-recovery\Scripts\python.exe -m pip install -r requirements-streamlit.txt
```

PyTorch/Transformers kurtarma ortamı yerine `.venv` kullanılıyorsa komuttaki ortam adı
değiştirilebilir.

## Çalıştırma

```powershell
.\run_streamlit.ps1
```

PowerShell script çalıştırma ilkesi izin vermiyorsa eşdeğer doğrudan komutlar:

```powershell
$env:PYTHONPATH = (Resolve-Path .\src)
$env:HF_HOME = (Resolve-Path .\.runtime_cache\huggingface)
$env:HF_MODULES_CACHE = Join-Path $env:HF_HOME "modules"
.\.venv-recovery\Scripts\python.exe -m streamlit run streamlit_app.py
```

Tarayıcı otomatik açılmazsa terminalde gösterilen yerel adres (genellikle
`http://localhost:8501`) açılır. Durdurmak için terminalde `Ctrl+C` kullanılır.

## Gerçekte çalışan akış

1. Arayüz tam olarak bir üst-seviye Python fonksiyonunu kabul eder.
2. Kod `ast` ve Tree-sitter ile doğrulanır; **çalıştırılmaz**.
3. Sabit commit'teki yerel CodeT5+ artifact'leri hash/güvenlik kontrollerinden geçer.
4. Gerçek model CPU smoke testi yapılır.
5. Yalnızca kullanıcı fonksiyonunun 256 boyutlu embedding'i hesaplanır.
6. Experiment 03'ün hash doğrulamalı 120 corpus vektörü yüklenir.
7. Exact cosine full-corpus retrieval yapılır.
8. İstenirse embedding Top-20, Experiment 04'ün yalnız geliştirme split'inde seçilmiş
   ağırlıklarıyla AST/statik sinyaller kullanılarak yeniden sıralanır.
9. Kayıtlı modda sorgunun kendi kaydı önerilerden çıkarılır. Sorgu ve adaylar default-deny
   registry ile doğrulanır; frozen contract vakaları kısa ömürlü worker süreçlerinde çalışır.
10. Her aday için `compatible_on_tested_inputs`, `incompatible`, `insufficient_evidence`
    veya hata/blok durumu; vaka sayıları ve bulunan karşı örnekler gösterilir.
11. Top-K aday kodları, skorlar ve dataset sözleşmeleri arayüzde gösterilir.

Fake adapter bu arayüzün gerçek sonuçlarına katılmaz. Serbest kullanıcı kodu hiçbir zaman
çalıştırılmaz. Behavioral mod yalnız kaynak metni frozen corpus kaydıyla eşleşen fonksiyonun
registry kimliğini çalıştırır; düzenlenmiş kaynak default-deny ile reddedilir. Behavioral
`compatible_on_tested_inputs` sonucu da genel eşdeğerlik kanıtı değil, yalnız test edilen
girdiler kapsamındaki gözlemdir.
