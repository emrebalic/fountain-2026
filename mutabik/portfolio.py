"""Atlas Lojistik'in hizmet alımı portföyü: projeler, kişiler, faturalar, belgeler ve açılışta hazır yükleme.

Her faturanın belgeleri `data/<kod>/` altında gerçek dosyalardır (vaka.json manifesti). Kullanıcının sonradan
yüklediği belgeler `data/<kod>/yuklenen/` altına kaydedilir ve vakanın bir sonraki okumasına katılır.
Tüm belgeler LLM ile okunur (önbellekten), sonuçlar aynı hesap motorundan geçer.
"""

from __future__ import annotations

import json
import shutil
from dataclasses import dataclass
from datetime import timedelta
from functools import lru_cache
from pathlib import Path

from mutabik import config, store
from mutabik.engine.pricing import kalem_anahtari
from mutabik.engine.summary import VakaSonucu, vaka_hesapla
from mutabik.extract.extractor import BELGE_TURLERI, BelgeTanimi, manifest_oku
from mutabik.store import VakaDurumu

ORGANIZASYON = ("Atlas Lojistik", "Hizmet alımları", "AL")


@dataclass(frozen=True)
class Kisi:
    kod: str
    ad: str
    unvan: str
    rol: str  # Muhasebe | Satın Alma | İş sahibi | Tedarikçi
    renk: str
    eposta: str = ""
    telefon: str = ""


KISILER = {
    "AA": Kisi("AA", "Ahmet Aksoy", "Muhasebe", "Muhasebe", "#6D5DD3"),
    "KY": Kisi("KY", "Kerem Yalçın", "Satın Alma", "Satın Alma", "#D9822B"),
    "CE": Kisi("CE", "Can Ersoy", "BT Operasyon", "İş sahibi", "#1F9D6B"),
    "ZA": Kisi("ZA", "Zeynep Arslan", "Gebze Depo tesis sorumlusu", "İş sahibi", "#D6336C"),
    "EK": Kisi("EK", "Ebru Koç", "Merkez Ofis idari işler", "İş sahibi", "#2F6FED"),
    "MD": Kisi("MD", "Mert Doğan", "Gebze Depo idari işler", "İş sahibi", "#E03131"),
    "SÖ": Kisi("SÖ", "Selin Öztürk", "Ankara Aktarma merkez müdürü", "İş sahibi", "#C99A06"),
    "EY": Kisi("EY", "Emre Yıldız", "Ankara Aktarma", "İş sahibi", "#1C7ED6"),
    # Tedarikçi temsilcileri (iletişim bilgileri sentetiktir)
    "BŞ": Kisi("BŞ", "Burak Şen", "NetOrbit müşteri temsilcisi", "Tedarikçi", "#495057",
               "burak.sen@netorbit.example", "0216 555 01 14"),
    "SA": Kisi("SA", "Serkan Aydın", "Parlak Tesis müşteri temsilcisi", "Tedarikçi", "#495057",
               "serkan.aydin@parlaktesis.example", "0262 555 03 41"),
    "OK": Kisi("OK", "Okan Kılıç", "Kalkan Koruma bölge müdürü", "Tedarikçi", "#495057",
               "okan.kilic@kalkankoruma.example", "0312 555 07 20"),
    "TK": Kisi("TK", "Tuba Kaya", "Mavi Sofra operasyon sorumlusu", "Tedarikçi", "#495057",
               "tuba.kaya@mavisofra.example", "0262 555 09 18"),
    "HA": Kisi("HA", "Hakan Acar", "Hızlı Ekip kurumsal satış", "Tedarikçi", "#495057",
               "hakan.acar@hizliekip.example", "0212 555 04 66"),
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
    "merkez": Proje("merkez", "Merkez Ofis", "İstanbul · BT ve ofis hizmetleri", "#2F6FED", ("CE", "EK", "AA", "KY")),
    "gebze": Proje("gebze", "Gebze Depo", "Kocaeli · tesis hizmetleri", "#1F9D6B", ("MD", "ZA", "AA")),
    "ankara": Proje("ankara", "Ankara Aktarma", "Ankara · güvenlik", "#6D5DD3", ("SÖ", "EY", "KY")),
}


@dataclass(frozen=True)
class Fatura:
    kod: str
    tedarikci: str
    tedarikci_unvan: str
    kisa: str
    hizmet: str
    proje: str
    sorumlu: str  # iş sahibi persona kodu
    tedarikci_kisi: str
    fatura_no: str
    sozlesme_no: str
    sozlesme_adi: str
    vade_gun: int


FATURALAR: dict[str, Fatura] = {
    "vaka1_atlas_netorbit": Fatura(
        "vaka1_atlas_netorbit", "NetOrbit Bilişim", "NetOrbit Bilişim Hizmetleri Ltd. Şti.", "NO", "BT destek",
        "merkez", "CE", "BŞ", "NB-2026-1187", "AL-NB-2025-014", "BT destek hizmet sözleşmesi", 30,
    ),
    "vaka2_atlas_parlak": Fatura(
        "vaka2_atlas_parlak", "Parlak Tesis Hizmetleri", "Parlak Tesis Hizmetleri A.Ş.", "PT", "Temizlik",
        "gebze", "ZA", "SA", "PT-2026-0458", "AL-PT-2025-031", "Temizlik hizmeti alım sözleşmesi", 18,
    ),
    "kalkan_koruma": Fatura(
        "kalkan_koruma", "Kalkan Koruma", "Kalkan Koruma ve Güvenlik Hizmetleri A.Ş.", "KK", "Güvenlik",
        "ankara", "SÖ", "OK", "KK-2026-0311", "AL-KK-2025-022", "Özel güvenlik hizmet sözleşmesi", 15,
    ),
    "mavi_sofra": Fatura(
        "mavi_sofra", "Mavi Sofra Yemek", "Mavi Sofra Yemek Hizmetleri Ltd. Şti.", "MS", "Personel yemeği",
        "gebze", "MD", "TK", "MS-2026-1102", "AL-MS-2025-009", "Toplu yemek hizmet sözleşmesi", 10,
    ),
    "hizli_ekip": Fatura(
        "hizli_ekip", "Hızlı Ekip Kurye", "Hızlı Ekip Kurye ve Lojistik Ltd. Şti.", "HE", "Kurye",
        "merkez", "EK", "HA", "HE-2026-0877", "AL-HE-2025-017", "Kurye hizmet sözleşmesi", 21,
    ),
}

KOLONLAR = ["İnceleme gerekli", "İş sahibine soruldu", "Uyumlu", "ERP'ye gönderildi"]


# ---------------------------------------------------------------- Belgeler

YUKLENEN = "yuklenen"
SOZLESME_TURLERI = ("sozlesme", "ek_protokol", "fiyat_cetveli")


@dataclass(frozen=True)
class Belge:
    kod: str  # fatura / vaka kodu
    dosya: str  # vaka klasörüne göre yol
    tur: str
    ad: str
    yuklenen: bool = False

    @property
    def yol(self) -> Path:
        return config.DATA_DIR / self.kod / self.dosya

    @property
    def tur_adi(self) -> str:
        return BELGE_TURLERI.get(self.tur, self.tur)

    @property
    def bicim(self) -> str:
        return "PDF" if self.yol.suffix.lower() == ".pdf" else "Görsel"

    @property
    def sozlesme_belgesi(self) -> bool:
        return self.tur in SOZLESME_TURLERI

    @property
    def ozet(self) -> str:
        """'PDF · 2 sayfa · 41 KB' gibi; dosyanın kendisinden okunur."""
        parcalar = [self.bicim]
        sayfa = _sayfa_sayisi(str(self.yol), self.yol.stat().st_mtime) if self.yol.suffix.lower() == ".pdf" else None
        if sayfa:
            parcalar.append(f"{sayfa} sayfa")
        parcalar.append(f"{max(1, round(self.yol.stat().st_size / 1024))} KB")
        return " · ".join(parcalar)


@lru_cache(maxsize=256)
def _sayfa_sayisi(yol: str, _mtime: float) -> int:
    from pypdf import PdfReader

    return len(PdfReader(yol).pages)


def _yuklenen_manifest(kod: str) -> Path:
    return config.DATA_DIR / kod / YUKLENEN / "yuklenen.json"


def yuklenen_tanimlari(kod: str) -> list[BelgeTanimi]:
    yol = _yuklenen_manifest(kod)
    if not yol.exists():
        return []
    return [BelgeTanimi.model_validate(x) for x in json.loads(yol.read_text(encoding="utf-8"))]


def belgeler(kod: str) -> list[Belge]:
    """Faturanın tüm belgeleri: manifestteki demo belgeleri + kullanıcının yükledikleri."""
    man = manifest_oku(config.DATA_DIR / kod)
    out = [Belge(kod, b.dosya, b.tur, b.ad) for b in man.belgeler]
    out += [Belge(kod, b.dosya, b.tur, b.ad, yuklenen=True) for b in yuklenen_tanimlari(kod)]
    return [b for b in out if b.yol.exists()]


def belge_kaydet(kod: str, dosya_adi: str, icerik: bytes, tur: str) -> BelgeTanimi:
    """Yüklenen dosyayı kalıcı olarak kaydeder (aynı adla yüklenen dosyanın üzerine yazar)."""
    klasor = config.DATA_DIR / kod / YUKLENEN
    klasor.mkdir(parents=True, exist_ok=True)
    ad = Path(dosya_adi).name
    (klasor / ad).write_bytes(icerik)
    tanim = BelgeTanimi(dosya=f"{YUKLENEN}/{ad}", tur=tur, ad=f"{Path(ad).stem} (yüklendi)")
    liste = [b for b in yuklenen_tanimlari(kod) if b.dosya != tanim.dosya] + [tanim]
    _yuklenen_manifest(kod).write_text(
        json.dumps([b.model_dump() for b in liste], ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return tanim


def belge_kaldir(kod: str, dosya: str) -> None:
    """Okunamayan bir yüklemeyi geri alır (dosyayı ve manifest kaydını kaldırır)."""
    liste = [b for b in yuklenen_tanimlari(kod) if b.dosya != dosya]
    (config.DATA_DIR / kod / dosya).unlink(missing_ok=True)
    if _yuklenen_manifest(kod).exists():
        _yuklenen_manifest(kod).write_text(
            json.dumps([b.model_dump() for b in liste], ensure_ascii=False, indent=2), encoding="utf-8"
        )


def yuklenenleri_kaldir(kod: str) -> None:
    """Demo sıfırlanırken kullanıcının yüklediği belgeleri kaldırır (demo belgelerine dokunmaz)."""
    klasor = config.DATA_DIR / kod / YUKLENEN
    if klasor.is_dir():
        shutil.rmtree(klasor)


# ---------------------------------------------------------------- Vaka durumu

def _yukle(kod: str) -> VakaDurumu:
    from mutabik.agent import runner
    from mutabik.extract.extractor import vaka_yukle

    vaka, _ = vaka_yukle(config.DATA_DIR / kod, ek_belgeler=yuklenen_tanimlari(kod))
    d = VakaDurumu(kod=kod, vaka=vaka, is_sahibi=KISILER[FATURALAR[kod].sorumlu].ad)
    runner.soru_taslaklari(d)  # ajan, sorulacak bulgular için taslak hazırlar (gönderim insanda)
    return d


def durum_hazirla(kod: str, yeniden: bool = False) -> VakaDurumu:
    """Vaka durumu yoksa (veya yeniden=True ise) belgelerden oluşturur ve kaydeder."""
    d = None if yeniden else store.yukle(kod)
    if d is not None and d.vaka is not None:
        return d
    d = _yukle(kod)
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
        yuklenenleri_kaldir(kod)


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
