"""Elimizdeki bütün videoların tablosu + görüntü parmak izleri (mükerrer kontrolü için).

  python -I tablo.py                 video_tablosu.json + VIDEO_TABLOSU.md'yi günceller (izler önbellekten, yalnız yeniler hesaplanır)
  python -I tablo.py ara <dosya>     bu video bizde var mı? (en benzer 3 kayıt; ≥ 0.8 = aynı video)

Kaynaklar: kuyruk.json (her kayıt) · is/<id>/kaynak/video.* ya da giriş dosyası · çıktı klasörü · reels/<id>/ayar.json → reels
dosyası · reels/durum_listesi.md (Instagram durumu). Telegram botu Hamdi abinin attığı her videoyu `ara` ile buna karşı denetler.
"""
from __future__ import annotations

import glob
import json
import os
import re
import sys
from pathlib import Path

KOK = Path(__file__).resolve().parent
sys.path.insert(0, str(KOK))
from asamalar.parmak_izi import benzerlik, iz_cikar  # noqa: E402

TABLO = KOK / "video_tablosu.json"
MD = KOK / "VIDEO_TABLOSU.md"
CIKTI = Path(r"C:\Users\ASUS\Desktop\İspanyolca\Türkçe- Çevrilen")
REELS = Path(r"C:\Users\ASUS\Desktop\İspanyolca\Reels")


def oku(p, vars_):
    try:
        return json.loads(Path(p).read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return vars_


def kaynak_yolu(r: dict) -> str | None:
    g = sorted(glob.glob(str(KOK / "is" / r["id"] / "kaynak" / "video.*")))
    if g:
        return g[0]
    if r.get("dosya") and os.path.exists(r["dosya"]):
        return r["dosya"]
    return None


def instagram_durumu() -> dict:
    out = {}
    for satir in (KOK / "reels" / "durum_listesi.md").read_text(encoding="utf-8").splitlines():
        h = [x.strip() for x in satir.split("|")]
        if len(h) > 4 and re.fullmatch(r"\d+", h[1] or ""):
            out[h[2]] = f"{h[3]} ({h[4]})" if h[3].startswith("⛔") and h[4] else h[3]
    return out


def guncelle() -> list[dict]:
    eski = {x["id"]: x for x in oku(TABLO, [])}
    ig = instagram_durumu()
    tablo = []
    for r in oku(KOK / "kuyruk.json", {"videolar": []})["videolar"]:
        kay = kaynak_yolu(r)
        x = {"id": r["id"], "baslik_tr": r.get("baslik_tr") or oku(KOK / "is" / r["id"] / "kaynak" / "meta.json", {}).get("title")
                 or Path(r.get("dosya") or "").stem,
             "kaynak": r.get("kaynak"), "url": r.get("url"), "dosya": kay, "cikti": r.get("cikti"),
             "durum": "bitti" if r.get("bitti") or r.get("eski") else "atlandı" if r.get("atla") else "işleniyor"}
        ay = oku(KOK / "reels" / r["id"] / "ayar.json", {})
        if ay.get("cikti") and Path(ay["cikti"]).exists():
            x["reels"] = Path(ay["cikti"]).name
            x["instagram"] = ig.get(Path(ay["cikti"]).stem.removesuffix("_reels"), "")
        o = eski.get(r["id"], {})
        if kay and o.get("dosya") == kay and o.get("iz"):
            x["iz"] = o["iz"]
        elif kay:
            x["iz"] = iz_cikar(kay)
        tablo.append(x)
    TABLO.write_text(json.dumps(tablo, ensure_ascii=False, indent=1), encoding="utf-8")
    satirlar = ["# Elimizdeki videolar (otomatik — `python -I tablo.py`)", "",
                "Mükerrer kontrolü: Telegram'dan gelen her video bu tablodaki görüntü parmak izleriyle karşılaştırılır (`tablo.py ara`).", "",
                "| # | id | Türkçe başlık | kaynak | İspanyolca çıktı | reels | Instagram |", "|---|---|---|---|---|---|---|"]
    for i, x in enumerate(tablo, 1):
        satirlar.append(f"| {i} | {x['id']} | {x['baslik_tr'][:60]} | {x['kaynak']} | {x.get('cikti') or x['durum']} | "
                        f"{'✓' if x.get('reels') else ''} | {x.get('instagram', '')} |")
    MD.write_text("\n".join(satirlar) + "\n", encoding="utf-8")
    return tablo


def ara(yol: str, tablo: list[dict] | None = None, haric: str | None = None) -> list[tuple[float, dict]]:
    tablo = tablo or oku(TABLO, []) or guncelle()
    a = iz_cikar(yol)
    sonuc = sorted(((benzerlik(a, x.get("iz")), x) for x in tablo if x["id"] != haric), key=lambda t: -t[0])
    return sonuc[:3]


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if len(sys.argv) > 2 and sys.argv[1] == "ara":
        for s, x in ara(sys.argv[2]):
            print(f"{s:.2f}  {x['id']}  {x['baslik_tr']}  -> {x.get('cikti') or x['durum']}")
    else:
        t = guncelle()
        print(f"{len(t)} video, {sum(1 for x in t if x.get('iz'))} parmak izli -> {MD.name}")
