"""5) transkript — müziksiz Türkçe konuşmayı (konusma.wav) cümlelere ve kelime zamanlarına döker.

faster-whisper large-v3-turbo, işlemcide int8 (Faz 0: ekrandaki altyazıyla %100 örtüştü). Yerel, ücretsiz.
Cümle sınırı: kelime .?! ile bitiyorsa ya da iki kelime arasında `bolme_sessizligi` saniyeden uzun sessizlik varsa.

Çıktı: tr_transkript.json {"dil", "model", "cumleler": [{"no", "bas", "son", "metin", "kelimeler": [{"w","s","e","p"}]}]}
"""
from __future__ import annotations

from .ortak import Hata, Video, oku_json, wav_sure, yaz_json

AD = "transkript"
ONCEKI = ["muzik_ayir"]
GIRDILER = ["konusma.wav"]
CIKTILAR = ["tr_transkript.json"]
AYAR = ("whisper",)
SURUM = 1


def calistir(v: Video) -> str:
    from faster_whisper import WhisperModel

    a = v.ayar["whisper"]
    m = WhisperModel(a["tr_model"], device="cpu", compute_type="int8")
    seg, bilgi = m.transcribe(str(v.yol("konusma.wav")), language="tr", vad_filter=True, beam_size=5,
                              word_timestamps=True, initial_prompt=a.get("tr_ipucu") or None)
    kel = [{"w": w.word.strip(), "s": round(w.start, 3), "e": round(w.end, 3), "p": round(w.probability, 3)}
           for s in seg for w in (s.words or []) if w.word.strip()]
    if not kel:
        raise Hata("Whisper hiç kelime duymadı (konusma.wav boş mu?)")

    cumleler, simdiki = [], []
    for i, k in enumerate(kel):
        simdiki.append(k)
        son_kelime = i + 1 == len(kel)
        bosluk = 0 if son_kelime else kel[i + 1]["s"] - k["e"]
        if son_kelime or k["w"][-1] in ".?!" or bosluk > a["bolme_sessizligi"]:
            cumleler.append({"no": len(cumleler) + 1, "bas": simdiki[0]["s"], "son": simdiki[-1]["e"],
                             "metin": " ".join(x["w"] for x in simdiki), "kelimeler": simdiki})
            simdiki = []
    yaz_json(v.yol("tr_transkript.json"), {"dil": bilgi.language, "model": a["tr_model"], "cumleler": cumleler})
    supheli = sum(1 for k in kel if k["p"] < 0.5)
    return f"{len(cumleler)} cümle · {len(kel)} kelime · {supheli} düşük güvenli kelime"


def dogrula(v: Video) -> None:
    t = oku_json(v.yol("tr_transkript.json"))
    if not t or not t.get("cumleler"):
        raise Hata("tr_transkript.json yok ya da boş")
    if t["dil"] != "tr":
        raise Hata(f"dil tr değil: {t['dil']}")
    onceki = -1.0
    for c in t["cumleler"]:
        if not c["metin"].strip() or c["son"] < c["bas"] or c["bas"] < onceki - 0.05:
            raise Hata(f"cümle {c['no']} zamanı/metni geçersiz")
        onceki = c["bas"]
    if t["cumleler"][-1]["son"] > wav_sure(v.yol("konusma.wav")) + 0.5:
        raise Hata("transkript sesin süresini aşıyor")
