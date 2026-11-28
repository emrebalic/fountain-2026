"""HTML ve stil yardımcıları (tasarım dili: beyaz kartlar, yumuşak renkli etiketler, avatarlar)."""

from __future__ import annotations

import html as _html
import re
from urllib.parse import urlencode

import streamlit as st

from mutabik.portfolio import KISILER, PROJELER

TONLAR = {
    "kirmizi": ("#C92A2A", "#FDECEC"),
    "yesil": ("#1B7F55", "#E6F6EE"),
    "amber": ("#B35C00", "#FFF1DC"),
    "mor": ("#5B4BC4", "#EFEDFD"),
    "mavi": ("#2457C5", "#E8F0FE"),
    "gri": ("#4B5563", "#EEF0F4"),
}

CSS = """
<style>
@import url("https://fonts.googleapis.com/css2?family=Fraunces:opsz,wght@9..144,700&display=swap");
:root{--bg:#F5F6FA;--kart:#FFFFFF;--cizgi:#E7E9F0;--yazi:#1C2130;--soluk:#6B7280;--ana:#2F6FED;}
html, body, [class*="css"], .stApp {font-family: "Inter","Segoe UI",system-ui,-apple-system,sans-serif;}
.stApp {background: var(--bg);}
header[data-testid="stHeader"]{display:none;}
#MainMenu, footer, [data-testid="stToolbar"], [data-testid="stDecoration"]{display:none;}
.block-container{padding-top:1.1rem;padding-bottom:3rem;max-width:1420px;}
[data-testid="stSidebar"]{background:#fff;border-right:1px solid var(--cizgi);min-width:262px;max-width:262px;}
[data-testid="stSidebar"] .block-container, [data-testid="stSidebarContent"]{padding-top:.6rem;}
[data-testid="stSidebarHeader"]{display:none;}
a.m-link, a.m-link:hover{text-decoration:none;color:inherit;}
.m-logo,.m-marka{font-family:"Fraunces","Georgia","Times New Roman",serif !important;font-weight:700;letter-spacing:-0.01em;color:var(--yazi);}
.m-logo{font-size:26px;margin:6px 4px 18px;}
.m-marka{font-size:24px;}
.m-org{display:flex;align-items:center;gap:10px;margin:0 4px 14px;}
.m-org .ad{font-weight:700;color:var(--yazi);line-height:1.1;} .m-org .alt{font-size:12.5px;color:var(--soluk);}
.m-nav{display:flex;align-items:center;gap:12px;padding:10px 12px;border-radius:10px;color:#374151;font-weight:500;margin-bottom:3px;font-size:15px;}
.m-nav:hover{background:#F3F5F9;}
.m-nav.aktif{background:#E8F0FE;color:var(--ana);font-weight:600;}
.m-nav .ikon{width:20px;text-align:center;opacity:.85;}
.m-nav .rozet{margin-left:auto;font-size:12px;font-weight:700;border-radius:8px;padding:1px 8px;}
.m-baslik-kucuk{font-size:11.5px;font-weight:700;letter-spacing:.06em;color:#8A90A0;margin:22px 12px 8px;}
.m-proje{display:flex;align-items:center;gap:10px;padding:8px 12px;color:#374151;font-weight:500;font-size:14.5px;}
.m-proje .nokta{width:9px;height:9px;border-radius:3px;}
.m-proje .ekip{margin-left:auto;display:flex;}
.m-av{display:inline-flex;align-items:center;justify-content:center;border-radius:50%;font-weight:700;border:2px solid #fff;flex-shrink:0;}
.m-ekip .m-av{margin-left:-7px;}
.m-ust-ara{background:#fff;border:1px solid var(--cizgi);border-radius:22px;padding:9px 16px;color:#9AA1AE;font-size:14.5px;}
.m-kirinti{color:var(--soluk);font-size:14px;margin-bottom:2px;}
.m-kirinti a{color:var(--soluk);}
.m-h1{font-size:30px;font-weight:800;color:var(--yazi);margin:0 0 6px;display:flex;align-items:center;gap:14px;flex-wrap:wrap;}
.m-alt{color:var(--soluk);font-size:15px;margin-bottom:14px;}
.m-kart{background:var(--kart);border:1px solid var(--cizgi);border-radius:16px;padding:18px 20px;margin-bottom:14px;}
.m-kart h3{font-size:18px;font-weight:700;margin:0 0 12px;color:var(--yazi);}
.m-pill{display:inline-flex;align-items:center;gap:6px;border-radius:8px;padding:3px 10px;font-size:13px;font-weight:600;white-space:nowrap;}
.m-durum{font-size:13px;font-weight:700;letter-spacing:.03em;border-radius:8px;padding:4px 10px;}
.m-metrik{background:#fff;border:1px solid var(--cizgi);border-radius:16px;padding:16px 20px;height:100%;}
.m-metrik .et{font-size:14px;color:var(--soluk);} .m-metrik .deg{font-size:28px;font-weight:800;color:var(--yazi);margin-top:2px;}
.m-metrik .alt{font-size:13px;color:var(--soluk);}
.m-metrik.kirmizi{background:#FDECEC;border-color:#FBD5D5;} .m-metrik.kirmizi .et,.m-metrik.kirmizi .deg,.m-metrik.kirmizi .alt{color:#C92A2A;}
.m-ozet{display:flex;align-items:center;gap:16px;background:#fff;border:1px solid var(--cizgi);border-radius:16px;padding:16px 20px;}
.m-ozet .sayi{min-width:44px;height:44px;border-radius:10px;display:flex;align-items:center;justify-content:center;font-weight:800;font-size:20px;}
.m-ozet.kirmizi{background:#FDECEC;border-color:#FBD5D5;}
.m-kolon{background:#EDEFF4;border-radius:16px;padding:14px 12px;min-height:120px;}
.m-kolon .bas{display:flex;justify-content:space-between;font-weight:700;color:#374151;margin:2px 6px 12px;font-size:15px;}
.m-fkart{display:block;background:#fff;border:1px solid var(--cizgi);border-radius:14px;padding:14px 16px;margin-bottom:12px;transition:box-shadow .15s;}
.m-fkart:hover{box-shadow:0 4px 16px rgba(20,30,60,.08);}
.m-fkart .ust{display:flex;gap:12px;align-items:center;}
.m-fkart .logo{width:38px;height:38px;border-radius:10px;display:flex;align-items:center;justify-content:center;font-weight:800;font-size:14px;}
.m-fkart .ad{font-weight:700;color:var(--yazi);} .m-fkart .alt{font-size:13px;color:var(--soluk);}
.m-fkart .etiketler{display:flex;gap:6px;flex-wrap:wrap;margin:12px 0 8px;}
.m-fkart .alt-satir{display:flex;justify-content:space-between;align-items:center;gap:8px;font-size:13px;color:var(--soluk);white-space:nowrap;}
.m-fkart .alt-satir span{overflow:hidden;text-overflow:ellipsis;}
.m-ozet{color:var(--yazi);font-size:15.5px;}
.stTextInput input{background:#fff;border-radius:22px;border:1px solid var(--cizgi);color:var(--yazi);}
.stTextInput [data-baseweb="input"]{background:#fff;border-radius:22px;border:none;}
.m-bulgu{display:flex;gap:14px;background:#F8F9FB;border-radius:12px;padding:14px 16px;margin-bottom:10px;}
.m-bulgu .ikon{width:34px;height:34px;border-radius:9px;display:flex;align-items:center;justify-content:center;font-weight:800;flex-shrink:0;}
.m-bulgu .gov{flex:1;} .m-bulgu .bas{display:flex;justify-content:space-between;gap:10px;font-weight:700;color:var(--yazi);}
.m-bulgu .aci{color:#374151;margin:4px 0 8px;font-size:14.5px;} .m-bulgu .yz{color:#5B6170;font-size:13.5px;margin:6px 0 8px;border-left:3px solid #D9DEF0;padding-left:10px;}
.m-hesap{display:flex;justify-content:space-between;padding:9px 0;border-bottom:1px solid #F0F1F5;font-size:15px;}
.m-hesap .tut{font-family:"JetBrains Mono","Consolas",monospace;}
.m-hesap.toplam{background:#F3F5F9;border-radius:10px;padding:12px 14px;border:none;font-weight:700;margin-top:8px;}
.m-adim{display:flex;gap:10px;background:#fff;border:1px solid var(--cizgi);border-radius:18px;padding:8px;}
.m-adim div{flex:1;border-radius:12px;padding:10px 14px;font-weight:600;display:flex;align-items:center;gap:10px;}
.m-adim .ok{background:#E6F6EE;color:#1B7F55;} .m-adim .sira{background:#E8F0FE;color:var(--ana);} .m-adim .bekle{background:#F3F4F6;color:#9CA3AF;}
.m-adim .daire{width:24px;height:24px;border-radius:50%;display:flex;align-items:center;justify-content:center;color:#fff;font-size:13px;}
.m-belge{display:flex;align-items:center;gap:12px;background:#F8F9FB;border-radius:12px;padding:11px 14px;margin-bottom:8px;}
.m-belge .tur{width:38px;height:38px;border-radius:9px;display:flex;align-items:center;justify-content:center;font-size:11.5px;font-weight:800;}
.m-belge .ad{font-weight:600;color:var(--yazi);} .m-belge .alt{font-size:13px;color:var(--soluk);}
.m-belge .sag{margin-left:auto;}
.m-kural{background:#fff;border:1px solid var(--cizgi);border-radius:16px;padding:16px 18px;height:100%;}
.m-kural.belirsiz{background:#FFF8E1;border-color:#F5D77A;}
.m-kural .ne{color:var(--soluk);font-size:14px;margin-top:10px;} .m-kural .deg{font-weight:800;font-size:19px;color:var(--yazi);margin-top:2px;}
.m-kural .guv{font-size:12px;color:#9AA1AE;margin-top:6px;}
.m-cakisma{background:#FFF4E5;border:1px solid #F8DDB3;border-radius:16px;padding:18px 20px;margin:6px 0 16px;}
.m-cakisma .taraf{background:#FFFAF2;border-radius:12px;padding:12px 16px;}
.m-cakisma .taraf.gecerli{background:#fff;border:2px solid #F0A43A;}
.m-uyari{background:#FFF4E5;border:1px solid #F8DDB3;border-radius:16px;padding:16px 18px;display:flex;gap:14px;align-items:center;margin-bottom:14px;}
.m-gun{min-width:58px;background:#fff;border-radius:12px;text-align:center;padding:8px 6px;color:#B35C00;}
.m-gun .s{font-size:26px;font-weight:800;line-height:1;} .m-gun .y{font-size:12px;}
.m-acil{background:#fff;border:2px solid #F0A43A;border-radius:18px;padding:22px 24px;margin-bottom:18px;}
.m-acil .gunkutu{min-width:96px;height:96px;background:#FFF1DC;border-radius:16px;display:flex;flex-direction:column;align-items:center;justify-content:center;color:#B35C00;}
.m-acil .gunkutu .s{font-size:40px;font-weight:800;line-height:1;}
.m-bilgi{border-radius:12px;padding:12px 16px;background:#F8F9FB;height:100%;}
.m-bilgi .et{font-size:13px;color:var(--soluk);} .m-bilgi .deg{font-weight:700;color:var(--yazi);}
.m-bilgi.kirmizi{background:#FDECEC;} .m-bilgi.kirmizi .et,.m-bilgi.kirmizi .deg{color:#C92A2A;}
.m-oneri{background:#EFEDFD;color:#3B2F99;border-radius:12px;padding:12px 16px;margin:14px 0;}
.m-tarihkutu{min-width:58px;height:60px;border-radius:12px;background:#E8F0FE;color:var(--ana);display:flex;flex-direction:column;align-items:center;justify-content:center;font-weight:800;}
.m-tarihkutu .g{font-size:22px;line-height:1;} .m-tarihkutu .a{font-size:12px;font-weight:600;}
.m-tkart{background:#fff;border:1px solid var(--cizgi);border-radius:16px;padding:18px 20px;margin-bottom:16px;}
.m-bar{height:8px;background:#EEF0F4;border-radius:6px;overflow:hidden;margin:6px 0 14px;} .m-bar div{height:100%;border-radius:6px;}
.m-takvim{display:grid;grid-template-columns:repeat(7,1fr);gap:8px;}
.m-takvim .g{background:#F8F9FB;border-radius:10px;min-height:104px;padding:8px 9px;font-size:14px;font-weight:600;color:#374151;}
.m-takvim .g.disari{color:#C0C4CC;background:#FBFBFD;} .m-takvim .g.bugun{outline:2px solid var(--ana);}
.m-takvim .gb{font-size:13px;color:var(--soluk);font-weight:600;padding:0 4px;}
.m-olay{font-size:12.5px;font-weight:600;border-radius:8px;padding:5px 8px;margin-top:6px;line-height:1.25;}
.m-harita{display:grid;grid-template-columns:1fr 1.15fr 1fr 1.1fr;gap:26px;align-items:center;border-radius:18px;padding:22px;margin-bottom:16px;}
.m-hkutu{background:#fff;border:2px solid;border-radius:16px;padding:14px 16px;position:relative;}
.m-hkutu.dolu{color:#fff;border:none;}
.m-ok{position:relative;} .m-ok:after{content:"→";position:absolute;right:-22px;top:50%;transform:translateY(-50%);color:#9AA1AE;font-size:20px;}
.m-mobil{max-width:430px;margin:10px auto;background:#F2F4F8;border-radius:28px;padding:22px 20px;border:1px solid var(--cizgi);}
div[class*="st-key-kart"]{background:#fff;border:1px solid var(--cizgi);border-radius:16px;padding:18px 20px;}
.stButton>button{border-radius:12px;font-weight:600;min-height:44px;border:1px solid var(--cizgi);}
.stButton>button[kind="primary"]{background:var(--ana);border-color:var(--ana);}
.stButton>button[kind="secondary"]{background:#F1F3F7;border-color:#F1F3F7;color:#1C2130;}
.st-key-kisi_secici [data-testid="stPopover"] button{border-radius:50%;}
</style>
"""


def css() -> None:
    st.markdown(CSS, unsafe_allow_html=True)


def bildir(metin: str, ikon: str = "✅") -> None:
    """İşlem sonrası kısa bildirim; st.rerun() sonrasında da gösterilir."""
    st.session_state.setdefault("_bildirimler", []).append((metin, ikon))


def bildirimleri_goster() -> None:
    for metin, ikon in st.session_state.pop("_bildirimler", []):
        st.toast(metin, icon=ikon)


def tek(s: str) -> str:
    """Markdown'ın girintili satırları kod bloğu sanmaması için HTML'i tek satıra indirir."""
    return re.sub(r"\n\s*", "", s.strip())


def yaz(s: str) -> None:
    st.markdown(tek(s), unsafe_allow_html=True)


def e(x) -> str:
    return _html.escape(str(x))


def link(**params) -> str:
    """Kişi (k) parametresini koruyarak uygulama içi bağlantı."""
    q = dict(params)
    q.setdefault("k", st.query_params.get("k", "AA"))
    return "?" + urlencode({k: v for k, v in q.items() if v is not None})


def pill(metin: str, ton: str = "gri") -> str:
    fg, bg = TONLAR[ton]
    return f'<span class="m-pill" style="color:{fg};background:{bg}">{e(metin)}</span>'


def durum_etiketi(metin: str, ton: str) -> str:
    fg, bg = TONLAR[ton]
    return f'<span class="m-durum" style="color:{fg};background:{bg}">{e(metin)}</span>'


def avatar(kod: str, boyut: int = 30, beyaz: bool = False) -> str:
    k = KISILER.get(kod)
    renk = k.renk if k else "#6B7280"
    ad = k.ad if k else kod
    zemin = "#fff" if beyaz else f"{renk}1A"
    return (f'<span class="m-av" title="{e(ad)}" style="width:{boyut}px;height:{boyut}px;font-size:{int(boyut*0.38)}px;'
            f'background:{zemin};color:{renk}">{e(kod)}</span>')


def ekip(kodlar, boyut: int = 28, beyaz: bool = False) -> str:
    return ('<span class="m-ekip" style="display:inline-flex;padding-left:7px">'
            + "".join(avatar(k, boyut, beyaz) for k in kodlar) + "</span>")


def proje_cipi(proje_kod: str) -> str:
    p = PROJELER[proje_kod]
    return (f'<span class="m-pill" style="background:#E8F0FE;color:#2457C5;font-size:14px;padding:5px 12px">'
            f'<span style="width:9px;height:9px;border-radius:3px;background:{p.renk};display:inline-block"></span>{e(p.ad)}</span>')


def logo_kutu(kisa: str, renk: str, boyut: int = 38) -> str:
    return (f'<div class="logo" style="width:{boyut}px;height:{boyut}px;background:{renk}1A;color:{renk};border-radius:10px;'
            f'display:flex;align-items:center;justify-content:center;font-weight:800">{e(kisa)}</div>')


def madde_kisa(kaynak: str) -> str:
    """'Ana sözleşme, Madde 7.1 ve 7.2' → 'md. 7.1'; 'Ek Protokol 2, Madde 1' → 'EP2 md. 1'."""
    m = re.search(r"Madde\s*([\d.]+)", kaynak)
    ep = re.search(r"Ek Protokol\s*(\d+)", kaynak)
    if m:
        return (f"EP{ep.group(1)} " if ep else "") + f"md. {m.group(1).rstrip('.')}"
    return kaynak.split(",")[0][:28]
