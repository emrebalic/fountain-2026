"""Takip ajanı döngüsü (LLM + tool use). Her adım vaka durumundaki ajan kaydına yazılır."""

from __future__ import annotations

import json

from mutabik import config
from mutabik.agent import tools
from mutabik.llm.client import LLMHatasi, chat
from mutabik.store import AjanAdimi, VakaDurumu, zaman_damgasi

SISTEM = """Sen Mutabık'ın takip ajanısın. Faturadaki doğrulanamayan kalemler için iş sahibine soru sorar,
cevabı yorumlar ve hesabın güncellenmesini sağlarsın.

KURALLAR
- Yalnızca araçları kullan; tutar, oran veya tarih hesaplama. Rakamları araç çıktısından aynen aktar.
- Mesajı kendin gönderemezsin; taslak yazarsın, insan "Gönder"e basar.
- Kabul kaydı kararı: cevap metni ve iş sahibinin açık kararı (is_sahibinin_acik_karari) birlikte onay
  diyorsa "onayla"; ikisi birlikte hizmetin alınmadığını söylüyorsa "reddet"; aksi halde "belirsiz".
- Sorular kısa, nazik, Türkçe olsun; hangi belge/kayıttan şüphe doğduğunu ve tutarı söylesin,
  evet/hayır ile cevaplanabilsin. Kendini tanıtma, imza atma.
- İş bitince 1–2 cümlelik Türkçe bir özet yaz."""

GOREV_TASLAK = ("Vakadaki eksik kanıt bulgularını getir. Henüz sorulmamış her bulgu için iş sahibine "
                "soru taslağı yaz. Sonra kısa bir özet ver.")
GOREV_CEVAP = ("{mesaj_id} numaralı mesaj cevaplandı. Cevabı oku, yorumla, kabul kaydını buna göre güncelle, "
               "sonra yeniden hesapla ve sonucu kısaca özetle.")


def _kayit(durum: VakaDurumu, tur: str, metin: str) -> None:
    durum.ajan_kaydi.append(AjanAdimi(zaman=zaman_damgasi(), tur=tur, metin=metin))


def calistir(durum: VakaDurumu, gorev: str, araclar: list[str], max_adim: int = 8) -> str:
    """Ajanı çalıştırır, son özeti döndürür. Araç hataları modele geri verilir."""
    mesajlar = [{"role": "system", "content": SISTEM}, {"role": "user", "content": gorev}]
    semalar = [tools.SEMALAR[a] for a in araclar]
    for adim in range(max_adim):
        y = chat(mesajlar, config.model_text(), tools=semalar, max_tokens=1200, etiket=f"ajan:{durum.kod}:{adim}")
        mesajlar.append(y.mesaj())
        if not y.arac_cagrilari:
            ozet = y.icerik.strip()
            if ozet:
                _kayit(durum, "ozet", ozet)
            return ozet
        for c in y.arac_cagrilari:
            fn = tools.ARACLAR.get(c.ad)
            if c.ad not in araclar or fn is None:
                sonuc = {"hata": f"{c.ad} bu adımda kullanılamaz."}
            else:
                try:
                    sonuc = fn(durum, **c.argumanlar)
                except tools.AracHatasi as e:
                    sonuc = {"hata": str(e)}
                except TypeError as e:
                    sonuc = {"hata": f"Geçersiz argüman: {e}"}
            _kayit(durum, "arac", f"{c.ad}({json.dumps(c.argumanlar, ensure_ascii=False)}) → "
                                  f"{json.dumps(sonuc, ensure_ascii=False)[:400]}")
            mesajlar.append({"role": "tool", "tool_call_id": c.id, "content": json.dumps(sonuc, ensure_ascii=False)})
    _kayit(durum, "hata", "Adım sınırına ulaşıldı.")
    return ""


def soru_taslaklari(durum: VakaDurumu) -> str:
    try:
        ozet = calistir(durum, GOREV_TASLAK, ["bulgulari_getir", "mesaj_taslagi_yaz"])
    except LLMHatasi as e:
        _kayit(durum, "hata", f"LLM'e ulaşılamadı, şablon soru kullanıldı: {e}")
        return _sablon_taslaklar(durum)
    # Model araç çağırmadıysa sorulmamış bulgu kalmasın
    if any(not b["zaten_soruldu"] for b in tools.bulgulari_getir(durum)["eksik_kanit_bulgulari"]):
        _kayit(durum, "hata", "Ajan bazı bulgular için taslak yazmadı; şablon soru eklendi.")
        ozet = (ozet + " " + _sablon_taslaklar(durum)).strip()
    return ozet


def cevabi_isle(durum: VakaDurumu, mesaj_id: str) -> str:
    try:
        ozet = calistir(durum, GOREV_CEVAP.format(mesaj_id=mesaj_id),
                        ["cevabi_oku", "kabul_kaydini_guncelle", "yeniden_hesapla"])
    except LLMHatasi as e:
        _kayit(durum, "hata", f"LLM'e ulaşılamadı, cevap kurala göre işlendi: {e}")
        ozet = ""
    m = tools._mesaj(durum, mesaj_id)
    if m.ajan_yorumu is None:  # model güncellemeyi yapmadıysa güvenli varsayılan: iş sahibinin açık kararı
        karar = {"onay": "onayla", "ret": "reddet"}.get(m.acik_karar, "belirsiz")
        try:
            tools.kabul_kaydini_guncelle(durum, mesaj_id, karar, "Açık onay kutusuna göre işlendi.")
        except tools.AracHatasi as e:
            _kayit(durum, "hata", str(e))
        _kayit(durum, "arac", f"kabul_kaydini_guncelle({karar}) [kural tabanlı]")
    return ozet or (m.sonuc or "")


def _sablon_taslaklar(durum: VakaDurumu) -> str:
    sonuc = tools.bulgulari_getir(durum)
    n = 0
    for b in sonuc["eksik_kanit_bulgulari"]:
        if b["zaten_soruldu"]:
            continue
        tools.mesaj_taslagi_yaz(
            durum,
            b["bulgu_id"],
            f"Merhaba, {b['aciklama']} Bu hizmet gerçekten alındı mı? Lütfen cevabınızla birlikte kararınızı seçin.",
        )
        n += 1
    return f"{n} soru taslağı hazırlandı."
