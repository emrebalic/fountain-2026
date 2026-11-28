# Mutabık

Dış kaynak hizmet faturalarını ödemeden önce sözleşmeye, hizmet kabulüne ve SLA kayıtlarına karşı kontrol eden yapay zekâ denetçisi (Fountain Hackathon 2026).

**Yapay zekâ okur ve yorumlar, kod hesaplar, insan onaylar.** Tutar, KDV, SLA, indirim ve tarih hesapları `mutabik/engine/` altında `Decimal` ile yapılır; LLM yalnızca belgeden veri çıkarır, açıklama, soru ve madde taslağı yazar. Ayrıntılar: [`docs/SPEC.md`](docs/SPEC.md), kurallar: [`CLAUDE.md`](CLAUDE.md).

> Tüm şirket adları ve rakamlar demo için uydurulmuş sentetik verilerdir.

## Kurulum

```powershell
uv sync
copy .env.example .env   # EACHLABS_API_KEY'i girin
```

## Çalıştırma

```powershell
uv run streamlit run app/streamlit_app.py
```

- İnternetsiz demo: `.env` içinde `USE_CACHE=1`. Tüm LLM yanıtları `data/cache/` altında kayıtlıdır.
- Uygulama açılışta tüm faturaları hazır yükler: belgeli iki fatura (NetOrbit, Parlak Tesis) önbellekteki LLM çıkarımından, üç sentetik tedarikçi (Kalkan Koruma, Mavi Sofra, Hızlı Ekip Kurye) yapılandırılmış veriden; hepsi aynı motordan geçer.
- Kullanıcı (persona) sağ üstten veya adres çubuğundan seçilir: `?k=AA` Ahmet Aksoy (Muhasebe), `?k=KY` Kerem Yalçın (Satın Alma), `?k=CE` Can Ersoy ve `?k=ZA` Zeynep Arslan (iş sahipleri).
- Demo tarihi `DEMO_TODAY` (varsayılan 2026-11-28); kalan gün hesabı buna göre yapılır.
- Sol menüdeki **Demoyu baştan başlat** demo durumunu (`data/state/`) temizler.

## Demo akışı (SPEC §9)

1. **Faturalar (pano)**: 5 fatura kontrol edildi, 3'ü uyumlu, 26.625 TL fark yakalandı; kartlar durum kolonlarında.
2. **NetOrbit faturası**: 26.910 TL fazla faturalanan (22.425 TL net = 15.000 TL kanıtsız 12 saat + 7.425 TL SLA indirimi); SLA birleşik %85 ve hedef bazlı oranlar; hesap kodla; belgelerden çıkarılan alanlar kaynak + güvenle (belirsizler sarı).
3. **Takip ajanı**: soru taslağı → *Gönder* → sağ üstten **Can Ersoy** / **Zeynep Arslan** → mobil onay ekranında tek dokunuşla açık karar → hesap güncellenir (Parlak Tesis: kalan fark 4.200 TL).
4. **Karar** (Ahmet Aksoy): *Düzeltme faturası iste* → kart "ERP'ye gönderildi" kolonuna geçer.
5. **Kritik tarihler** / **Sözleşmeler**: "NetOrbit fesih bildirimine 4 gün kaldı"; 30 gün ↔ 60 gün çakışması yan yana.
6. **Yenileme** (*Maddeleri gör*, Kerem Yalçın): 6 aylık geçmiş + madde önerisi (*Taslak — hukuk birimi onayı gerekir*).
7. **Tedarikçiler**, **Takvim**, **İlişki haritası**: portföy görünümü.

## Geliştirme

```powershell
uv run pytest                                   # SPEC §6 kabul testleri dahil
uv run python scripts/generate_demo_docs.py     # demo PDF'leri ve saha fişi
uv run python scripts/warm_cache.py             # canlı LLM ile önbelleği doldur
uv run python scripts/offline_prova.py          # USE_CACHE=1 ile demo provası
```

| Klasör | İçerik |
|---|---|
| `mutabik/engine/` | Saf Python hesap motoru (fiyat dilimi, fatura, SLA, tarih, çakışma, geçmiş) |
| `mutabik/extract/` | Belge → JSON (kaynak + güven), Pydantic doğrulama |
| `mutabik/llm/client.py` | each::labs (OpenAI uyumlu) istemcisi ve önbellek |
| `mutabik/agent/` | Takip ajanı (tool use) ve araçları |
| `app/` | Streamlit arayüzü |
