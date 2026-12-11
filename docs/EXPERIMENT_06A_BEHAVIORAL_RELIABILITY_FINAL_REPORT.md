# Experiment 06A — Behavioral Training Data Reliability

**Tarih:** 2026-11-24  
**Deney:** `experiment_06a_behavioral_reliability_v1`  
**Durum:** Pilot çalıştı; fine-tuning veri kabul kapısı geçilmedi.

## 1. Executive Summary

CodeMatch'in SHA ile sabitlenmiş yerel fonksiyonları üzerinde 8 çift ve 91 vaka incelendi. 86 ortak-domain vakası gerçek worker sürecinde yürütüldü. 6 çiftte 50 karşı örnek gözlendi. İki çift test edilen girdilerde uyumluydu; bağımsız sözleşme incelemesi bulunmadığından pozitif eğitim etiketi verilmedi. Ayrıca mevcut split manifestinde normalize kaynak bakımından 4 train/dev/test çakışması bulundu. Bu nedenle train ve dev contrastive export dosyaları bilinçli olarak boştur. Model fine-tuning yapılmadı.

## 2. Başlangıçtaki CodeMatch durumu

Experiment 01–05 kaynak ve artifact'leri mevcuttu. Expanded-v1: 120 fonksiyon, 24 query, 2.856 qrel, 24 aile. Başlangıç regresyonu `.venv-recovery` ile **86 passed** idi. Eski artifact'lerin başlangıç SHA-256 listesi `results/experiment_06a_prechange_hashes.txt` dosyasına kaydedildi. Repo kökündeki `.git` ayrı üst dizindedir; bu çalışma `codematch-lab` içinde yürütüldü.

## 3. Behavioral Engine v1 sınırlamaları

V1 `BehavioralCaseFactory` yalnız frozen `contract_cases.jsonl` kayıtlarını aileye göre topluyordu. Domain uygunluğu aile haritası ve arity düzeyindeydi; her vakanın query/candidate domain durumu ayrı tutulmuyordu. `compatible_on_tested_inputs` eğitim pozitifliği anlamına gelmiyordu; qrel ve gözlem için bağımsız denetim/export katmanı yoktu. Curated vakalar benchmark ailesi bilgisiyle hazırlandığından kör, bağımsız değerlendirme sayılamaz.

## 4. Geliştirilen modüller

- `behavioral_test_generator.py`: mevcut factory üzerinde deterministik sözleşme probları ve vaka bazlı domain etiketi.
- `behavioral_label_validator.py`: worker gözlemi, qrel, karşı örnek ve eğitim uygunluğu ayrımı.
- `contrastive_dataset_exporter.py`: kanıt kapılı triplet export ve split sızıntısı denetimi.
- `experiment06a_reliability_pipeline.py`: terminalden tekrar çalıştırılan gerçek deney.

V1 motorunun worker, registry, karşılaştırma ve eski pipeline kodu değiştirilmedi.

## 5. Contract-Aware Test Generator mimarisi

Generator, frozen fixture hash kontrolünden geçen `BehavioralCaseFactory` vakalarını alır; desteklenen tek parametreli tamsayı listesi sözleşmelerine ek problar ekler. `input_contract` içindeki tamsayı listesi ve `non-empty` beyanları okunur. Desteklenmeyen sözleşmelerde iki kayıt metni aynıysa frozen incelenmiş vakalar ortak domain kabul edilir; aksi durumda `domain_unknown` olarak yürütülmez. Bu metin eşitliği semantik ispat değildir.

## 6. Test case generation stratejisi

Sabit liste probları `[2,9,4]`, `[-5,-1,-9]`, `[7]`, `[3,3,8,3]`, `[0,1,-1]`, `[9,4,1]`, `[5,5,5]`, `[]`; ek dört elemanlı liste `random.Random(1506)` ile oluşturulur. Frozen contract vakaları da korunur. Girdiler güvenli JSON tipleriyle serialize edilir. Aynı args/kwargs tekrarı tek vakadır; ID, normalize JSON SHA-256 özetinden türetilir. Kayıtta strateji, seed, contract revision, kategori, provenance ve gözlem kapsamı vardır. Tüm 91 girdi ve kategori `generated_test_cases.jsonl` içindedir.

## 7. Domain kontrolü

Durumlar: `valid_shared_domain`, `query_only_valid`, `candidate_only_valid`, `out_of_domain`, `domain_unknown`. Yalnız shared vakalar worker'a gönderilir. Sum/average için `[]`, sum sözleşmesinde geçerli, average sözleşmesinde geçersizdir; dolayısıyla negatif karşı örnek sayılmaz. Max/min boş listesi iki sözleşmede de domain dışıdır. İlan edilen domain farkı ayrıca kaydedilir: sum/average çifti `different_declared_domains`.

## 8. Discriminating test generation

Eşit değerler tek başına güven vermesin diye çok değerli, negatif, tekrarlı, sıralı ve ters sıralı girdiler eklendi. Vaka seçimi qrel etiketinden türetilmez. `[2,9,4]` max/min, sum/average ve sıra koruma ayrımını worker çıktısıyla gösterdi. İlk/son indeks, case-sensitivity, exception türü ve mutation için genel amaçlı yeni jeneratör bu pilotta tamamlanmadı; mevcut frozen vakalar/karşılaştırma altyapısı bazılarını kapsar.

## 9. Evidence-Based Label Validator

`observed_behavior` mevcut beş behavioral statüsünden biridir. Ayrı `training_eligibility` pozitif, negatif, manuel inceleme, yetersiz kanıt veya hariç durumunu taşır. Negatif kabul, yalnız `valid_shared_domain` ve gerçek return/status/type/exception/mutation/input-state farkı olan worker gözleminden gelir; yalnız sözleşme ihlali bayrağı yeterli değildir. Qrel sadece karşılaştırma kaydıdır.

## 10. Pozitif eğitim etiketi kabul şartları

Tamamlayıcı koşullar: aynı ilan edilmiş domain, normal ve boundary kapsaması, açık ve aynı output contract, başarılı worker vakaları ve bağımsız incelenmiş sözleşme. Bu pilotta `independently_reviewed_contract=False`; frozen qrel ile curated case aynı benchmark üretiminden geldiği için bağımsız onay sayılmadı. `max_values_for/max_values_sorted` ve `sum_values_builtin/sum_values_for` bu nedenle `needs_manual_review` durumundadır. Geçen testler matematiksel eşdeğerlik ispatı değildir.

## 11. Negatif karşı örnek doğrulaması

Her karşı örnekte args/kwargs, query/candidate gözlemi, fark türü, domain durumu, worker ortamı ve evidence ID saklanır. 50 karşı örnek 6 çiftte bulundu. Cross-split çiftler de araştırma gözlemi olarak tutuldu, eğitim export'una alınmadı.

## 12. Qrel/family etiketi uyuşmazlıkları

İncelenen `min_instead_of_max`, `max_instead_of_min`, `first_occurrence_index` için ilgili qrel `functionally_related` idi ve worker farkı bu etiketle doğrudan çelişmedi: bu pilotta **0 doğrulanmış qrel uyuşmazlığı**. Ancak aynı aile adı, bu adayların eşdeğer olduğu anlamına gelmez. İlk iki kayıtta `[2,9,4]` için ters uç değer, üçüncüde `([1,1],1)` için indeks 0 / adet 2 görüldü. Öneri: qrel düzeltmesi otomatik yapılmadan family/role açıklaması insan incelemesinde doğrulansın. Önceki etiketler değiştirilmedi.

## 13. Contrastive Dataset Exporter

Triplet yalnız bağımsız incelenmiş pozitif evidence ID ve shared-domain worker negatif evidence ID varsa kurulur. Fonksiyon kimliği, aile, kaynak hash'i, lisans, split ve tekrar kontrolü uygulanır. Ters yönler bağımsız örnek sayılmaz. Test split'i export edilmez. Bu pilotta pozitif kapısı ve global normalize-kaynak sızıntısı nedeniyle `contrastive_train.jsonl` ile `contrastive_dev.jsonl` boştur.

## 14. Gerçek anchor-positive-hard-negative örnekleri

**Export edilmiş triplet yoktur.** `sum_values_builtin` / `sum_values_for` gözlenen pozitif aday, `sum_absolute_values` potansiyel negatif olabilir; bu deney yalnız ilk pozitif çifti çalıştırdı ve bağımsız inceleme yoktur. Dolayısıyla örnek triplet olarak kaydedilmedi. 2.856 qrel, 2.856 bağımsız eğitim örneği sayılmadı.

## 15. Train/dev/test sızıntısı denetimi

Split manifesti aile bazında ayrık olsa da normalize AST kaynak hash'i dört çakışma gösterdi:

| Splitler | Fonksiyonlar |
|---|---|
| dev/train | `any_occurrence` / `contains_target` |
| test/train | `reverse_text` / `reversed_text_value` |
| test/train | `min_instead_of_max` / `min_values_builtin` |
| test/train | `max_instead_of_min` / `max_values_builtin` |

Bu kayıtlar yeni bir dataset revision'ında gruplanmadan contrastive export fail-closed kalır. Son iki çakışma aynı algoritmanın farklı aile/split altında bulunduğunu gösterir.

## 16. Dataset ve evidence manifest

`experiment_manifest.json` seed 1506, Python/pytest sürümleri, worker timeout, frozen corpus/query/qrel/contract/split/functions SHA-256, kullanılan CodeMatch modüllerinin kaynak hash'leri ve üretilen artifact hash'lerini içerir. `pipeline_run.json` komut sonucu ve metrikleri taşır. Süre alanı makine yüküne bağlıdır; vaka listesi ve gözlem/etiket kayıtları deterministik hedeflenmiştir.

## 17. Gerçek deney metrikleri

| Ölçüm | Değer | Payda/tanım |
|---|---:|---|
| İncelenen/registry-eligible çift | 8 / 8 | Seçilmiş pilot çiftler |
| Üretilen/worker'da yürütülen vaka | 91 / 86 | Çift bazında vaka |
| Ortak domain / dışarıda | 86 / 5 | Üretilen 91 vaka |
| Gerçek karşı örnek / negatif çift | 50 / 6 | Shared-domain worker farkları |
| Pozitif onay / manuel inceleme | 0 / 2 | İncelenen 8 çift |
| Domain farkı / şüpheli qrel | 1 / 0 | İncelenen 8 çift |
| Split sızıntısı | 4 | Normalize kaynak çakışması |
| Train/dev triplet | 0 / 0 | Kanıt kapısından geçen kayıt |
| Benzersiz train anchor/positive/negative/aile | 0 / 0 / 0 / 0 | Export edilmiş train kayıtları |
| Export oranı | 0/8 = %0 | İncelenen çift başına train triplet |

İlk çalışmada üretim ve yürütme 36,866 saniye, son yeniden çalıştırmada 40,324 saniye sürdü. Bu değer performans benchmark'ı değildir; kontrollü fixture sonuçları gerçek dünya doğruluğu olarak yorumlanamaz.

## 18. Fonksiyon bazında gerçek örnekler

| Query / candidate | Gerçek girdi | Query / candidate dönüşü | Sonuç ve eğitim kararı |
|---|---|---|---|
| `max_values_for` / `min_values_for` | `[2,9,4]` | `9` / `2` | Fark; negatif kanıt, split farklı |
| `max_values_for` / `max_values_sorted` | `[2,9,4]` | `9` / `9` | Uyumlu; manuel inceleme |
| `sum_values_builtin` / `average_values_builtin` | `[2,9,4]` | `15` / `5.0` | Tür/değer farkı; split ve domain farkı |
| `sum_values_builtin` / `sum_values_for` | `[2,9,4]` | `15` / `15` | Uyumlu; manuel inceleme |
| `unique_order_membership` / `unique_sorted` | `[2,9,4]` | `[2,9,4]` / `[2,4,9]` | Sıra farkı; negatif kanıt |
| `max_values_builtin` / `min_instead_of_max` | `[2,9,4]` | `9` / `2` | Negatif kanıt; qrel related |
| `min_values_builtin` / `max_instead_of_min` | `[2,9,4]` | `2` / `9` | Negatif kanıt; qrel related |
| `count_occurrences_builtin` / `first_occurrence_index` | `([1,1],1)` | `2` / `0` | Adet/konum farkı; qrel related |

Diğer tüm gerçek girdiler, statüler, worker dönüşleri ve exception/mutation metadata'sı vaka/evidence JSONL dosyalarındadır. Son üç örnekte yalnız fonksiyon adına bakılarak karar verilmedi.

## 19. Artifact tam yolları

Kök: `C:\Users\lenovo\OneDrive\Desktop\CodeMatch\codematch-lab\results\experiment_06a_behavioral_reliability_v1\`.

Bu kökte `experiment_manifest.json`, `generated_test_cases.jsonl`, `behavioral_evidence.jsonl`, `label_audit.jsonl`, `contrastive_train.jsonl`, `contrastive_dev.jsonl`, `excluded_pairs.jsonl`, `leakage_report.json`, `metrics.json`, `pipeline_run.json` bulunur. Ön değişiklik hash listesi: `C:\Users\lenovo\OneDrive\Desktop\CodeMatch\codematch-lab\results\experiment_06a_prechange_hashes.txt`.

## 20. Kaynak kod değişiklikleri

Yalnız dört yeni CodeMatch modülü ve `tests/test_experiment06a.py` eklendi. Experiment 01–05 kaynak artifact'leri değiştirilmedi. V1 web UI entegrasyonu yerinde bırakıldı; v1.5 eğitim uygunluğu UI'da henüz gösterilmiyor.

## 21. Çalıştırılan komutlar

```powershell
$env:PYTHONPATH='src'
.\.venv-recovery\Scripts\python.exe -m pytest -q
.\.venv-recovery\Scripts\python.exe -m pytest tests/test_experiment06a.py -q
.\.venv-recovery\Scripts\python.exe -m codematch.experiment06a_reliability_pipeline
```

## 22. Otomatik test sonuçları

Yeni odak testleri **4 passed**: seed/tekrarlanabilirlik, domain daralması, gerçek worker karşı örneği, pozitif kapısı, evidence eksikliği, split/aile sızıntısı, normalize kaynak hash'i. Tam suite son sonucu aşağıdaki regresyon bölümünde belirtilir.

## 23. Önceki deney regresyonu

Başlangıçta 86 test geçti. Yeni modüller eklendikten sonra tam suite **90 passed** oldu. Başlangıç listesinde kayıtlı **91 dataset/results/models artifact** dosyasının SHA-256 değeri yeniden hesaplandı; **91/91 aynı, değişen 0**. Frozen dataset/embedding/model artifact dosyalarına yazılmadı.

## 24. Güvenlik sınırları

Registry varsayılan reddeder; yalnız fixed-path, SHA-pinned ve yerel araştırma lisanslı fixture'ları çalıştırır. Worker kısa ömürlü subprocess ve timeout kullanır. Kaynak metni kullanıcıdan alıp `exec`/`eval` ile çalıştırılmaz; pickle kullanılmaz. Worker OS sandbox değildir; dış repository kodu bu deney kapsamı dışındadır.

## 25. Metodolojik sınırlamalar

Pilot 8 seçilmiş çiftle sınırlıdır. Sözleşme parser'ı tüm Python domainlerini anlamaz; bazı eşit sözleşme metinleri frozen vaka güvenine dayanır. Pozitif bağımsız review yoktur. Curated testler kör benchmark değildir. Süre ölçümü benchmark motoru değildir. Model seçimi için test split'i kullanılmadı. Domain dışı vakadan negatif etiket çıkarılmadı.

## 26. Fine-tuning hazırlık değerlendirmesi

**Hazır değil.** Train triplet 0; bağımsız pozitif onay ve sızıntısız yeni split revision gerekiyor. Model ağırlıkları değiştirilmedi.

## 27. Eksik kalan işler

Geniş sözleşme dili; genel AST tabanlı ayırt edici vaka üretimi; case-sensitive/exception/mutation odaklı ek karşılaştırmalar; insan review kayıt formatı; normalized-source collision çözümü; gerçek dış repository kaynak/lisans denetimi; bağımsız holdout; v1.5 UI sunumu. Bu işler tamamlanmış sayılmadı.

## 28. Sonraki geliştirme önerileri

Yeni dataset revision'ında dört collision'ı tek split'e grupla; bağımsız uzmanların pozitif sözleşmeleri imzaladığı kayıtları ekle; ardından train/dev tripletleri tekrar üret. Test split'ini kapalı tut. Gerekli güvenlik izolasyonu olmadan harici kod yürütme.

## 29. Genel sonuç

V1.5, worker gözlemi ile eğitim etiketini ayrı tutan, kanıt ve leakage kapıları olan tekrar çalıştırılabilir bir pilot sağladı. Gerçek negatif davranış farkları kaydedildi; güvenilir pozitif eğitim seti henüz oluşmadı. Bu boş export, hatalı pozitif üretmekten kaçınan beklenen bilimsel sonuçtur.
