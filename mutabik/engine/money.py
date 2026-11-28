"""Para yardımcıları. Para her zaman Decimal'dir; float kabul edilmez."""

from __future__ import annotations

from datetime import date
from decimal import ROUND_HALF_UP, Decimal

KDV_ORANI = Decimal("0.20")
KURUS = Decimal("0.01")


def D(x) -> Decimal:
    """Güvenli Decimal dönüşümü; float'u reddeder."""
    if isinstance(x, float):
        raise TypeError("Para ve oran için float kullanılamaz; Decimal, int veya str verin.")
    if isinstance(x, Decimal):
        return x
    return Decimal(str(x))


def tl(x) -> Decimal:
    """Kuruşa yuvarlar (ROUND_HALF_UP)."""
    return D(x).quantize(KURUS, rounding=ROUND_HALF_UP)


def kdv(net) -> Decimal:
    return tl(D(net) * KDV_ORANI)


def brut(net) -> Decimal:
    return tl(D(net) + kdv(net))


def tl_yaz(x) -> str:
    """Türkçe para biçimi: 22425 → '22.425 TL', 12.5 → '12,50 TL'."""
    x = tl(x)
    metin = f"{x:,.2f}".replace(",", "_").replace(".", ",").replace("_", ".")
    if metin.endswith(",00"):
        metin = metin[:-3]
    return f"{metin} TL"


def yuzde_yaz(oran) -> str:
    """0.85 → '%85', 0.955 → '%95,5'."""
    deger = (D(oran) * 100).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)
    metin = f"{deger:f}".replace(".", ",")
    if metin.endswith(",0"):
        metin = metin[:-2]
    return f"%{metin}"


def tarih_yaz(t: date) -> str:
    return t.strftime("%d.%m.%Y")
