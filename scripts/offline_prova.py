"""İnternetsiz demo provası: USE_CACHE=1 ile SPEC §9 demo akışını kodla yürütür.

    uv run python scripts/offline_prova.py
Önbellekte eksik bir LLM yanıtı varsa hangi adımın şablona düştüğünü gösterir.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ["USE_CACHE"] = "1"

from mutabik import config, renewal  # noqa: E402
from mutabik.agent import runner, tools  # noqa: E402
from mutabik.engine.money import tl_yaz  # noqa: E402
from mutabik.engine.summary import vaka_hesapla  # noqa: E402
from mutabik.explain import aciklama_yaz  # noqa: E402
from mutabik.extract.extractor import vaka_yukle  # noqa: E402
from mutabik.portfolio import KISILER, cevap_secenekleri  # noqa: E402
from mutabik.store import VakaDurumu  # noqa: E402

bugun = config.demo_today()
sorunlar = []

# 1) Vaka 1: belgeler → bulgular
v1, _ = vaka_yukle(config.DATA_DIR / "vaka1_atlas_netorbit")
s1 = vaka_hesapla(v1, bugun)
print(f"Vaka 1 fark: {tl_yaz(s1.fark_net)} net (miktar {tl_yaz(s1.miktar_farki)} + SLA {tl_yaz(s1.sla_indirimi)})")
for b in s1.bulgular:
    if b.tur in ("miktar_farki", "sla_indirimi"):
        _, llm = aciklama_yaz(b)
        if not llm:
            sorunlar.append(f"Vaka 1 açıklama şablona düştü: {b.tur}")

# 2) Vaka 2: ajan sorar → iş sahibi onaylar → 4.200 TL
v2, _ = vaka_yukle(config.DATA_DIR / "vaka2_yildiz_parlak")
d = VakaDurumu(kod="vaka2_yildiz_parlak", vaka=v2, is_sahibi=KISILER["ZA"].ad)
for b in vaka_hesapla(v2, bugun).bulgular:
    if b.tur in ("fiyat_farki", "eksik_kanit"):
        _, llm = aciklama_yaz(b)
        if not llm:
            sorunlar.append(f"Vaka 2 açıklama şablona düştü: {b.tur}")
runner.soru_taslaklari(d)
if any(a.tur == "hata" for a in d.ajan_kaydi):
    sorunlar.append("Ajan soru taslağı önbellekte yok; şablon soru kullanıldı")
m = d.mesajlar[0]
tools.gelen_kutusuna_gonder(d, m.id, insan_onayi=True)
etiket = dict((k, e) for e, k in cevap_secenekleri(m, vaka_hesapla(d.vaka, bugun)))["onay"]
m.cevap, m.acik_karar, m.cevaplayan, m.durum = etiket, "onay", KISILER["ZA"].ad, "cevaplandi"
runner.cevabi_isle(d, m.id)
if any(a.tur == "hata" for a in d.ajan_kaydi):
    sorunlar.append("Ajanın cevap işleme adımı önbellekte yok; kural tabanlı yol kullanıldı")
s2 = vaka_hesapla(d.vaka, bugun)
print(f"Vaka 2 onay sonrası: doğru net {tl_yaz(s2.dogru_net)}, kalan fark {tl_yaz(s2.fark_net)}")
print(f"  soru: {m.soru[:100]}")

# 3) Tarih uyarısı ve yenileme
print(f"Vaka 3: {s1.kritik.bulgu.baslik} (son bildirim {s1.kritik.son_bildirim:%d.%m.%Y})")
o = renewal.oneri_yaz(renewal.analiz("vaka1_atlas_netorbit"))
if not o.llm:
    sorunlar.append("Yenileme önerisi şablona düştü")
print(f"Yenileme: {renewal.TASLAK_ETIKETI} — {o.madde_basligi}")

beklenen = (s1.fark_net, s2.fark_net, s1.kritik.kalan_gun)
assert beklenen == (22425, 4200, 4), beklenen
print("\nSonuç: rakamlar §6 ile uyumlu.")
print("Önbellek eksikleri:" if sorunlar else "Önbellek eksiksiz: tüm LLM adımları internetsiz çalışıyor.")
for s in sorunlar:
    print("  -", s)
print("(Not: iş sahibi cevaba not eklerse ajanın cevap adımı internetsizken kural tabanlı yoldan işlenir; sonuç aynıdır.)")
