"""Mutabık — Streamlit arayüzü."""

from __future__ import annotations

import streamlit as st

from mutabik import config

VAKALAR = {
    "vaka1_atlas_netorbit": "Vaka 1 — Atlas Lojistik / NetOrbit Bilişim",
    "vaka2_yildiz_parlak": "Vaka 2 — Yıldız AVM / Parlak Tesis Hizmetleri",
}
ROLLER = ["İş sahibi", "Satın Alma", "Muhasebe"]
SAYFALAR = [
    "Belgeler",
    "Bulgular",
    "Takip",
    "Muhasebe onayı",
    "Tarihler ve çakışmalar",
    "Yenileme",
]

st.set_page_config(page_title="Mutabık", page_icon="🧾", layout="wide")

with st.sidebar:
    st.title("Mutabık")
    st.caption("Yapay zekâ okur ve yorumlar, kod hesaplar, insan onaylar.")
    vaka = st.selectbox("Vaka", list(VAKALAR), format_func=VAKALAR.get)
    rol = st.radio("Rol", ROLLER)
    st.divider()
    st.caption(f"Demo tarihi: {config.demo_today():%d.%m.%Y}")
    st.caption("Önbellekten çalışıyor" if config.use_cache() else "Canlı LLM çağrısı")

st.header(VAKALAR[vaka])

for sekme, ad in zip(st.tabs(SAYFALAR), SAYFALAR):
    with sekme:
        st.info(f"{ad} sayfası yakında.")
