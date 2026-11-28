"""Belgeler arası çelişki (SPEC §4.2).

Aynı kural alanı için belgeler farklı değer veriyorsa bulgu üretilir. Ek protokol ana maddeyi
açıkça değiştiriyorsa (`degistirdigi_madde`) onun değeri geçerlidir; çakışma yine kaynaklarıyla
gösterilir.
"""

from __future__ import annotations

from datetime import date

from mutabik.engine.money import tarih_yaz
from mutabik.models import Bulgu, SureAlani, SureKurali

ALAN_ADLARI = {
    "baslangic": "Başlangıç tarihi",
    "bitis": "Bitiş tarihi",
    "otomatik_yenileme_ay": "Otomatik yenileme süresi",
    "fesih_ihbar_gun": "Fesih bildirim süresi",
}


def deger_yaz(alan: str, deger) -> str:
    if isinstance(deger, date):
        return tarih_yaz(deger)
    if alan == "fesih_ihbar_gun":
        return f"{deger} gün"
    if alan == "otomatik_yenileme_ay":
        return f"{deger} ay"
    return str(deger)


def _sec(kayitlar: list[SureAlani]) -> SureAlani | None:
    """Geçerli kaydı seçer. Değiştiren ek protokol varsa o; yoksa değerler aynıysa ilki."""
    degistirenler = [k for k in kayitlar if k.degistirdigi_madde]
    if degistirenler:
        return degistirenler[-1]
    if len({k.deger for k in kayitlar}) == 1:
        return kayitlar[0]
    return None  # çözülemeyen çakışma: insan karar verir


def sure_kuralini_coz(alanlar: list[SureAlani]) -> tuple[SureKurali | None, list[Bulgu]]:
    bulgular: list[Bulgu] = []
    secilen: dict[str, SureAlani] = {}

    gruplar: dict[str, list[SureAlani]] = {}
    for a in alanlar:
        if a.belirsiz:
            continue
        gruplar.setdefault(a.alan, []).append(a)

    for alan, kayitlar in gruplar.items():
        kazanan = _sec(kayitlar)
        if len({k.deger for k in kayitlar}) > 1:
            ad = ALAN_ADLARI[alan]
            taraflar = [
                {"kaynak": k.kaynak, "deger": deger_yaz(alan, k.deger)} for k in kayitlar
            ]
            if kazanan:
                sonuc = (
                    f"{kazanan.kaynak} ana maddeyi açıkça değiştirdiği için geçerli değer "
                    f"{deger_yaz(alan, kazanan.deger)}."
                )
            else:
                sonuc = "Hangisinin geçerli olduğu belgelerden çıkmıyor; hukuk/Satın Alma kararı gerekir."
            bulgular.append(
                Bulgu(
                    id=f"cakisma:{alan}",
                    tur="cakisma",
                    baslik=f"Çakışma: {ad}",
                    aciklama=" ↔ ".join(f"{t['kaynak']}: {t['deger']}" for t in taraflar)
                    + ". "
                    + sonuc,
                    kaynaklar=[k.kaynak for k in kayitlar],
                    detay={
                        "alan": alan,
                        "taraflar": taraflar,
                        "gecerli": deger_yaz(alan, kazanan.deger) if kazanan else None,
                        "gecerli_kaynak": kazanan.kaynak if kazanan else None,
                    },
                    durum="acik" if kazanan else "beklemede",
                )
            )
        if kazanan:
            secilen[alan] = kazanan

    if "bitis" not in secilen or "fesih_ihbar_gun" not in secilen:
        return None, bulgular

    def deger(alan):
        return secilen[alan].deger if alan in secilen else None

    return (
        SureKurali(
            baslangic=deger("baslangic"),
            bitis=deger("bitis"),
            otomatik_yenileme_ay=deger("otomatik_yenileme_ay"),
            fesih_ihbar_gun=deger("fesih_ihbar_gun"),
            kaynaklar={alan: k.kaynak for alan, k in secilen.items()},
        ),
        bulgular,
    )
