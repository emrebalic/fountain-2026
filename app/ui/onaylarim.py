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

    _, orta, _ = st.columns([1, 1.25, 1])
    with orta:
        h.yaz(f'<div style="display:flex;align-items:center;justify-content:space-between;margin:6px 2px 14px">'
              f'<div style="display:flex;gap:10px;align-items:center;font-weight:800;font-size:20px">'
              f'<span style="width:30px;height:30px;border-radius:8px;background:#2F6FED;color:#fff;display:flex;align-items:center;justify-content:center">✓</span>Mutabık</div>'
              f'{h.avatar(kisi, 36)}</div>'
              f'<div style="color:#6B7280">Merhaba {h.e(ben.ad)}</div>'
              f'<div style="font-size:26px;font-weight:800;line-height:1.2;margin:4px 0 16px">'
              f'{baslik}</div>')

        for kod, d, m in bekleyen:
            f, s = FATURALAR[kod], sonuclar[kod]
            sol_et, sol_deg, sag_et, sag_deg = _karsilastirma(d, s, m)
            with st.container(key=f"kart_onay_{kod}_{m.id}"):
                h.yaz(f'<div style="display:flex;gap:12px;align-items:center;margin-bottom:12px">{h.logo_kutu(f.kisa, f.renk, 40)}'
                      f'<div><div style="font-weight:700">{h.e(f.tedarikci)}</div><div style="color:#6B7280;font-size:13px">{h.e(f.hizmet)} · {h.e(donem_adi(d.vaka))}</div></div></div>'
                      f'<div style="display:flex;gap:10px;margin-bottom:12px">'
                      f'<div style="flex:1;background:#FDECEC;border-radius:12px;padding:10px 14px"><div style="color:#C92A2A;font-size:13px">{sol_et}</div>'
                      f'<div style="color:#C92A2A;font-size:24px;font-weight:800">{h.e(sol_deg)}</div></div>'
                      f'<div style="flex:1;background:#F3F5F9;border-radius:12px;padding:10px 14px"><div style="color:#6B7280;font-size:13px">{sag_et}</div>'
                      f'<div style="font-size:24px;font-weight:800">{h.e(sag_deg)}</div></div></div>'
                      f'<div style="background:#EFEDFD;border-radius:12px;padding:12px 14px;color:#2A2350">{h.e(m.soru)}</div>'
                      f'<div style="color:#2457C5;font-size:13px;font-weight:600;margin-top:8px">Kaynak: '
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
                        h.bildir("Cevabınız iletildi; hesap güncellendi. Teşekkürler!")
                        st.rerun()
                st.caption("Cevabınız muhasebeye iletilir, hesap kendiliğinden güncellenir.")

        for kod, d, m in cevaplanan:
            f, s = FATURALAR[kod], sonuclar[kod]
            h.yaz(f'<div class="m-kart"><div style="font-weight:700">{h.e(f.tedarikci)} · cevaplandı</div>'
                  f'<div style="color:#6B7280;font-size:14px;margin:4px 0">{h.e(m.cevap or "")}</div>'
                  f'<div style="font-size:14px">{h.e(m.sonuc or "")}</div>'
                  f'<div style="font-size:13px;color:#6B7280;margin-top:6px">Güncel fark: {tl_yaz(s.fark_net)} net</div></div>')
