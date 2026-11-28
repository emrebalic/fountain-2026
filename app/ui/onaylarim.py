"""İş sahibi görünümü (mobil tarzı): kendisine gönderilen sorular ve tek dokunuşla açık karar."""

from __future__ import annotations

import streamlit as st

from mutabik import store
from mutabik.agent import runner
from mutabik.engine.money import tl_yaz
from mutabik.portfolio import FATURALAR, KISILER, bulgu_kalemi, cevap_secenekleri, donem_adi

from . import h


def _karsilastirma(d, s, m) -> tuple[str, str, str, str]:
    """Sol (faturada) ve sağ (onaylı kabul) kutularının etiket ve değerleri."""
    k = bulgu_kalemi(m.bulgu_id, s)
    birim = k.birim if k else ""
    if m.bulgu_id.startswith("miktar_farki:") and k:
        return "Faturada", f"{k.faturalanan_miktar} {birim}", "Onaylı kabul", f"{k.onayli_miktar} {birim}"
    b = next((x for x in s.bulgular if x.id == m.bulgu_id), None)
    miktar = b.detay.get("miktar") if b else ""
    kaynak = (m.hedef_kayit or "").casefold()
    if "fiş" in kaynak or "fis" in kaynak:
        return "Saha fişinde (el yazısı)", f"+{miktar} {birim}", "İmza", "Okunaksız"
    return "Doğrulanamayan kayıt", f"+{miktar} {birim}", "Durum", "Onay bekliyor"


def goster(durumlar, sonuclar, kisi) -> None:
    ben = KISILER[kisi]
    bekleyen = [(kod, d, m) for kod, d in durumlar.items() for m in d.mesajlar
                if m.durum == "gonderildi" and m.alici_rol == ben.ad]
    cevaplanan = [(kod, d, m) for kod, d in durumlar.items() for m in d.mesajlar
                  if m.durum == "cevaplandi" and m.alici_rol == ben.ad]

    faturalar = {kod for kod, _, _ in bekleyen}
    if not bekleyen:
        baslik = "Onayınızı bekleyen bir soru yok"
    elif len(faturalar) == 1:
        baslik = "Bir faturada sizin onayınız gerekiyor" if len(bekleyen) == 1 else f"Bir faturada {len(bekleyen)} sorunuz var"
    else:
        baslik = f"{len(faturalar)} faturada sizin onayınız gerekiyor"

    _, orta, _ = st.columns([1, 1.3, 1])
    with orta:
        h.yaz(f'<div style="display:flex;align-items:center;justify-content:space-between;margin:4px 0 10px">'
              f'<div class="m-logo" style="margin:0">Mutabık</div>{h.avatar(kisi, 32)}</div>'
              f'<div class="m-soluk">Merhaba {h.e(ben.ad)}</div>'
              f'<div class="m-h1" style="margin:2px 0 14px">{baslik}</div>')

        for kod, d, m in bekleyen:
            f, s = FATURALAR[kod], sonuclar[kod]
            sol_et, sol_deg, sag_et, sag_deg = _karsilastirma(d, s, m)
            with st.container(key=f"kutu_onay_{kod}_{m.id}"):
                h.yaz(f'<div style="font-weight:600">{h.e(f.tedarikci)}</div>'
                      f'<div class="m-soluk m-kucuk" style="margin-bottom:10px">{h.e(f.hizmet)} · {h.e(donem_adi(d.vaka))} · '
                      f'{h.e(f.fatura_no)}</div>'
                      f'<div style="display:grid;grid-template-columns:1fr 1fr;border:1px solid #E5E7EB;border-radius:6px;margin-bottom:10px">'
                      f'<div style="padding:10px 12px"><div class="m-kucuk" style="color:#B42318">{sol_et}</div>'
                      f'<div class="m-sayi" style="color:#B42318;font-size:20px;font-weight:600">{h.e(sol_deg)}</div></div>'
                      f'<div style="padding:10px 12px;border-left:1px solid #E5E7EB"><div class="m-kucuk m-soluk">{sag_et}</div>'
                      f'<div class="m-sayi" style="font-size:20px;font-weight:600">{h.e(sag_deg)}</div></div></div>'
                      + h.yz_notu(m.soru, "Muhasebeden soru (yapay zekâ taslağı, insan gönderdi)")
                      + f'<div class="m-soluk m-kucuk" style="margin:4px 0 8px">Kaynak: '
                      f'{" · ".join(h.e(h.madde_kisa(k)) for k in m.kaynaklar)}</div>')
                not_ = st.text_input("Not (isteğe bağlı)", key=f"not_{kod}_{m.id}", placeholder="Örn. ek iş için e-posta onayı verdim")
                for (etiket, karar), tip in zip(cevap_secenekleri(m, s), ("primary", "secondary")):
                    if st.button(etiket, type=tip, key=f"{karar}_{kod}_{m.id}", width="stretch"):
                        m.cevap = (etiket + (f". {not_.strip()}" if not_.strip() else "")).strip()
                        m.acik_karar, m.cevaplayan, m.durum = karar, ben.ad, "cevaplandi"
                        runner._kayit(d, "insan", f"{ben.ad} {m.id} mesajını cevapladı (açık karar: {karar}).")
                        with st.spinner("Cevabınız işleniyor, hesap güncelleniyor…"):
                            runner.cevabi_isle(d, m.id)
                        store.kaydet(d)
                        h.bildir("Cevabınız iletildi; hesap güncellendi.")
                        st.rerun()
                st.caption("Cevabınız muhasebeye iletilir, hesap kendiliğinden güncellenir.")
            st.write("")

        for kod, d, m in cevaplanan:
            f, s = FATURALAR[kod], sonuclar[kod]
            h.yaz(f'<div class="m-kutu"><div style="font-weight:600">{h.e(f.tedarikci)} · cevaplandı</div>'
                  f'<div class="m-soluk" style="font-size:13.5px;margin:4px 0">{h.e(m.cevap or "")}</div>'
                  f'<div style="font-size:13.5px">{h.e(m.sonuc or "")}</div>'
                  f'<div class="m-soluk m-kucuk" style="margin-top:6px">Güncel fark: {tl_yaz(s.fark_net)} net</div></div>')
