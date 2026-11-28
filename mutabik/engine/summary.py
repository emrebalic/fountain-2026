"""Bir vakanın tüm hesabını tek yerde toplar."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal

from mutabik.engine.conflicts import ALAN_ADLARI, deger_yaz, sure_kuralini_coz
from mutabik.engine.deadlines import KritikTarih, kritik_tarihler
from mutabik.engine.invoice_check import KalemKontrolu, fatura_kontrol
from mutabik.engine.money import brut, tl
from mutabik.engine.sla import SlaIndirimi, SlaSonucu, sla_indirimi, sla_oranlari
from mutabik.models import Bulgu, SureKurali, Vaka

SIFIR = Decimal("0")


@dataclass
class VakaSonucu:
    kalemler: list[KalemKontrolu]
    sla: SlaSonucu | None
    sla_indirim: SlaIndirimi | None
    sure: SureKurali | None
    kritik: KritikTarih | None
    faturalanan_net: Decimal
    faturalanan_brut: Decimal
    onayli_net: Decimal
    miktar_farki: Decimal
    fiyat_farki: Decimal
    belirsiz_bedel: Decimal
    sla_indirimi: Decimal
    dogru_net: Decimal
    dogru_brut: Decimal
    fark_net: Decimal
    fark_brut: Decimal
    bulgular: list[Bulgu] = field(default_factory=list)

    @property
    def para_bulgulari(self) -> list[Bulgu]:
        return [b for b in self.bulgular if b.tur in ("miktar_farki", "fiyat_farki", "sla_indirimi")]


def vaka_hesapla(vaka: Vaka, bugun: date) -> VakaSonucu:
    bulgular: list[Bulgu] = []

    for kural in vaka.fiyat_kurallari + vaka.sla_kurallari:
        if kural.belirsiz:
            bulgular.append(
                Bulgu(
                    id=f"eksik_kanit:kural:{kural.kaynak}",
                    tur="eksik_kanit",
                    baslik="Belirsiz sözleşme kuralı",
                    aciklama=f"{kural.kaynak} düşük güvenle okundu; onaylanana kadar hesaba girmedi.",
                    kaynaklar=[kural.kaynak],
                    durum="beklemede",
                )
            )

    # Belirsiz süre alanları (bitiş, fesih bildirimi...) çakışma ve kritik tarih hesabına girmez; insana gider.
    for a in vaka.sure_alanlari:
        if a.belirsiz:
            bulgular.append(
                Bulgu(
                    id=f"eksik_kanit:kural:{a.kaynak}:{a.alan}",
                    tur="eksik_kanit",
                    baslik=f"Belirsiz sözleşme alanı: {ALAN_ADLARI[a.alan]}",
                    aciklama=(
                        f"{a.kaynak} içindeki '{ALAN_ADLARI[a.alan]}' ({deger_yaz(a.alan, a.deger)}) düşük güvenle "
                        "okundu; onaylanana kadar fesih ve yenileme tarihi hesabına girmedi."
                    ),
                    kaynaklar=[a.kaynak],
                    durum="beklemede",
                )
            )

    belirsiz_talepler = [t for t in vaka.destek_talepleri if t.belirsiz]
    if belirsiz_talepler:
        bulgular.append(
            Bulgu(
                id="eksik_kanit:destek_talepleri",
                tur="eksik_kanit",
                baslik="Belirsiz destek kayıtları",
                aciklama=(
                    f"{len(belirsiz_talepler)} destek talebi düşük güvenle okundu "
                    f"({', '.join(t.id for t in belirsiz_talepler)}); onaylanana kadar SLA oranına katılmadı."
                ),
                kaynaklar=[t.kaynak for t in belirsiz_talepler],
                durum="beklemede",
            )
        )

    kalemler = fatura_kontrol(vaka.fatura_satirlari, vaka.kabul_kayitlari, vaka.fiyat_kurallari)
    for k in kalemler:
        bulgular.extend(k.bulgular)

    faturalanan_net = tl(sum((k.faturalanan_bedel for k in kalemler), SIFIR))
    onayli_net = tl(sum((k.onayli_bedel for k in kalemler), SIFIR))
    miktar_farki = tl(sum((k.miktar_farki for k in kalemler), SIFIR))
    fiyat_farki = tl(sum((k.fiyat_farki for k in kalemler), SIFIR))
    belirsiz_bedel = tl(sum((k.belirsiz_bedel for k in kalemler), SIFIR))

    sla = indirim = None
    sla_kurallari = [k for k in vaka.sla_kurallari if not k.belirsiz]
    if sla_kurallari and vaka.destek_talepleri:
        kural = sla_kurallari[0]
        sla = sla_oranlari(vaka.destek_talepleri, kural)
        talep_kaynaklari = sorted({t.kaynak.split(",")[0] for t in vaka.destek_talepleri})
        indirim = sla_indirimi(sla, kural, onayli_net, talep_kaynaklari)
        if indirim.bulgu:
            bulgular.append(indirim.bulgu)
    sla_tutari = indirim.indirim if indirim else SIFIR

    sure, cakisma_bulgulari = sure_kuralini_coz(vaka.sure_alanlari)
    bulgular.extend(cakisma_bulgulari)
    kritik = None
    if sure:
        kritik = kritik_tarihler(sure, bugun, vaka.tedarikci)
        if kritik.bulgu:
            bulgular.append(kritik.bulgu)

    dogru_net = tl(onayli_net - sla_tutari)
    faturalanan_brut = brut(faturalanan_net)
    dogru_brut = brut(dogru_net)

    return VakaSonucu(
        kalemler=kalemler,
        sla=sla,
        sla_indirim=indirim,
        sure=sure,
        kritik=kritik,
        faturalanan_net=faturalanan_net,
        faturalanan_brut=faturalanan_brut,
        onayli_net=onayli_net,
        miktar_farki=miktar_farki,
        fiyat_farki=fiyat_farki,
        belirsiz_bedel=belirsiz_bedel,
        sla_indirimi=sla_tutari,
        dogru_net=dogru_net,
        dogru_brut=dogru_brut,
        fark_net=tl(faturalanan_net - dogru_net),
        fark_brut=tl(faturalanan_brut - dogru_brut),
        bulgular=bulgular,
    )
