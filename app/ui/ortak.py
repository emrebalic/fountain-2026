"""Birden fazla sayfanın kullandığı durum, SLA ve tarih hücreleri."""

from __future__ import annotations

from mutabik.engine.money import tl_yaz, yuzde_yaz
from mutabik.portfolio import AYLAR, FATURALAR, kolon

from . import h

SLA_ACIKLAMA = ("SLA (hizmet seviyesi anlaşması): sözleşmede söz verilen yanıt ve çözüm süreleri. Oran, bu süreleri "
                "tutturan kayıtların payıdır; hedefin altında kalırsa sözleşmedeki indirim uygulanır.")
SLA_YOK = ("Bu sözleşmede yanıt veya çözüm süresi taahhüdü (SLA maddesi) yok. Fatura yalnızca miktar ve fiyat "
           "açısından kontrol edilir.")

# Renk anlamı: risk = kritik, yakin = uyarı (turuncu), bekle = insan cevabı / onayı bekleniyor (mavi).
KOLON_TONU = {"İnceleme gerekli": "yakin", "İş sahibine soruldu": "bekle", "Uyumlu": "ok", "ERP'ye gönderildi": "gri"}


def kisa_tarih(t) -> str:
    return f"{t.day} {AYLAR[t.month - 1]} {t.year}"


def sozlesme_durumu(d, s) -> tuple[str, str]:
    k = s.kritik
    if k and k.bulgu and k.kalan_gun >= 0:
        return "Fesih kararı", "risk"
    if s.fark_net > 0:
        return "Faturada fark", "yakin"
    if k and 0 <= k.kalan_gun <= 90:
        return "Yenileme yaklaşıyor", "yakin"
    if d.muhasebe_onayi:
        return "Onaylandı", "ok"
    return "Uyumlu", "ok"


def fatura_durumu(d, s) -> tuple[str, str]:
    k = kolon(d, s)
    return {"ERP'ye gönderildi": "Onaylandı, ERP'de"}.get(k, k), KOLON_TONU[k]


def sla_hucre(d, s) -> str:
    if not (s.sla and s.sla.birlesik_oran is not None):
        return f'<span class="m-soluk" title="{h.e(SLA_YOK)}">Yok</span>'
    hedef = d.vaka.sla_kurallari[0].hedef_oran
    ton = "risk" if s.sla.birlesik_oran < hedef else "ok"
    return (f'<span class="m-sayi" style="color:{h.TONLAR[ton][0]};font-weight:600" title="{h.e(SLA_ACIKLAMA)}">'
            f'{yuzde_yaz(s.sla.birlesik_oran)}</span><span class="m-ikincil m-sayi">hedef {yuzde_yaz(hedef)}</span>')


def kalan_hucre(s) -> str:
    k = s.kritik
    if not k:
        return '<span class="m-soluk">—</span>'
    ton = h.kalan_gun_tonu(k.kalan_gun, bool(k.otomatik_yenileme_ay))
    gun = f"{k.kalan_gun} gün" if k.kalan_gun >= 0 else "geçti"
    return h.ikili(f'<span style="color:{h.TONLAR[ton][0]};font-weight:{600 if ton != "gri" else 400}">{gun}</span>',
                   f'<span class="m-sayi">{k.son_bildirim:%d.%m.%Y}</span>')


def tedarikci_kisa(kod: str) -> str:
    return FATURALAR[kod].tedarikci.split()[0]


def bulgu_basligi(b, birim: str = "") -> str:
    """Bulgunun kısa, insan okunur başlığı (panel ve listeler için)."""
    if b.tur == "miktar_farki":
        return f"Kanıtsız {b.detay.get('fark_miktar')} {birim}".strip()
    if b.tur == "sla_indirimi":
        return "Uygulanmayan SLA indirimi"
    if b.tur == "fiyat_farki":
        if b.detay.get("alt_tur") == "yanlis_fiyat":
            return f"Yanlış birim fiyat: {b.detay.get('kalem', '')}".strip(": ")
        return "Yeni fiyat yürürlükten önce uygulanmış"
    if b.tur == "eksik_kanit" and b.detay.get("miktar"):
        return f"Doğrulanamayan {b.detay['miktar']} {b.detay.get('birim', birim)}"
    return b.baslik


def bulgu_birimi(s, b) -> str:
    from mutabik.portfolio import bulgu_kalemi

    k = bulgu_kalemi(b.id, s)
    return k.birim if k else ""


def bulgu_tonu(b) -> str:
    """SLA ihlali kritik (kırmızı); miktar / fiyat farkı uyarı (turuncu); onay bekleyen kanıt beklemede (mavi)."""
    if b.tur == "sla_indirimi":
        return "risk"
    if b.tur == "eksik_kanit":
        return "bekle"
    return "yakin"


def para_bulgulari(s) -> list:
    return [b for b in s.bulgular if b.tur in ("miktar_farki", "fiyat_farki", "sla_indirimi", "eksik_kanit")]


def tl(x) -> str:
    return tl_yaz(x)
