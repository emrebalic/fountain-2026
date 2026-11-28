"""Fesih / yenileme tarihleri ve kalan gün (SPEC §4.2). `bugun` her zaman parametredir."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta

from mutabik.engine.money import tarih_yaz
from mutabik.models import Bulgu, SureKurali

UYARI_ESIGI_GUN = 30


@dataclass
class KritikTarih:
    bitis: date
    son_bildirim: date
    kalan_gun: int
    otomatik_yenileme_ay: int | None
    bulgu: Bulgu | None


def _ay_ekle(t: date, ay: int) -> date:
    yil, ay_ = divmod(t.month - 1 + ay, 12)
    yil += t.year
    ay_ += 1
    # Ayın son gününü taşmadan koru
    for gun in (t.day, 30, 29, 28):
        try:
            return date(yil, ay_, gun)
        except ValueError:
            continue
    raise ValueError("Geçersiz tarih")


def yenileme_tutari(aylik_net, ay: int | None):
    """Otomatik yenilemede taahhüt edilecek yaklaşık net tutar = aylık net × yenileme ayı."""
    from mutabik.engine.money import D, tl

    return tl(D(aylik_net) * D(ay or 0))


def kritik_tarihler(
    sure: SureKurali, bugun: date, tedarikci: str = "Tedarikçi", uyari_esigi: int = UYARI_ESIGI_GUN
) -> KritikTarih:
    son_bildirim = sure.bitis - timedelta(days=sure.fesih_ihbar_gun)
    kalan = (son_bildirim - bugun).days

    yenileme = ""
    if sure.otomatik_yenileme_ay:
        yeni_bitis = _ay_ekle(sure.bitis, sure.otomatik_yenileme_ay)
        yenileme = (
            f" Bildirim yapılmazsa sözleşme {sure.otomatik_yenileme_ay} ay otomatik yenilenir "
            f"(yeni bitiş {tarih_yaz(yeni_bitis)})."
        )

    bulgu = None
    if kalan < 0:
        bulgu_metni = (
            f"{tedarikci} fesih bildirimi için son tarih {tarih_yaz(son_bildirim)} geçti."
            + yenileme
        )
    elif kalan <= uyari_esigi:
        bulgu_metni = (
            f"{tedarikci} fesih bildirimine {kalan} gün kaldı "
            f"(son bildirim tarihi {tarih_yaz(son_bildirim)}; bitiş {tarih_yaz(sure.bitis)}, "
            f"bildirim süresi {sure.fesih_ihbar_gun} gün)." + yenileme
        )
    else:
        bulgu_metni = None

    if bulgu_metni:
        bulgu = Bulgu(
            id="kritik_tarih:fesih",
            tur="kritik_tarih",
            baslik=f"Fesih bildirimine {kalan} gün kaldı" if kalan >= 0 else "Fesih bildirim süresi geçti",
            aciklama=bulgu_metni,
            kaynaklar=sorted(set(sure.kaynaklar.values())),
            detay={
                "bitis": sure.bitis.isoformat(),
                "fesih_ihbar_gun": sure.fesih_ihbar_gun,
                "son_bildirim": son_bildirim.isoformat(),
                "kalan_gun": kalan,
                "bugun": bugun.isoformat(),
            },
        )

    return KritikTarih(
        bitis=sure.bitis,
        son_bildirim=son_bildirim,
        kalan_gun=kalan,
        otomatik_yenileme_ay=sure.otomatik_yenileme_ay,
        bulgu=bulgu,
    )
