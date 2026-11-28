"""Mutabık — Streamlit arayüzü."""

from __future__ import annotations

import streamlit as st

from mutabik import config, store
from ui import belgeler, bulgular, muhasebe
from ui.ortak import Baglam

VAKALAR = {
    "vaka1_atlas_netorbit": "Vaka 1 — Atlas Lojistik / NetOrbit Bilişim",
    "vaka2_yildiz_parlak": "Vaka 2 — Yıldız AVM / Parlak Tesis Hizmetleri",
}
ROLLER = ["İş sahibi", "Satın Alma", "Muhasebe"]

st.set_page_config(page_title="Mutabık", page_icon="🧾", layout="wide")

with st.sidebar:
    st.title("Mutabık")
    st.caption("Yapay zekâ okur ve yorumlar, kod hesaplar, insan onaylar.")
    kod = st.selectbox("Vaka", list(VAKALAR), format_func=VAKALAR.get)
    rol = st.radio("Rol", ROLLER)
    st.divider()
    st.caption(f"Demo tarihi: {config.demo_today():%d.%m.%Y}")
    st.caption("Önbellekten çalışıyor" if config.use_cache() else "Canlı LLM (önbellek varsa kullanılır)")
    if st.button("Bu vakayı sıfırla"):
        store.sifirla(kod)
        st.session_state.pop(f"durum_{kod}", None)
        st.rerun()

durum = store.yukle(kod)
baglam = Baglam(kod=kod, rol=rol, durum=durum)

st.header(VAKALAR[kod])

sekmeler = st.tabs(["Belgeler", "Bulgular", "Takip", "Muhasebe onayı", "Tarihler ve çakışmalar", "Yenileme"])
with sekmeler[0]:
    belgeler.goster(baglam)
with sekmeler[1]:
    bulgular.goster(baglam)
with sekmeler[2]:
    st.info("Takip ajanı yakında.")
with sekmeler[3]:
    muhasebe.goster(baglam)
with sekmeler[4]:
    st.info("Tarihler ve çakışmalar yakında.")
with sekmeler[5]:
    st.info("Yenileme önerisi yakında.")
