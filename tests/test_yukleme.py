"""Kullanıcının yüklediği belgeler kalıcı kaydedilir, listelenir, vakaya katılır ve geri alınabilir."""

import shutil

import pytest

from mutabik import config, portfolio
from mutabik.extract.extractor import vaka_yukle
from mutabik.llm.client import OnbellekteYok


@pytest.fixture
def gecici_veri(tmp_path, monkeypatch):
    """Vaka klasörünün kopyası üzerinde çalışır; önbellek gerçek klasörden okunur."""
    shutil.copytree(config.DATA_DIR / "kalkan_koruma", tmp_path / "kalkan_koruma")
    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    monkeypatch.setenv("USE_CACHE", "1")
    return tmp_path


def test_yuklenen_belge_listelenir_ve_vakaya_katilir(gecici_veri):
    kaynak = gecici_veri / "kalkan_koruma" / "ek1_fiyat_cetveli.pdf"
    tanim = portfolio.belge_kaydet("kalkan_koruma", "ek1_fiyat_cetveli.pdf", kaynak.read_bytes(), "fiyat_cetveli")
    assert tanim.dosya == "yuklenen/ek1_fiyat_cetveli.pdf"

    bl = portfolio.belgeler("kalkan_koruma")
    yuklenen = [b for b in bl if b.yuklenen]
    assert len(yuklenen) == 1 and yuklenen[0].yol.exists() and yuklenen[0].ozet.startswith("PDF · 1 sayfa")

    try:
        vaka, _ = vaka_yukle(gecici_veri / "kalkan_koruma", ek_belgeler=portfolio.yuklenen_tanimlari("kalkan_koruma"))
    except OnbellekteYok as e:
        pytest.skip(str(e))
    assert any(k.belge == tanim.dosya for k in vaka.fiyat_kurallari)

    portfolio.belge_kaldir("kalkan_koruma", tanim.dosya)
    assert not any(b.yuklenen for b in portfolio.belgeler("kalkan_koruma"))


def test_sifirlama_yuklenenleri_kaldirir(gecici_veri):
    portfolio.belge_kaydet("kalkan_koruma", "not.png", b"\x89PNG", "saha_fisi")
    portfolio.yuklenenleri_kaldir("kalkan_koruma")
    assert not (gecici_veri / "kalkan_koruma" / "yuklenen").exists()
