"""İlişki haritası: proje → tedarikçi → sözleşme → belgeler (bulgunun hangi belgeden geldiği zinciri)."""

from __future__ import annotations

import streamlit as st

from mutabik.portfolio import FATURALAR, KISILER, PROJELER, belgeler

from . import h, nav, ortak


def goster(durumlar, sonuclar) -> None:
    toplam_belge = sum(len(belgeler(k)) for k in FATURALAR)
    kisiler = {k for p in PROJELER.values() for k in p.ekip}
    h.sayfa_basi(f"{len(PROJELER)} proje · {len(kisiler)} kişi · {len(FATURALAR)} tedarikçi · {toplam_belge} belge",
                 "İlişki haritası",
                 "Her bulgu bu zincir üzerinden kaynağına bağlanır: proje, tedarikçi, sözleşme ve yapay zekânın okuduğu belge.")
    for pkod, p in PROJELER.items():
        kodlar = [k for k, f in FATURALAR.items() if f.proje == pkod]
        if not kodlar:
            continue
        ekip = ", ".join(KISILER[k].ad for k in p.ekip)
        h.yaz(f'<div class="m-bolum"><b><i style="width:8px;height:8px;border-radius:2px;display:inline-block;'
              f'background:{p.renk};margin-right:8px"></i>{h.e(p.ad)}</b><span>{h.e(p.aciklama)} · ekip: {h.e(ekip)}</span></div>')
        satirlar = []
        for kod in kodlar:
            f, d, s = FATURALAR[kod], durumlar[kod], sonuclar[kod]
            metin, ton = ortak.sozlesme_durumu(d, s)
            bl = belgeler(kod)
            satirlar.append((kod, [
                nav.linkci("tedarikciler", f.tedarikci, t=kod),
                h.ikili(h.e(f.hizmet), f"temsilci {h.e(KISILER[f.tedarikci_kisi].ad)}"),
                nav.linkci("sozlesmeler", f.sozlesme_no, f=kod),
                h.etiket(metin, ton),
                h.ikili(f"{len(bl)} belge", h.e(", ".join(b.ad for b in bl))),
            ]))
        h.satir_tablosu(f"harita_{pkod}", [("Tedarikçi", 1.4, "sol"), ("Hizmet", 1.4, "sol"), ("Sözleşme", 1.2, "sol"),
                                           ("Durum", 1.4, "sol"), ("Belgeler", 3.2, "sol")], satirlar)
    st.caption("Belgeleri açmak için tedarikçi veya sözleşme sayfasındaki Belgeler bölümünü kullanın.")
