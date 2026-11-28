"""Fatura kontrolü: miktar farkı ve fiyat farkı ayrı ayrı (SPEC §4.2).

Ayrıştırma (her kalem için):
    faturalanan bedel = onaylı kabul bedeli + fiyat farkı + belirsiz kanıt bedeli + miktar farkı
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal

from mutabik.engine.money import D, tl, tl_yaz, tarih_yaz
from mutabik.engine.pricing import fiyat_dilimleri, kalem_anahtari
from mutabik.models import Bulgu, FaturaSatiri, FiyatKurali, KabulKaydi

SIFIR = Decimal("0")


@dataclass
class FiyatlanmisKabul:
    kayit: KabulKaydi
    birim_fiyat: Decimal | None
    fiyat_kaynagi: str | None
    bedel: Decimal | None


@dataclass
class KalemKontrolu:
    kalem: str
    birim: str
    faturalanan_miktar: Decimal
    fatura_birim_fiyat: Decimal
    faturalanan_bedel: Decimal
    onayli_miktar: Decimal
    onayli_bedel: Decimal
    belirsiz_miktar: Decimal
    belirsiz_bedel: Decimal
    miktar_farki_miktar: Decimal
    miktar_farki: Decimal
    fiyat_farki: Decimal
    kabuller: list[FiyatlanmisKabul] = field(default_factory=list)
    fatura_kaynaklari: list[str] = field(default_factory=list)
    bulgular: list[Bulgu] = field(default_factory=list)


def _kabulu_fiyatla(kayit: KabulKaydi, kurallar: list[FiyatKurali]) -> FiyatlanmisKabul:
    dilimler = fiyat_dilimleri(kurallar, kayit.kalem, kayit.baslangic, kayit.bitis)
    if len(dilimler) == 1 and dilimler[0].birim_fiyat is not None:
        fiyat = dilimler[0].birim_fiyat
        return FiyatlanmisKabul(kayit, fiyat, dilimler[0].kaynak, tl(kayit.miktar * fiyat))
    # Birden fazla fiyat dilimine yayılan veya fiyatı olmayan kayıt fiyatlanamaz (tahmin yok).
    return FiyatlanmisKabul(kayit, None, None, None)


def kalem_kontrol(
    kalem: str,
    fatura_satirlari: list[FaturaSatiri],
    kabul_kayitlari: list[KabulKaydi],
    fiyat_kurallari: list[FiyatKurali],
) -> KalemKontrolu:
    anahtar = kalem_anahtari(kalem)
    satirlar = [s for s in fatura_satirlari if kalem_anahtari(s.kalem) == anahtar]
    kabuller = [k for k in kabul_kayitlari if kalem_anahtari(k.kalem) == anahtar]
    if not satirlar:
        raise ValueError(f"'{kalem}' için fatura satırı yok.")

    faturalanan_miktar = sum((D(s.miktar) for s in satirlar), SIFIR)
    faturalanan_bedel = tl(sum((D(s.miktar) * D(s.birim_fiyat) for s in satirlar), SIFIR))
    fatura_bf = (
        tl(faturalanan_bedel / faturalanan_miktar) if faturalanan_miktar else SIFIR
    )
    birim = satirlar[0].birim

    fiyatli = [_kabulu_fiyatla(k, fiyat_kurallari) for k in kabuller]
    bulgular: list[Bulgu] = []

    onayli = [f for f in fiyatli if f.kayit.durum == "onayli" and f.bedel is not None]
    belirsiz = [f for f in fiyatli if f.kayit.durum == "belirsiz"]
    fiyatsiz = [f for f in fiyatli if f.kayit.durum == "onayli" and f.bedel is None]

    onayli_miktar = sum((f.kayit.miktar for f in onayli), SIFIR)
    onayli_bedel = tl(sum((f.bedel for f in onayli), SIFIR))
    belirsiz_miktar = sum((f.kayit.miktar for f in belirsiz + fiyatsiz), SIFIR)
    belirsiz_bedel = tl(belirsiz_miktar * fatura_bf)

    fiyat_farki = tl(
        sum(((fatura_bf - f.birim_fiyat) * f.kayit.miktar for f in onayli), SIFIR)
    )
    fazla_miktar = faturalanan_miktar - onayli_miktar - belirsiz_miktar
    miktar_farki_miktar = fazla_miktar if fazla_miktar > 0 else SIFIR
    miktar_farki = tl(miktar_farki_miktar * fatura_bf)

    fatura_kaynaklari = [s.kaynak for s in satirlar]
    kabul_kaynaklari = [k.kaynak for k in kabuller if k.durum == "onayli"]

    if miktar_farki > 0:
        bulgular.append(
            Bulgu(
                id=f"miktar_farki:{anahtar}",
                tur="miktar_farki",
                baslik="Miktar farkı",
                tutar_net=miktar_farki,
                aciklama=(
                    f"Faturada {faturalanan_miktar} {birim}, onaylı hizmet kabulünde "
                    f"{onayli_miktar} {birim} var. Fark {miktar_farki_miktar} {birim} × "
                    f"{tl_yaz(fatura_bf)} = {tl_yaz(miktar_farki)}."
                ),
                kaynaklar=fatura_kaynaklari + kabul_kaynaklari,
                detay={
                    "faturalanan_miktar": str(faturalanan_miktar),
                    "onayli_miktar": str(onayli_miktar),
                    "fark_miktar": str(miktar_farki_miktar),
                    "birim_fiyat": str(fatura_bf),
                    "tutar": str(miktar_farki),
                },
            )
        )

    if fiyat_farki != 0:
        satir_aciklamalari = [
            f"{tarih_yaz(f.kayit.baslangic)}–{tarih_yaz(f.kayit.bitis)}: {f.kayit.miktar} {birim} "
            f"faturada {tl_yaz(fatura_bf)}, geçerli fiyat {tl_yaz(f.birim_fiyat)}"
            for f in onayli
            if f.birim_fiyat != fatura_bf
        ]
        gecerli_fiyatlar = {f.birim_fiyat for f in onayli}
        if len(gecerli_fiyatlar) > 1:
            # Dönem içinde fiyat değişmiş (ör. ek protokol) ama faturada tek fiyat kullanılmış.
            aciklama = (
                "Faturada dönemin tamamına tek fiyat uygulanmış. "
                + "; ".join(satir_aciklamalari)
                + f". Fark {tl_yaz(fiyat_farki)}."
            )
            alt_tur = "dilim"
        else:
            # Dönem boyunca tek fiyat geçerli ama faturadaki fiyat ondan farklı (ör. cetvelde yanlış satır).
            gecerli = next(iter(gecerli_fiyatlar))
            kaynak = next((f.fiyat_kaynagi for f in onayli if f.fiyat_kaynagi), "sözleşme")
            aciklama = (
                f"{kalem}: faturada birim fiyat {tl_yaz(fatura_bf)}, {kaynak} uyarınca geçerli fiyat "
                f"{tl_yaz(gecerli)}. {onayli_miktar} {birim} × {tl_yaz(fatura_bf - gecerli)} = {tl_yaz(fiyat_farki)}."
            )
            alt_tur = "yanlis_fiyat"
        bulgular.append(
            Bulgu(
                id=f"fiyat_farki:{anahtar}",
                tur="fiyat_farki",
                baslik="Fiyat farkı",
                tutar_net=fiyat_farki,
                aciklama=aciklama,
                kaynaklar=fatura_kaynaklari
                + sorted({f.fiyat_kaynagi for f in onayli if f.fiyat_kaynagi})
                + kabul_kaynaklari,
                detay={
                    "alt_tur": alt_tur,
                    "kalem": kalem,
                    "fatura_birim_fiyat": str(fatura_bf),
                    "dilimler": [
                        {
                            "baslangic": f.kayit.baslangic.isoformat(),
                            "bitis": f.kayit.bitis.isoformat(),
                            "miktar": str(f.kayit.miktar),
                            "gecerli_fiyat": str(f.birim_fiyat),
                            "fark": str(tl((fatura_bf - f.birim_fiyat) * f.kayit.miktar)),
                        }
                        for f in onayli
                    ],
                    "tutar": str(fiyat_farki),
                },
            )
        )

    for f in belirsiz:
        bedel = tl(f.kayit.miktar * fatura_bf)
        bulgular.append(
            Bulgu(
                id=f"eksik_kanit:{anahtar}:{f.kayit.kaynak}",
                tur="eksik_kanit",
                baslik="Doğrulanamayan kanıt",
                tutar_net=bedel,
                aciklama=(
                    f"{tarih_yaz(f.kayit.baslangic)}–{tarih_yaz(f.kayit.bitis)} için "
                    f"{f.kayit.miktar} {birim} kaydı belirsiz ({f.kayit.kaynak}). "
                    f"İş sahibi onaylayana kadar {tl_yaz(bedel)} hesaba katılmadı."
                ),
                kaynaklar=[f.kayit.kaynak],
                detay={
                    "kayit_kaynak": f.kayit.kaynak,
                    "miktar": str(f.kayit.miktar),
                    "birim": birim,
                    "baslangic": f.kayit.baslangic.isoformat(),
                    "bitis": f.kayit.bitis.isoformat(),
                    "tutar": str(bedel),
                },
                durum="beklemede",
            )
        )

    for f in fiyatsiz:
        bulgular.append(
            Bulgu(
                id=f"eksik_kanit:fiyat:{anahtar}:{f.kayit.kaynak}",
                tur="eksik_kanit",
                baslik="Fiyatlanamayan kabul kaydı",
                tutar_net=tl(f.kayit.miktar * fatura_bf),
                aciklama=(
                    f"{f.kayit.kaynak} kaydının tarih aralığı için tek bir geçerli fiyat "
                    "bulunamadı (birden fazla fiyat dilimine yayılıyor veya fiyat yok). "
                    "Dilim bazında miktar gerekir."
                ),
                kaynaklar=[f.kayit.kaynak],
                durum="beklemede",
            )
        )

    return KalemKontrolu(
        kalem=kalem,
        birim=birim,
        faturalanan_miktar=faturalanan_miktar,
        fatura_birim_fiyat=fatura_bf,
        faturalanan_bedel=faturalanan_bedel,
        onayli_miktar=onayli_miktar,
        onayli_bedel=onayli_bedel,
        belirsiz_miktar=belirsiz_miktar,
        belirsiz_bedel=belirsiz_bedel,
        miktar_farki_miktar=miktar_farki_miktar,
        miktar_farki=miktar_farki,
        fiyat_farki=fiyat_farki,
        kabuller=fiyatli,
        fatura_kaynaklari=fatura_kaynaklari,
        bulgular=bulgular,
    )


def fatura_kontrol(
    fatura_satirlari: list[FaturaSatiri],
    kabul_kayitlari: list[KabulKaydi],
    fiyat_kurallari: list[FiyatKurali],
) -> list[KalemKontrolu]:
    kalemler: dict[str, str] = {}
    for s in fatura_satirlari:
        kalemler.setdefault(kalem_anahtari(s.kalem), s.kalem)
    return [
        kalem_kontrol(k, fatura_satirlari, kabul_kayitlari, fiyat_kurallari)
        for k in kalemler.values()
    ]
