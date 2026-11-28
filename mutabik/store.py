"""Vaka durumunun kalıcılığı (demo için JSON: data/state/<vaka>.json)."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel

from mutabik import config
from mutabik.models import TakipMesaji, Vaka


class Onay(BaseModel):
    rol: str
    karar: str
    zaman: str
    not_: str | None = None
    ozet: dict = {}
    geri_alinabilir: bool = True  # geçmişte ERP'ye aktarılmış kayıtlar geri alınamaz


class AjanAdimi(BaseModel):
    zaman: str
    tur: str  # arac | dusunce | hata
    metin: str


# Kayıtlı durumun biçim sürümü. Veri modeli veya demo belgeleri değişince artırılır; eski sürümdeki
# durum dosyaları yok sayılır ve vaka belgelerden yeniden hazırlanır.
DURUM_SURUMU = 2


class VakaDurumu(BaseModel):
    surum: int = 0
    kod: str
    vaka: Vaka | None = None
    is_sahibi: str = "İş sahibi"
    bildirim_taslagi: str | None = None
    mesajlar: list[TakipMesaji] = []
    ajan_kaydi: list[AjanAdimi] = []
    muhasebe_onayi: Onay | None = None
    yenileme_karari: Onay | None = None
    aciklamalar: dict[str, str] = {}


def zaman_damgasi() -> str:
    """Kayıt zamanı: demo tarihi + saat (hesaplarda kullanılmaz)."""
    return f"{config.demo_today():%d.%m.%Y} {datetime.now():%H:%M}"


def _yol(kod: str):
    return config.STATE_DIR / f"{kod}.json"


def yukle(kod: str) -> VakaDurumu:
    yol = _yol(kod)
    if yol.exists():
        d = VakaDurumu.model_validate_json(yol.read_text(encoding="utf-8"))
        if d.surum == DURUM_SURUMU:
            return d
    return VakaDurumu(kod=kod)


def kaydet(durum: VakaDurumu) -> None:
    durum.surum = DURUM_SURUMU
    config.STATE_DIR.mkdir(parents=True, exist_ok=True)
    _yol(durum.kod).write_text(durum.model_dump_json(indent=2), encoding="utf-8")


def sifirla(kod: str) -> VakaDurumu:
    yol = _yol(kod)
    if yol.exists():
        yol.unlink()
    return VakaDurumu(kod=kod)
