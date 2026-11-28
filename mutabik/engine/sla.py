"""SLA oranları ve indirimi (SPEC §4.2).

Hem hedef bazlı (ilk yanıt, çözüm) hem birleşik oran hesaplanır. Birleşik: bir talep
ancak tüm hedefleri tutarsa başarılıdır. İndirimde sözleşmenin belirttiği yöntem kullanılır.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta
from decimal import Decimal

from mutabik.engine.money import D, tl, tl_yaz, yuzde_yaz
from mutabik.models import Bulgu, DestekTalebi, SlaKurali


@dataclass
class SlaSonucu:
    toplam: int
    ilk_yanit_basarili: int
    cozum_basarili: int
    birlesik_basarili: int
    ilk_yanit_oran: Decimal | None
    cozum_oran: Decimal | None
    birlesik_oran: Decimal | None
    hedef_bazli_oran: Decimal | None  # iki hedef oranından düşük olanı
    ihlaller: list[dict]


def _tuttu(baslangic, bitis, hedef_dk: int) -> bool:
    return bitis is not None and (bitis - baslangic) <= timedelta(minutes=hedef_dk)


def _dk(baslangic, bitis) -> int | None:
    if bitis is None:
        return None
    return int((bitis - baslangic).total_seconds() // 60)


def _oran(pay: int, payda: int) -> Decimal | None:
    return D(pay) / D(payda) if payda else None


def sla_oranlari(talepler: list[DestekTalebi], kural: SlaKurali) -> SlaSonucu:
    gecerli = [t for t in talepler if not t.belirsiz]
    ilk = cozum = birlesik = 0
    ihlaller = []
    for t in gecerli:
        ilk_ok = _tuttu(t.acilis, t.ilk_yanit, kural.ilk_yanit_dk)
        coz_ok = _tuttu(t.acilis, t.cozum, kural.cozum_dk)
        ilk += ilk_ok
        cozum += coz_ok
        birlesik += ilk_ok and coz_ok
        if not (ilk_ok and coz_ok):
            ihlaller.append(
                {
                    "id": t.id,
                    "ilk_yanit_dk": _dk(t.acilis, t.ilk_yanit),
                    "cozum_dk": _dk(t.acilis, t.cozum),
                    "ilk_yanit_tuttu": ilk_ok,
                    "cozum_tuttu": coz_ok,
                    "kaynak": t.kaynak,
                }
            )
    n = len(gecerli)
    ilk_o, coz_o = _oran(ilk, n), _oran(cozum, n)
    return SlaSonucu(
        toplam=n,
        ilk_yanit_basarili=ilk,
        cozum_basarili=cozum,
        birlesik_basarili=birlesik,
        ilk_yanit_oran=ilk_o,
        cozum_oran=coz_o,
        birlesik_oran=_oran(birlesik, n),
        hedef_bazli_oran=min(ilk_o, coz_o) if n else None,
        ihlaller=ihlaller,
    )


@dataclass
class SlaIndirimi:
    yontem: str
    kullanilan_oran: Decimal | None
    indirim_orani: Decimal
    indirim: Decimal
    bulgu: Bulgu | None


def sla_indirimi(
    sonuc: SlaSonucu, kural: SlaKurali, net_bedel: Decimal, kaynaklar: list[str]
) -> SlaIndirimi:
    yontem = kural.hesaplama_yontemi
    if yontem == "belirsiz":
        return SlaIndirimi(
            yontem,
            None,
            D(0),
            D(0),
            Bulgu(
                id="eksik_kanit:sla_yontemi",
                tur="eksik_kanit",
                baslik="SLA hesaplama yöntemi belirsiz",
                aciklama=(
                    "Sözleşme SLA oranının birleşik mi hedef bazlı mı hesaplanacağını açıkça "
                    f"belirtmiyor ({kural.kaynak}). Birleşik oran {yuzde_yaz(sonuc.birlesik_oran or 0)}, "
                    f"hedef bazlı en düşük oran {yuzde_yaz(sonuc.hedef_bazli_oran or 0)}. "
                    "İndirim, yöntem netleşene kadar uygulanmadı."
                ),
                kaynaklar=[kural.kaynak, *kaynaklar],
                durum="beklemede",
            ),
        )

    oran = sonuc.birlesik_oran if yontem == "birlesik" else sonuc.hedef_bazli_oran
    if oran is None:
        return SlaIndirimi(yontem, None, D(0), D(0), None)

    tetiklenen = [k for k in kural.ceza_kademeleri if oran < k.esik_oran]
    if not tetiklenen:
        return SlaIndirimi(yontem, oran, D(0), D(0), None)

    kademe = max(tetiklenen, key=lambda k: k.indirim_orani)
    indirim = tl(D(net_bedel) * kademe.indirim_orani)
    yontem_adi = "birleşik" if yontem == "birlesik" else "hedef bazlı"
    if yontem == "birlesik":
        dayanak = f"{sonuc.birlesik_basarili}/{sonuc.toplam} talep tüm hedefleri tuttu"
    else:
        dayanak = (f"ilk yanıt {yuzde_yaz(sonuc.ilk_yanit_oran)}, çözüm {yuzde_yaz(sonuc.cozum_oran)}; "
                   "düşük olan esas alındı")
    return SlaIndirimi(
        yontem,
        oran,
        kademe.indirim_orani,
        indirim,
        Bulgu(
            id="sla_indirimi",
            tur="sla_indirimi",
            baslik="Uygulanmamış SLA indirimi",
            tutar_net=indirim,
            aciklama=(
                f"Aylık {yontem_adi} SLA oranı {yuzde_yaz(oran)} "
                f"({dayanak}), "
                f"hedef {yuzde_yaz(kademe.esik_oran)}. Sözleşmeye göre net hizmet bedeli "
                f"{tl_yaz(net_bedel)} üzerinden {yuzde_yaz(kademe.indirim_orani)} indirim: "
                f"{tl_yaz(indirim)}. Faturada indirim uygulanmamış."
            ),
            kaynaklar=[kural.kaynak, *kaynaklar],
            detay={
                "yontem": yontem,
                "ilk_yanit_oran": str(sonuc.ilk_yanit_oran),
                "cozum_oran": str(sonuc.cozum_oran),
                "birlesik_oran": str(sonuc.birlesik_oran),
                "kullanilan_oran": str(oran),
                "hedef": str(kademe.esik_oran),
                "indirim_orani": str(kademe.indirim_orani),
                "net_bedel": str(net_bedel),
                "tutar": str(indirim),
            },
        ),
    )
