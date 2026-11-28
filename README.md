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
- Vaka ve rol adres çubuğundan seçilebilir: `http://localhost:8501/?vaka=vaka2_yildiz_parlak&rol=Muhasebe`
- Demo tarihi `DEMO_TODAY` (varsayılan 2026-11-28); kalan gün hesabı buna göre yapılır.
- Kenar çubuğundaki **Bu vakayı sıfırla** demo durumunu (`data/state/`) temizler.

## Demo akışı (SPEC §9)

1. **Belgeler** → *Demo belgelerini yükle*: çıkarılan kurallar kaynak + güvenle; belirsizler sarı.
2. **Bulgular** (Vaka 1): 22.425 TL fark = 15.000 TL miktar + 7.425 TL SLA indirimi.
3. **Takip** (Vaka 2): ajan belirsiz 3 vardiyayı sorar → *Gönder* → rol **İş sahibi**: cevap + açık onay → kalan fark 4.200 TL.
4. **Muhasebe onayı** (rol **Muhasebe**): düzeltme faturası talebi → *Onayla*.
5. **Tarihler ve çakışmalar**: "NetOrbit fesih bildirimine 4 gün kaldı"; 30 gün ↔ 60 gün çakışması.
6. **Yenileme**: 6 aylık geçmiş + madde önerisi (*Taslak — hukuk birimi onayı gerekir*).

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
