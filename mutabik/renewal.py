"""Yenileme maddesi önerisi (SPEC §4.5): history.py çıktısından madde taslağı.

Geçmişe ait rakamlar motordan gelir ve ekranda ayrıca gösterilir; LLM yalnızca madde metnini,
hedef revizyonunu ve gerekçeyi yazar. Çıktı her zaman "Taslak — hukuk birimi onayı gerekir"
etiketiyle gösterilir.
"""

from __future__ import annotations

import json

from pydantic import BaseModel, ValidationError

from mutabik import config
from mutabik.engine.history import GecmisAnalizi, gecmis_analizi
from mutabik.engine.money import D, tl_yaz, yuzde_yaz
from mutabik.explain import rakamlar_girdide_mi
from mutabik.llm.client import LLMHatasi, chat, json_ayikla
from mutabik.models import Gecmis

TASLAK_ETIKETI = "Taslak — hukuk birimi onayı gerekir"
GECMIS_DOSYALARI = {"vaka1_atlas_netorbit": "gecmis_netorbit.json"}

SISTEM = """Sen bir satın alma sözleşmesi danışmanısın. Tedarikçinin son aylardaki performans özetine bakarak
sözleşme yenilemesi için Türkçe madde önerisi yazarsın.

KURALLAR
- Geçmişe ait her rakamı (SLA oranları, saatler, TL toplamları) yalnızca girdiden aynen aktar; hesap yapma.
- Yeni önerdiğin değerler (hedef, indirim oranı, süre) açıkça "öneri" olarak yazılsın.
- Madde metni sözleşme dilinde, numaralı fıkralarla, kısa olsun (en fazla 5 fıkra).
- Yalnızca şu JSON'u döndür:
{"madde_basligi": str, "madde_metni": str, "hedef_revizyonu": str, "gerekce": str}"""


class YenilemeOnerisi(BaseModel):
    madde_basligi: str
    madde_metni: str
    hedef_revizyonu: str
    gerekce: str
    llm: bool = True


def gecmis_yukle(kod: str) -> Gecmis | None:
    dosya = GECMIS_DOSYALARI.get(kod)
    if not dosya:
        return None
    yol = config.DATA_DIR / dosya
    return Gecmis.model_validate_json(yol.read_text(encoding="utf-8")) if yol.exists() else None


def _ay_adi(ay: str) -> str:
    adlar = ["Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık"]
    yil, a = ay.split("-")
    return f"{adlar[int(a) - 1]} {yil}"


def girdi_ozeti(a: GecmisAnalizi) -> dict:
    return {
        "tedarikci": a.tedarikci,
        "ay_sayisi": a.ay_sayisi,
        "sla_hedefi": yuzde_yaz(a.sla_hedef),
        "aylik_birlesik_sla": {_ay_adi(x["ay"]): yuzde_yaz(D(x["birlesik_sla"])) for x in a.aylar},
        "hedef_alti_ay_sayisi": a.hedef_alti_ay_sayisi,
        "ardisik_dusus": f"{_ay_adi(a.ardisik_dusus_aylari[0])}–{_ay_adi(a.ardisik_dusus_aylari[-1])} arası her ay düşüş"
        if a.ardisik_dusus_aylari else "yok",
        "kanitsiz_faturalanan_saat": {_ay_adi(x["ay"]): f"{D(x['kanitsiz_saat'])} saat" for x in a.aylar},
        "kanitsiz_saatli_ay_sayisi": a.kanitsiz_ay_sayisi,
        "kanitsiz_toplam": f"{a.kanitsiz_toplam_saat} saat × {tl_yaz(a.birim_fiyat)} = {tl_yaz(a.kanitsiz_toplam_tl)}",
    }


def sablon_oneri(a: GecmisAnalizi) -> YenilemeOnerisi:
    return YenilemeOnerisi(
        madde_basligi="Hizmet seviyesi ve faturalama kanıtı",
        madde_metni=(
            "1. Aylık birleşik SLA oranı hedefin altında kalırsa, kademeli indirim uygulanır (öneri: "
            "hedefin 5 puana kadar altı %3, daha altı %6).\n"
            "2. Art arda iki ay hedefin altında kalınması halinde Müşteri, ek ihbar süresine bağlı kalmaksızın "
            "sözleşmeyi feshedebilir.\n"
            "3. Tedarikçi, faturaladığı her saat için iş kaydı sunar; iş kaydı olmayan saatler faturalanamaz.\n"
            "4. Kanıtsız faturalanan tutar, bir sonraki faturadan mahsup edilir."
        ),
        hedef_revizyonu="Birleşik SLA hedefi korunur; indirim kademelendirilir ve tekrarlayan ihlalde fesih hakkı eklenir.",
        gerekce=(
            f"Son {a.ay_sayisi} ayın {a.hedef_alti_ay_sayisi}'inde SLA hedefin altında; kanıtsız faturalanan "
            f"toplam {tl_yaz(a.kanitsiz_toplam_tl)} ({a.kanitsiz_ay_sayisi} ay)."
        ),
        llm=False,
    )


def oneri_yaz(a: GecmisAnalizi) -> YenilemeOnerisi | None:
    if not a.veri_yeterli:
        return None
    girdi = json.dumps(girdi_ozeti(a), ensure_ascii=False, indent=1)
    mesajlar = [{"role": "system", "content": SISTEM}, {"role": "user", "content": girdi}]
    try:
        y = chat(mesajlar, config.model_text(), max_tokens=1200, etiket=f"yenileme:{a.tedarikci}")
        oneri = YenilemeOnerisi.model_validate(json_ayikla(y.icerik))
        # Gerekçe yalnızca geçmiş olguları anlatır: girdide olmayan rakam varsa motorun gerekçesini kullan.
        if not rakamlar_girdide_mi(oneri.gerekce, girdi):
            oneri.gerekce = sablon_oneri(a).gerekce
        return oneri
    except (LLMHatasi, ValidationError, ValueError, json.JSONDecodeError):
        return sablon_oneri(a)


def analiz(kod: str) -> GecmisAnalizi | None:
    g = gecmis_yukle(kod)
    return gecmis_analizi(g) if g else None
