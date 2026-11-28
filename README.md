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
- Uygulama açılışta beş tedarikçinin faturalarını hazır yükler: NetOrbit, Parlak Tesis, Kalkan Koruma (fiyat cetveli), Mavi Sofra ve Hızlı Ekip. Hepsinin belgeleri `data/<vaka>/` altında gerçek PDF / görsel dosyalardır, önbellekteki LLM çıkarımıyla okunur ve aynı motordan geçer. Belgeye tıklanınca orijinali açılır.
- Kullanıcı (persona) sağ üstten veya adres çubuğundan seçilir: `?k=AA` Ahmet Aksoy (Muhasebe), `?k=KY` Kerem Yalçın (Satın Alma), `?k=CE` Can Ersoy ve `?k=ZA` Zeynep Arslan (iş sahipleri).
- Demo tarihi `DEMO_TODAY` (varsayılan 2026-11-28); kalan gün hesabı buna göre yapılır.
- Sağ üstteki kullanıcı menüsündeki **Demoyu sıfırla** demo durumunu (`data/state/`) ve yüklenen belgeleri (`data/<vaka>/yuklenen/`) temizler.

## Demo akışı (SPEC §9)

1. **Genel bakış** (Ahmet Aksoy): 5 sözleşme, 35.685 TL net fark, en yakın son tarih 4 gün; sağda riskler, yaklaşan tarihler ve yükümlülükler.
2. **NetOrbit faturası**: 26.910 TL fazla faturalanan (22.425 TL net = 15.000 TL kanıtsız 12 saat + 7.425 TL SLA indirimi); belgeler tıklanınca orijinal PDF ve o belgeden çıkarılan alanlar.
3. **Takip ajanı**: Parlak Tesis'te soru taslağı → *Gönder* → sağ üstten **Zeynep Arslan** → tek dokunuşla onay → kalan fark 4.200 TL.
4. **Kalkan Koruma**: Ek-1 Fiyat Cetveli; hafta sonu nöbeti cetvelin yanlış satırından faturalanmış, 6.300 TL.
5. **Karar** (Ahmet Aksoy): *Düzeltme faturası iste*.
6. **Kritik tarihler** (Kerem Yalçın): "NetOrbit fesih bildirimine 4 gün kaldı", 30 ↔ 60 gün çakışması, yenileme maddesi önerisi (*Taslak — hukuk birimi onayı gerekir*).
7. **Arama**: üst kutuda "fiyat cetveli", "fesih" veya bir fatura numarası.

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
