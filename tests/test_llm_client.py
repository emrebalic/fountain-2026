"""LLM istemcisinin ağsız davranışı: önbellek ve JSON ayıklama."""

import json

import pytest

from mutabik import config
from mutabik.extract.extractor import BelgeCiktisi
from mutabik.llm import client


@pytest.fixture
def gecici_onbellek(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "CACHE_DIR", tmp_path)
    return tmp_path


def test_use_cache_kayit_yoksa_hata(gecici_onbellek, monkeypatch):
    monkeypatch.setenv("USE_CACHE", "1")
    with pytest.raises(client.OnbellekteYok):
        client.chat([{"role": "user", "content": "x"}], "model-a")


def test_use_cache_kayit_varsa_okur(gecici_onbellek, monkeypatch):
    monkeypatch.setenv("USE_CACHE", "1")
    msgs = [{"role": "user", "content": "merhaba"}]
    anahtar = client._anahtar("model-a", msgs, None, 4000)
    (gecici_onbellek / f"{anahtar}.json").write_text(json.dumps({"icerik": "selam"}), encoding="utf-8")
    y = client.chat(msgs, "model-a")
    assert y.icerik == "selam" and y.onbellekten


def test_canli_mod_onbellege_yazar(gecici_onbellek, monkeypatch):
    monkeypatch.setenv("USE_CACHE", "0")
    cagri = []

    def sahte(model, messages, tools, max_tokens):
        cagri.append(model)
        return client.LLMYaniti(icerik='{"ok": true}')

    monkeypatch.setattr(client, "_canli_cagri", sahte)
    msgs = [{"role": "user", "content": "x"}]
    client.chat(msgs, "model-a")
    client.chat(msgs, "model-a")  # ikinci kez önbellekten
    assert cagri == ["model-a"]
    assert len(list(gecici_onbellek.glob("*.json"))) == 1


@pytest.mark.parametrize(
    "metin",
    ['{"a": 1}', '```json\n{"a": 1}\n```', 'İşte sonuç:\n{"a": 1}\nUmarım yardımcı olur.'],
)
def test_json_ayikla(metin):
    assert client.json_ayikla(metin) == {"a": 1}


def test_model_insan_onayi_veremez():
    c = BelgeCiktisi.model_validate(
        {
            "kabul_kayitlari": [
                {
                    "kalem": "Temizlik",
                    "miktar": 3,
                    "baslangic": "2026-11-16",
                    "bitis": "2026-11-30",
                    "durum": "onayli",
                    "insan_onayi": True,
                    "kaynak": "fiş",
                    "guven": 0.5,
                }
            ]
        }
    ).insan_onaylarini_temizle()
    [k] = c.kabul_kayitlari
    assert not k.insan_onayi and k.belirsiz and k.durum == "belirsiz"
