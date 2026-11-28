"""Demo için tüm LLM yanıtlarını canlı üretip data/cache/ altına yazar (sonra USE_CACHE=1 ile internetsiz çalışır).

    uv run python scripts/warm_cache.py

Kapsam: belge çıkarma, ajanın soru taslakları, iş sahibinin iki olası cevabının (onay/ret) işlenmesi,
her durumdaki bulgu açıklamaları ve yenileme önerisi.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ["USE_CACHE"] = "0"

from mutabik import config, portfolio, renewal  # noqa: E402
from mutabik.agent import runner, tools  # noqa: E402
from mutabik.engine.money import tl_yaz, yuzde_yaz  # noqa: E402
from mutabik.engine.summary import vaka_hesapla  # noqa: E402
from mutabik.explain import aciklama_yaz  # noqa: E402
from mutabik.extract.extractor import vaka_yukle  # noqa: E402
from mutabik.portfolio import FATURALAR, KISILER  # noqa: E402
from mutabik.store import VakaDurumu  # noqa: E402

bugun = config.demo_today()


def aciklamalar(etiket: str, v) -> None:
    for b in vaka_hesapla(v, bugun).bulgular:
        if b.tur in ("miktar_farki", "fiyat_farki", "sla_indirimi", "eksik_kanit"):
            _, llm = aciklama_yaz(b)
            print(f"    açıklama [{etiket}] {b.tur}: {'LLM' if llm else 'ŞABLON'}")


for kod, f in FATURALAR.items():
    print(f"\n=== {kod} ===")
    vaka, ciktilar = vaka_yukle(config.DATA_DIR / kod,
                                ilerleme=lambda i, n, ad: print(f"  [{i + 1}/{n}] {ad} okunuyor...", flush=True))
    for fs in vaka.fatura_satirlari:
        print(f"  fatura: {fs.kalem} {fs.miktar} {fs.birim} × {fs.birim_fiyat} ({fs.kaynak})")
    for fk in vaka.fiyat_kurallari:
        print(f"  fiyat: {fk.kalem} {fk.birim_fiyat}/{fk.birim} başlangıç={fk.gecerlilik_baslangic} ({fk.kaynak}, {fk.guven})")
    for k in vaka.kabul_kayitlari:
        print(f"  kabul: {k.miktar} {k.baslangic}–{k.bitis} durum={k.durum} guven={k.guven} ({k.kaynak})")
    s = vaka_hesapla(vaka, bugun)
    if s.sla:
        print(f"  SLA ilk yanıt {yuzde_yaz(s.sla.ilk_yanit_oran)}, çözüm {yuzde_yaz(s.sla.cozum_oran)}, birleşik {yuzde_yaz(s.sla.birlesik_oran)}")
    print(f"  faturalanan {tl_yaz(s.faturalanan_net)} | doğru {tl_yaz(s.dogru_net)} | fark {tl_yaz(s.fark_net)}")
    aciklamalar("ilk", vaka)

    d = VakaDurumu(kod=kod, vaka=vaka, is_sahibi=KISILER[f.sorumlu].ad)
    runner.soru_taslaklari(d)
    for m in d.mesajlar:
        print(f"  soru {m.id} → {m.alici_rol}: {m.soru}")
    for m in d.mesajlar:
        for etiket, karar in portfolio.cevap_secenekleri(m, s):
            kopya = d.model_copy(deep=True)
            km = tools._mesaj(kopya, m.id)
            tools.gelen_kutusuna_gonder(kopya, km.id, insan_onayi=True)
            km.cevap, km.acik_karar, km.cevaplayan, km.durum = etiket, karar, KISILER[f.sorumlu].ad, "cevaplandi"
            runner.cevabi_isle(kopya, km.id)
            s2 = vaka_hesapla(kopya.vaka, bugun)
            print(f"  cevap '{etiket}' → {km.sonuc[:80]} | fark {tl_yaz(s2.fark_net)}")
            aciklamalar(karar, kopya.vaka)

    a = renewal.analiz(kod)
    if a and a.veri_yeterli:
        o = renewal.oneri_yaz(a)
        print(f"  yenileme önerisi: {'LLM' if o.llm else 'ŞABLON'} — {o.madde_basligi}")
