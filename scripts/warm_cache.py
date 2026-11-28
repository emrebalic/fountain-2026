"""Demo belgelerini canlı LLM ile okur, sonuçları data/cache/ altına yazar ve §6 ile karşılaştırır.

    uv run python scripts/warm_cache.py            # iki vaka
    uv run python scripts/warm_cache.py vaka2_yildiz_parlak
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ["USE_CACHE"] = "0"

from mutabik import config, renewal  # noqa: E402
from mutabik.explain import aciklama_yaz  # noqa: E402
from mutabik.engine.money import tl_yaz, yuzde_yaz  # noqa: E402
from mutabik.engine.summary import vaka_hesapla  # noqa: E402
from mutabik.extract.extractor import vaka_yukle  # noqa: E402

VAKALAR = sys.argv[1:] or ["vaka1_atlas_netorbit", "vaka2_yildiz_parlak"]

for kod in VAKALAR:
    print(f"\n=== {kod} ===")
    vaka, ciktilar = vaka_yukle(
        config.DATA_DIR / kod, ilerleme=lambda i, n, ad: print(f"  [{i + 1}/{n}] {ad} okunuyor...", flush=True)
    )
    for dosya, c in ciktilar.items():
        sayilar = {k: len(v) for k, v in c.__dict__.items() if v}
        print(f"  {dosya}: {sayilar}")
    for k in vaka.kabul_kayitlari:
        print(f"  kabul: {k.miktar} {k.baslangic}–{k.bitis} durum={k.durum} guven={k.guven} ({k.kaynak})")
    s = vaka_hesapla(vaka, config.demo_today())
    if s.sla:
        print(f"  SLA ilk yanıt {yuzde_yaz(s.sla.ilk_yanit_oran)}, çözüm {yuzde_yaz(s.sla.cozum_oran)}, "
              f"birleşik {yuzde_yaz(s.sla.birlesik_oran)}")
    print(f"  faturalanan {tl_yaz(s.faturalanan_net)} | doğru net {tl_yaz(s.dogru_net)} | fark {tl_yaz(s.fark_net)} "
          f"(miktar {tl_yaz(s.miktar_farki)}, fiyat {tl_yaz(s.fiyat_farki)}, belirsiz {tl_yaz(s.belirsiz_bedel)}, "
          f"SLA {tl_yaz(s.sla_indirimi)})")
    if s.kritik:
        print(f"  son bildirim {s.kritik.son_bildirim:%d.%m.%Y}, kalan {s.kritik.kalan_gun} gün")
    for b in s.bulgular:
        print(f"  - [{b.tur}] {b.baslik}: {b.aciklama[:110]}")

    # İnternetsiz demo için açıklamaları da önbelleğe al (belirsiz kayıtlar onaylanmış hâli dahil)
    durumlar = [vaka]
    if any(k.durum == "belirsiz" for k in vaka.kabul_kayitlari):
        onayli = vaka.model_copy(deep=True)
        onayli.kabul_kayitlari = [k.onayla("İş sahibi") if k.durum == "belirsiz" else k for k in onayli.kabul_kayitlari]
        durumlar.append(onayli)
    for v in durumlar:
        for b in vaka_hesapla(v, config.demo_today()).bulgular:
            if b.tur in ("miktar_farki", "fiyat_farki", "sla_indirimi", "eksik_kanit"):
                metin, llm = aciklama_yaz(b)
                print(f"  açıklama [{b.tur}] {'LLM' if llm else 'ŞABLON'}: {metin[:90]}")

    a = renewal.analiz(kod)
    if a and a.veri_yeterli:
        o = renewal.oneri_yaz(a)
        print(f"  yenileme önerisi: {'LLM' if o.llm else 'ŞABLON'} — {o.madde_basligi}")
