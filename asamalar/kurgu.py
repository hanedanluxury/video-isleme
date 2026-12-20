"""8) kurgu — bütün parçaları zaman çizelgesine yerleştirir → kurgu.json (Remotion girdisi, biçim: montaj/src/tipler.ts).

Ses kuralı (eski seslendir.py ile aynı): her İspanyolca cümle, karşılığı olan Türkçe cümlenin başladığı anda başlar;
önceki cümle bitmeden başlamaz (zincirli, üst üste binmez); sonraki Türkçe cümleye kadar sığmazsa en çok
`azami_hiz` kadar hızlanır — TONU KORUNARAK (ortak.zaman_esnet), ses izi es_ses_kurgu.wav olarak hazır yazılır. Altyazı İspanyolca sesle aynı anda akar: cümle, kelime zamanlarına göre
`azami_karakter`'lik parçalara bölünür, her parça ilk kelimesi okunurken görünür.
Türkçe konuşma montaja HİÇ girmez; müzik (muzik_ayir kullan=true ise) konuşma altında kısılır.
"""
from __future__ import annotations

from fractions import Fraction

import numpy as np

from .ortak import ClaudeBekliyor, Hata, Video, oku_json, wav_oku, wav_yaz, yaz_json, zaman_esnet

AD = "kurgu"
ONCEKI = ["temizle", "seslendir"]
GIRDILER = ["tr_transkript.json", "ceviri.json", "es_hizalama.json", "es_ses.wav", "bant.json", "yama.json",
            "muzik_ayir.json", "kaynak/meta.json"]
SES_IZI = "es_ses_kurgu.wav"
CIKTILAR = ["kurgu.json", SES_IZI]
AYAR = ("muzik", "seslendirme", "altyazi")
SURUM = 3  # 3: ses izi Python'da tonu koruyarak hızlandırılıp hazır yerleştiriliyor (sesHazir)


# Altyazı parçası bunlarla BİTMESİN ("…fábricas gigantes con" | "tecnología."), sonrakinin başına geçsin.
BAGLAC = {"a", "al", "como", "con", "cuya", "cuyo", "de", "del", "e", "el", "en", "es", "la", "las", "lo", "los", "mi",
          "mis", "ni", "no", "o", "para", "por", "que", "se", "sin", "su", "sus", "te", "tu", "tus", "u", "un", "una", "y"}
# Önünden bölmek doğal olan bağlaçlar ("…materia prima | ni su propia energía…")
ONUNDE_BOL = {"y", "e", "ni", "o", "u", "que", "pero", "cuya", "cuyo", "donde", "porque", "aunque"}


def _parcala(kel: list[dict], azami: int) -> list[list[dict]]:
    """Cümleyi en az sayıda, BOYCA DENK parçaya böler (dinamik programlama). Virgülde bölmek ödüllendirilir;
    bağlaçla/tanımlıkla bitmek ve tek kelimelik parça cezalandırılır; azami*1.15'i aşan parça olmaz."""
    w = [k["w"] for k in kel]
    uz = lambda a, b: len(" ".join(w[a:b]))  # noqa: E731
    toplam = uz(0, len(w))
    if toplam <= azami:
        return [kel]
    sonsuz = float("inf")
    for n in range(-(-toplam // azami), len(w) + 1):
        hedef = toplam / n
        # m[j][i]: ilk i kelimeyi j parçaya bölmenin en düşük maliyeti
        m = [[sonsuz] * (len(w) + 1) for _ in range(n + 1)]
        geri = [[0] * (len(w) + 1) for _ in range(n + 1)]
        m[0][0] = 0
        for j in range(1, n + 1):
            for i in range(1, len(w) + 1):
                for a in range(i):
                    if m[j - 1][a] == sonsuz:
                        continue
                    L = uz(a, i)
                    if L > azami * 1.15:
                        continue
                    son = w[i - 1]
                    c = (L - hedef) ** 2 / hedef
                    if i < len(w):
                        c += 40 if son.lower().strip(",;:") in BAGLAC else 0
                        c -= 25 if son[-1] in ",;:" else 0
                        c -= 20 if w[i].lower().strip("¿¡") in ONUNDE_BOL else 0
                    c += 30 if i - a == 1 else 0
                    if m[j - 1][a] + c < m[j][i]:
                        m[j][i], geri[j][i] = m[j - 1][a] + c, a
        if m[n][len(w)] < sonsuz:
            sinirlar, i = [], len(w)
            for j in range(n, 0, -1):
                sinirlar.append((geri[j][i], i))
                i = geri[j][i]
            return [kel[a:b] for a, b in reversed(sinirlar)]
    return [kel]


def ses_izi_yaz(v: Video, cumleler: list[dict], sure: float) -> None:
    """SURUM 3: İspanyolca sesi video zaman çizelgesine hazır yerleştirir → es_ses_kurgu.wav (videoyla aynı uzunlukta).
    Hızlanan cümleler zaman_esnet ile TONU KORUNARAK kısaltılır; Remotion bu izi hızlandırmadan, tek parça çalar."""
    x, sr = wav_oku(v.yol("es_ses.wav"))
    x = x.mean(0)
    iz_ = np.zeros(int(round(sure * sr)) + 1, np.float32)
    kenar = int(0.006 * sr)
    yumusat = np.linspace(0, 1, kenar, dtype=np.float32)
    for c in cumleler:
        parca = zaman_esnet(x[int(round(c["kaynakBas"] * sr)):int(round(c["kaynakSon"] * sr))], c["hiz"], sr)
        if len(parca) > 2 * kenar:  # 6 ms giriş/çıkış: kesim yerinde tık olmasın
            parca[:kenar] *= yumusat
            parca[-kenar:] *= yumusat[::-1]
        b = int(round(c["bas"] * sr))
        parca = parca[:max(0, len(iz_) - b)]
        iz_[b:b + len(parca)] += parca
    wav_yaz(v.yol(SES_IZI), np.clip(iz_, -1, 1), sr)


def kapak_listesi(c: dict) -> list[dict]:
    """ceviri.json'daki "kapaklar" listesi ya da tek "kapak" → kurgu.json biçimi."""
    ham = c.get("kapaklar") or ([c["kapak"]] if c.get("kapak") else [])
    return [{"bas": float(k.get("bas", 0)), "son": float(k["son"]), "kutu": k["kutu"], "satirlar": k["satirlar"],
             "stil": k.get("stil", "baslik")} for k in ham]


def calistir(v: Video) -> str:
    s, a, mz = v.ayar["seslendirme"], v.ayar["altyazi"], v.ayar["muzik"]
    meta = v.meta()
    t = oku_json(v.yol("tr_transkript.json"))
    h = oku_json(v.yol("es_hizalama.json"))
    bant = oku_json(v.yol("bant.json"))["bant"]
    yama = oku_json(v.yol("yama.json"))
    muzik = oku_json(v.yol("muzik_ayir.json"))
    sure = meta["sure"]
    tr_bas = {c["no"]: c["bas"] for c in t["cumleler"]}
    birimler = h["birimler"]

    cumleler, altyazilar, imlec, kaymalar = [], [], 0.0, []
    for i, b in enumerate(birimler):
        tb = tr_bas[min(b["nolar"])]
        d = b["kaynakSon"] - b["kaynakBas"]
        bas = max(tb, imlec)
        sonraki = tr_bas[min(birimler[i + 1]["nolar"])] if i + 1 < len(birimler) else sure
        hiz = min(s["azami_hiz"], max(1.0, d / max(0.3, sonraki - 0.1 - bas)))
        son = bas + d / hiz
        cumleler.append({"bas": round(bas, 3), "kaynakBas": b["kaynakBas"], "kaynakSon": b["kaynakSon"], "hiz": round(hiz, 3)})
        kaymalar.append((bas - tb, b["nolar"]))
        kel = [{"w": k["w"],
                "s": bas + (min(max(k["s"], b["kaynakBas"]), b["kaynakSon"]) - b["kaynakBas"]) / hiz}
               for k in b["kelimeler"]]
        parcalar = _parcala(kel, a["azami_karakter"])
        for j, p in enumerate(parcalar):
            a_son = parcalar[j + 1][0]["s"] - 0.03 if j + 1 < len(parcalar) else son + a["son_bekleme"]
            altyazilar.append({"bas": max(bas - 0.05, p[0]["s"] - 0.05), "son": a_son, "metin": " ".join(x["w"] for x in p)})
        imlec = son + s["cumle_arasi"]

    if son > sure + 0.02:
        raise ClaudeBekliyor(f"seslendirme videodan {son - sure:.1f} sn uzun — ceviri.json'da son cümleleri kısalt "
                             "(seslendirme yeniden istenecek: 1 Gemini isteği)")
    en_kayma = max(kaymalar)
    if en_kayma[0] > s["azami_kayma"] + 1.0:
        raise ClaudeBekliyor(f"#{en_kayma[1]} görüntüden {en_kayma[0]:.1f} sn geride başlıyor — önceki cümleleri kısalt")
    # altyazılar üst üste binmesin, videoyu aşmasın
    for i, x in enumerate(altyazilar):
        if i + 1 < len(altyazilar):
            x["son"] = min(x["son"], altyazilar[i + 1]["bas"] - 0.02)
        x["son"] = round(min(x["son"], sure), 3)
        x["bas"] = round(max(0.0, x["bas"]), 3)

    ses_izi_yaz(v, cumleler, sure)
    kurgu = {
        "fps": float(Fraction(meta["fps_kesir"])), "genislik": meta["genislik"], "yukseklik": meta["yukseklik"],
        "sure": sure, "video": meta["video"],
        "muzik": "muzik.wav" if muzik["kullan"] else None, "ses": SES_IZI, "sesHazir": True,
        "cumleler": cumleler, "altyazilar": altyazilar, "bant": bant,
        "yama": {"dizin": yama["dizin"], "kareler": yama["kareler"]} if yama.get("dizin") else None,
        "muzikSeviye": {"konusma": mz["konusma_seviye"], "ara": mz["ara_seviye"]},
    }
    kapaklar = kapak_listesi(oku_json(v.yol("ceviri.json")))
    if kapaklar:  # anahtar yalnız kapak varsa eklenir: kapaksız videoların kurgu.json'u (ve render'ı) değişmesin
        kurgu["kapaklar"] = kapaklar
    yaz_json(v.yol("kurgu.json"), kurgu)
    hizli = sum(1 for c in cumleler if c["hiz"] > 1.01)
    return (f"{len(cumleler)} cümle · {len(altyazilar)} altyazı · {hizli} cümle hızlandı (en çok x{max(c['hiz'] for c in cumleler):.2f}) · "
            f"en çok kayma {en_kayma[0]:.1f} sn · ses bitişi {son:.1f}/{sure:.1f} sn · müzik {'var' if kurgu['muzik'] else 'yok'}")


def dogrula(v: Video) -> None:
    k = oku_json(v.yol("kurgu.json"))
    if not k:
        raise Hata("kurgu.json yok")
    azami = v.ayar["seslendirme"]["azami_hiz"]
    imlec = 0.0
    for i, c in enumerate(k["cumleler"]):
        if c["bas"] < imlec - 0.01 or not (1.0 <= c["hiz"] <= azami + 1e-6) or c["kaynakSon"] <= c["kaynakBas"]:
            raise Hata(f"cümle {i + 1} zamanlaması geçersiz")
        imlec = c["bas"] + (c["kaynakSon"] - c["kaynakBas"]) / c["hiz"]
    if imlec > k["sure"] + 0.02:
        raise Hata("seslendirme videoyu aşıyor")
    onceki = -1.0
    for x in k["altyazilar"]:
        if not (onceki - 0.001 <= x["bas"] < x["son"] <= k["sure"] + 0.001) or not x["metin"].strip():
            raise Hata(f"altyazı geçersiz: {x}")
        onceki = x["son"]
    for dosya in (k["video"], k["ses"], k["muzik"]):
        if dosya and not v.yol(dosya).exists():
            raise Hata(f"kurgunun kullandığı dosya yok: {dosya}")
