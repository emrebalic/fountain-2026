"""Sayfa kaydı ve uygulama içi bağlantılar.

Gezinme Streamlit'in kendi mekanizmasıyla (st.navigation + st.page_link) yapılır: tıklamada sayfa baştan
yüklenmez, oturum ve arama kutusu korunur. Kullanıcı (k) her bağlantıda taşınır ki adres paylaşılabilsin.
"""

from __future__ import annotations

import streamlit as st

from mutabik.portfolio import MUHASEBE


# Ayrıntı sayfaları ayrı sayfadır: Streamlit aynı sayfaya farklı parametreyle gidişte parametreyi adres
# çubuğuna yazmıyor, bir sonraki etkileşimde de kaybediyor. Liste → ayrıntı geçişi bu yüzden sayfalar arasıdır.
DETAY = {("faturalar", "f"): "fatura", ("sozlesmeler", "f"): "sozlesme", ("tedarikciler", "t"): "tedarikci"}
UST_SAYFA = {"fatura": "faturalar", "yeni": "faturalar", "sozlesme": "sozlesmeler", "tedarikci": "tedarikciler",
             "yenileme": "tedarikciler"}


def _hedef(anahtar: str, params: dict) -> str:
    for (liste, param), detay in DETAY.items():
        if anahtar == liste and params.get(param):
            return detay
    return anahtar


def kaydet(sayfalar: dict) -> None:
    st.session_state["_sayfalar"] = sayfalar


def sayfa(anahtar: str):
    return st.session_state["_sayfalar"][anahtar]


def kisi() -> str:
    return st.session_state.get("kisi", MUHASEBE)


def parametreler(**params) -> dict:
    q = {k: str(v) for k, v in params.items() if v is not None}
    q.setdefault("k", kisi())
    return q


def link(anahtar: str, etiket: str, *, help: str | None = None, icon: str | None = None,
         icon_position: str = "left", **params) -> None:
    st.page_link(sayfa(_hedef(anahtar, params)), label=etiket, query_params=parametreler(**params), help=help, icon=icon,
                 icon_position=icon_position)


def linkci(anahtar: str, etiket: str, **params):
    """Tablo hücresi olarak kullanılacak bağlantı: mavi ve sağında '›' ile (tıklanabilir olduğu belli olsun)."""
    return lambda: link(anahtar, etiket, icon=":material/chevron_right:", icon_position="right", **params)


def git(anahtar: str, **params) -> None:
    st.switch_page(sayfa(_hedef(anahtar, params)), query_params=parametreler(**params))
