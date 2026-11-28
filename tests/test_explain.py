"""LLM metinlerinde yeni rakam denetimi."""

from mutabik.explain import rakamlar_girdide_mi

GIRDI = '{"aciklama": "Birleşik SLA %85, hedef %95. 247.500 TL üzerinden %3 indirim: 7.425 TL. Son bildirim 02.12.2026.", "oran": "0.9", "ay": 5}'


def test_girdideki_rakamlar_kabul():
    assert rakamlar_girdide_mi("Oran %85 (hedef %95); 7.425 TL indirim uygulanmalı, son tarih 02.12.2026.", GIRDI)
    assert rakamlar_girdide_mi("İlk yanıt oranı %90.", GIRDI)  # 0.9 → %90


def test_yeni_tutar_red():
    assert not rakamlar_girdide_mi("Fark 8.000 TL.", GIRDI)


def test_yeni_yuzde_red():
    # "5" girdide başka anlamda geçse de "%5" yüzdesi girdide yok
    assert not rakamlar_girdide_mi("Hedefin %5 puan altında.", GIRDI)


def test_yeni_tarih_red():
    assert not rakamlar_girdide_mi("Son tarih 05.12.2026.", GIRDI)
