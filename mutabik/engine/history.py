"""Tedarikçi geçmişi: eğilim ve tekrar sıklığı (SPEC §4.2)."""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal

from mutabik.engine.money import tl
from mutabik.models import Gecmis

MIN_AY = 6
VERI_YETERSIZ = "Eğilim için veri yetersiz"


@dataclass
class GecmisAnalizi:
    veri_yeterli: bool
    mesaj: str
    tedarikci: str
    ay_sayisi: int
    sla_hedef: Decimal | None = None
    hedef_alti_ay_sayisi: int = 0
    hedef_alti_aylar: list[str] = field(default_factory=list)
    ardisik_dusus_aylari: list[str] = field(default_factory=list)
    kanitsiz_ay_sayisi: int = 0
    kanitsiz_toplam_saat: Decimal = Decimal("0")
    kanitsiz_toplam_tl: Decimal = Decimal("0")
    birim_fiyat: Decimal | None = None
    aylar: list[dict] = field(default_factory=list)


def gecmis_analizi(gecmis: Gecmis) -> GecmisAnalizi:
    aylar = sorted(gecmis.aylar, key=lambda a: a.ay)
    if len(aylar) < MIN_AY:
        return GecmisAnalizi(
            veri_yeterli=False,
            mesaj=VERI_YETERSIZ,
            tedarikci=gecmis.tedarikci,
            ay_sayisi=len(aylar),
        )

    hedef_alti = [a.ay for a in aylar if a.birlesik_sla < gecmis.sla_hedef]

    # Sondan geriye: her ay bir öncekinden düşük olan kesintisiz aylar
    dusus: list[str] = []
    for onceki, simdiki in zip(reversed(aylar[:-1]), reversed(aylar[1:])):
        if simdiki.birlesik_sla < onceki.birlesik_sla:
            dusus.insert(0, simdiki.ay)
        else:
            break

    kanitsiz = [a for a in aylar if a.kanitsiz_saat > 0]
    toplam_saat = sum((a.kanitsiz_saat for a in aylar), Decimal("0"))

    return GecmisAnalizi(
        veri_yeterli=True,
        mesaj="",
        tedarikci=gecmis.tedarikci,
        ay_sayisi=len(aylar),
        sla_hedef=gecmis.sla_hedef,
        hedef_alti_ay_sayisi=len(hedef_alti),
        hedef_alti_aylar=hedef_alti,
        ardisik_dusus_aylari=dusus,
        kanitsiz_ay_sayisi=len(kanitsiz),
        kanitsiz_toplam_saat=toplam_saat,
        kanitsiz_toplam_tl=tl(toplam_saat * gecmis.birim_fiyat),
        birim_fiyat=gecmis.birim_fiyat,
        aylar=[
            {
                "ay": a.ay,
                "birlesik_sla": str(a.birlesik_sla),
                "kanitsiz_saat": str(a.kanitsiz_saat),
                "kanitsiz_tl": str(tl(a.kanitsiz_saat * gecmis.birim_fiyat)),
            }
            for a in aylar
        ],
    )
