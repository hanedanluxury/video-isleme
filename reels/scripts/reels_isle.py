"""Onaylı bir videonun teslimi + reels'i tek komutta (laptopsuz hat, 4. aşama; GitHub Actions'ta da laptopta da çalışır).

  python -I reels/scripts/reels_isle.py <id>

Ön koşul: kontrol onaylı (`hat.py onayla <id>`) ve `reels/<id>/ayar.json` (hook, kirp… — Claude yazar; "cikti" yazılmaz).
Sıra (CLAUDE.md kuralı: temiz video TESLİMDEN ÖNCE, teslim yamaları siler):
  1. reels/<id>/temiz.mp4 yoksa ve yamalar duruyorsa → temiz_video.py
  2. hat.py calistir --id <id>  → teslim (✅ bildirimi hat.py'den)
  3. temiz.mp4 hâlâ yoksa (yamalar önceden silinmiş) → temiz_video.py (temizle'yi yeniden çalıştırır)
  4. reels_yap.py → cikti/reels/<ad>_reels.mp4
  5. reels/<id>/kapak.jpg (1. sn) + tabaka.jpg (1 kare/sn) — Claude bunlara bakar
  6. Gemini ses kontrolü → reels/ses_kontrol/<ad>_reels.json
  7. Telegram önizlemesi (bot en çok 50 MB gönderir): büyükse cikti/reels/<ad>_onizleme.mp4
Sonuç: reels/<id>/reels.json {"reels", "onizleme", "boyut_mb", "ses": severity, "zaman"}.
Gruba gönderim burada YAPILMAZ: Claude tabakaya baktıktan sonra sunucuda `sunucu/reels_gonder.py <id>`.
"""
import json, os, subprocess, sys, time
from pathlib import Path

KOK = Path(__file__).resolve().parents[2]
PY = [sys.executable, "-I"]
vid = sys.argv[1]
IS, RD = KOK / "is" / vid, KOK / "reels" / vid
CK = KOK / "cikti" / "reels"


def calis(*komut, **kw):
    t = time.time()
    r = subprocess.run([str(k) for k in komut], cwd=KOK, capture_output=True, text=True, encoding="utf-8", errors="replace", **kw)
    print(f"[{round(time.time() - t)} sn] {' '.join(str(k) for k in komut)[:120]}\n{(r.stdout + r.stderr)[-1500:]}", flush=True)
    return r


def dur(neden):
    json.dump({"hata": neden, "zaman": time.strftime("%Y-%m-%d %H:%M:%S")}, open(RD / "reels.json", "w", encoding="utf-8"), ensure_ascii=False)
    sys.exit(f"DUR: {neden}")


RD.mkdir(parents=True, exist_ok=True)
if not (RD / "ayar.json").exists():
    dur("reels/<id>/ayar.json yok (hook/kirp Claude yazar)")
temiz = RD / "temiz.mp4"
if not temiz.exists() and (IS / "yama").exists():
    calis(*PY, "reels/scripts/temiz_video.py", vid, temiz)
calis(*PY, "hat.py", "calistir", "--id", vid)
teslim = json.load(open(IS / "teslim.json", encoding="utf-8")) if (IS / "teslim.json").exists() else None
if not teslim:
    dur("teslim olmadı (kontrol onaylı mı? hat.py durum)")
if not temiz.exists():
    calis(*PY, "reels/scripts/temiz_video.py", vid, temiz)
if not temiz.exists():
    dur("temiz video üretilemedi")

ad = Path(teslim["dosya"]).stem
CK.mkdir(parents=True, exist_ok=True)
reels = CK / f"{ad}_reels.mp4"
ayar = {**json.load(open(RD / "ayar.json", encoding="utf-8")), "cikti": str(reels)}
gecici_ayar = RD / "_ayar_isle.json"
json.dump(ayar, open(gecici_ayar, "w", encoding="utf-8"), ensure_ascii=False)
calis(*PY, "reels/scripts/reels_yap.py", vid, temiz, gecici_ayar)
gecici_ayar.unlink(missing_ok=True)
if not reels.exists() or reels.stat().st_size < 100_000:
    dur("reels_yap çıktı vermedi")

calis("ffmpeg", "-v", "error", "-y", "-ss", "1", "-i", reels, "-frames:v", "1", "-q:v", "3", RD / "kapak.jpg")
calis("ffmpeg", "-v", "error", "-y", "-i", reels, "-vf", "fps=1,scale=120:-1,tile=14x6", "-frames:v", "1", "-q:v", "4", RD / "tabaka.jpg")

ses = "?"
r = calis(*PY, "deneme/gemini_ses_kontrol.py", reels, "--yeniden")
sj = KOK / "reels" / "ses_kontrol" / f"{reels.stem}.json"
if sj.exists():
    ses = json.load(open(sj, encoding="utf-8")).get("severity", "?")

onizleme = reels
if reels.stat().st_size > 48e6:
    sure = float(calis("ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", reels).stdout.strip() or 90)
    kbit = int(44e6 * 8 / sure / 1000) - 128   # 44 MB hedef, ses 128k
    onizleme = CK / f"{ad}_onizleme.mp4"
    calis("ffmpeg", "-v", "error", "-y", "-i", reels, "-vf", "scale=720:-2", "-c:v", "libx264", "-preset", "medium",
          "-b:v", f"{kbit}k", "-maxrate", f"{kbit}k", "-bufsize", f"{2 * kbit}k", "-c:a", "aac", "-b:a", "128k",
          "-movflags", "+faststart", onizleme)
sonuc = {"reels": f"cikti/reels/{reels.name}", "onizleme": f"cikti/reels/{onizleme.name}",
         "boyut_mb": round(reels.stat().st_size / 1e6, 1), "onizleme_mb": round(onizleme.stat().st_size / 1e6, 1),
         "ses": ses, "video": Path(teslim["dosya"]).name, "zaman": time.strftime("%Y-%m-%d %H:%M:%S")}
json.dump(sonuc, open(RD / "reels.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("REELS_TAMAM", json.dumps(sonuc, ensure_ascii=False), flush=True)
