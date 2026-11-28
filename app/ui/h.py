"""Tasarım sistemi: renkler, CSS ve küçük HTML yardımcıları.

Dil: Linear tabanlı, Stripe dokunuşlu sade arayüz. Beyaz ve çok açık gri zemin, koyu lacivert ana renk,
mor yalnızca yapay zekâ çıktıları için. Durum renkleri: kırmızı kritik (30 gün içinde son tarih, SLA ihlali),
turuncu uyarı (faturada fark, inceleme, çakışma, 90 gün içinde son tarih), mavi beklemede (insan cevabı / onayı),
yeşil onaylı / uyumlu.
Tablolar sık satırlı, rakamlar sağa hizalı ve eşit genişlikli; köşeler 6 px.
"""

from __future__ import annotations

import html as _html
import re
from decimal import Decimal

import streamlit as st

from mutabik.engine.money import tl_yaz
from mutabik.portfolio import KISILER

# (yazı, zemin, nokta)
TONLAR = {
    "risk": ("#B42318", "#FEF3F2", "#D92D20"),
    "yakin": ("#B54708", "#FFFAEB", "#F79009"),
    "ok": ("#067647", "#ECFDF3", "#17B26A"),
    "bekle": ("#175CD3", "#EFF8FF", "#2E90FA"),
    "yz": ("#5925DC", "#F4F3FF", "#7A5AF8"),
    "ana": ("#1E2A4F", "#EEF1F8", "#1E2A4F"),
    "gri": ("#475467", "#F2F4F7", "#98A2B3"),
}

CSS = """
<style>
@import url("https://fonts.googleapis.com/css2?family=Manrope:wght@800&display=swap");
:root{--zemin:#FFFFFF;--yuzey:#F7F8FA;--cizgi:#E5E7EB;--cizgi-a:#EEF0F3;--yazi:#111827;--soluk:#6B7280;--silik:#9CA3AF;
--ana:#1E2A4F;--ana-a:#EEF1F8;--yz:#6E56CF;--yz-a:#F6F4FE;--risk:#D92D20;--yakin:#DC6803;--ok:#067647;}
/* Zemin: logodaki lacivert (#1E3F8A) ve morun (#635BFF) çok soluk tonlarıyla köşelerden yumuşak geçiş */
.stApp{background:
  radial-gradient(900px 520px at 0% 0%, rgba(30,63,138,.075), transparent 70%),
  radial-gradient(1000px 560px at 100% 0%, rgba(99,91,255,.08), transparent 70%),
  radial-gradient(900px 600px at 100% 100%, rgba(99,91,255,.035), transparent 70%),
  linear-gradient(180deg, #F8FAFF 0%, #FCFCFF 45%, #FFFFFF 100%);background-attachment:fixed;}
[data-testid="stMain"],[data-testid="stHeader"]{background:transparent;}
/* Streamlit, paragraf boşluğunu telafi için her markdown bloğuna negatif alt boşluk verir. Paragrafsız HTML
   bloklarımızda bu, yazının satır / kutu çizgisinin dışına taşmasına yol açar; orada kapatılır. */
[data-testid="stMarkdownContainer"]:not(:has(p)){margin-bottom:0 !important;}
header[data-testid="stHeader"]{display:none;}
#MainMenu, footer, [data-testid="stToolbar"], [data-testid="stDecoration"]{display:none;}
.block-container{padding-top:1rem;padding-bottom:3rem;max-width:1440px;}
[data-testid="stSidebar"]{border-right:1px solid rgba(30,63,138,.08);min-width:236px;max-width:236px;background:rgba(247,248,252,.72) !important;backdrop-filter:blur(6px);}
[data-testid="stSidebar"] > div{background:transparent !important;}
[data-testid="stSidebarContent"]{padding-top:.4rem;}
[data-testid="stSidebarHeader"]{display:none;}
.st-key-menu [data-testid="stVerticalBlock"],.st-key-menu{gap:2px !important;}

/* Sol menü (Linear tarzı kompakt) */
/* Logo: assets/logo.svg ile aynı (Manrope 800, #1E3F8A, nokta #635BFF, harf aralığı -3.5/68) */
.m-logo{font-family:Manrope,Arial,sans-serif;font-weight:800;font-size:26px;line-height:1.1;letter-spacing:-0.0515em;color:#1E3F8A;margin:4px 8px 2px;}
.m-logo span{color:#635BFF;font-size:1.42em;line-height:0;margin-left:1px;}
.m-org{font-size:12.5px;color:var(--soluk);margin:0 8px 14px;}
.m-menu-bas{font-size:11.5px;font-weight:600;color:var(--silik);margin:16px 8px 4px;}
[data-testid="stSidebar"] [data-testid="stPageLink"] a{padding:4px 8px;border-radius:6px;min-height:30px;}
[data-testid="stSidebar"] [data-testid="stPageLink"] a span{font-size:13.5px;color:#374151;font-weight:500;}
[data-testid="stSidebar"] [data-testid="stPageLink"] a:hover{background:#ECEEF2;}
[data-testid="stSidebar"] [data-testid="stPageLink"] a[aria-current="page"],
[data-testid="stSidebar"] [data-testid="stPageLink"] a[data-active="true"]{background:#E8EBF2;}
[data-testid="stSidebar"] [data-testid="stPageLink"] a[aria-current="page"] span{color:var(--ana);font-weight:600;}
[data-testid="stSidebar"] [data-testid="stPageLink"] a::after{margin-left:auto;font-size:12px;font-weight:600;color:var(--soluk);}
.m-proje{display:flex;align-items:center;gap:8px;padding:3px 8px;color:#374151;font-size:13px;}
.m-proje i{width:8px;height:8px;border-radius:2px;display:inline-block;}

/* Sayfa başlığı */
.m-kirinti{color:var(--soluk);font-size:12.5px;margin-bottom:2px;}
.m-h1{font-size:22px;font-weight:600;color:var(--yazi);margin:0 0 2px;letter-spacing:-.01em;display:flex;align-items:center;gap:10px;flex-wrap:wrap;}
.m-alt{color:var(--soluk);font-size:13.5px;margin-bottom:12px;}

/* İstatistik şeridi (Stripe) */
.m-serit{display:grid;border:1px solid var(--cizgi);border-radius:6px;margin:8px 0 18px;background:#fff;}
.m-serit>div{padding:12px 16px;border-left:1px solid var(--cizgi);}
.m-serit>div:first-child{border-left:none;}
.m-serit .et{font-size:12.5px;color:var(--soluk);font-weight:500;}
.m-serit .deg{font-size:21px;font-weight:600;color:var(--yazi);margin-top:2px;font-variant-numeric:tabular-nums;letter-spacing:-.01em;}
.m-serit .alt{font-size:12px;color:var(--silik);margin-top:1px;}

/* Bölüm başlığı */
.m-bolum{display:flex;align-items:baseline;justify-content:space-between;gap:10px;margin:18px 0 6px;}
.m-bolum b{font-size:14px;font-weight:600;color:var(--yazi);}
.m-bolum span{font-size:12.5px;color:var(--soluk);}

/* HTML tablo */
.m-tablo{width:100%;border-collapse:collapse;font-size:13.5px;}
.m-tablo th{font-size:12px;font-weight:500;color:var(--soluk);text-align:left;padding:7px 10px;border-bottom:1px solid var(--cizgi);background:var(--yuzey);white-space:nowrap;}
.m-tablo td{padding:8px 10px;border-bottom:1px solid var(--cizgi-a);color:var(--yazi);vertical-align:middle;overflow-wrap:break-word;}
.m-kir{overflow-wrap:anywhere;}
.m-tablo tr:last-child td{border-bottom:none;}
.m-tablo .sag,.m-th.sag{text-align:right;overflow-wrap:normal;white-space:nowrap;}
.m-tablo tr.belirsiz td{background:#FFFAEB;}
.m-tablo tr.gecersiz td{color:var(--silik);}
.m-cerceve{border:1px solid var(--cizgi);border-radius:6px;overflow:hidden;background:#fff;}
.m-sayi,.m-tablo .sag{font-variant-numeric:tabular-nums;font-feature-settings:"tnum";}
.m-soluk{color:var(--soluk);} .m-kucuk{font-size:12.5px;}

/* Etkileşimli satır tablosu (st.container + st.columns) */
div[class*="st-key-tbas_"]{background:var(--yuzey);border:1px solid var(--cizgi);border-radius:6px 6px 0 0;padding:0 8px;}
div[class*="st-key-tsat_"]{border:1px solid var(--cizgi);border-top:none;padding:0 8px;background:#fff;}
div[class*="st-key-tsat_"]:hover{background:#FAFBFC;}
div[class*="tsat_tson_"]{border-radius:0 0 6px 6px;}
div[class*="st-key-tgrup_"]{border:1px solid var(--cizgi);border-top:none;padding:6px 10px;background:var(--yuzey);}
div[class*="st-key-tsat_"] [data-testid="stHorizontalBlock"],div[class*="st-key-tbas_"] [data-testid="stHorizontalBlock"]{gap:.6rem;}
div[class*="st-key-tsat_"] [data-testid="stMarkdownContainer"] p{margin:0;}
.m-th{font-size:12px;font-weight:500;color:var(--soluk);padding:7px 0;white-space:nowrap;}
.m-td{font-size:13.5px;color:var(--yazi);padding:7px 0;line-height:1.35;}
.m-td.sag{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap;}
.m-sayi{white-space:nowrap;}
.m-ikincil{display:block;font-size:12px;color:var(--soluk);font-weight:400;}
.m-tek{white-space:nowrap;overflow:hidden;text-overflow:ellipsis;}
div[class*="st-key-tsat_"] [data-testid="stPageLink"] a{padding:6px 0;min-height:0;background:none !important;}
/* Tablodaki bağlantılar: logo mavisi ve sağda '›' (tıklanabilir olduğu belli olsun); alt çizgi yok */
div[class*="st-key-tsat_"] [data-testid="stPageLink"] a{gap:2px;}
div[class*="st-key-tsat_"] [data-testid="stPageLink"] a span{white-space:normal;overflow:visible;text-overflow:clip;line-height:1.3;}
div[class*="st-key-tsat_"] [data-testid="stPageLink"] a p{font-size:13.5px;font-weight:600;color:#1E3F8A;text-decoration:none;}
div[class*="st-key-tsat_"] [data-testid="stPageLink"] a:hover p{color:#142B63;}
div[class*="st-key-tsat_"] [data-testid="stPageLink"] a [data-testid="stIconMaterial"]{color:#1E3F8A;font-size:18px;opacity:.75;}
div[class*="st-key-tsat_"] [data-testid="stPageLink"] a:hover [data-testid="stIconMaterial"]{opacity:1;}
div[class*="st-key-tsat_"] .stButton>button{min-height:28px;padding:2px 10px;font-size:12.5px;}

/* Etiketler */
.m-etiket{display:inline-flex;align-items:center;gap:6px;font-size:12.5px;font-weight:500;white-space:nowrap;max-width:100%;
  border:1px solid var(--cizgi);border-radius:5px;padding:1px 7px;background:#fff;color:#344054;}
.m-etiket i{width:7px;height:7px;border-radius:50%;display:inline-block;flex-shrink:0;}
.m-td .m-etiket{white-space:normal;line-height:1.3;}
.m-rozet{display:inline-block;font-size:12px;font-weight:600;border-radius:5px;padding:1px 7px;white-space:nowrap;}
.m-av{display:inline-flex;align-items:center;justify-content:center;border-radius:50%;font-weight:600;flex-shrink:0;}

/* Kutular */
.m-kutu{border:1px solid var(--cizgi);border-radius:6px;padding:14px 16px;background:#fff;margin-bottom:12px;}
.m-kutu h4{font-size:14px;font-weight:600;margin:0 0 8px;color:var(--yazi);}
.m-uyari{border:1px solid;border-radius:6px;padding:12px 14px;margin-bottom:12px;font-size:13.5px;}
.m-uyari.risk{border-color:#FECDCA;background:#FEF3F2;color:#912018;}
.m-uyari.yakin{border-color:#FEDF89;background:#FFFAEB;color:#93370D;}
.m-uyari.ok{border-color:#ABEFC6;background:#ECFDF3;color:#085D3A;}
.m-uyari.bilgi{border-color:var(--cizgi);background:var(--yuzey);color:#344054;}
.m-yz{border-left:2px solid var(--yz);background:var(--yz-a);padding:8px 12px;border-radius:0 6px 6px 0;font-size:13px;color:#3E2C8C;margin:6px 0;}
.m-yz .ust{font-size:11.5px;font-weight:600;color:var(--yz);margin-bottom:2px;}

/* Sağ panel: tespitler */
.m-panel{border:1px solid var(--cizgi);border-radius:6px;background:#fff;}
.m-panel .bas{padding:10px 14px;border-bottom:1px solid var(--cizgi);display:flex;justify-content:space-between;align-items:center;}
.m-panel .bas b{font-size:14px;font-weight:600;}
.m-panel .grup{padding:8px 14px 4px;font-size:12px;font-weight:600;color:var(--soluk);}
.m-panel .oge{padding:7px 14px;border-top:1px solid var(--cizgi-a);font-size:13px;display:flex;gap:10px;}
.m-panel .oge .sol{flex:1;min-width:0;} .m-panel .oge .sag{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap;}
.m-panel .oge i{width:7px;height:7px;border-radius:50%;display:inline-block;margin-top:6px;flex-shrink:0;}

/* Hesap dökümü */
.m-hesap{display:flex;justify-content:space-between;padding:7px 0;border-bottom:1px solid var(--cizgi-a);font-size:13.5px;}
.m-hesap .tut{font-variant-numeric:tabular-nums;}
.m-hesap.toplam{border-bottom:none;border-top:1px solid var(--cizgi);font-weight:600;padding-top:10px;}

/* Takvim */
.m-takvim{display:grid;grid-template-columns:repeat(7,1fr);border-top:1px solid var(--cizgi);border-left:1px solid var(--cizgi);}
.m-takvim .g{border-right:1px solid var(--cizgi);border-bottom:1px solid var(--cizgi);min-height:92px;padding:6px 7px;font-size:12.5px;color:#344054;background:#fff;}
.m-takvim .g.disari{color:#C0C4CC;background:#FCFCFD;} .m-takvim .g.bugun .gun{background:var(--ana);color:#fff;border-radius:4px;padding:0 5px;}
.m-takvim .gb{font-size:12px;color:var(--soluk);padding:6px 7px;border-right:1px solid var(--cizgi);border-bottom:1px solid var(--cizgi);background:var(--yuzey);}
.m-olay{font-size:11.5px;font-weight:500;border-radius:4px;padding:2px 5px;margin-top:4px;line-height:1.25;border-left:2px solid;}

/* Bileşenler */
.stButton>button,.stDownloadButton>button{border-radius:6px;font-weight:500;min-height:34px;font-size:13.5px;}
.stButton>button[kind="primary"]{background:var(--ana);border-color:var(--ana);}
.stButton>button[kind="primary"]:hover{background:#2A3A68;border-color:#2A3A68;}
.stButton>button[kind="primary"]:disabled{background:#F2F4F7;border-color:#E5E7EB;color:#667085;}
.stTextInput input{font-size:13.5px;}
div[class*="st-key-kutu_"]{border:1px solid var(--cizgi);border-radius:6px;padding:14px 16px;background:#fff;}
/* Düğme görünümlü bağlantılar: yenikontrol / cta_ dolu (birincil), cta2_ çerçeveli (ikincil) */
div[class*="st-key-yenikontrol"] [data-testid="stPageLink"] a,div[class*="st-key-cta_"] [data-testid="stPageLink"] a{
  background:var(--ana);border-radius:6px;padding:6px 12px;justify-content:center;}
div[class*="st-key-cta_"] [data-testid="stPageLink"] a:hover{background:#2A3A68;}
div[class*="st-key-yenikontrol"] [data-testid="stPageLink"] a span,div[class*="st-key-cta_"] [data-testid="stPageLink"] a span{
  color:#fff !important;font-weight:500;font-size:13.5px;}
div[class*="st-key-cta2_"] [data-testid="stPageLink"] a{border:1px solid var(--cizgi);border-radius:6px;padding:6px 12px;
  background:#fff;justify-content:center;min-height:34px;}
div[class*="st-key-cta2_"] [data-testid="stPageLink"] a:hover{background:var(--yuzey);border-color:#D0D5DD;}
div[class*="st-key-cta2_"] [data-testid="stPageLink"] a span{color:var(--ana) !important;font-weight:600;font-size:13.5px;}
div[class*="st-key-kutu_yenileme_"]{border-color:#D9D6FE !important;background:#FCFBFF !important;}
/* Kullanıcı seçici: avatarlı hap düğme ve açılır kişi listesi (avatar harfleri ve rengi sayfada eklenir) */
.st-key-kisi_secici [data-testid="stPopover"] button{border-radius:999px;min-height:36px;padding:3px 12px 3px 4px;
  background:#fff;border:1px solid var(--cizgi);gap:8px;box-shadow:0 1px 2px rgba(16,24,40,.05);}
.st-key-kisi_secici [data-testid="stPopover"] button:hover{background:var(--yuzey);border-color:#D0D5DD;}
.st-key-kisi_secici [data-testid="stPopover"] button p{font-size:13.5px;font-weight:600;color:var(--yazi);}
.st-key-kisi_secici [data-testid="stPopover"] button::before,div[class*="st-key-kisi_sec_"] button::before{
  width:28px;height:28px;border-radius:50%;display:inline-flex;align-items:center;justify-content:center;
  font-size:11px;font-weight:700;flex-shrink:0;}
div[class*="st-key-kisi_sec_"] button::before{width:26px;height:26px;margin-right:10px;}
.m-kisi-bas{display:flex;gap:10px;align-items:center;min-width:260px;}
.st-key-kisi_menu{gap:2px !important;}
.st-key-kisi_menu button{justify-content:flex-start;padding:5px 8px;border-radius:6px;min-height:38px;}
.st-key-kisi_menu button:hover{background:var(--yuzey);}
.st-key-kisi_menu button > div{justify-content:space-between;flex:1;}
.st-key-kisi_menu button > div > span{justify-content:flex-start;}
.st-key-kisi_menu button p{font-size:13.5px;color:var(--yazi);text-align:left;}
.st-key-kisi_sifirla button > div{justify-content:flex-start;}
[data-testid='stPopoverBody'] hr{margin:8px 0;}
.st-key-kisi_sifirla button p{font-size:13px;color:var(--soluk);}
</style>
"""


LOGO = '<div class="m-logo">mutabık<span>.</span></div>'


def css() -> None:
    st.markdown(CSS, unsafe_allow_html=True)


def bildir(metin: str) -> None:
    """İşlem sonrası kısa bildirim; st.rerun() sonrasında da gösterilir."""
    st.session_state.setdefault("_bildirimler", []).append(metin)


def bildirimleri_goster() -> None:
    for metin in st.session_state.pop("_bildirimler", []):
        st.toast(metin)


def tek(s: str) -> str:
    """Markdown'ın girintili satırları kod bloğu sanmaması için HTML'i tek satıra indirir."""
    return re.sub(r"\n\s*", "", s.strip())


def yaz(s: str, yer=None) -> None:
    (yer or st).markdown(tek(s), unsafe_allow_html=True)


def e(x) -> str:
    return _html.escape(str(x))


# ---------------------------------------------------------------- Küçük parçalar

def etiket(metin: str, ton: str = "gri") -> str:
    """Noktalı durum etiketi (Linear tarzı)."""
    return f'<span class="m-etiket"><i style="background:{TONLAR[ton][2]}"></i>{e(metin)}</span>'


def rozet(metin: str, ton: str = "gri") -> str:
    fg, bg, _ = TONLAR[ton]
    return f'<span class="m-rozet" style="color:{fg};background:{bg}">{e(metin)}</span>'


def tutar(x, ton: str | None = None, isaret: bool = False) -> str:
    """Eşit genişlikli TL tutarı."""
    renk = f"color:{TONLAR[ton][0]};" if ton else ""
    on = "−" if isaret and x and Decimal(x) > 0 else ""
    return f'<span class="m-sayi" style="{renk}">{on}{tl_yaz(x)}</span>'


def fark(x) -> str:
    return tutar(x, "risk") if x and Decimal(x) > 0 else '<span class="m-soluk">—</span>'


def avatar(kod: str, boyut: int = 24) -> str:
    k = KISILER.get(kod)
    renk = k.renk if k else "#6B7280"
    return (f'<span class="m-av" title="{e(k.ad if k else kod)}" style="width:{boyut}px;height:{boyut}px;'
            f'font-size:{int(boyut * .42)}px;background:{renk}1F;color:{renk}">{e(kod)}</span>')


def kisi_adi(kod: str) -> str:
    k = KISILER.get(kod)
    return e(k.ad) if k else e(kod)


def yz_notu(metin: str, ust: str = "Yapay zekâ açıklaması") -> str:
    return f'<div class="m-yz"><div class="ust">{e(ust)}</div>{e(metin)}</div>'


def kalan_gun_tonu(kalan: int, otomatik_uzar: bool = True) -> str:
    """Kalan gün rengi: 30 gün ve altı (kaçarsa sözleşme uzar) kırmızı, 90 gün ve altı turuncu, sonrası gri."""
    if kalan < 0:
        return "gri"
    if kalan <= 30 and otomatik_uzar:
        return "risk"
    if kalan <= 90:
        return "yakin"
    return "gri"


def madde_kisa(kaynak: str) -> str:
    """'Ana sözleşme, Madde 7.1 ve 7.2' → 'md. 7.1'; 'Ek Protokol 2, Madde 1' → 'EP2 md. 1';
    'Ek-1 Fiyat Cetveli, Satır 3' → 'Ek-1 s. 3'."""
    m = re.search(r"Madde\s*([\d.]+)", kaynak)
    ep = re.search(r"Ek Protokol\s*(\d+)", kaynak)
    if m:
        return (f"EP{ep.group(1)} " if ep else "") + f"md. {m.group(1).rstrip('.')}"
    s = re.search(r"Ek-(\d+).*?Satır\s*(\d+)", kaynak)
    if s:
        return f"Ek-{s.group(1)} s. {s.group(2)}"
    return kaynak.split(",")[0][:28]


# ---------------------------------------------------------------- Bloklar

def sayfa_basi(kirinti: str, baslik: str, alt: str | None = None, sag=None, oran=(3, 1)) -> None:
    """Başlık satırı. `sag`: sağ sütuna çizilecek fonksiyon (düğme vb.)."""
    govde = f'<div class="m-kirinti">{kirinti}</div><div class="m-h1">{baslik}</div>'
    if alt:
        govde += f'<div class="m-alt">{alt}</div>'
    if sag is None:
        yaz(govde)
        return
    sol, sag_kol = st.columns(oran, vertical_alignment="bottom")
    yaz(govde, sol)
    with sag_kol:
        sag()


def serit(hucreler: list[tuple[str, str, str | None, str | None]]) -> None:
    """İstatistik şeridi: (etiket, değer html, alt yazı, ton)."""
    parcalar = []
    for et, deg, alt, ton in hucreler:
        renk = f' style="color:{TONLAR[ton][0]}"' if ton else ""
        parcalar.append(f'<div><div class="et">{e(et)}</div><div class="deg"{renk}>{deg}</div>'
                        + (f'<div class="alt">{alt}</div>' if alt else "") + "</div>")
    yaz(f'<div class="m-serit" style="grid-template-columns:repeat({len(hucreler)},1fr)">{"".join(parcalar)}</div>')


def bolum(baslik: str, sag: str = "", yer=None) -> None:
    yaz(f'<div class="m-bolum"><b>{e(baslik)}</b><span>{sag}</span></div>', yer)


def tablo(sutunlar: list[tuple[str, str]], satirlar: list[list[str]], siniflar: list[str] | None = None,
          baslikli: bool = True, genislikler: list[int] | None = None) -> str:
    """Salt okunur HTML tablo. sutunlar: (başlık, 'sol'|'sag'); hücreler hazır HTML.
    genislikler: sütun yüzdeleri (verilirse tablo sabit düzende çizilir, sütunlar sıkışmaz)."""
    bas = "".join(f'<th class="{"sag" if h == "sag" else ""}">{e(b)}</th>' for b, h in sutunlar)
    bas = f"<thead><tr>{bas}</tr></thead>" if baslikli else ""
    govde = []
    for i, satir in enumerate(satirlar):
        sinif = siniflar[i] if siniflar else ""
        govde.append(f'<tr class="{sinif}">' + "".join(
            f'<td class="{"sag" if h == "sag" else ""}">{c}</td>' for c, (_, h) in zip(satir, sutunlar)) + "</tr>")
    duzen, kolonlar = "", ""
    if genislikler:
        duzen = ' style="table-layout:fixed"'
        kolonlar = "<colgroup>" + "".join(f'<col style="width:{g}%">' for g in genislikler) + "</colgroup>"
    return (f'<div class="m-cerceve"><table class="m-tablo"{duzen}>{kolonlar}{bas}<tbody>{"".join(govde)}</tbody>'
            "</table></div>")


def satir_tablosu(anahtar: str, sutunlar: list[tuple[str, float, str]], satirlar: list[tuple[str, list]],
                  gruplar: dict[int, str] | None = None) -> None:
    """Etkileşimli tablo: hücre ya HTML metni ya da sütun içinde çizilecek fonksiyondur (bağlantı, düğme).

    sutunlar: (başlık, genişlik oranı, 'sol'|'sag'); satirlar: (satır anahtarı, hücreler);
    gruplar: {satır sırası: grup başlığı HTML} — o satırdan önce grup başlığı çizilir.
    """
    genislik = [g for _, g, _ in sutunlar]
    with st.container(key=f"tbas_{anahtar}"):
        for c, (b, _, hz) in zip(st.columns(genislik, vertical_alignment="center"), sutunlar):
            c.markdown(f'<div class="m-th {"sag" if hz == "sag" else ""}">{e(b)}</div>', unsafe_allow_html=True)
    for i, (sk, hucreler) in enumerate(satirlar):
        if gruplar and i in gruplar:
            with st.container(key=f"tgrup_{anahtar}_{i}"):
                yaz(f'<div style="display:flex;align-items:center;gap:6px">{gruplar[i]}</div>')
        son = "tson_" if i == len(satirlar) - 1 else ""
        with st.container(key=f"tsat_{son}{anahtar}_{sk}"):
            for c, h_, (_, _, hz) in zip(st.columns(genislik, vertical_alignment="center"), hucreler, sutunlar):
                with c:
                    if callable(h_):
                        h_()
                    else:
                        st.markdown(f'<div class="m-td {"sag" if hz == "sag" else ""}">{h_}</div>', unsafe_allow_html=True)


def ikili(ust: str, alt: str) -> str:
    """Hücre içinde ana metin + soluk ikinci satır."""
    return f'{ust}<span class="m-ikincil">{alt}</span>'
