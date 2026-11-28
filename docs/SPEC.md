# Mutabık — Teknik şartname

> Bu belge Claude Code içindir. Proje kuralları için kök dizindeki `CLAUDE.md` dosyasına bakın.
> Tüm şirket adları ve rakamlar demo için uydurulmuş **sentetik** verilerdir.

## 1. Ürün özeti

Mutabık, dış kaynak hizmeti alan şirketlerin Satın Alma ve Muhasebe ekipleri için bir yapay zekâ denetçisidir.

- Sözleşmeyi, ek protokolleri, faturayı, hizmet kabulünü, saha fişlerini ve SLA (destek) kayıtlarını okur.
- Faturayı ödemeden önce sözleşmeye karşı kontrol eder; miktar farkını, fiyat farkını ve uygulanmamış SLA indirimini **ayrı ayrı** bulur.
- Kanıt eksikse iş sahibine kaynağı belirtilmiş bir soru yazar, cevabı okur ve hesabı yeniden çalıştırır.
- Sözleşmeler arasındaki çakışmaları ve yaklaşan kritik tarihleri (fesih bildirimi, otomatik yenileme) uyarır.
- Yenileme döneminde tedarikçinin geçmiş sapmalarına dayanarak yeni sözleşme için madde taslağı önerir.

**Temel ilke:** Yapay zekâ okur ve yorumlar, kod hesaplar, insan onaylar.

**Roller:**

| Rol | Ne yapar | Onay yetkisi |
|---|---|---|
| İş sahibi | Ajanın sorularını cevaplar, belirsiz kayıtları doğrular | Hizmetin gerçekten alındığı |
| Satın Alma | Tedarikçi performansını, fesih ve yenileme tarihlerini, madde önerilerini görür | Yenileme / fesih kararı |
| Muhasebe | Fatura farklarını ve kanıtları görür | Fatura onayı / düzeltme faturası talebi |

## 2. Mimari

```
Belgeler (PDF, görüntü)
   │
   ▼
[1] Okuma ve çıkarma — LLM ──► yapılandırılmış JSON (kaynak + güven ile)
   │
   ▼
[2] Veri katmanı — Pydantic modelleri + SQLite/JSON
   │
   ▼
[3] Hesap motoru — saf Python, Decimal (fiyat dilimi, miktar, SLA, KDV, tarih, çakışma)
   │
   ├──► Açıklama — LLM (bulguyu kaynakla Türkçe anlatır)
   ├──► Takip ajanı — LLM + tool use (eksik kanıtı sorar, cevapla yeniden hesaplar)
   ├──► Yenileme maddesi önerisi — LLM (geçmiş sapmalardan madde taslağı)
   └──► (opsiyonel) Belgelerle sohbet — LLM, tüm vaka belgeleri bağlamda
   │
   ▼
[4] İnsan onayı — Streamlit, rol bazlı ekranlar
```

### Önerilen repo yapısı

```
fountain-2026/
├── CLAUDE.md
├── README.md
├── pyproject.toml
├── .env.example
├── docs/SPEC.md
├── data/
│   ├── vaka1_atlas_netorbit/
│   ├── vaka2_yildiz_parlak/
│   └── gecmis_netorbit.json
├── scripts/generate_demo_docs.py
├── mutabik/
│   ├── models.py            # Pydantic modelleri
│   ├── llm/client.py        # sağlayıcı soyutlaması (anthropic / eachlabs)
│   ├── extract/             # belge → JSON
│   ├── engine/              # saf Python hesaplar
│   │   ├── pricing.py       # tarih dilimine göre fiyat
│   │   ├── invoice_check.py # miktar ve fiyat farkı
│   │   ├── sla.py           # birleşik ve hedef bazlı SLA
│   │   ├── deadlines.py     # fesih / yenileme tarihleri, kalan gün
│   │   ├── conflicts.py     # belgeler arası çelişki
│   │   └── history.py       # eğilim ve tekrar sıklığı
│   ├── explain.py
│   ├── agent/               # takip ajanı ve araçları
│   ├── renewal.py           # yenileme maddesi önerisi
│   └── store.py             # SQLite/JSON kalıcılık
├── app/streamlit_app.py
└── tests/
    ├── test_engine.py
    └── test_acceptance.py
```

## 3. Veri modelleri (öneri; alan adları değiştirilebilir)

Her çıkarılan alan şu sarmalayıcıyla tutulur:

```python
class Kaynakli(BaseModel, Generic[T]):
    deger: T
    kaynak: str          # örn. "Ek Protokol 1, Madde 2" veya "Saha fişi, satır 3"
    guven: float         # 0–1; < 0.8 ise belirsiz
    belirsiz: bool = False
```

Ana kurallar (sözleşme ve ek protokollerden çıkarılır):

- `FiyatKurali`: kalem, birim (saat / vardiya), birim_fiyat, gecerlilik_baslangic, gecerlilik_bitis
- `SlaKurali`: hedefler (ilk_yanit_dk, cozum_dk), hedef_oran, **hesaplama_yontemi** (`birlesik` | `hedef_bazli` | `belirsiz`), donem (aylık), ceza_kademeleri
- `SureKurali`: baslangic, bitis, otomatik_yenileme_ay, fesih_ihbar_gun
- `Yukumluluk`: kim, ne, son_tarih (görev takibi için)
- Ek protokol, açıkça değiştirdiği maddeyi belirtir (`degistirdigi_madde`); çakışma çözümünde kullanılır.

Kanıtlar:

- `FaturaSatiri`: kalem, miktar, birim_fiyat, donem
- `KabulKaydi`: kalem, miktar, tarih aralığı, onaylayan, durum (`onayli` | `belirsiz`)
- `DestekTalebi`: id, acilis, ilk_yanit, cozum (zaman damgaları)

Çıktılar:

- `Bulgu`: tur (`miktar_farki` | `fiyat_farki` | `sla_indirimi` | `cakisma` | `kritik_tarih` | `eksik_kanit`), tutar_net, aciklama, kaynaklar, durum
- `TakipMesaji`: alici_rol, soru, kaynaklar, durum (`taslak` | `gonderildi` | `cevaplandi`), cevap

## 4. Bileşenlerin davranışı

### 4.1 Okuma ve çıkarma (LLM)
- Girdi: PDF (metin) veya görüntü (taranmış / el yazılı fiş).
- Çıktı: §3'teki şemaya uyan JSON. Modelden **sadece JSON** iste ve Pydantic ile doğrula; doğrulama başarısızsa bir kez yeniden dene.
- El yazısı veya okunaksız alanlar `guven < 0.8` ile döner ve `belirsiz=True` olur.
- SLA hesaplama yöntemi sözleşmede açık değilse `hesaplama_yontemi="belirsiz"` döner. **Tahmin etme.**
- Sağlayıcı PDF'i doğrudan okuyamıyorsa `pypdf` ile metne çevirip gönder.

### 4.2 Hesap motoru (saf Python)
- **Fiyat dilimi:** Bir dönemde birden fazla fiyat geçerliyse dönemi tarihlere göre böl; her dilime o tarihte geçerli fiyatı uygula.
- **Miktar farkı ve fiyat farkı ayrı hesaplanır.**
- **SLA:** Hem hedef bazlı oranları (ilk yanıt, çözüm) hem birleşik oranı (bir talep ancak tüm hedefleri tutarsa başarılı) hesapla. Bulguda sözleşmenin belirttiği yöntemi kullan; ekranda ikisini birlikte göster.
- **İndirim:** SLA oranı hedefin altındaysa ilgili ceza kademesini net hizmet bedeline uygula.
- **KDV:** %20, nete uygulanır.
- **Belirsiz kanıt** onaylanana kadar kabul miktarına eklenmez.
- **Kritik tarih:** son_bildirim = bitis − fesih_ihbar_gun; kalan_gun = son_bildirim − bugün. `bugun` parametre olarak verilir (test edilebilirlik için).
- **Çakışma:** Aynı kural için belgeler farklı değer veriyorsa bulgu üret. Ek protokol ana maddeyi açıkça değiştiriyorsa ek protokolün değeri geçerlidir, ama çakışma yine kaynaklarıyla gösterilir.
- **Geçmiş:** En az 6 aylık veri yoksa "eğilim için veri yetersiz" döndür.

### 4.3 Açıklama (LLM)
Bulgu JSON'unu alır, kısa ve kaynak gösteren Türkçe bir açıklama yazar. **Yeni rakam üretmez;** yalnızca girdideki rakamları kullanır.

### 4.4 Takip ajanı (LLM + tool use)
- Araçlar: `bulgulari_getir`, `mesaj_taslagi_yaz`, `gelen_kutusuna_gonder`, `cevabi_oku`, `kabul_kaydini_guncelle`, `yeniden_hesapla`.
- Akış: eksik kanıt bulgusu → soru taslağı → **insan "Gönder"e basar** → iş sahibi gelen kutusunda (uygulama içi) cevap → ajan cevabı yorumlar → kabul kaydı güncellenir → yeniden hesap.
- Ajan kabul kaydını yalnızca iş sahibinin açık onayıyla günceller.

### 4.5 Yenileme maddesi önerisi (LLM)
- Girdi: `engine/history.py` çıktısı (aylık SLA, kanıtsız saatler, TL toplamları).
- Çıktı: önerilen madde metni + hedef revizyonu + gerekçe.
- Ekranda her zaman şu etiketle gösterilir: **"Taslak — hukuk birimi onayı gerekir"**.

## 5. Sentetik demo verisi

`scripts/generate_demo_docs.py` aşağıdaki belgeleri üretir (PDF için `reportlab`, Türkçe karakter desteği olan bir fontla). Rakamlar **birebir** bu şekilde olmalı.

### Vaka 1 — Atlas Lojistik (müşteri) / NetOrbit Bilişim (tedarikçi), BT destek
- **Ana sözleşme:**
  - Madde 4.1: birim fiyat **1.250 TL/saat**.
  - Madde 7.1: SLA hedefleri: ilk yanıt **15 dk**, çözüm **240 dk**.
  - Madde 7.2: Aylık **birleşik** SLA (bir talep ancak iki hedefi de tutarsa başarılı sayılır) **%95**'in altındaysa aylık net hizmet bedelinden **%3** indirim.
  - Madde 9: Bitiş **31.01.2027**; itiraz edilmezse **12 ay** otomatik yenileme; fesih bildirimi **30 gün** önceden.
- **Ek Protokol 2:** "Ana sözleşmenin 9. maddesindeki fesih bildirim süresi **60 gün** olarak değiştirilmiştir."
- **Kasım 2026 faturası:** BT destek, **210 saat × 1.250 TL**.
- **Hizmet kabul formu (Kasım):** **198 saat**, onaylı.
- **Destek kayıtları (Kasım):** **20 talep**. 2 talepte ilk yanıt gecikmiş (örn. 21 dk ve 19 dk), **farklı** 1 talepte çözüm gecikmiş (örn. 268 dk). Diğer 17 talep iki hedefi de tutmuş.

### Vaka 2 — Yıldız AVM (müşteri) / Parlak Tesis Hizmetleri (tedarikçi), temizlik
- **Ana sözleşme:** birim fiyat **850 TL/vardiya**.
- **Ek Protokol 1:** **16.11.2026**'dan itibaren birim fiyat **920 TL/vardiya**.
- **Kasım faturası:** **127 vardiya × 920 TL** (tüm aya yeni fiyat uygulanmış).
- **Hizmet kabulü:** 1–15 Kasım **60 vardiya**, 16–30 Kasım **64 vardiya** (onaylı).
- **Saha fişi (görüntü):** 16–30 Kasım dönemine ait, el yazısıyla eklenmiş **3 vardiya**; imzası belirsiz → `belirsiz`.

### Geçmiş — NetOrbit, son 6 ay (`data/gecmis_netorbit.json`)

| Ay | Haz | Tem | Ağu | Eyl | Eki | Kas |
|---|---|---|---|---|---|---|
| Birleşik SLA (hedef %95) | 97 | 94 | 92 | 90 | 88 | 85 |
| Kanıtsız faturalanan saat | 0 | 0 | 6 | 0 | 8 | 12 |

## 6. Kabul testleri (beklenen değerler)

`tests/test_acceptance.py` motor fonksiyonlarını **LLM olmadan**, doğrudan yapılandırılmış girdilerle test eder. Demo tarihi: `bugun = 2026-11-28`.

**Vaka 1**
- İlk yanıt oranı %90 (18/20), çözüm oranı %95 (19/20), **birleşik SLA %85 (17/20)**
- Faturalanan net: 262.500 TL; kabul edilen net: 198 × 1.250 = 247.500 TL
- Miktar farkı: **15.000 TL**
- SLA indirimi: 247.500 × %3 = **7.425 TL**
- Doğru net tutar: **240.075 TL**; doğru brüt: **288.090 TL**
- Toplam fark: **22.425 TL net**, **26.910 TL brüt** (faturalanan brüt 315.000 TL)

**Vaka 2**
- Faturalanan net: 116.840 TL
- Onaylı kabul bedeli: 60 × 850 + 64 × 920 = 51.000 + 58.880 = **109.880 TL**
- İlk durumda doğrulanamayan: **6.960 TL** = fiyat farkı 60 × 70 = **4.200 TL** + belirsiz 3 vardiya × 920 = **2.760 TL**
- İş sahibi 3 vardiyayı onayladıktan sonra: doğru net **112.640 TL**, brüt **135.168 TL**; kalan fark yalnızca **4.200 TL** (fiyat farkı)

**Vaka 3 (çakışma ve tarih, Vaka 1 sözleşmesi)**
- Çakışma bulgusu: fesih bildirimi 30 gün (Ana sözleşme Md. 9) ↔ 60 gün (Ek Protokol 2); geçerli: **60 gün**
- Son bildirim tarihi: **02.12.2026**; kalan gün: **4**

**Geçmiş**
- SLA 6 ayın 5'inde hedefin altında; Temmuz'dan Kasım'a kadar her ay düşüş
- Kanıtsız saat 6 ayın 3'ünde; toplam **26 saat × 1.250 = 32.500 TL**
- 6 aydan az veriyle çağrıldığında "veri yetersiz" sonucu

## 7. Arayüz (Streamlit)

Kenar çubuğunda vaka seçimi ve rol seçimi (İş sahibi / Satın Alma / Muhasebe). Sayfalar:

1. **Belgeler:** Yükle / demo belgelerini yükle; çıkarılan kurallar tablo halinde, her satırda kaynak ve güven; belirsiz alanlar sarı.
2. **Bulgular:** Fark özeti (kırmızı), miktar / fiyat / SLA ayrı satırlarda; birleşik ve hedef bazlı SLA birlikte; açıklama metni.
3. **Takip:** Ajanın mesaj taslağı + "Gönder" butonu; İş sahibi rolünde gelen kutusu ve cevap alanı; cevap sonrası güncellenen hesap.
4. **Muhasebe onayı:** Düzeltme faturası talebi + "Onayla" butonu.
5. **Tarihler ve çakışmalar:** Fesih uyarısı (kalan gün), çakışan maddeler yan yana.
6. **Yenileme:** 6 aylık geçmiş grafiği/tablosu + önerilen madde (taslak etiketiyle).
7. *(opsiyonel)* **Görevler:** Yükümlülüklerden ve bulgulardan oluşan görev listesi.
8. *(opsiyonel)* **Sohbet:** Vaka belgeleri üzerine kaynaklı soru-cevap.

Demo, internet bağlantısı olmadan da gösterilebilmeli: LLM çağrılarının çıktıları `data/cache/` altına kaydedilsin ve "önbellekten çalış" seçeneği olsun.

## 8. Kilometre taşları (sırayla)

| # | İş | Bitti sayılır |
|---|---|---|
| M0 | Proje iskeleti, `uv`, `.env.example`, boş Streamlit sayfası | `uv run streamlit run app/streamlit_app.py` açılıyor |
| M1 | Pydantic modelleri + hesap motoru + kabul testleri | `pytest` §6'nın tamamını geçiyor (LLM yok) |
| M2 | Sentetik demo belgelerini üreten script | `data/` altında PDF'ler ve fiş görüntüsü |
| M3 | LLM istemcisi + okuma/çıkarma | Demo belgelerinden çıkan JSON, M1 motoruna verilince §6 sonuçları çıkıyor |
| M4 | Streamlit: Belgeler, Bulgular, Muhasebe onayı | Vaka 1 uçtan uca ekranda |
| M5 | Takip ajanı + iş sahibi gelen kutusu | Vaka 2: belirsiz 3 vardiya sorulur, onaylanır, kalan fark 4.200 TL |
| M6 | Tarihler ve çakışmalar ekranı | Vaka 3: "4 gün kaldı" uyarısı |
| M7 | Yenileme maddesi önerisi | Geçmişten madde taslağı, taslak etiketiyle |
| M8 | Opsiyonel: görevler, sohbet, sesli cevap | — |

**Kod dondurma: 29 Kasım 11.00.** M6'ya kadar olanlar zorunlu; M7 güçlü tercih; M8 yalnızca zaman kalırsa.

## 9. Demo akışı (2 dakika)

Belgeleri yükle → çıkarılan kurallar kaynaklarıyla görünür → Vaka 1 bulguları: 22.425 TL fark (15.000 miktar + 7.425 SLA) → Vaka 2: ajan belirsiz 3 vardiyayı sorar → iş sahibi onaylar → hesap güncellenir, kalan fark 4.200 TL → Muhasebe onaylar → "NetOrbit fesih bildirimine 4 gün kaldı" uyarısı → yenileme maddesi önerisi.

## 10. Kapsam dışı

- RAG / vektör veritabanı
- Gerçek e-posta, WhatsApp, ERP veya e-Fatura entegrasyonu (yalnızca yol haritası)
- Kullanıcı girişi / yetkilendirme (rol seçimi kenar çubuğundan)
- Çoklu dil
