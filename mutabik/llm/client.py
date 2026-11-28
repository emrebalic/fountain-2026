"""LLM sağlayıcı soyutlaması. Projedeki tüm LLM çağrıları buradan geçer.

- Sağlayıcı `LLM_PROVIDER` ile seçilir (şimdilik `eachlabs`: OpenAI uyumlu API).
- Her yanıt `data/cache/` altına yazılır. `USE_CACHE=1` iken ağ çağrısı yapılmaz,
  yalnızca önbellek okunur (internetsiz demo).
"""

from __future__ import annotations

import hashlib
import json
import time
from dataclasses import dataclass, field

from mutabik import config


class LLMHatasi(RuntimeError):
    pass


class OnbellekteYok(LLMHatasi):
    pass


@dataclass
class AracCagrisi:
    id: str
    ad: str
    argumanlar: dict


@dataclass
class LLMYaniti:
    icerik: str
    arac_cagrilari: list[AracCagrisi] = field(default_factory=list)
    onbellekten: bool = False

    def mesaj(self) -> dict:
        """Sohbet geçmişine eklenecek assistant mesajı (OpenAI biçimi)."""
        m: dict = {"role": "assistant", "content": self.icerik or ""}
        if self.arac_cagrilari:
            m["tool_calls"] = [
                {
                    "id": a.id,
                    "type": "function",
                    "function": {"name": a.ad, "arguments": json.dumps(a.argumanlar, ensure_ascii=False)},
                }
                for a in self.arac_cagrilari
            ]
        return m


def _anahtar(model: str, messages: list, tools: list | None, max_tokens: int) -> str:
    ham = json.dumps(
        {"model": model, "messages": messages, "tools": tools, "max_tokens": max_tokens},
        ensure_ascii=False,
        sort_keys=True,
        default=str,
    )
    return hashlib.sha256(ham.encode("utf-8")).hexdigest()[:32]


def _onbellek_oku(anahtar: str) -> LLMYaniti | None:
    yol = config.CACHE_DIR / f"{anahtar}.json"
    if not yol.exists():
        return None
    veri = json.loads(yol.read_text(encoding="utf-8"))
    return LLMYaniti(
        icerik=veri.get("icerik") or "",
        arac_cagrilari=[AracCagrisi(**a) for a in veri.get("arac_cagrilari", [])],
        onbellekten=True,
    )


def _onbellege_yaz(anahtar: str, yanit: LLMYaniti, etiket: str | None, model: str) -> None:
    config.CACHE_DIR.mkdir(parents=True, exist_ok=True)
    veri = {
        "etiket": etiket,
        "model": model,
        "icerik": yanit.icerik,
        "arac_cagrilari": [a.__dict__ for a in yanit.arac_cagrilari],
    }
    (config.CACHE_DIR / f"{anahtar}.json").write_text(
        json.dumps(veri, ensure_ascii=False, indent=2), encoding="utf-8"
    )


_istemci = None


def _openai_istemcisi():
    global _istemci
    if _istemci is None:
        from openai import OpenAI

        anahtar = config.eachlabs_api_key()
        if not anahtar or anahtar.startswith("buraya"):
            raise LLMHatasi("EACHLABS_API_KEY tanımlı değil (.env). Önbellekten çalışmak için USE_CACHE=1.")
        _istemci = OpenAI(base_url=config.eachlabs_base_url(), api_key=anahtar, timeout=120)
    return _istemci


def _canli_cagri(model: str, messages: list, tools: list | None, max_tokens: int) -> LLMYaniti:
    saglayici = config.llm_provider()
    if saglayici != "eachlabs":
        raise NotImplementedError(f"LLM_PROVIDER={saglayici} henüz desteklenmiyor (yalnızca eachlabs).")

    istemci = _openai_istemcisi()
    kwargs = {"model": model, "messages": messages, "max_tokens": max_tokens, "temperature": 0}
    if tools:
        kwargs["tools"] = tools

    son_hata = None
    for deneme in range(2):
        try:
            r = istemci.chat.completions.create(**kwargs)
            m = r.choices[0].message
            cagrilar = []
            for t in m.tool_calls or []:
                try:
                    args = json.loads(t.function.arguments or "{}")
                except json.JSONDecodeError:
                    args = {"_ham": t.function.arguments}
                cagrilar.append(AracCagrisi(id=t.id, ad=t.function.name, argumanlar=args))
            return LLMYaniti(icerik=m.content or "", arac_cagrilari=cagrilar)
        except Exception as e:  # ağ / sağlayıcı hatası: bir kez yeniden dene
            son_hata = e
            if deneme == 0:
                time.sleep(2)
    raise LLMHatasi(f"LLM çağrısı başarısız: {son_hata}") from son_hata


def chat(
    messages: list[dict],
    model: str,
    *,
    tools: list[dict] | None = None,
    max_tokens: int = 4000,
    etiket: str | None = None,
) -> LLMYaniti:
    """Tek giriş noktası. `etiket` yalnızca önbellek dosyasında okunabilirlik içindir."""
    if not model:
        raise LLMHatasi("Model adı boş; .env içinde LLM_MODEL_EXTRACT / LLM_MODEL_TEXT tanımlayın.")
    anahtar = _anahtar(model, messages, tools, max_tokens)

    onbellek = _onbellek_oku(anahtar)
    if config.use_cache():
        if onbellek is None:
            raise OnbellekteYok(
                f"Önbellekte kayıt yok ({etiket or anahtar}). USE_CACHE=0 ile bir kez canlı çalıştırın."
            )
        return onbellek
    # Canlı modda da aynı istek önbellekte varsa yeniden ödeme yapmayalım.
    if onbellek is not None:
        return onbellek

    yanit = _canli_cagri(model, messages, tools, max_tokens)
    _onbellege_yaz(anahtar, yanit, etiket, model)
    return yanit


def json_ayikla(metin: str):
    """Model çıktısından JSON'u ayıklar (```json çitlerini ve ön/arka metni temizler)."""
    m = metin.strip()
    if m.startswith("```"):
        m = m.split("\n", 1)[1] if "\n" in m else m[3:]
        if m.rstrip().endswith("```"):
            m = m.rstrip()[:-3]
    m = m.strip()
    try:
        return json.loads(m)
    except json.JSONDecodeError:
        bas = min((i for i in (m.find("{"), m.find("[")) if i >= 0), default=-1)
        son = max(m.rfind("}"), m.rfind("]"))
        if bas >= 0 and son > bas:
            return json.loads(m[bas : son + 1])
        raise
