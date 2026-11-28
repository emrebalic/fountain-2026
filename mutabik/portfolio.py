"""Atlas Lojistik'in hizmet alımı portföyü: projeler, kişiler, faturalar ve açılışta hazır yükleme.

Belgesi olan faturalar (NetOrbit, Parlak Tesis) LLM çıkarımından (önbellek) yüklenir; belgesi
olmayan sentetik tedarikçiler doğrudan yapılandırılmış veriden gelir. Hepsi aynı motordan geçer.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import timedelta

from mutabik import config, demo_data, store
from mutabik.engine.pricing import kalem_anahtari
from mutabik.engine.summary import VakaSonucu, vaka_hesapla
from mutabik.store import VakaDurumu

ORGANIZASYON = ("Atlas Lojistik", "Hizmet alımları", "AL")


@dataclass(frozen=True)
class Kisi:
    kod: str
    ad: str
    unvan: str
    rol: str  # Muhasebe | Satın Alma | İş sahibi | Tedarikçi
    renk: str


KISILER = {
    "AA": Kisi("AA", "Ahmet Aksoy", "Muhasebe", "Muhasebe", "#6D5DD3"),
    "KY": Kisi("KY", "Kerem Yalçın", "Satın Alma", "Satın Alma", "#D9822B"),
    "CE": Kisi("CE", "Can Ersoy", "BT Operasyon", "İş sahibi", "#1F9D6B"),
    "ZA": Kisi("ZA", "Zeynep Arslan", "Gebze Depo tesis sorumlusu", "İş sahibi", "#D6336C"),
    "EK": Kisi("EK", "Ebru Koç", "Merkez Ofis BT", "İş sahibi", "#2F6FED"),
    "MD": Kisi("MD", "Mert Doğan", "Gebze Depo", "İş sahibi", "#E03131"),
    "SÖ": Kisi("SÖ", "Selin Öztürk", "Ankara Aktarma", "İş sahibi", "#C99A06"),
    "EY": Kisi("EY", "Emre Yıldız", "Ankara Aktarma", "İş sahibi", "#1C7ED6"),
    "BŞ": Kisi("BŞ", "Burak Şen", "NetOrbit müşteri temsilcisi", "Tedarikçi", "#495057"),
    "SA": Kisi("SA", "Serkan Aydın", "Parlak Tesis müşteri temsilcisi", "Tedarikçi", "#495057"),
    "OK": Kisi("OK", "Okan Kılıç", "Kalkan Koruma müşteri temsilcisi", "Tedarikçi", "#495057"),
}
PERSONALAR = ["AA", "KY", "CE", "ZA"]  # arayüzde seçilebilen kullanıcılar
MUHASEBE = "AA"  # fatura onayı / düzeltme faturası talebi
SATINALMA = "KY"  # yenileme / fesih kararı
KONTROL_YETKILILERI = (MUHASEBE, SATINALMA)  # yeni kontrol başlatabilir, belirsiz sözleşme alanlarını onaylayabilir

AYLAR = ["Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık"]


def donem_adi(vaka) -> str:
    """Faturanın hizmet dönemi, örn. 'Kasım 2026'."""
    t = vaka.donem_baslangic
    return f"{AYLAR[t.month - 1]} {t.year}"


@dataclass(frozen=True)
class Proje:
    kod: str
    ad: str
    aciklama: str
    renk: str
    ekip: tuple[str, ...]


PROJELER = {
    "merkez": Proje("merkez", "Merkez Ofis BT", "İstanbul · BT altyapısı", "#2F6FED", ("CE", "EK", "AA", "KY")),
    "gebze": Proje("gebze", "Gebze Depo", "Kocaeli · tesis hizmetleri", "#1F9D6B", ("MD", "ZA", "AA")),
    "ankara": Proje("ankara", "Ankara Aktarma", "Ankara · güvenlik", "#6D5DD3", ("EY", "SÖ", "KY")),
}


@dataclass(frozen=True)
class BelgeBilgisi:
    ad: str
    tur: str  # PDF | FOTO | XML | CSV
    etiket: str  # Fatura | Kabul | SLA | Kurallar | Fiş
    aciklama: str


@dataclass(frozen=True)
class Fatura:
    kod: str
    tedarikci: str
    kisa: str
    hizmet: str
    proje: str
    sorumlu: str  # iş sahibi persona kodu
    tedarikci_kisi: str
    fatura_no: str
    sozlesme_adi: str
    vade_gun: int
    renk: str
    belgeli: bool  # LLM ile okunan belgeleri var mı
    belgeler: tuple[BelgeBilgisi, ...] = field(default_factory=tuple)


FATURALAR: dict[str, Fatura] = {
    "vaka1_atlas_netorbit": Fatura(
        "vaka1_atlas_netorbit", "NetOrbit Bilişim", "NO", "BT destek", "merkez", "CE", "BŞ", "NB-2026-1187",
        "BT destek hizmet sözleşmesi", 30, "#2F6FED", True,
        (
            BelgeBilgisi("fatura_2026_11.pdf", "PDF", "Fatura", "Kasım faturası · 1 sayfa"),
            BelgeBilgisi("hizmet_kabul_2026_11.pdf", "PDF", "Kabul", "İmzalı form · 1 sayfa"),
            BelgeBilgisi("destek_kayitlari_2026_11.pdf", "PDF", "SLA", "20 talep"),
            BelgeBilgisi("ana_sozlesme.pdf", "PDF", "Kurallar", "Ana sözleşme"),
            BelgeBilgisi("ek_protokol_2.pdf", "PDF", "Kurallar", "Ek Protokol 2"),
        ),
    ),
    "vaka2_yildiz_parlak": Fatura(
        "vaka2_yildiz_parlak", "Parlak Tesis Hizmetleri", "PT", "Temizlik", "gebze", "ZA", "SA", "PT-2026-0458",
        "Temizlik sözleşmesi", 18, "#1F9D6B", True,
        (
            BelgeBilgisi("fatura_2026_11.pdf", "PDF", "Fatura", "Kasım faturası · 1 sayfa"),
            BelgeBilgisi("hizmet_kabul_2026_11.pdf", "PDF", "Kabul", "Kabul kaydı · 2 satır"),
            BelgeBilgisi("saha_fisi.png", "FOTO", "Fiş", "Taranmış saha fişi · el yazısı"),
            BelgeBilgisi("ana_sozlesme.pdf", "PDF", "Kurallar", "Ana sözleşme"),
            BelgeBilgisi("ek_protokol_1.pdf", "PDF", "Kurallar", "Fiyat ek protokolü"),
        ),
    ),
    "kalkan_koruma": Fatura(
        "kalkan_koruma", "Kalkan Koruma", "KK", "Güvenlik", "ankara", "SÖ", "OK", "KK-2026-0311",
        "Güvenlik sözleşmesi", 15, "#6D5DD3", False,
        (BelgeBilgisi("Kasım faturası", "XML", "Fatura", "e-Fatura"), BelgeBilgisi("Nöbet çizelgesi", "CSV", "Kabul", "230 saat")),
    ),
    "mavi_sofra": Fatura(
        "mavi_sofra", "Mavi Sofra Yemek", "MS", "Personel yemeği", "gebze", "MD", "SA", "MS-2026-1102",
        "Yemek hizmeti sözleşmesi", 10, "#E8590C", False,
        (BelgeBilgisi("Kasım faturası", "XML", "Fatura", "e-Fatura"), BelgeBilgisi("Öğün sayımları", "CSV", "Kabul", "2.050 öğün")),
    ),
    "hizli_ekip": Fatura(
        "hizli_ekip", "Hızlı Ekip Kurye", "HE", "Kurye", "merkez", "EY", "BŞ", "HE-2026-0877",
        "Kurye hizmeti sözleşmesi", 21, "#495057", False,
        (BelgeBilgisi("Kasım faturası", "XML", "Fatura", "e-Fatura"), BelgeBilgisi("Teslimat kayıtları", "CSV", "SLA", "25 teslimat")),
    ),
}

SENTETIK = {
    "kalkan_koruma": demo_data.kalkan_koruma,
    "mavi_sofra": demo_data.mavi_sofra,
    "hizli_ekip": demo_data.hizli_ekip,
}

KOLONLAR = ["İnceleme gerekli", "İş sahibine soruldu", "Uyumlu", "ERP'ye gönderildi"]


def _belgeli_yukle(kod: str) -> VakaDurumu:
    from mutabik.agent import runner
    from mutabik.extract.extractor import vaka_yukle

    vaka, _ = vaka_yukle(config.DATA_DIR / kod)
    d = VakaDurumu(kod=kod, vaka=vaka, is_sahibi=KISILER[FATURALAR[kod].sorumlu].ad)
    runner.soru_taslaklari(d)  # ajan, sorulacak bulgular için taslak hazırlar (gönderim insanda)
    return d


def durum_hazirla(kod: str, yeniden: bool = False) -> VakaDurumu:
    """Vaka durumu yoksa (veya yeniden=True ise) hazır veriyle oluşturur ve kaydeder."""
    d = None if yeniden else store.yukle(kod)
    if d is not None and d.vaka is not None:
        return d
    f = FATURALAR[kod]
    if f.belgeli:
        d = _belgeli_yukle(kod)
    else:
        d = VakaDurumu(kod=kod, vaka=SENTETIK[kod](), is_sahibi=KISILER[f.sorumlu].ad)
        if kod == "hizli_ekip":  # geçmişte muhasebece onaylanıp ERP'ye aktarılmış örnek fatura
            s = vaka_hesapla(d.vaka, config.demo_today())
            d.muhasebe_onayi = store.Onay(
                rol="Muhasebe", karar="Fatura olduğu gibi onaylandı ve ERP'ye aktarıldı (simülasyon).",
                zaman=f"{config.demo_today() - timedelta(days=1):%d.%m.%Y} 16:40", ozet={"dogru_net": str(s.dogru_net)},
                not_=KISILER[MUHASEBE].ad, geri_alinabilir=False,
            )
    store.kaydet(d)
    return d


def hepsini_hazirla() -> dict[str, VakaDurumu]:
    return {kod: durum_hazirla(kod) for kod in FATURALAR}


def sifirla_hepsi() -> None:
    for kod in FATURALAR:
        store.sifirla(kod)


def kolon(d: VakaDurumu, s: VakaSonucu) -> str:
    if d.muhasebe_onayi:
        return "ERP'ye gönderildi"
    if any(m.durum == "gonderildi" for m in d.mesajlar):
        return "İş sahibine soruldu"
    if s.fark_net > 0 or any(b.durum == "beklemede" for b in s.bulgular if b.tur == "eksik_kanit"):
        return "İnceleme gerekli"
    return "Uyumlu"


def bulgu_kalemi(bulgu_id: str, s: VakaSonucu):
    """Bulgunun ait olduğu fatura kalemi (bulgu kimliği 'tur:kalem_anahtari[:...]' biçimindedir)."""
    parcalar = bulgu_id.split(":")
    anahtar = parcalar[1] if len(parcalar) > 1 else ""
    return next((k for k in s.kalemler if kalem_anahtari(k.kalem) == anahtar), s.kalemler[0] if s.kalemler else None)


def cevap_secenekleri(m, s: VakaSonucu) -> list[tuple[str, str]]:
    """İş sahibinin tek dokunuşla verdiği açık kararlar: (buton metni, karar). Önce 'ret', sonra 'onay'."""
    k = bulgu_kalemi(m.bulgu_id, s)
    if m.bulgu_id.startswith("miktar_farki:") and k:
        return [(f"Hayır, {k.onayli_miktar} {k.birim} doğru", "ret"), ("Evet, onay verdim", "onay")]
    return [("Hayır, bu hizmet alınmadı", "ret"), ("Evet, hizmet alındı — onaylıyorum", "onay")]


def sonuc(d: VakaDurumu) -> VakaSonucu:
    return vaka_hesapla(d.vaka, config.demo_today())
