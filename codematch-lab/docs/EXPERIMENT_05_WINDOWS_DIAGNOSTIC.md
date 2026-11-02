# CodeMatch Experiment 05 — Windows / PyTorch Tanı Raporu

**Tarih:** 2026-11-02  
**Kapsam:** `WinError 4551`, PyTorch `torch/lib/shm.dll`, CodeT5+ canlı smoke testi  
**Son durum:** Kök neden doğrulandı; güvenlik politikası değiştirilmedi; mevcut yetkilerle güvenli Windows-native düzeltme bulunmadı; smoke ve tam pytest paketi tamamen geçmedi.

## 1. Yönetici özeti

CodeT5+ canlı testinin başarısız olmasının nedeni bozuk veya eksik bir DLL değildir. Kurulu resmi PyTorch `2.15.0+cpu` paketindeki `torch/lib/shm.dll` dosyası wheel `RECORD` kaydıyla byte düzeyinde uyuşmaktadır; bütün hash'li paket dosyaları doğrulanmıştır. Sorun, DLL'nin Authenticode imzasının olmaması ve Windows Smart App Control'ün enforcement policy'si olan `VerifiedAndReputableDesktop` tarafından engellenmesidir.

Windows Code Integrity Operational log bunu doğrudan doğruladı:

- Event ID: `3077` — enforced App Control block;
- policy: `VerifiedAndReputableDesktop`;
- policy GUID: `{0283ac0f-fff1-49ae-ada1-8a933130cad6}`;
- requested signing level: `2`;
- validated signing level: `1`;
- status: `0xc0e90002`, yani `STATUS_SYSTEM_INTEGRITY_POLICY_VIOLATION`;
- correlated `3089`: `TotalSignatureCount=0`, publisher/issuer `Unknown`, `KnownRoot=0`.

Smart App Control veya başka bir güvenlik politikası kapatılmadı. DLL silinmedi, değiştirilmedi, yeniden imzalanmadı ve güvenilmeyen paket kurulmadı. Experiment 01–05 dataset ve result artifact'leri değişmedi.

## 2. İncelenen ortam

| Alan | Gerçek değer |
|---|---|
| Python | CPython 3.11, proje `.venv` |
| PyTorch | `2.15.0+cpu` |
| PyTorch kaynak tanımı | `requirements-embedding.txt`; resmi PyTorch CPU extra index |
| DLL | `.venv/Lib/site-packages/torch/lib/shm.dll` |
| DLL boyutu | 15.360 byte |
| DLL SHA-256 flat hash | `55720A7D976733ADE40E9E4E8A7DD6F277072A13688F7549D53EBB1445A62E50` |
| Authenticode | `NotSigned` |
| OS build | `10.0.26300.0` |
| Smart App Control state kanıtı | enforced 3077 block + 3099 policy activation + registry state `1` |
| WSL | Kurulu değil |
| Docker | Bulunamadı |

DLL'nin PE version resource alanları boştu; bu nedenle sürüm DLL resource'undan değil Python distribution metadata'sı ve wheel dist-info dizininden doğrulandı:

```text
TORCH_METADATA_VERSION=2.15.0+cpu
torch-2.15.0+cpu.dist-info
```

## 3. DLL ve paket bütünlüğü

### 3.1 Dosya varlığı ve doğrudan hash

`shm.dll` mevcut ve okunabilir durumdadır. PowerShell `Get-FileHash -Algorithm SHA256` sonucu:

```text
55720A7D976733ADE40E9E4E8A7DD6F277072A13688F7549D53EBB1445A62E50
```

### 3.2 Wheel RECORD doğrulaması

PyTorch wheel kaydı:

```text
torch/lib/shm.dll,
sha256=VXIKfZdnM63kDp5Oin3W8ncHKhNoj3VJ1T67FEWmLlA,
15360
```

Yerel dosyadan hesaplanan URL-safe base64 hash aynı çıktı:

```text
RECORD_HASH_MATCH=True
RECORD_SIZE_MATCH=True
```

Yalnız DLL değil, PyTorch distribution `RECORD` dosyasındaki bütün hash'li girdiler doğrulandı:

| Kontrol | Sonuç |
|---|---:|
| RECORD satırı | 14.921 |
| Hash'li dosya kontrolü | 12.357 |
| Wheel tarafından hash verilmemiş satır | 2.564 |
| Eksik dosya | 0 |
| Boyut uyuşmazlığı | 0 |
| Hash uyuşmazlığı | 0 |

`pip check` sonucu `No broken requirements found` oldu. Bu kontroller paketin wheel manifestine göre tutarlı olduğunu gösterir; tek başına yazılımın güvenli olduğuna dair genel malware analizi değildir.

### 3.3 İmza kapsamı

`torch/lib` içindeki dokuz DLL'nin Authenticode özeti:

- 2 DLL `Valid`: Intel imzalı `libiomp5md.dll`, `libiompstubs5md.dll`;
- 7 DLL `NotSigned`: `c10.dll`, `shm.dll`, `torch.dll`, `torch_cpu.dll`, `torch_global_deps.dll`, `torch_python.dll`, `uv.dll`.

Dolayısıyla sorun yalnız tesadüfi tek bir bozuk `shm.dll` kopyası değildir; PyTorch Windows wheel paketleme/imzalama durumuyla uyumludur. PyTorch'un resmi issue tracker'ında Windows wheel içindeki native DLL'lerin halen Authenticode-signed olmadığı ve uzun vadeli doğru çözümün release pipeline'ında imzalama olduğu belirtilmektedir: [pytorch/pytorch#199711](https://github.com/pytorch/pytorch/issues/199711), [pytorch/pytorch#182008](https://github.com/pytorch/pytorch/issues/182008).

## 4. Code Integrity 3077 analizi

`Microsoft-Windows-CodeIntegrity/Operational` log'u etkin ve okunabilirdi. İlk tanı sırasında aynı DLL için üç 3077 block kaydı bulundu. Testler yeniden çalıştırıldığında iki yeni block kaydı daha üretildi.

Örnek 3077 alanları:

| Alan | Değer |
|---|---|
| File Name | `.../.venv/Lib/site-packages/torch/lib/shm.dll` |
| Process Name | Python 3.11 `python.exe` |
| Requested Signing Level | 2 |
| Validated Signing Level | 1 |
| Status | `0xc0e90002` |
| SHA256 Flat Hash | `55720A...A62E50` |
| PolicyName | `VerifiedAndReputableDesktop` |
| Policy ID | `27555.1000.240208` |
| Policy GUID | `{0283ac0f-fff1-49ae-ada1-8a933130cad6}` |
| Policy hash | `2668895A...937A01` |
| UserWriteable | `false` |

Windows `certutil -error 0xc0e90002` çıktısı status değerini `STATUS_SYSTEM_INTEGRITY_POLICY_VIOLATION` olarak çözdü.

Windows'taki aktif policy dosyası da bulundu:

```text
C:\Windows\System32\CodeIntegrity\CiPolicies\Active\
{0283ac0f-fff1-49ae-ada1-8a933130cad6}.cip
```

Bu dosyanın SHA-256 değeri `2668895A5B233A80432D00D67251D7B7F52686A3FB13780F4B242C5A1F937A01` olup 3077 event'indeki `PolicyHash` ile aynıdır.

Event ID 3099, policy'nin başarıyla etkinleştirildiğini ayrıca gösterdi:

```text
Refreshed and activated Code Integrity policy
{0283ac0f-fff1-49ae-ada1-8a933130cad6}
VerifiedAndReputableDesktop
Status 0x0
```

Microsoft'a göre 3077 enforced block olayıdır ve policy/file/parent process bilgilerini taşır. Alanların yorumlanması için: [App Control debugging and troubleshooting](https://learn.microsoft.com/windows/security/application-security/application-control/app-control-for-business/operations/appcontrol-debugging-and-troubleshooting).

## 5. Correlated 3089 imza analizi

3077 kayıtlarının `Correlation ActivityID` alanı kullanılarak 3089 olayları eşleştirildi. Bu sistemde her incelenen block için aynı Activity ID'ye sahip iki, içerik olarak eşdeğer 3089 kaydı görüldü. İmza sonucu değişmedi:

| Alan | Değer |
|---|---|
| TotalSignatureCount | 0 |
| SignatureType | 0 |
| ValidatedSigningLevel | 0 |
| PublisherName | `Unknown` |
| IssuerName | `Unknown` |
| KnownRoot | 0 |
| OPUSInfo | `None` |

Bu, Authenticode `NotSigned` sonucuyla tutarlıdır. Microsoft dokümantasyonu, 3089'un block/audit block için signature bilgisini taşıdığını ve unsigned dosyalarda `TotalSignatureCount=0` olduğunu açıklar: [Understanding App Control events](https://learn.microsoft.com/en-us/windows/security/application-security/application-control/app-control-for-business/operations/event-id-explanations).

## 6. Kök neden

Kök neden zinciri şöyledir:

1. `CodeT5P110MEmbeddingAdapter` kurulurken `import torch` çalışır.
2. PyTorch `torch/__init__.py`, Windows'ta `torch/lib/*.dll` dosyalarını glob ile yüklemeye çalışır.
3. Bu sürümde `shm.dll` Authenticode-signed değildir ve loader'da bu DLL'yi atlamak için desteklenen bir environment seçeneği bulunmamaktadır.
4. Aktif `VerifiedAndReputableDesktop` policy'si DLL'yi enforcement modunda reddeder.
5. Python `LoadLibraryExW` çağrısı WinError 4551 / status `0xc0e90002` alır.
6. Hata model/tokenizer yüklenmeden önce oluşur; CodeT5+ smoke test fixture'ı kurulamaz.

Bu nedenle sorun CodeMatch behavioral pipeline'ından, model artifact hash'inden veya test assertion'ından kaynaklanmamaktadır.

## 7. Denenen güvenli işlemler

| İşlem | Sonuç |
|---|---|
| DLL varlığı/boyut/hash | Başarılı; dosya mevcut |
| DLL ↔ wheel RECORD karşılaştırması | Başarılı; hash ve boyut aynı |
| Bütün hash'li PyTorch package dosyaları | Başarılı; 0 mismatch |
| `pip check` | Başarılı |
| Authenticode kontrolü | `shm.dll` unsigned |
| 3077 policy analizi | `VerifiedAndReputableDesktop` kesin olarak bulundu |
| 3089 korelasyonu | 0 signature, unknown publisher/issuer |
| Active policy file/hash | Bulundu; event policy hash'iyle aynı |
| WSL alternatifi | Kurulu değil |
| Docker alternatifi | Bulunamadı |
| Canlı CodeT5+ smoke tekrar | Aynı 4551 ile setup error |
| Tam pytest tekrar | 73 passed, 1 setup error |

## 8. Uygulanmayan riskli işlemler

Aşağıdaki işlemler bilinçli olarak yapılmadı:

- Smart App Control veya başka bir Code Integrity policy'sini kapatma;
- registry/policy dosyasını değiştirme veya silme;
- DLL'yi silme, rename etme, patch etme ya da loader'dan gizleme;
- third-party/self-signed imza ekleme;
- wheel `RECORD` bütünlüğünü bozma;
- güvenilmeyen veya resmî olmayan PyTorch paketi kurma;
- model pipeline'ını farklı bir runtime ile sessizce değiştirme.

Bu seçeneklerin bazıları import'u geçirebilse bile güvenlik özelliğini zayıflatır, binary provenance'ı değiştirir veya deney tekrarlanabilirliğini bozar.

## 9. Yönetici yetkisi gerektiren kontroller

Şu salt-okunur envanter komutları mevcut kullanıcıyla erişim reddi verdi:

- `CiTool.exe -lp -json` → operation result `-2147024891` (`Access denied`);
- `Get-CimInstance Win32_DeviceGuard -Namespace root/Microsoft/Windows/DeviceGuard` → access denied.

Tam sistem policy envanterini almak için bunların **elevated PowerShell** içinde bir yönetici tarafından çalıştırılması gerekir. Bu görevde privilege escalation yapılmadı. Policy'nin bu dosyayı engelleyen kimliği için bu envanter zorunlu değildi; 3077, 3099 ve aktif `.cip` hash'i aynı policy'yi doğruladı.

## 10. Güvenli çözüm seçenekleri

### 10.1 Tercih edilen çözüm: resmi imzalı PyTorch wheel

En doğru Windows-native çözüm, PyTorch release pipeline'ından Authenticode-signed x64 DLL'ler içeren resmi bir wheel kullanmaktır. Mevcut tarihte incelenen PyTorch issue'ları bunun henüz genel Windows x64 wheel'lerde çözülmediğini gösteriyor. Böyle bir sürüm yayımlandığında:

1. mevcut `.venv` yerinde değiştirilmemeli;
2. ayrı bir test virtualenv oluşturulmalı;
3. wheel hash/provenance ve bütün native DLL imzaları doğrulanmalı;
4. pinned CodeT5+ smoke ve tam pytest çalıştırılmalı;
5. ancak başarıdan sonra dependency pin'i kontrollü bir değişiklik olarak ele alınmalıdır.

Bu tanı görevinde paket yükseltilmedi.

### 10.2 Smart App Control açık kalacaksa Linux/WSL veya ayrı Linux ortamı

Linux wheel'leri Windows Authenticode policy'sinin native DLL yükleme yoluna girmez. WSL bu bilgisayarda kurulu değildir. Microsoft'un WSL kurulum belgesi yönetici PowerShell ve restart gerektiğini belirtir: [Install WSL](https://learn.microsoft.com/en-us/windows/wsl/install).

Bu nedenle WSL'yi kendiliğimden kurmadım. Kullanıcı/yönetici onayıyla ayrı bir görevde WSL2 kurulup yeni, pinned Linux environment kurulabilir. Alternatif olarak mevcut bir Linux makine/VM/CI runner kullanılabilir. Bu seçenek Windows host'ta Smart App Control'ü kapatmadan güvenlik sınırını korur.

### 10.3 Microsoft/PyTorch upstream çözümü

- PyTorch imzalama issue'ları takip edilebilir ve bu exact wheel sürümü/hash kanıtları upstream'e eklenebilir.
- Dosya Microsoft reputation/analysis sürecine kullanıcı tarafından gönderilebilir; ancak bu dış veri gönderimidir ve çalışacağı garanti değildir. Bu görevde upload yapılmadı.

### 10.4 Smart App Control ayarını değiştirmek

Microsoft, Smart App Control'de tek uygulama/dosya için allow-list olmadığını; seçeneklerin policy'yi kapatmak veya geliştiriciden geçerli imzalı binary istemek olduğunu belirtir: [Smart App Control FAQ](https://support.microsoft.com/en-us/windows/security/threat-malware-protection/smart-app-control-frequently-asked-questions).

Smart App Control'ü kapatmak sistem güvenliğini azaltan bir ayar değişikliğidir. Bu nedenle uygulanmadı ve otomatik çözüm olarak önerilmez. Böyle bir karar yalnız kullanıcı/yönetici tarafından, risk kabulüyle verilmelidir. Kendi sertifikamızla DLL imzalamak da uygun değildir: Smart App Control yalnız trusted provider sertifikalarını dikkate alır ve üçüncü taraf wheel byte'larını değiştirmek provenance/RECORD bütünlüğünü bozar. Ayrıntı: [Sign your app for Smart App Control compliance](https://learn.microsoft.com/en-us/windows/apps/develop/smart-app-control/code-signing-for-smart-app-control).

## 11. Yeniden çalıştırılan testler

### Canlı CodeT5+ smoke

```powershell
$env:PYTHONPATH='src'
.\.venv\Scripts\python.exe -m pytest `
  tests\test_codet5p_real.py::test_real_codet5p_smoke_dimension_norm_finite_and_batch_single `
  -q --disable-warnings --tb=short
```

Gerçek sonuç:

```text
1 error in 0.68s
OSError: [WinError 4551] An Application Control policy has blocked this file.
Error loading "...torch\lib\shm.dll" or one of its dependencies.
```

### Tam pytest

```powershell
.\.venv\Scripts\python.exe -m pytest -q --disable-warnings --tb=short
```

Gerçek sonuç:

```text
73 passed, 1 error in 11.81s
```

Tek hata aynı canlı CodeT5+ fixture setup hatasıdır. Dolayısıyla testlerin tamamı geçmemiştir. Başarılı 73 test, canlı model smoke testinin geçtiği anlamına gelmez.

## 12. Artifact koruma doğrulaması

`datasets/` ve `results/` altındaki Experiment 01–05 artifact'leri için test öncesi ve sonrası 68 dosyalık aggregate SHA-256 hesaplandı.

```text
Önce: 3029B564AE552F956D26CF1BE684E9BFC4FAB47434FEC3EEA671E3DE58261A87
Sonra: 3029B564AE552F956D26CF1BE684E9BFC4FAB47434FEC3EEA671E3DE58261A87
MATCHES_INITIAL=True
```

Behavioral pipeline yeniden çalıştırılmadı ve hiçbir deney metriği değiştirilmedi. Kaynak kodda yeni özellik eklenmedi.

## 13. Kullanıcıdan gereken karar/işlem

Mevcut yetkilerle güvenli Windows-native düzeltme kalmadı. İlerlemek için aşağıdakilerden biri kullanıcı kararı gerektirir:

1. **Önerilen:** PyTorch'un resmi imzalı Windows x64 wheel'ini beklemek ve geldiğinde ayrı virtualenv'de doğrulamak.
2. **En güvenli hemen uygulanabilir mimari alternatif:** Yönetici onayıyla WSL2 kurmak veya ayrı bir Linux VM/makine kullanmak; CodeT5+ smoke ve tüm pytest'i pinned Linux ortamında çalıştırmak.
3. **Ek envanter:** Yönetici PowerShell'de yalnız salt-okunur `CiTool.exe -lp -json` ve Device Guard CIM sorgusunu çalıştırıp çıktıyı paylaşmak. Kök neden zaten belirlenmiştir; bu yalnız tam policy envanteri sağlar.
4. **Güvenlik azaltan seçenek:** Smart App Control'ü kullanıcı olarak kapatma. Bu işlem yapılmadı; tek dosya istisnası bulunmadığından ancak açık risk kabulüyle düşünülebilir.

Bu tanı sonucuna göre en uygun sonraki adım, Smart App Control'ü koruyarak WSL/Linux ortamı için ayrı ve açıkça yetkilendirilmiş bir kurulum görevidir veya upstream imzalı wheel'i beklemektir.

## 14. Sonuç

`WinError 4551` kesin olarak Windows Smart App Control enforcement kaynaklıdır. `shm.dll` mevcut, PyTorch `2.15.0+cpu` wheel kaydıyla birebir uyumlu fakat Authenticode-signed değildir. 3077 event'i `VerifiedAndReputableDesktop` policy'sini, 3089 event'leri sıfır imzayı ve policy activation kaydı enforcement durumunu doğrulamaktadır.

Güvenliği devre dışı bırakmadan ve ortamı değiştirmeden Windows-native smoke testi geçirilememiştir. Canlı smoke `1 error`, tam paket `73 passed, 1 error` olarak kalmıştır. Experiment 01–05 artifact'leri korunmuştur.
