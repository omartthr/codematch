<p align="center">
  <img src="docs/assets/codematch_banner.jpg" alt="CodeMatch" width="100%" />
</p>

<p align="center">
  <strong>İşlevsel Eşdeğerlik Analizi ve Davranışsal Doğrulama Tabanlı Akıllı Fonksiyon Öneri Motoru</strong>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.11%2B-3776AB?style=for-the-badge&logo=python&logoColor=white" alt="Python 3.11+" />
  <img src="https://img.shields.io/badge/Analysis-AST%20%2B%20Semantic%20%2B%20Behavioral-38BDF8?style=for-the-badge" alt="Hybrid Analysis" />
  <img src="https://img.shields.io/badge/Interface-Streamlit%20Lab-FF4B4B?style=for-the-badge&logo=streamlit&logoColor=white" alt="Streamlit" />
  <img src="https://img.shields.io/badge/Status-Active%20Development-10B981?style=for-the-badge" alt="Active Development" />
</p>

---

## CodeMatch Nedir?

**CodeMatch**, yazılım geliştiricilerin kendi geçmiş projelerindeki veya referans kütüphanelerindeki fonksiyonları **değişken ve fonksiyon isimlerine değil, gerçekte ne iş yaptıklarına göre** bulup öneren yerel bir kod analiz ve öneri sistemidir.

İki fonksiyon tamamen farklı isimlerle ve farklı algoritmalarla yazılmış olsa bile (örneğin biri `for` döngüsüyle, diğeri yerleşik bir fonksiyonla aynı hesabı yapıyorsa) **CodeMatch** bunların aynı amaca hizmet ettiğini yakalamayı hedefler. Aynı zamanda dışarıdan çok benzeyen fakat gerçekte farklı sonuç üreten veya yan etki oluşturan fonksiyonları da **çalışma zamanı test kanıtlarıyla** birbirinden ayırır.

> **Temel İlke:** Kod benzerliği bulmak, işlevsel eşdeğerliği kanıtlamaz. CodeMatch bu yüzden öneri üretme (retrieval) ile davranışsal doğrulama (verification) katmanlarını birbirinden ayrı ve şeffaf biçimde çalıştırır.

---

## Ne İçin Kullanılır?

* **Geçmiş Kodların Yeniden Kullanımı:** Yeni bir özellik geliştirirken daha önce farklı bir projede yazdığınız ve aynı işi yapan fonksiyonları saniyeler içinde bulmanızı sağlar.
* **IDE İçi Akıllı Öneri (Hedef Ürün):** Klasik metin tamamlama yerine, yazdığınız fonksiyonun amacını anlayarak alternatif ve daha temiz/performanslı implementasyonlar öneren bir IDE eklentisine temel oluşturur.
* **AI Ajanları İçin Yerel Kod Bilgi Tabanı:** Kod tabanını bir kez yerel olarak indeksleyerek yapay zekâ kodlama ajanlarının her seferinde tüm projeyi baştan taramasını önler; **zaman ve token maliyetini** azaltır.
* **Güvenilir Davranış Karşılaştırması:** Benzer görünen fonksiyonlar arasındaki uç durum (*edge case*), tip, hata (*exception*) veya yan etki (*side effect*) farklarını somut girdi örnekleriyle görünür kılar.

---

## Sistem Nasıl Çalışır?

```mermaid
flowchart LR
    A[Kod Tabanı &<br/>Fonksiyon Kütüphanesi] --> B[Yapısal & Semantik<br/>İndeksleme]
    B --> C[Hızlı Aday Getirme<br/>Retrieval]
    C --> D[Davranışsal Doğrulama<br/>Karşı Örnek Analizi]
    D --> E[Açıklanabilir Öneri<br/>Streamlit · IDE · AI Agent]
```

1. **Ayrıştırma ve İndeksleme:** Kaynak kodlar fonksiyon düzeyinde ayrıştırılır; yapısal özellikleri (AST), sözleşme bilgileri ve yerel semantik vektörleri (embedding) çıkarılır.
2. **Hızlı Aday Bulma:** Yeni bir fonksiyon yazıldığında veya sorgulandığında, tüm fonksiyon havuzu taranarak işlevsel olarak en yakın adaylar öne getirilir.
3. **Davranışsal Doğrulama:** Öne çıkan adaylar kontrollü ve güvenlik sınırları tanımlı bir yürütme katmanında ortak test girdileriyle karşılaştırılır; davranış farkı varsa somut karşı örnek (*counterexample*) raporlanır.
4. **Şeffaf Sunum:** Kullanıcıya kapalı bir "yüzde" yerine benzerlik sinyali, sözleşme uyumu ve gerçek test kanıtları ayrı ayrı gösterilir.

---

## Güvenlik ve Gizlilik Yaklaşımı

* **Yerel Çalışma:** Kod analizi, vektör indeksleme ve öneri süreci harici bulut API'lerine zorunlu bağımlılık olmadan yerel ortamda çalışır.
* **Varsayılan Reddetme (Default-Deny):** Güvenilmeyen veya serbest kullanıcı kodu hiçbir zaman otomatik çalıştırılmaz; davranışsal doğrulama yalnızca doğrulanmış ve bütünlüğü kontrol edilmiş yerel fonksiyonlar üzerinde izole süreçlerle yürütülür.
* **Açık Kanıt ve Dürüstlük:** Sınırlı testlerden geçen çiftler otomatik olarak "kesin eşdeğer" ilan edilmez; inceleme ve doğrulama durumu kullanıcıya açıkça belirtilir.

---

## Mevcut Durum ve Gelecek Vizyonu

### Bugün Neler Çalışıyor?
* **Çekirdek Analiz Motoru:** Tree-sitter tabanlı Python fonksiyon ayrıştırma, normalizasyon ve yapısal özellik çıkarımı.
* **Semantik Arama & Öneri:** Yerel CodeT5+ modeliyle aday getirme ve deneysel hibrit yeniden sıralama katmanı.
* **Geniş Fonksiyon Kütüphanesi:** 20 farklı programlama alanına yayılan, sözleşmeli ve sızıntı denetimli veri kümesi altyapısı.
* **Davranışsal Doğrulama Motoru:** Dönüş değeri, tip, exception ve yan etki farklarını yakalayan kısa ömürlü worker mimarisi.
* **Yerel Streamlit Arayüzü:** Önerileri ve davranışsal karşılaştırma sonuçlarını görsel olarak incelemek için etkileşimli laboratuvar ekranı.

### İleride Neler Olacak?
* **Alan Odaklı Model İyileştirmesi (Fine-Tuning):** Bağımsız sözleşme incelemesi ve davranışsal kanıtlarla olgunlaştırılan veri setiyle işlevsel eşdeğerlik odaklı model eğitimi.
* **Tam İzole Sandbox Katmanı:** Gerçek açık kaynak ve kişisel projelerin güvenli davranışsal doğrulaması için ağ/dosya sistemi/kaynak limitli sandbox yürütme ortamı.
* **VS Code Eklentisi:** Geliştiricinin editör içinde kod yazarken anlık işlevsel öneri ve kanıt kartları görmesi.
* **AI Agent Tool / Skill Entegrasyonu:** Kodlama ajanlarının doğrudan CodeMatch indeksini sorgulayarak doğru fonksiyonları düşük maliyetle yeniden kullanması.

---

## Hızlı Başlangıç

Python **3.11+** gereklidir.

```powershell
# 1. Ortam kurulumu
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-streamlit.txt

# 2. Testleri çalıştırma
$env:PYTHONPATH = "src"
.\.venv\Scripts\python.exe -m pytest -q

# 3. Yerel Streamlit arayüzünü başlatma
.\run_streamlit.ps1
```

> **Not:** Büyük model ağırlıkları ve sanal ortamlar `.gitignore` ile depo dışında tutulur. Yerel geliştirme ve demo kılavuzu için [docs/STREAMLIT_DEMO.md](docs/STREAMLIT_DEMO.md) dosyasına bakabilirsiniz.

---

## Proje Yapısı

```text
CodeMatch/
├── src/codematch/     # Çekirdek analiz, retrieval, behavioral doğrulama ve veri motoru
├── datasets/          # Sürümlü fonksiyon kütüphaneleri ve sözleşme kayıtları
├── results/           # Tekrarlanabilir deney çıktıları ve doğrulama kanıtları
├── docs/              # Mimari, yol haritası, teknik kararlar ve deney raporları
├── tests/             # Otomatik birim, bütünlük ve regresyon testleri
├── streamlit_app.py   # Yerel etkileşimli öneri arayüzü
└── run_streamlit.ps1  # Tek komutlu arayüz başlatıcı
```

---

## Dokümantasyon

Projenin mimari tasarımı, araştırma yol haritası ve tüm deneylerin ayrıntılı bilimsel raporları [`docs/`](docs/) klasöründe yer alır:

* [Sistem Mimarisi](docs/ARCHITECTURE.md)
* [Ana Proje Planı](docs/MASTER_PLAN.md)
* [İlerleme Günlüğü](docs/PROGRESS.md)
* [Teknik Karar Kaydı](docs/TECHNICAL_DECISIONS.md)
* [Streamlit Demo Kılavuzu](docs/STREAMLIT_DEMO.md)

---

<p align="center">
  <em>Omar Taher tarafından yazılım mühendisliği ve program analizi araştırması kapsamında geliştirilmektedir.</em>
</p>
