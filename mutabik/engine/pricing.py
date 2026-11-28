"""Tarih dilimine göre fiyat (SPEC §4.2)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal

from mutabik.models import FiyatKurali


@dataclass(frozen=True)
class FiyatDilimi:
    baslangic: date
    bitis: date
    birim_fiyat: Decimal | None  # None: o günler için geçerli fiyat yok
    kaynak: str | None


class FiyatCakismasi(ValueError):
    pass


def kalem_anahtari(kalem: str) -> str:
    return " ".join(kalem.casefold().split())


def _gecerli_kural(kurallar: list[FiyatKurali], gun: date) -> FiyatKurali | None:
    adaylar = [
        k
        for k in kurallar
        if (k.gecerlilik_baslangic is None or k.gecerlilik_baslangic <= gun)
        and (k.gecerlilik_bitis is None or gun <= k.gecerlilik_bitis)
    ]
    if not adaylar:
        return None
    # En geç başlayan kural (ek protokol) geçerlidir; başlangıcı olmayan ana sözleşmedir.
    en_gec = max(adaylar, key=lambda k: k.gecerlilik_baslangic or date.min)
    ayni = [k for k in adaylar if k.gecerlilik_baslangic == en_gec.gecerlilik_baslangic]
    if len({k.birim_fiyat for k in ayni}) > 1:
        raise FiyatCakismasi(
            f"{gun:%d.%m.%Y} için aynı başlangıçlı farklı fiyatlar var: "
            + ", ".join(f"{k.birim_fiyat} ({k.kaynak})" for k in ayni)
        )
    return en_gec


def fiyat_dilimleri(
    kurallar: list[FiyatKurali], kalem: str, baslangic: date, bitis: date
) -> list[FiyatDilimi]:
    """[baslangic, bitis] aralığını, her günde geçerli fiyata göre dilimlere böler.

    Belirsiz (onaylanmamış) kurallar dikkate alınmaz.
    """
    anahtar = kalem_anahtari(kalem)
    ilgili = [k for k in kurallar if kalem_anahtari(k.kalem) == anahtar and not k.belirsiz]
    dilimler: list[FiyatDilimi] = []
    gun = baslangic
    while gun <= bitis:
        kural = _gecerli_kural(ilgili, gun)
        fiyat = kural.birim_fiyat if kural else None
        kaynak = kural.kaynak if kural else None
        if dilimler and dilimler[-1].birim_fiyat == fiyat and dilimler[-1].kaynak == kaynak:
            son = dilimler[-1]
            dilimler[-1] = FiyatDilimi(son.baslangic, gun, fiyat, kaynak)
        else:
            dilimler.append(FiyatDilimi(gun, gun, fiyat, kaynak))
        gun += timedelta(days=1)
    return dilimler
