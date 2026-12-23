"""Video Çeviri hattı — MOTOR. Durumu tutar, sıradaki aşamayı bilir, kaldığı yerden devam eder.

  python -I hat.py durum [--id ID]                 kuyruk ve her videonun aşama durumu
  python -I hat.py calistir [--adet N] [--id ID] [--son ASAMA] [--zorla ASAMA]
  python -I hat.py ekle [--eski] <youtube-id | url | dosya> ...
  python -I hat.py klasor                          giriş klasöründeki yeni videoları kuyruğa ekler
  python -I hat.py kesif [--adet N]                kaynak kanaldan kuyrukta olmayan en yeni N Shorts'u ekler
                                                   (calistir bunu kuyruk azalınca kendisi yapar: ayarlar → kesif)
  python -I hat.py denetle ID                      ceviri.json'u kilitsiz/kotasız denetle (hat başka videoyla meşgulken de)
  python -I hat.py onayla ID [--not "..."]         kontrol/izgara.jpg'ye bakıldı, sorun yok → teslim edilebilir
  python -I hat.py rapor [--gun YYYY-AA-GG]        günün özeti → loglar/rapor-<gün>.md
  python -I hat.py sifirla ID [ASAMA]              o aşamadan (verilmezse baştan) itibaren yeniden yapılsın

`calistir` sürerken Windows uyku moduna geçmez (SetThreadExecutionState; yalnız süreç yaşadıkça).

Kurallar (MIMARI.md):
- Aşama ATLANIR: durumu "tamam" + girdi izi (girdi dosyalarının içeriği + ayarlar + aşama sürümü) değişmemiş + doğrulama geçiyor.
- Girdi değişirse yalnız o aşama ve ONDAN SONRAKİLER yeniden çalışır.
- Hata → o video o aşamada bekler, sıradaki videoya geçilir; sonraki çalıştırma kaldığı yerden başlar.
  Aynı aşama `azami_deneme` kez hata verirse video otomatik seçilmez (--id ile elle denenir).
- Claude'un işi gereken aşama "claude_bekliyor" olur; Claude işini yapınca `calistir` tekrar çağrılır.
"""
from __future__ import annotations

import argparse
import atexit
import os
import re
import subprocess
import sys
import time
import traceback
import unicodedata
from pathlib import Path

KOK = Path(__file__).resolve().parent
sys.path.insert(0, str(KOK))  # python -I ile de kendi modüllerimizi bulalım (yalnız proje klasörü)

from asamalar import SIRA  # noqa: E402
from asamalar.bildirim import bildir  # noqa: E402
from asamalar.hata import acikla, gecici_mi  # noqa: E402
from asamalar.ortak import ClaudeBekliyor, Hata, Video, ayarlar, iz, log, oku_json, simdi, yaz_json  # noqa: E402

KUYRUK = KOK / "kuyruk.json"
KILIT = KOK / "hat.kilit"
VIDEO_UZANTILARI = {".mp4", ".mov", ".mkv", ".webm", ".m4v"}
ISARET = {"tamam": "✓", "hata": "✗", "claude_bekliyor": "C", None: "·"}


# ── Kuyruk ────────────────────────────────────────────────────────────────────

def kuyruk() -> dict:
    return oku_json(KUYRUK, {"videolar": []})


def kayit_bul(k: dict, vid: str) -> dict:
    for r in k["videolar"]:
        if r["id"] == vid:
            return r
    sys.exit(f"Kuyrukta yok: {vid}")


def youtube_id(s: str) -> str | None:
    m = re.search(r"(?:shorts/|v=|youtu\.be/)([\w-]{11})", s)
    if m:
        return m.group(1)
    return s if re.fullmatch(r"[\w-]{11}", s) and not Path(s).exists() else None


def dosya_id(yol: Path) -> str:
    t = unicodedata.normalize("NFKD", yol.stem).encode("ascii", "ignore").decode().lower()
    return "k-" + (re.sub(r"[^a-z0-9]+", "-", t).strip("-")[:40] or "video")


def ekle(degerler: list[str], eski: bool = False) -> None:
    k = kuyruk()
    var = {r["id"] for r in k["videolar"]}
    dosyalar = {r.get("dosya") for r in k["videolar"]}
    for d in degerler:
        yid = youtube_id(d)
        if yid:
            r = {"id": yid, "kaynak": "youtube", "url": f"https://www.youtube.com/shorts/{yid}"}
        else:
            p = Path(d).resolve()
            if not p.is_file():
                print(f"  ? tanınmadı (YouTube id/url ya da dosya değil): {d}")
                continue
            if str(p) in dosyalar:
                print(f"  = zaten kuyrukta: {p.name}")
                continue
            r = {"id": dosya_id(p), "kaynak": "klasor", "dosya": str(p)}
            n = 2
            while r["id"] in var:
                r["id"] = f"{dosya_id(p)}-{n}"
                n += 1
        if r["id"] in var:
            print(f"  = zaten kuyrukta: {r['id']}")
            continue
        r["eklendi"] = simdi()
        if eski:
            r["eski"] = True
        k["videolar"].append(r)
        var.add(r["id"])
        print(f"  + {r['id']}{'  (eski, işlenmeyecek)' if eski else ''}")
    yaz_json(KUYRUK, k)


def klasor_tara(ayar: dict) -> None:
    kl = Path(ayar["giris_klasoru"])
    yeni = [str(p) for p in sorted(kl.iterdir()) if p.suffix.lower() in VIDEO_UZANTILARI]
    bilinen = {r.get("dosya") for r in kuyruk()["videolar"]}
    yeni = [p for p in yeni if p not in bilinen]
    print(f"{kl}: {len(yeni)} yeni video")
    if yeni:
        ekle(yeni)


# ── Motor ─────────────────────────────────────────────────────────────────────

def girdi_izi(m, v: Video) -> str:
    """GIRDILER'de "@video" = kaynak görüntü dosyası (adı meta.json'da). Girdi okunamıyorsa iz "<yok>" olur
    → kayıtlıyla tutmaz → aşama yeniden çalışır."""
    ayar = {a: v.ayar.get(a) for a in m.AYAR}
    ek = f"{m.AD}|{m.SURUM}|{ayar}|{m.ek_iz(v) if hasattr(m, 'ek_iz') else ''}"
    try:
        return iz([v.video_yolu() if g == "@video" else v.yol(g) for g in m.GIRDILER], ek)
    except Hata:
        return "<yok>"


YTDLP_GUNCELLENDI = False


def otomatik_denemeli(m, v: Video) -> str:
    """Aşamayı çalıştırır; geçici hatada (Google yoğun, YouTube 403, ağ kopması) kendisi çare uygulayıp
    bekleyerek en çok 3 kez dener. Kalıcı hata ya da 3. başarısızlık yukarı fırlatılır."""
    global YTDLP_GUNCELLENDI
    bekleme = [60, 180]
    for deneme in range(3):
        try:
            not_ = m.calistir(v) or ""
            m.dogrula(v)
            return not_
        except ClaudeBekliyor:
            raise
        except Exception as e:  # noqa: BLE001
            metin = f"{type(e).__name__}: {e}"
            if deneme == 2 or not gecici_mi(metin) or "kotası doldu" in metin:
                raise
            if "yt-dlp" in metin and not YTDLP_GUNCELLENDI:
                YTDLP_GUNCELLENDI = True
                log("     ↻ yt-dlp güncelleniyor (YouTube indirme hatası için çare)")
                subprocess.run([sys.executable, "-m", "pip", "install", "-q", "-U", "yt-dlp"], capture_output=True)
            log(f"     ↻ geçici hata ({acikla(metin)}) — {bekleme[deneme]} sn sonra kendiliğinden yeniden deneniyor")
            time.sleep(bekleme[deneme])
    raise Hata("ulaşılmamalı")


def video_isle(v: Video, son: str | None = None, zorla: set[str] = frozenset()) -> str:
    """Aşamaları sırayla yürütür. Dönüş: tamam | hata | claude_bekliyor | bekliyor | durdu"""
    v.klasor.mkdir(parents=True, exist_ok=True)
    for m in SIRA:
        ad, k = m.AD, v.asama(m.AD)
        eksik = [o for o in m.ONCEKI if v.asama(o).get("durum") != "tamam"]
        if eksik:
            log(f"  ·  {ad}: önce {', '.join(eksik)} bitmeli")
            return "bekliyor"
        gi = girdi_izi(m, v)
        if k.get("durum") == "tamam" and k.get("girdi_izi") == gi and ad not in zorla:
            try:
                m.dogrula(v)
                log(f"  ⏭  {ad}: zaten tamam — atlandı")
                if ad == son:
                    return "durdu"
                continue
            except Hata as e:
                log(f"  ↻  {ad}: çıktı bozuk ({e}) — yeniden çalışıyor")
        elif k.get("durum") == "tamam":
            log(f"  ↻  {ad}: {'elle zorlandı' if ad in zorla else 'girdisi değişti'} — yeniden çalışıyor")
        elif k.get("durum") == "hata":
            log(f"  ↻  {ad}: önceki denemede hata vardı ({k.get('hata')}) — tekrar deneniyor")

        log(f"  ▶  {ad} …")
        t0 = time.time()
        try:
            not_ = otomatik_denemeli(m, v)
        except ClaudeBekliyor as e:  # olağan iş adımı: gruba yazılmaz (Claude günlük görevde bakar)
            v.durum["asamalar"][ad] = {"durum": "claude_bekliyor", "girdi_izi": gi, "not": str(e), "zaman": simdi()}
            v.kaydet()
            log(f"  C  {ad}: Claude bekleniyor — {e}")
            return "claude_bekliyor"
        except Exception as e:  # noqa: BLE001 — her hata kaydedilir, hat durmaz
            deneme = k.get("deneme", 0) + 1 if k.get("durum") == "hata" else 1
            v.durum["asamalar"][ad] = {"durum": "hata", "girdi_izi": gi, "hata": f"{type(e).__name__}: {e}",
                                       "deneme": deneme, "zaman": simdi()}
            v.kaydet()
            log(f"  ✗  {ad}: {type(e).__name__}: {e}  (deneme {deneme})")
            # gruba burada yazılmaz: kendiliğinden düzelmeyen hatayı telegram/bot.py (sorun_tara) açık dille bildirir
            log(traceback.format_exc(), yalniz_dosya=True)
            return "hata"
        v.durum["asamalar"][ad] = {"durum": "tamam", "girdi_izi": gi,
                                   "cikti_izi": iz([v.yol(c) for c in m.CIKTILAR]),
                                   "sure_sn": round(time.time() - t0, 1), "zaman": simdi(), "not": not_}
        v.kaydet()
        log(f"  ✓  {ad} ({time.time() - t0:.0f} sn) {not_}")
        # aynı montaj çıktısı yeniden teslim edilince (ör. GitHub'da reels için teslim tekrar çalışır) ✅ ikinci kez gitmesin (2026-12-23)
        montaj_izi = v.asama("montaj").get("cikti_izi")
        if ad == "teslim" and montaj_izi and v.durum.get("bildirilen_montaj") == montaj_izi:
            pass
        elif ad == "teslim":
            v.durum["bildirilen_montaj"] = montaj_izi
            v.kaydet()
            bildir(f"✅ Video hazır: {Path((oku_json(v.yol('teslim.json')) or {}).get('dosya') or v.id).name} ({v.id}). Sırada reels ve Instagram planlaması.", video_id=v.id,
                   yanit_mesaj_id=v.kayit.get("telegram_mesaj_id"))
        if ad == son:
            return "durdu"
    return "tamam"


def is_var_mi(v: Video) -> bool:
    """Videonun yapılacak işi var mı? (her aşama tamam + girdi izi aynı → yok)"""
    for m in SIRA:
        k = v.asama(m.AD)
        if k.get("durum") != "tamam" or k.get("girdi_izi") != girdi_izi(m, v):
            return True
    return False


def takildi_mi(v: Video, azami: int) -> str | None:
    for m in SIRA:
        k = v.asama(m.AD)
        if k.get("durum") == "hata" and k.get("deneme", 0) >= azami:
            return m.AD
    return None


def kilitle() -> None:
    try:
        fd = os.open(KILIT, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except FileExistsError:
        yas = time.time() - KILIT.stat().st_mtime
        if yas < 6 * 3600:
            sys.exit(f"Hat zaten çalışıyor ({yas / 60:.0f} dk önce başladı). Takıldıysa {KILIT.name} dosyasını sil.")
        KILIT.unlink()
        return kilitle()
    os.write(fd, f"{os.getpid()} {simdi()}".encode())
    os.close(fd)
    atexit.register(lambda: KILIT.unlink(missing_ok=True))


def uyanik_tut() -> None:
    """Hat çalışırken Windows uyku moduna geçmesin (yalnız bu süreç yaşadıkça; ayar değiştirmez).
    Faz 0'da render gece uykuya takılmıştı."""
    if os.name == "nt":
        import ctypes
        ES_CONTINUOUS, ES_SYSTEM_REQUIRED = 0x80000000, 0x00000001
        ctypes.windll.kernel32.SetThreadExecutionState(ES_CONTINUOUS | ES_SYSTEM_REQUIRED)
        atexit.register(lambda: ctypes.windll.kernel32.SetThreadExecutionState(ES_CONTINUOUS))


def bekleyenler(ayar: dict) -> list[dict]:
    """Otomatik seçilebilecek videolar (bitmemiş, eski/atla değil, takılmamış)."""
    out = []
    for r in kuyruk()["videolar"]:
        if r.get("eski") or r.get("atla") or r.get("bitti"):
            continue
        if takildi_mi(Video(r, ayar), ayar["azami_deneme"]):
            continue
        out.append(r)
    return out


def kesif(ayar: dict, adet: int) -> list[str]:
    """Kaynak kanalın Shorts listesinden kuyrukta olmayan en yeni `adet` videoyu ekler."""
    r = subprocess.run(["yt-dlp", "-q", "--no-warnings", "--encoding", "utf-8", "--flat-playlist", "--print", "%(id)s\t%(title)s",
                        ayar["kaynak_kanal"]], capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode:
        log(f"⚠ kanal listesi alınamadı: {(r.stderr.strip().splitlines() or ['?'])[-1]}")
        return []
    k = kuyruk()
    var = {x["id"] for x in k["videolar"]}
    eklenen = []
    for satir in r.stdout.splitlines():
        vid, _, baslik = satir.partition("\t")
        if vid and vid not in var and len(eklenen) < adet:
            k["videolar"].append({"id": vid, "kaynak": "youtube", "url": f"https://www.youtube.com/shorts/{vid}",
                                  "baslik_tr": baslik.strip(), "eklendi": simdi(), "kesif": True})
            eklenen.append(vid)
    yaz_json(KUYRUK, k)
    log(f"kanal keşfi: {len(r.stdout.splitlines())} Shorts, {len(eklenen)} yeni eklendi" +
        (f" ({', '.join(eklenen)})" if eklenen else ""))
    return eklenen


def calistir(ayar: dict, adet: int, vid: str | None, son: str | None, zorla: set[str]) -> None:
    kilitle()
    uyanik_tut()
    if not vid and len(bekleyenler(ayar)) < ayar["kesif"]["bekleyen_en_az"]:
        kesif(ayar, ayar["kesif"]["eklenecek"])
    k = kuyruk()
    if vid:
        secilen = [Video(kayit_bul(k, vid), ayar)]
    else:
        secilen = []
        for r in sorted(k["videolar"], key=lambda x: -x.get("oncelik", 0)):  # Telegram/RSS'ten gelen yeniler önce
            if r.get("eski") or r.get("atla") or r.get("bitti"):
                continue
            v = Video(r, ayar)
            t = takildi_mi(v, ayar["azami_deneme"])
            if t:
                log(f"⚠ {v.id}: '{t}' aşaması {ayar['azami_deneme']} kez hata verdi — elle bakılmalı, atlandı")
                continue
            if is_var_mi(v):
                secilen.append(v)
            if len(secilen) >= adet:
                break
    if not secilen:
        log("Yapılacak iş yok.")
        return
    sonuclar = {}
    for v in secilen:
        log(f"▶ {v.id}  ({v.kayit.get('kaynak')})")
        sonuclar[v.id] = video_isle(v, son, zorla)
    log("SONUÇ: " + " · ".join(f"{i}={s}" for i, s in sonuclar.items()))


def durum_yaz(ayar: dict, vid: str | None) -> None:
    k = kuyruk()
    adlar = [m.AD for m in SIRA]
    print("aşamalar: " + " ".join(f"{i + 1}={a}" for i, a in enumerate(adlar)) + "   (✓ tamam · ✗ hata · C Claude · · yok)")
    for r in k["videolar"]:
        if vid and r["id"] != vid:
            continue
        if r.get("eski") and not vid:
            continue
        v = Video(r, ayar)
        isaret = "".join(ISARET.get(v.asama(a).get("durum"), "?") for a in adlar)
        baslik = r.get("baslik_tr") or (oku_json(v.yol("kaynak", "meta.json")) or {}).get("title", "")
        print(f"  {isaret}  {r['id']:<22} {baslik}" + (f"  → {r['cikti']}" if r.get("cikti") else ""))
        for a in adlar:
            s = v.asama(a)
            if s.get("durum") == "hata" or (vid and s):
                print(f"        {a}: {s.get('durum')} {s.get('hata') or s.get('not') or ''}")
    eski = sum(1 for r in k["videolar"] if r.get("eski"))
    print(f"(eski akışla bitmiş {eski} video listelenmedi)" if eski and not vid else "")


def rapor(ayar: dict, gun: str | None = None) -> None:
    """Günün özeti → ekrana + loglar/rapor-<gün>.md: teslim edilenler, Claude'u bekleyenler, hatalar, kota, kuyruk."""
    from datetime import date
    gun = gun or date.today().isoformat()
    k = kuyruk()
    teslim, bekleyen, hatali = [], [], []
    for r in k["videolar"]:
        if r.get("eski"):
            continue
        v = Video(r, ayar)
        if r.get("bitti") and str(r.get("bitis", "")).startswith(gun):
            t = oku_json(v.yol("teslim.json")) or {}
            teslim.append(f"- `{r['cikti']}` ({t.get('boyut_mb', '?')} MB) ← {r['id']} {r.get('baslik_tr', '')}")
        for m in SIRA:
            s = v.asama(m.AD)
            if s.get("durum") == "claude_bekliyor":
                bekleyen.append(f"- {r['id']} · {m.AD}: {s.get('not', '')}")
            elif s.get("durum") == "hata":
                hatali.append(f"- {r['id']} · {m.AD} (deneme {s.get('deneme')}): {s.get('hata', '')}")
    kota = oku_json(KOK / "kota.json", {})
    sira = [r["id"] for r in bekleyenler(ayar)]
    satirlar = [f"# Video Çeviri — günlük rapor {gun}", "",
                f"## Teslim edilen ({len(teslim)}) → `{ayar['cikti_klasoru']}`", *(teslim or ["- yok"]), "",
                f"## Claude'u bekleyen ({len(bekleyen)})", *(bekleyen or ["- yok"]), "",
                f"## Hata ({len(hatali)})", *(hatali or ["- yok"]), "",
                f"Gemini kotası: {kota.get('istek', 0)}/{ayar['gemini']['gunluk_kota']} (gün {kota.get('gun', '?')}, Pasifik)",
                f"Kuyrukta bekleyen: {len(sira)} — {', '.join(sira[:8])}"]
    metin = "\n".join(satirlar) + "\n"
    (KOK / "loglar").mkdir(exist_ok=True)
    (KOK / "loglar" / f"rapor-{gun}.md").write_text(metin, encoding="utf-8")
    print(metin)


def sifirla(vid: str, asama: str | None) -> None:
    v = Video(kayit_bul(kuyruk(), vid), ayarlar())
    adlar = [m.AD for m in SIRA]
    bas = adlar.index(asama) if asama else 0
    for a in adlar[bas:]:
        v.durum["asamalar"].pop(a, None)
    v.kaydet()
    print(f"{vid}: {', '.join(adlar[bas:])} yeniden yapılacak")


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(description="Video Çeviri hattı")
    alt = p.add_subparsers(dest="komut", required=True)
    d = alt.add_parser("durum")
    d.add_argument("--id")
    c = alt.add_parser("calistir")
    c.add_argument("--adet", type=int)
    c.add_argument("--id")
    c.add_argument("--son", choices=[m.AD for m in SIRA], help="bu aşamadan sonra dur")
    c.add_argument("--zorla", action="append", default=[], choices=[m.AD for m in SIRA])
    e = alt.add_parser("ekle")
    e.add_argument("--eski", action="store_true", help="eski akışla bitmiş, işlenmeyecek")
    e.add_argument("deger", nargs="+")
    alt.add_parser("klasor")
    ks = alt.add_parser("kesif", help="kaynak kanaldan yeni Shorts'ları kuyruğa ekle")
    ks.add_argument("--adet", type=int, default=6)
    dn = alt.add_parser("denetle", help="ceviri.json'u kilitsiz ve kotasız denetle (hat çalışırken de)")
    dn.add_argument("id")
    o = alt.add_parser("onayla", help="kontrol/izgara.jpg'ye bakıldı, sorun yok")
    o.add_argument("id")
    o.add_argument("--not", dest="not_", default="")
    rp = alt.add_parser("rapor")
    rp.add_argument("--gun")
    s = alt.add_parser("sifirla")
    s.add_argument("id")
    s.add_argument("asama", nargs="?", choices=[m.AD for m in SIRA])
    a = p.parse_args()

    # 2026-12-23: asıl kuyruk SUNUCUDA (sunucu/yonetici.py). Bu dosya duran makinede (laptop) yeni video seçen komutlar çalışmaz;
    # yoksa aynı videolar iki yerde işlenir ve Gemini kotası iki sayaçla aşılır. Tek video için `calistir --id` serbest.
    if (Path(__file__).resolve().parent / "sunucu_asil.txt").exists() and \
            (a.komut in ("kesif", "klasor") or (a.komut == "calistir" and not a.id)):
        sys.exit("⛔ Asıl kuyruk artık sunucuda (sunucu_asil.txt). Günlük iş için gunluk-gorev.md'ye bak: "
                 "ssh videoceviri@45.81.115.169 'cd ~/vc && .venv/bin/python -I hat.py durum'")

    ayar = ayarlar()
    if a.komut == "durum":
        durum_yaz(ayar, a.id)
    elif a.komut == "calistir":
        calistir(ayar, a.adet or ayar["gunluk_adet"], a.id, a.son, set(a.zorla))
    elif a.komut == "ekle":
        ekle(a.deger, a.eski)
    elif a.komut == "klasor":
        klasor_tara(ayar)
    elif a.komut == "kesif":
        kesif(ayar, a.adet)
    elif a.komut == "denetle":
        from asamalar import ceviri
        print(ceviri.ozet(Video(kayit_bul(kuyruk(), a.id), ayar)))
    elif a.komut == "onayla":
        from asamalar import kontrol
        print(kontrol.onayla(Video(kayit_bul(kuyruk(), a.id), ayar), a.not_))
    elif a.komut == "rapor":
        rapor(ayar, a.gun)
    elif a.komut == "sifirla":
        sifirla(a.id, a.asama)


if __name__ == "__main__":
    main()
