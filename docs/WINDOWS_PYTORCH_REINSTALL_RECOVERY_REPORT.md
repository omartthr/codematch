# CodeMatch — Windows Native PyTorch Clean Reinstallation & Recovery

**Tarih:** 2026-11-02  
**Platform:** Windows `10.0.26300.0`, x64  
**Recovery ortamı:** `.venv-recovery`  
**Son durum:** **Başarılı.** PyTorch import, tensor işlemi, gerçek CodeT5+ smoke, behavioral testleri ve tam pytest paketi geçti.

## Yönetici özeti

Mevcut `.venv` silinmeden aynı Python ve aynı exact dependency setiyle ayrı bir `.venv-recovery` oluşturuldu. PyTorch `2.15.0+cpu`, resmî PyTorch CPU wheel kaynağından yeniden kuruldu. Yeni ve eski `shm.dll` dosyaları byte düzeyinde aynıdır ve ikisi de Authenticode açısından `NotSigned` durumundadır. Buna rağmen temiz kurulum sonrasında Windows yeni ortamda DLL'yi kabul etti; daha sonra eski `.venv` de tekrar çalışır hale geldi.

Başarı zinciri:

```text
PyTorch import: geçti, 2.15.0+cpu
Tensor: geçti, tensor(6)
Gerçek CodeT5+ smoke: geçti, 256-d, norm=1, batch/single delta=6.7055e-08
Behavioral Engine: 14 passed
Tam regresyon: 74 passed
```

Smart App Control veya Defender kapatılmadı. Registry ve Code Integrity policy dosyaları değiştirilmedi. DLL silinmedi, patch edilmedi veya yeniden imzalanmadı. Model ağırlıkları tekrar indirilmedi. Experiment 01–05 sonuçları ve model artifact'leri değişmedi.

Windows'un neden aynı unsigned hash'i yeniden kurulum sonrasında kabul ettiği Code Integrity log'unda açıklanmadı. En makul teknik çıkarım bir reputation/cache kararının değişmiş olabileceğidir; fakat allow/ISG event'i bulunmadığından bu bir **çıkarımdır**, doğrulanmış kök neden değildir.

## 1. Başlangıç ortamı

### Python ve sanal ortam

| Alan | Değer |
|---|---|
| Mevcut ortam | `.venv` |
| Python | 3.11.9, 64-bit |
| Base executable | `C:\Users\lenovo\AppData\Local\Programs\Python\Python311\python.exe` |
| pip | 24.0 |
| `.venv` oluşturulma zamanı | 2026-10-31 15:04:39 UTC |
| Başlangıç boş disk alanı | 31,92 GiB |

Python launcher `py.exe` bu sistemde bulunmadı. Bu nedenle recovery ortamı, mevcut venv'in `sys._base_executable` ile doğrulanan aynı Python executable'ı kullanılarak oluşturuldu.

### Başlangıç dependency seti

Mevcut ortamın `pip freeze --all` çıktısı değiştirilmeden [WINDOWS_PYTORCH_REINSTALL_BASELINE_FREEZE.txt](WINDOWS_PYTORCH_REINSTALL_BASELINE_FREEZE.txt) dosyasına kaydedildi. Toplam 33 package kaydı vardır.

### Başlangıç PyTorch durumu

| Alan | Değer |
|---|---|
| PyTorch | `2.15.0+cpu` |
| Dist-info | `torch-2.15.0+cpu.dist-info` |
| Kurucu | pip |
| `shm.dll` boyutu | 15.360 byte |
| `shm.dll` SHA-256 | `55720A7D976733ADE40E9E4E8A7DD6F277072A13688F7549D53EBB1445A62E50` |
| Authenticode | `NotSigned` |

Önceki tanıda 14.921 PyTorch RECORD satırından hash taşıyan 12.357 dosya doğrulanmış; eksik dosya, boyut veya hash uyuşmazlığı bulunmamıştı.

### Başlangıç artifact koruma özeti

`src`, `tests`, `datasets`, `results`, `models`, requirements dosyaları, `pytest.ini` ve `README.md` için:

```text
Dosya: 207
Aggregate SHA-256:
70C4C016A2C7C20201A903E0F4D9A3106269C6E13FC8B5D09F312A88980731A7
```

Mevcut 15 dokümanın ayrı aggregate hash'i:

```text
10EE0B039AA59E7A242618592EFB429899E6AA8A672D402A15EF711EF8802261
```

## 2. Önceki başarılı ortamla karşılaştırma

Experiment 03 model manifesti önceki başarılı koşunun library sürümlerini açıkça kaydetmiştir:

| Bileşen | Experiment 03 | Başlangıç `.venv` | Recovery |
|---|---:|---:|---:|
| Python | 3.11.9 | 3.11.9 | 3.11.9 |
| NumPy | 2.4.6 | 2.4.6 | 2.4.6 |
| PyTorch | 2.15.0+cpu | 2.15.0+cpu | 2.15.0+cpu |
| Transformers | 4.57.6 | 4.57.6 | 4.57.6 |
| Device/dtype | CPU/float32 | CPU/float32 | CPU/float32 |
| Max length | 360 | değişmedi | 360 |

Experiment 03 gerçek smoke artifact'i 1 Kasım 2026 11:38 UTC'de; Experiment 04 final smoke artifact'i 1 Kasım 12:23 UTC'de yazılmış ve ikisi de `passed: true` kaydetmiştir. İki koşuda da:

- dimension 256;
- batch/single norm 1,0;
- max batch/single delta `6.705522537231445e-08`;
- gerçek model kullanımı;
- fake adapter kullanılmaması

doğrulanmıştır.

Recovery ortamının freeze çıktısı ile mevcut `.venv` freeze çıktısı `Compare-Object` ile karşılaştırıldı. Fark yoktu; her ikisi de 33 kayıt içerir.

## 3. Smart App Control olay zaman çizelgesi

### Kanıtlanan olaylar

| Zaman | Olay |
|---|---|
| 2026-10-31 | Mevcut `.venv` ve PyTorch kuruldu |
| 2026-11-01 14:38 yerel civarı | Experiment 03 gerçek CodeT5+ smoke ve pipeline başarılı |
| 2026-11-01 15:23 yerel civarı | Experiment 04 gerçek smoke ve pipeline başarılı |
| 2026-11-01 14:32 yerel | Windows Update log'u bir update indirildiğini kaydetti; install/policy ilişkisi kanıtlanamadı |
| 2026-11-02 16:58 yerel | Sistem yeniden başlatıldı |
| 2026-11-02 16:58:42 | Event 3099: `VerifiedAndReputableDesktop` policy refreshed/activated, status 0x0 |
| 2026-11-02 17:50–18:22 | Eski `.venv` `shm.dll` için beş 3077 block olayı |
| 2026-11-02 18:30 civarı | `.venv-recovery` oluşturuldu ve resmi wheel yeniden kuruldu |
| Kurulum sonrası | Yeni ve eski venv import/tensor/smoke başarılı; yeni 3077 block yok |

### Önemli sınırlama

CodeIntegrity Operational log circular modda ve yaklaşık 1 MiB kapasitededir. İnceleme anında eldeki en eski kayıt 31 Ekim 16:32 idi. 31 Ekim 16:24 boot anındaki olası 3099 kayıtları retention nedeniyle silinmiş olabilir. Bu yüzden:

- `VerifiedAndReputableDesktop` policy'sinin ilk kez 2 Kasım'da etkinleştirildiği **iddia edilemez**;
- yalnız 2 Kasım boot'unda etkinleştirme/refresh kaydının mevcut olduğu kanıtlanmıştır;
- başarılı 1 Kasım koşuları, DLL'nin o anda yüklenebildiğini kanıtlar;
- update download event'i ile policy kararı arasında nedensellik kanıtlanmamıştır.

## 4. Temiz kurulum adımları

### 4.1 Ortam oluşturma

```powershell
& 'C:\Users\lenovo\AppData\Local\Programs\Python\Python311\python.exe' `
  -m venv .venv-recovery
```

Doğrulanan recovery Python:

```text
Python 3.11.9
64 bit
Base: C:\Users\lenovo\AppData\Local\Programs\Python\Python311\python.exe
pip 24.0
```

### 4.2 Paket kurulumu

```powershell
.\.venv-recovery\Scripts\python.exe -m pip install `
  --extra-index-url https://download.pytorch.org/whl/cpu `
  --report .runtime_cache\windows_pytorch_recovery\pip_install_report.json `
  -r docs\WINDOWS_PYTORCH_REINSTALL_BASELINE_FREEZE.txt
```

Kurulum 32 package artifact'i indirdi/kurdu; pip zaten recovery venv içinde 24.0 olduğu için yeniden indirilmedi. `pip check` sonucu:

```text
No broken requirements found.
```

### 4.3 Bütünlük

Recovery PyTorch RECORD doğrulaması:

```text
RECORD_ROWS=14921
HASHED_FILES_CHECKED=12357
UNHASHED_ROWS=2564
MISSING=0
SIZE_MISMATCH=0
HASH_MISMATCH=0
```

## 5. İndirilen paketler ve sürümleri

Exact recovery freeze:

```text
certifi==2026.10.23
charset-normalizer==3.5.2
colorama==0.4.6
filelock==4.2.5
fsspec==2026.9.0
huggingface_hub==0.36.2
idna==3.20
iniconfig==2.3.1
Jinja2==3.1.6
MarkupSafe==3.0.3
mpmath==1.3.0
networkx==3.6.1
numpy==2.4.6
packaging==26.3
pip==24.0
pluggy==1.7.0
psutil==7.2.2
Pygments==2.21.0
pytest==9.2.0
PyYAML==6.0.3
regex==2026.9.29
requests==2.34.2
safetensors==0.8.0
setuptools==78.1.0
sympy==1.14.0
tokenizers==0.22.2
torch==2.15.0+cpu
tqdm==4.70.1
transformers==4.57.6
tree-sitter==0.25.2
tree-sitter-python==0.25.0
typing_extensions==4.16.0
urllib3==2.8.0
```

Kaynak URL ve archive hash bilgileri pip'in makine tarafından üretilen install report'unda saklandı:

```text
.runtime_cache/windows_pytorch_recovery/pip_install_report.json
SHA-256: D62D3F6E0FA6BED055205B12365A996D4E27661AA9338B48B7D32CDBA4347850
```

Önemli artifact'ler:

| Paket | Kaynak | Archive SHA-256 |
|---|---|---|
| torch 2.15.0+cpu | `download-r2.pytorch.org/whl/cpu` | `773a685c0210c9c29e0ff4b6bc7f5ff98d3f7fa5853d62770c83babd75adf8c4` |
| numpy 2.4.6 | `files.pythonhosted.org` | `1e254a00cdf42b1e4d5b3d68d33af63268d41340d8885df2ab6470f2e1500147` |
| transformers 4.57.6 | `files.pythonhosted.org` | `4c9e9de11333ddfe5114bc872c9f370509198acf0b87a832a0ab9458e2bd0550` |
| tokenizers 0.22.2 | `files.pythonhosted.org` | `c9ea31edff2968b44a88f97d784c2f16dc0729b8b143ed004699ebca91f05c48` |
| huggingface_hub 0.36.2 | `files.pythonhosted.org` | `48f0c8eac16145dfce371e9d2d7772854a4f591bcb56c9cf548accf531d54270` |

PyTorch wheel resmî CPU indexinden geldi. Nightly veya üçüncü taraf wheel kullanılmadı.

## 6. Eski/yeni DLL hash karşılaştırması

| Ortam | Boyut | SHA-256 | Authenticode |
|---|---:|---|---|
| `.venv` | 15.360 | `55720A7D976733ADE40E9E4E8A7DD6F277072A13688F7549D53EBB1445A62E50` | NotSigned |
| `.venv-recovery` | 15.360 | `55720A7D976733ADE40E9E4E8A7DD6F277072A13688F7549D53EBB1445A62E50` | NotSigned |

Dosyaların ACL owner ve SDDL değerleri aynıydı. Her iki dosyada yalnız normal `:$DATA` stream'i vardı; Zone.Identifier stream'i yoktu. Eski DLL değiştirilmedi.

Bu sonuç, düzelmenin farklı DLL byte'larından kaynaklanmadığını kesin olarak gösterir.

## 7. PyTorch import sonucu

Komut:

```powershell
.\.venv-recovery\Scripts\python.exe -c "import torch; print(torch.__version__)"
```

Sonuç:

```text
2.15.0+cpu
exit code: 0
```

Test A geçti.

## 8. Tensor testi sonucu

Komut:

```powershell
.\.venv-recovery\Scripts\python.exe -c `
  "import torch; print(torch.tensor([1, 2, 3]).sum())"
```

Sonuç:

```text
tensor(6)
exit code: 0
```

Test B geçti.

## 9. Gerçek CodeT5+ smoke sonucu

Test mevcut CodeMatch adapter'ı ve mevcut yerel model snapshot'ıyla çalıştırıldı. Model indirilmedi.

| Alan | Sonuç |
|---|---|
| Model | `Salesforce/codet5p-110m-embedding` |
| Revision | `d9f3a534af4252f04b10cd9f78e05037542d10f6` |
| Real model | true |
| Fake adapter | false |
| Dimension | 256 |
| Batch shape | `[2, 256]` |
| Single shape | `[2, 256]` |
| Batch norm | `[1.0, 1.0]` |
| Single norm | `[1.0, 1.0]` |
| Finite | true |
| Max batch/single delta | `6.705522537231445e-08` |
| Tolerance | `1e-05` |
| Truncation | 0 |
| Passed | true |

Pytest sonucu:

```text
1 passed in 8.94s
```

Recovery smoke değerleri Experiment 03/04 frozen smoke değerleriyle aynı kabul sınırındadır. Model artifact'leri tam regresyondaki pinned artifact/hash testiyle de doğrulandı.

## 10. Behavioral Engine testi

Komut:

```powershell
$env:PYTHONPATH='src'
.\.venv-recovery\Scripts\python.exe -m pytest `
  tests\test_behavioral_engine.py -q --disable-warnings --tb=short
```

Sonuç:

```text
14 passed in 9.34s
```

Behavioral kaynak kodu veya metrikleri değiştirilmedi.

## 11. Tam pytest sonucu

Komut:

```powershell
$env:PYTHONPATH='src'
.\.venv-recovery\Scripts\python.exe -m pytest `
  -q --disable-warnings --tb=short
```

Sonuç:

```text
74 passed in 19.75s
```

Başarısız veya error durumunda test yoktur. Görevde belirtilen başarı koşulu sağlanmıştır.

Ek olarak temiz kurulumdan sonra eski `.venv` tekrar kontrol edildi:

```text
import torch → 2.15.0+cpu
tensor sum → tensor(6)
gerçek CodeT5+ smoke → 1 passed in 11.66s
```

## 12. Windows CodeIntegrity olayları

### Önceki block kanıtı

Eski `.venv` block kayıtları:

- event 3077;
- policy `VerifiedAndReputableDesktop`;
- policy GUID `{0283ac0f-fff1-49ae-ada1-8a933130cad6}`;
- requested signing level 2, validated level 1;
- status `0xc0e90002`;
- correlated 3089 `TotalSignatureCount=0`, publisher/issuer unknown.

### Recovery sonrası

Recovery oluşturulmasından sonraki CodeIntegrity log'unda `.venv-recovery` veya `shm.dll` ile ilişkili 3077 bulunmadı:

```text
POST_RECOVERY_3077_COUNT=0
```

3090/3091/3092 ISG/Managed Installer event'i de bulunmadı. Windows allowed binary'ler için zorunlu olarak event üretmediğinden, yalnız başarılı yükleme gözlemlenebildi.

Yeni ve eski dosyanın hash, ACL ve stream'leri aynı olduğu halde ikisinin de kurulum sonrası çalışması şu olasılıkları düşündürür:

- Smart App Control cloud reputation kararının güncellenmesi;
- Code Integrity/ISG cache kararının yenilenmesi;
- resmî kaynaktan temiz installation flow'un trust/reputation değerlendirmesini tetiklemesi.

Ancak bu olasılıklardan hangisinin gerçekleştiğini kanıtlayan allow event'i yoktur. Bu nedenle rapor bunlardan hiçbirini kesin kök neden olarak sunmaz.

## 13. Çözülüp çözülmediği

**Evet, çalışma zamanı problemi mevcut oturumda çözülmüştür.** Başarı yalnız import'a dayanmamaktadır:

1. PyTorch import geçti.
2. Gerçek tensor işlemi geçti.
3. Pinned gerçek CodeT5+ smoke geçti.
4. Experiment 05 behavioral testleri geçti.
5. Tam 74 test geçti.

Bu sonuç yeni `.venv-recovery` için doğrudan doğrulanmıştır. Eski `.venv` de kurulum sonrasında tekrar çalışır hale gelmiştir.

## 14. Kalan engeller ve belirsizlikler

- PyTorch DLL'leri halen unsigned'dır; binary signing sorunu ortadan kalkmamıştır.
- Windows'un allow kararını neden değiştirdiğine ilişkin kesin event yoktur.
- Yeni bir reboot, Smart App Control policy/reputation refresh veya wheel hash değişimi sonrasında karar tekrar değişebilir.
- CodeIntegrity log retention'ı geçmiş policy durumunu kesin olarak yeniden kurmaya yetmemektedir.
- Windows Update log'u bir download gösterir fakat update'in adı/kurulumu ve policy ile nedensel bağlantısı kanıtlanmamıştır.
- Bu recovery, farklı PyTorch sürümüne geçiş değildir; aynı wheel'in temiz ve resmî yeniden kurulumudur.

## 15. Sonraki önerilen adımlar

1. `.venv-recovery` geçici çalışan ortam olarak korunmalıdır.
2. CodeMatch komutları şimdilik şu interpreter ile çalıştırılmalıdır:

   ```powershell
   $env:PYTHONPATH='src'
   .\.venv-recovery\Scripts\python.exe -m pytest -q
   ```

3. Eski `.venv` silinmemelidir. Kullanıcı onayı olmadan kaldırılmayacaktır.
4. Bir sonraki normal Windows reboot'undan sonra şu üç kısa doğrulama yeniden yapılmalıdır:

   ```powershell
   .\.venv-recovery\Scripts\python.exe -c "import torch; print(torch.__version__)"
   .\.venv-recovery\Scripts\python.exe -c "import torch; print(torch.tensor([1,2,3]).sum())"
   .\.venv-recovery\Scripts\python.exe -m pytest `
     tests\test_codet5p_real.py::test_real_codet5p_smoke_dimension_norm_finite_and_batch_single -q
   ```

5. Reboot sonrası da recovery stabil kalırsa, eski `.venv` için kaldırma kararı ayrı kullanıcı onayıyla verilebilir. Şimdilik iki ortamın tutulması önerilir.
6. PyTorch resmi Windows x64 wheel'lerinde Authenticode signing durumu takip edilmelidir.

## Koruma doğrulaması

Kurulum ve bütün testlerden sonra başlangıçtaki 207 korumalı dosyanın aggregate hash'i tekrar hesaplandı:

```text
70C4C016A2C7C20201A903E0F4D9A3106269C6E13FC8B5D09F312A88980731A7
CORE_MATCH=True
```

Yeni oluşturulan baseline freeze ve bu rapor hariç, önceki 15 dokümanın hash özeti de değişmedi:

```text
10EE0B039AA59E7A242618592EFB429899E6AA8A672D402A15EF711EF8802261
DOCS_MATCH=True
```

Sonuç olarak `src/`, `tests/`, `datasets/`, `results/`, `models/`, model ağırlıkları, tokenizer, embedding cache'leri ve Experiment 01–05 artifact'leri korunmuştur.
