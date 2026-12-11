<p align="center">
  <img src="docs/assets/codematch_banner.jpg" alt="CodeMatch" width="100%" />
</p>

<p align="center">
  <strong>Yapay Zekâ Destekli İşlevsel Eşdeğerlik Analizi ve Performans Odaklı Fonksiyon Öneri Sistemi</strong>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.11%2B-3776AB?style=for-the-badge&logo=python&logoColor=white" alt="Python 3.11+" />
  <img src="https://img.shields.io/badge/Analysis-AST%20%2B%20Semantic%20%2B%20Behavioral-38BDF8?style=for-the-badge" alt="Hybrid Analysis" />
  <img src="https://img.shields.io/badge/Privacy-Local--First-818CF8?style=for-the-badge" alt="Local First" />
  <img src="https://img.shields.io/badge/Status-Active%20Development-10B981?style=for-the-badge" alt="Active Development" />
</p>

---

## CodeMatch Nedir?

**CodeMatch**, yazılım geliştiricilerin kendi geçmiş projelerindeki veya referans kütüphanelerindeki fonksiyonları **değişken ve fonksiyon isimlerine değil, gerçekte ne iş yaptıklarına göre** bulup öneren yerel bir kod analiz ve öneri sistemidir.

İki fonksiyon tamamen farklı isimlerle ve farklı algoritmalarla yazılmış olsa bile (örneğin biri `for` döngüsüyle, diğeri yerleşik bir fonksiyonla aynı hesabı yapıyorsa) **CodeMatch** bunların aynı amaca hizmet ettiğini yakalamayı hedefler. Aynı zamanda dışarıdan çok benzeyen fakat gerçekte farklı sonuç üreten veya yan etki oluşturan fonksiyonları da **çalışma zamanı test kanıtlarıyla** birbirinden ayırır; uzun vadede ise eşdeğer adaylar arasından **daha performanslı** olan alternatifleri öne çıkarmayı amaçlar.

> **Temel İlke:** Kod benzerliği bulmak, işlevsel eşdeğerliği kanıtlamaz. CodeMatch bu yüzden öneri üretme (*retrieval*) ile davranışsal doğrulama (*verification*) katmanlarını birbirinden ayrı ve şeffaf biçimde çalıştırır.

---

## Ne İçin Kullanılır?

* **Geçmiş Kodların Yeniden Kullanımı:** Yeni bir özellik geliştirirken daha önce farklı bir projede yazdığınız ve aynı işi yapan fonksiyonları saniyeler içinde bulmanızı sağlar.
* **Performans Odaklı Alternatif Keşfi:** Aynı işi yapan farklı implementasyonları karşılaştırarak daha hızlı, daha az bellek tüketen veya daha temiz alternatiflere yönlendirir.
* **IDE İçi Akıllı Öneri (Hedef Ürün):** Klasik metin tamamlama yerine, yazdığınız fonksiyonun amacını anlayarak işlevsel alternatifler sunan bir VS Code eklentisine temel oluşturur.
* **AI Ajanları İçin Yerel Kod Bilgi Tabanı:** Kod tabanını bir kez yerel olarak indeksleyerek yapay zekâ kodlama ajanlarının her seferinde tüm projeyi baştan taramasını önler; **zaman ve token maliyetini** azaltır.
* **Güvenilir Davranış Karşılaştırması:** Benzer görünen fonksiyonlar arasındaki uç durum (*edge case*), tip, hata (*exception*) veya yan etki (*side effect*) farklarını somut girdi örnekleriyle görünür kılar.

---

## Sistem Nasıl Çalışır?

```mermaid
flowchart LR
    A[Kod Tabanı &<br/>Fonksiyon Kütüphanesi] --> B[Yapısal & Semantik<br/>İndeksleme]
    B --> C[Hızlı Aday Getirme<br/>Retrieval]
    C --> D[Davranışsal Doğrulama &<br/>Performans Analizi]
    D --> E[Açıklanabilir Öneri<br/>IDE · API · AI Agent]
```

1. **Ayrıştırma ve İndeksleme:** Kaynak kodlar fonksiyon düzeyinde ayrıştırılır; yapısal özellikleri (AST), sözleşme bilgileri ve yerel semantik vektörleri (*embedding*) çıkarılır.
2. **Hızlı Aday Bulma:** Yeni bir fonksiyon yazıldığında veya sorgulandığında, tüm fonksiyon havuzu taranarak işlevsel olarak en yakın adaylar öne getirilir.
3. **Davranışsal Doğrulama ve Karşılaştırma:** Öne çıkan adaylar kontrollü ve güvenlik sınırları tanımlı bir yürütme katmanında ortak test girdileriyle karşılaştırılır; davranış farkı varsa somut karşı örnek (*counterexample*) raporlanır.
4. **Şeffaf Sunum:** Kullanıcıya kapalı bir "yüzde" yerine benzerlik sinyali, sözleşme uyumu, gerçek test kanıtları ve performans farkları ayrı ayrı sunulur.

---

## Güvenlik ve Gizlilik Yaklaşımı

* **Yerel Çalışma (*Local-First*):** Kod analizi, vektör indeksleme ve öneri süreci harici bulut API'lerine zorunlu bağımlılık olmadan yerel ortamda çalışır.
* **Varsayılan Reddetme (*Default-Deny*):** Güvenilmeyen veya serbest kullanıcı kodu hiçbir zaman otomatik çalıştırılmaz; davranışsal doğrulama yalnızca doğrulanmış ve bütünlüğü kontrol edilmiş yerel fonksiyonlar üzerinde izole süreçlerle yürütülür.
* **Açık Kanıt ve Dürüstlük:** Sınırlı testlerden geçen çiftler otomatik olarak "kesin eşdeğer" ilan edilmez; inceleme ve doğrulama durumu kullanıcıya açıkça belirtilir.

---

## Mevcut Durum ve Gelecek Vizyonu

### Bugün Neler Çalışıyor?
* **Çekirdek Analiz Motoru:** Tree-sitter tabanlı Python fonksiyon ayrıştırma, yerel ad normalizasyonu ve yapısal özellik çıkarımı.
* **Semantik Arama & Öneri:** Yerel CodeT5+ modeliyle aday getirme ve deneysel hibrit yeniden sıralama katmanı.
* **Geniş Fonksiyon Kütüphanesi:** 20 farklı programlama alanına yayılan, sözleşmeli, lisans/provenance kayıtlı ve sızıntı denetimli veri kümesi altyapısı.
* **Davranışsal Doğrulama Motoru:** Dönüş değeri, tip, exception ve yan etki farklarını somut karşı örneklerle yakalayan kısa ömürlü worker mimarisi.
* **Otomatik Doğrulama ve Tekrarlanabilirlik:** Tüm deney pipeline'larını ve bütünlük kontrollerini doğrulayan uçtan uca test paketi.

### İleride Neler Olacak?
* **Performans Odaklı Fonksiyon Karşılaştırma:** Eşdeğerliği doğrulanan adayların çalışma süresi, bellek tüketimi ve algoritmik verimlilik açısından ölçülerek daha performanslı alternatifin önerilmesi.
* **Alan Odaklı Model İyileştirmesi (*Fine-Tuning*):** Bağımsız sözleşme incelemesi ve davranışsal kanıtlarla olgunlaştırılan veri setiyle işlevsel eşdeğerlik odaklı contrastive model eğitimi.
* **Üç Kaynaklı Kütüphane ve Adaptive Function Library:** Çekirdek referans havuzu (*Core*), kişisel repo havuzu (*Personal*) ve hazır havuzu bulunmayan diller için lisans-denetimli yerel havuzu otomatik kuran *Adaptive* kütüphane sistemi.
* **Ölçeklenebilir Vektör İndeksleme:** On binlerce fonksiyonda düşük gecikmeli arama için SQLite metadata + yaklaşık en yakın komşu (FAISS / HNSW) indeksleri ve dosya değişikliklerinde tüm projeyi yeniden taramayan artımlı güncelleme (*incremental update*).
* **Tam İzole Sandbox Katmanı:** Gerçek açık kaynak ve kişisel projelerin güvenli davranışsal doğrulaması için ağ, dosya sistemi, CPU ve bellek limitli gerçek OS / container sandbox yürütme ortamı.
* **Çok Dil Desteği:** Python çekirdeğini bozmadan `LanguageAdapter` arayüzüyle Java ve diğer dillerin eklenmesi.
* **VS Code Eklentisi:** Geliştiricinin editör içinde kod yazarken editörü bloklamadan işlevsel alternatifleri, performans farkını ve davranışsal kanıtları görmesi.
* **AI Agent Tool / Skill Entegrasyonu:** Kod tabanını bir kez indeksleyerek yapay zekâ kodlama ajanlarının doğrudan CodeMatch indeksini sorgulaması ve zaman/token maliyetini düşürmesi.

---

## Hızlı Başlangıç

Python **3.11+** gereklidir.

```powershell
# 1. Çekirdek ortam kurulumu (AST, dataset ve testler)
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt

# 2. Yerel CodeT5+ embedding desteği için (opsiyonel)
.\.venv\Scripts\python.exe -m pip install -r requirements-embedding.txt

# 3. Otomatik test paketini çalıştırma
$env:PYTHONPATH = "src"
.\.venv\Scripts\python.exe -m pytest -m "not model" -q
```

> **Not:** Büyük model ağırlıkları (`models/`) ve sanal ortamlar (`.venv*`) `.gitignore` ile depo dışında tutulur.

---

## Proje Yapısı

```text
CodeMatch/
├── src/codematch/     # Çekirdek analiz, retrieval, behavioral doğrulama ve veri motoru
├── datasets/          # Sürümlü fonksiyon kütüphaneleri ve sözleşme kayıtları
├── results/           # Tekrarlanabilir deney çıktıları ve doğrulama kanıtları
├── docs/              # Mimari, yol haritası, teknik kararlar ve deney raporları
└── tests/             # Otomatik birim, bütünlük ve regresyon testleri
```

---

## Dokümantasyon

Projenin mimari tasarımı, araştırma yol haritası ve tüm aşamaların ayrıntılı bilimsel raporları [`docs/`](docs/) klasöründe yer alır:

* [Sistem Mimarisi](docs/ARCHITECTURE.md)
* [Ana Proje Planı](docs/MASTER_PLAN.md)
* [Araştırma Yol Haritası](docs/RESEARCH_ROADMAP.md)
* [İlerleme Günlüğü](docs/PROGRESS.md)
* [Teknik Karar Kaydı](docs/TECHNICAL_DECISIONS.md)

---

<p align="center">
  <em>Omar Taher tarafından yazılım mühendisliği ve program analizi araştırması kapsamında geliştirilmektedir.</em>
</p>
