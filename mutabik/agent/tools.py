"""Takip ajanının araçları (SPEC §4.4).

Araçlar vaka durumu üzerinde çalışır. İki güvenlik kuralı koddadır, modele bırakılmaz:
- `gelen_kutusuna_gonder` yalnızca insan "Gönder"e bastığında (insan_onayi=True) çalışır.
- `kabul_kaydini_guncelle` yalnızca iş sahibi cevabında açık onay kutusunu işaretlediyse kaydı onaylar.
"""

from __future__ import annotations

from mutabik import config
from mutabik.engine.money import tl_yaz
from mutabik.engine.summary import vaka_hesapla
from decimal import Decimal

from mutabik.models import KabulKaydi, TakipMesaji
from mutabik.store import VakaDurumu


class AracHatasi(Exception):
    pass


def _mesaj(durum: VakaDurumu, mesaj_id: str) -> TakipMesaji:
    for m in durum.mesajlar:
        if m.id == mesaj_id:
            return m
    raise AracHatasi(f"{mesaj_id} numaralı mesaj yok.")


def sorulacak_mi(b) -> bool:
    """İş sahibine sorulabilecek bulgular: belirsiz kabul kaydı ve kabulde karşılığı olmayan (kanıtsız) miktar.

    Belirsiz sözleşme alanları ve destek kayıtları iş sahibine sorulmaz; fatura ekranında Muhasebe /
    Satın Alma onaylar (cevapla güncellenecek bir kabul kaydı yoktur).
    """
    if b.tur == "miktar_farki":
        return True
    return b.tur == "eksik_kanit" and b.durum == "beklemede" and bool(b.detay.get("kayit_kaynak"))


def bulgulari_getir(durum: VakaDurumu) -> dict:
    s = vaka_hesapla(durum.vaka, config.demo_today())
    sorulmus = {m.bulgu_id for m in durum.mesajlar}
    return {
        "sorulacak_bulgular": [
            {
                "bulgu_id": b.id,
                "tur": b.tur,
                "baslik": b.baslik,
                "aciklama": b.aciklama,
                "tutar_net": tl_yaz(b.tutar_net) if b.tutar_net is not None else None,
                "kaynaklar": b.kaynaklar,
                "kayit_kaynak": b.detay.get("kayit_kaynak"),
                "zaten_soruldu": b.id in sorulmus,
            }
            for b in s.bulgular
            if sorulacak_mi(b)
        ],
        "is_sahibi": durum.is_sahibi,
        "tedarikci": durum.vaka.tedarikci,
        "musteri": durum.vaka.musteri,
    }


def mesaj_taslagi_yaz(durum: VakaDurumu, bulgu_id: str, soru: str, kaynaklar: list[str] | None = None,
                      alici_rol: str | None = None) -> dict:
    s = vaka_hesapla(durum.vaka, config.demo_today())
    bulgu = next((b for b in s.bulgular if b.id == bulgu_id), None)
    if bulgu is None:
        raise AracHatasi(f"{bulgu_id} bulgusu yok.")
    if any(m.bulgu_id == bulgu_id for m in durum.mesajlar):
        raise AracHatasi("Bu bulgu için zaten bir mesaj var.")
    m = TakipMesaji(
        id=f"M{len(durum.mesajlar) + 1}",
        bulgu_id=bulgu_id,
        alici_rol=alici_rol or durum.is_sahibi,
        soru=soru.strip(),
        kaynaklar=kaynaklar or bulgu.kaynaklar,
        hedef_kayit=bulgu.detay.get("kayit_kaynak"),
    )
    durum.mesajlar.append(m)
    return {"mesaj_id": m.id, "durum": m.durum, "not": "Taslak hazır. Gönderim için insan onayı gerekir."}


def gelen_kutusuna_gonder(durum: VakaDurumu, mesaj_id: str, insan_onayi: bool = False) -> dict:
    if not insan_onayi:
        raise AracHatasi("Mesaj insan onayı olmadan gönderilemez. Kullanıcı 'Gönder' butonuna basmalı.")
    m = _mesaj(durum, mesaj_id)
    if m.durum != "taslak":
        raise AracHatasi("Mesaj zaten gönderilmiş.")
    m.durum = "gonderildi"
    return {"mesaj_id": m.id, "durum": m.durum}


def cevabi_oku(durum: VakaDurumu, mesaj_id: str) -> dict:
    m = _mesaj(durum, mesaj_id)
    if m.durum != "cevaplandi":
        return {"mesaj_id": m.id, "durum": m.durum, "cevap": None}
    return {
        "mesaj_id": m.id,
        "soru": m.soru,
        "cevap": m.cevap,
        "cevaplayan": m.cevaplayan,
        "is_sahibinin_acik_karari": m.acik_karar or "secilmedi",
        "hedef_kayit": m.hedef_kayit,
    }


def kabul_kaydini_guncelle(durum: VakaDurumu, mesaj_id: str, karar: str, gerekce: str = "") -> dict:
    """karar: 'onayla' | 'reddet' | 'belirsiz'."""
    m = _mesaj(durum, mesaj_id)
    if m.durum != "cevaplandi":
        raise AracHatasi("Mesaj henüz cevaplanmadı.")
    if karar not in {"onayla", "reddet", "belirsiz"}:
        raise AracHatasi("karar 'onayla', 'reddet' veya 'belirsiz' olmalı.")
    m.ajan_yorumu = {"onayla": "onay", "reddet": "ret", "belirsiz": "belirsiz"}[karar]

    # Kayıt yalnızca iş sahibinin açık kararıyla değişir; ajanın yorumu bununla çelişirse dokunulmaz.
    beklenen = {"onayla": "onay", "reddet": "ret"}.get(karar)
    if beklenen and m.acik_karar != beklenen:
        m.sonuc = (f"Ajan cevabı '{m.ajan_yorumu}' olarak yorumladı ama iş sahibinin açık kararı "
                   f"'{m.acik_karar or 'seçilmedi'}'; kayıt değiştirilmedi.")
        raise AracHatasi(m.sonuc)

    if m.bulgu_id.startswith("miktar_farki:"):
        return _miktar_farki_karari(durum, m, karar, gerekce)

    if not m.hedef_kayit:  # eski mesajlarda boş olabilir: bulgudan bul
        s = vaka_hesapla(durum.vaka, config.demo_today())
        bulgu = next((b for b in s.bulgular if b.id == m.bulgu_id), None)
        m.hedef_kayit = bulgu.detay.get("kayit_kaynak") if bulgu else None
    kayitlar = durum.vaka.kabul_kayitlari
    idx = next((i for i, k in enumerate(kayitlar) if k.kaynak == m.hedef_kayit), None)
    if idx is None:
        m.sonuc = "Sorulan kabul kaydı vakada bulunamadı; kayıt değiştirilmedi."
        raise AracHatasi(m.sonuc)

    if karar == "onayla":
        kayitlar[idx] = kayitlar[idx].onayla(m.cevaplayan or "İş sahibi")
        m.sonuc = f"Kayıt iş sahibi onayıyla kabul edildi. {gerekce}".strip()
    elif karar == "reddet":
        reddedilen = kayitlar.pop(idx)
        m.sonuc = (f"İş sahibi hizmetin alınmadığını bildirdi; {reddedilen.miktar} birimlik kayıt kabulden çıkarıldı "
                   f"ve miktar farkına dönüştü. {gerekce}").strip()
    else:
        m.sonuc = f"Cevap net değil; kayıt belirsiz kaldı. {gerekce}".strip()
    return {"mesaj_id": m.id, "karar": karar, "sonuc": m.sonuc}


def _miktar_farki_karari(durum: VakaDurumu, m: TakipMesaji, karar: str, gerekce: str) -> dict:
    """Faturalanıp kabulde karşılığı olmayan miktar: onay → kabule eklenir; ret → fark kesinleşir."""
    s = vaka_hesapla(durum.vaka, config.demo_today())
    bulgu = next((b for b in s.bulgular if b.id == m.bulgu_id), None)
    if karar == "onayla":
        if bulgu is None:
            m.sonuc = "Miktar farkı artık yok; kayıt değiştirilmedi."
            raise AracHatasi(m.sonuc)
        anahtar = m.bulgu_id.split(":", 1)[1]
        satir = next(f for f in durum.vaka.fatura_satirlari if " ".join(f.kalem.casefold().split()) == anahtar)
        miktar = Decimal(bulgu.detay["fark_miktar"])
        durum.vaka.kabul_kayitlari.append(
            KabulKaydi(
                kalem=satir.kalem, miktar=miktar, baslangic=satir.donem_baslangic, bitis=satir.donem_bitis,
                onaylayan=m.cevaplayan or durum.is_sahibi, durum="onayli", insan_onayi=True,
                kaynak=f"İş sahibi onayı ({m.id}, {m.cevaplayan or durum.is_sahibi})", guven=1.0,
            )
        )
        m.sonuc = f"İş sahibi ek {miktar} {satir.birim} için onay verdiğini bildirdi; kabule eklendi. {gerekce}".strip()
    elif karar == "reddet":
        tutar = tl_yaz(bulgu.tutar_net) if bulgu else "—"
        m.sonuc = f"İş sahibi ek çalışmaya onay vermediğini doğruladı; {tutar} miktar farkı kesinleşti. {gerekce}".strip()
    else:
        m.sonuc = f"Cevap net değil; miktar farkı açık kaldı. {gerekce}".strip()
    return {"mesaj_id": m.id, "karar": karar, "sonuc": m.sonuc}


def yeniden_hesapla(durum: VakaDurumu) -> dict:
    s = vaka_hesapla(durum.vaka, config.demo_today())
    return {
        "faturalanan_net": tl_yaz(s.faturalanan_net),
        "dogru_net": tl_yaz(s.dogru_net),
        "dogru_brut": tl_yaz(s.dogru_brut),
        "fark_net": tl_yaz(s.fark_net),
        "fark_brut": tl_yaz(s.fark_brut),
        "miktar_farki": tl_yaz(s.miktar_farki),
        "fiyat_farki": tl_yaz(s.fiyat_farki),
        "sla_indirimi": tl_yaz(s.sla_indirimi),
        "dogrulanamayan": tl_yaz(s.belirsiz_bedel),
    }


ARACLAR = {
    "bulgulari_getir": bulgulari_getir,
    "mesaj_taslagi_yaz": mesaj_taslagi_yaz,
    "gelen_kutusuna_gonder": gelen_kutusuna_gonder,
    "cevabi_oku": cevabi_oku,
    "kabul_kaydini_guncelle": kabul_kaydini_guncelle,
    "yeniden_hesapla": yeniden_hesapla,
}


def _fn(ad, aciklama, ozellikler=None, zorunlu=None):
    return {
        "type": "function",
        "function": {
            "name": ad,
            "description": aciklama,
            "parameters": {"type": "object", "properties": ozellikler or {}, "required": zorunlu or []},
        },
    }


SEMALAR = {
    "bulgulari_getir": _fn("bulgulari_getir", "Vakada iş sahibine sorulması gereken bulguları (belirsiz kanıt, "
                                              "kabulde karşılığı olmayan faturalı miktar) ve iş sahibinin adını getirir."),
    "mesaj_taslagi_yaz": _fn(
        "mesaj_taslagi_yaz",
        "Bir eksik kanıt bulgusu için iş sahibine gidecek soru taslağı oluşturur. Taslak insan onayı olmadan gönderilmez.",
        {
            "bulgu_id": {"type": "string"},
            "soru": {"type": "string", "description": "Kısa, nazik, kaynak gösteren Türkçe soru. Evet/hayır ile cevaplanabilsin."},
            "kaynaklar": {"type": "array", "items": {"type": "string"}},
        },
        ["bulgu_id", "soru"],
    ),
    "gelen_kutusuna_gonder": _fn(
        "gelen_kutusuna_gonder", "Taslağı iş sahibinin gelen kutusuna gönderir. Yalnızca insan 'Gönder'e bastığında çalışır.",
        {"mesaj_id": {"type": "string"}}, ["mesaj_id"],
    ),
    "cevabi_oku": _fn("cevabi_oku", "İş sahibinin cevabını ve açık onay kutusunun durumunu okur.",
                      {"mesaj_id": {"type": "string"}}, ["mesaj_id"]),
    "kabul_kaydini_guncelle": _fn(
        "kabul_kaydini_guncelle",
        "Cevaba göre ilgili kabul kaydını günceller. 'onayla' / 'reddet' yalnızca iş sahibinin açık kararıyla "
        "(is_sahibinin_acik_karari) uyumluysa çalışır.",
        {
            "mesaj_id": {"type": "string"},
            "karar": {"type": "string", "enum": ["onayla", "reddet", "belirsiz"]},
            "gerekce": {"type": "string", "description": "Cevaba dayanan tek cümlelik gerekçe"},
        },
        ["mesaj_id", "karar"],
    ),
    "yeniden_hesapla": _fn("yeniden_hesapla", "Hesap motorunu yeniden çalıştırır ve güncel tutarları döndürür."),
}
