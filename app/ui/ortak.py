"""Sayfaların ortak bağlamı ve yardımcıları."""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd
import streamlit as st

from mutabik import config, store
from mutabik.engine.money import tl_yaz, yuzde_yaz
from mutabik.engine.summary import VakaSonucu, vaka_hesapla
from mutabik.explain import aciklama_yaz
from mutabik.models import Bulgu

SARI = "background-color: #FFF3BF"


@dataclass
class Baglam:
    kod: str
    rol: str
    durum: store.VakaDurumu

    @property
    def vaka(self):
        return self.durum.vaka

    def kaydet(self) -> None:
        store.kaydet(self.durum)

    def sonuc(self) -> VakaSonucu | None:
        if self.durum.vaka is None:
            return None
        return vaka_hesapla(self.durum.vaka, config.demo_today())


def vaka_yuklu_degil() -> None:
    st.info("Bu vaka için henüz belge okunmadı. **Belgeler** sekmesinden demo belgelerini yükleyin.")


def tablo(satirlar: list[dict], belirsiz_sutunu: str | None = "Durum", **kw) -> None:
    if not satirlar:
        st.caption("Kayıt yok.")
        return
    df = pd.DataFrame(satirlar)
    if belirsiz_sutunu and belirsiz_sutunu in df.columns:
        stil = df.style.apply(
            lambda r: [SARI if str(r[belirsiz_sutunu]).startswith("Belirsiz") else "" for _ in r], axis=1
        )
        st.dataframe(stil, hide_index=True, width="stretch", **kw)
    else:
        st.dataframe(df, hide_index=True, width="stretch", **kw)


def guven_yaz(guven: float) -> str:
    return f"{guven:.2f}"


def durum_yaz(kayit) -> str:
    if getattr(kayit, "insan_onayi", False):
        return f"Onaylandı ({kayit.onaylayan})"
    return "Belirsiz — insan onayı bekliyor" if kayit.belirsiz else "Net"


def bulgu_aciklamasi(b: Bulgu, baglam: Baglam) -> str:
    """LLM açıklaması (bir kez üretilip vaka durumunda saklanır); olmazsa motorun metni."""
    anahtar = f"{b.id}|{b.tutar_net}|{b.aciklama}"
    if anahtar not in baglam.durum.aciklamalar:
        metin, _ = aciklama_yaz(b)
        baglam.durum.aciklamalar[anahtar] = metin
        baglam.kaydet()
    return baglam.durum.aciklamalar[anahtar]


def para(x) -> str:
    return tl_yaz(x)


def yuzde(x) -> str:
    return "—" if x is None else yuzde_yaz(x)
