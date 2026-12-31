"""6) ceviri — Türkçe transkripti Meksika İspanyolcasına çevirir. Çeviriyi CLAUDE yapar (yönetici oturum).

Akış:
- ceviri.json yoksa ya da eski transkripte aitse → is/<id>/ceviri_istek.md yazılır, aşama "claude_bekliyor" olur.
  Claude istek dosyasını okur (gerekirse seritler/*.png'ye bakar), ceviri.json'u yazar, `hat.py calistir` tekrar çağrılır.
- ceviri.json varsa denetlenir: biçim, numaralar, noktalama, Türkçe harf, zorunlu terimler, SÜRE ÖN KONTROLÜ
  (Gemini'ye gitmeden: İspanyolca cümle Türkçe cümlenin yerine ≤1,3x hızla sığıyor mu). Sorun varsa istek dosyasına
  "Düzeltilecekler" eklenir, aşama yine "claude_bekliyor" olur.

ceviri.json: {"kaynak_izi": "<istek dosyasındaki değer>", "baslik": "...",
              "cumleler": [{"no": 1, "tr": "...", "es": "..."}, {"no": [2, 3], "tr": "...", "es": "..."}]}
"""
from __future__ import annotations

import re

from .ortak import KOK, ClaudeBekliyor, Hata, Video, iz, oku_json

AD = "ceviri"
ONCEKI = ["altyazi_tespit", "transkript"]
GIRDILER = ["tr_transkript.json"]
CIKTILAR = ["ceviri.json"]
AYAR = ("ceviri", "seslendirme")
SURUM = 2

TURKCE_HARF = re.compile(r"[ğĞıİşŞçÇöÖ]")


def _birimler(c: dict) -> list[tuple[list[int], dict]]:
    return [((u["no"] if isinstance(u["no"], list) else [u["no"]]), u) for u in c["cumleler"]]


def sure_plani(v: Video, t: dict, metinler: list[tuple[list[int], str]]) -> list[dict]:
    """Seslendirmenin videoya nasıl yerleşeceğinin TAHMİNİ (kurgu aşamasının aynı kuralı, ses yokken)."""
    s = v.ayar["seslendirme"]
    sure = v.meta()["sure"]
    bas_tr = {c["no"]: c["bas"] for c in t["cumleler"]}
    plan, imlec = [], 0.0
    for i, (nolar, es) in enumerate(metinler):
        tr_bas = bas_tr[min(nolar)]
        sonraki = bas_tr[min(metinler[i + 1][0])] if i + 1 < len(metinler) else sure - 0.1
        tahmin = len(es) / s["karakter_hizi"]
        bas = max(tr_bas, imlec)
        yer = max(0.3, sonraki - 0.1 - bas)
        hiz = min(s["azami_hiz"], max(1.0, tahmin / yer))
        son = bas + tahmin / hiz
        imlec = son + s["cumle_arasi"]
        plan.append({"nolar": nolar, "tr_bas": tr_bas, "bas": bas, "son": son, "hiz": hiz, "kayma": bas - tr_bas,
                     "yer": sonraki - tr_bas, "karakter": len(es)})
    return plan


def denetle(v: Video, c: dict, t: dict) -> list[str]:
    s = v.ayar["seslendirme"]
    sorunlar = []
    if not str(c.get("baslik", "")).strip():
        sorunlar.append("baslik boş")
    try:
        birimler = _birimler(c)
    except (KeyError, TypeError):
        return ["cumleler listesi biçimi bozuk (her öğede no + es olmalı)"]
    nolar = [n for ns, _ in birimler for n in ns]
    beklenen = [x["no"] for x in t["cumleler"]]
    if nolar != beklenen:
        sorunlar.append(f"numaralar transkriptle tutmuyor: {beklenen[0]}–{beklenen[-1]} hepsi bir kez ve sırayla olmalı")
        return sorunlar
    tr_metin = {x["no"]: x["metin"] for x in t["cumleler"]}
    for ns, u in birimler:
        es, etiket = str(u.get("es", "")).strip(), f"#{ns[0] if len(ns) == 1 else ns}"
        if not es:
            sorunlar.append(f"{etiket}: es boş")
            continue
        if not re.search(r"[.?!:»\"”]$", es):
            sorunlar.append(f"{etiket}: cümle .?!: ile bitmeli")
        izinli = v.ayar["ceviri"].get("turkce_harf_izinli", [])  # özel isimler (ör. "Tatlı")
        if TURKCE_HARF.search(" ".join(w for w in es.split() if w.strip(".,;:?!¿¡«»\"") not in izinli)):
            sorunlar.append(f"{etiket}: Türkçe harf var ({es[:40]}…)")
        tr = " ".join(tr_metin[n] for n in ns)
        if re.search(r"\bAllah", tr) and ("Dios" not in es or re.search(r"\b(Allah|Alá)\b", es)):
            sorunlar.append(f"{etiket}: 'Allah' → 'Dios' olmalı (2026-12-11 kararı; 'Alá' artık yok)")
    kapaklar = c.get("kapaklar") or ([c["kapak"]] if c.get("kapak") else [])
    m = v.meta()
    for i, kapak in enumerate(kapaklar, start=1):
        try:
            x1, y1, x2, y2 = kapak["kutu"]
            if not (0 <= x1 < x2 <= m["genislik"] and 0 <= y1 < y2 <= m["yukseklik"]):
                sorunlar.append(f"kapak {i}: kutu görüntünün dışında")
            if not (0 <= kapak.get("bas", 0) < kapak["son"] <= m["sure"]):
                sorunlar.append(f"kapak {i}: 0 ≤ bas < son ≤ video süresi olmalı")
            if not kapak["satirlar"] or any(not str(s).strip() or TURKCE_HARF.search(str(s)) for s in kapak["satirlar"]):
                sorunlar.append(f"kapak {i}: satirlar boş ya da Türkçe harfli")
            if kapak.get("stil", "baslik") not in ("baslik", "levha"):
                sorunlar.append(f"kapak {i}: stil 'baslik' ya da 'levha' olmalı")
        except (KeyError, TypeError, ValueError):
            sorunlar.append(f'kapak {i} biçimi: {{"bas": sn, "son": sn, "kutu": [x1,y1,x2,y2], "satirlar": ["…"], "stil": "baslik"}}')
    if sorunlar:
        return sorunlar
    plan = sure_plani(v, t, [(ns, str(u["es"]).strip()) for ns, u in birimler])
    sure = v.meta()["sure"]
    pay = s.get("bitis_payi", 0.6)  # tahmin gerçekten ±0,5 sn sapabiliyor (Faz 2): sona bu kadar pay kalsın
    if plan[-1]["son"] > sure - pay:
        sorunlar.append(f"seslendirme video sonuna çok yakın/uzun (tahmini bitiş {plan[-1]['son']:.1f}/{sure:.1f} sn, "
                        f"en az {pay} sn pay gerekir) — son cümle(ler)i kısalt")
    for p in plan:
        if p["kayma"] > s["azami_kayma"]:
            sorunlar.append(f"#{p['nolar']}: görüntüden {p['kayma']:.1f} sn geride başlıyor — önceki cümle(ler)i kısalt")
    return sorunlar


def _ilk_kareler(v: Video) -> str:
    """Videonun başından 4 kare (başlık kartı var mı diye) → ilk_kareler.jpg; yolu döndürür."""
    import av
    from PIL import Image

    hedef = v.yol("ilk_kareler.jpg")
    if not hedef.exists():
        anlar, kareler = [0.3, 1.5, 3.0, 5.0], []
        with av.open(str(v.video_yolu())) as c:
            for f in c.decode(video=0):
                if anlar and f.time is not None and f.time >= anlar[0]:  # bazı karelerde pts yok (ARP0j4CDneU)
                    kareler.append(f.to_image().resize((270, 480)))
                    anlar.pop(0)
                if not anlar:
                    break
        g = Image.new("RGB", (270 * len(kareler), 480))
        for i, im in enumerate(kareler):
            g.paste(im, (270 * i, 0))
        g.save(hedef, quality=85)
    return hedef.name


def istek_yaz(v: Video, t: dict, kaynak_izi: str, sorunlar: list[str] | None = None) -> None:
    s = v.ayar["seslendirme"]
    m = v.meta()
    sozluk = oku_json(KOK / "sozluk.json", {"terimler": [], "uslup": []})
    cs = t["cumleler"]
    seritler = sorted(v.yol("seritler").glob("seritler_*.png"))
    satirlar = [
        f"# Çeviri isteği — {v.id}", "",
        f"Video: **{m.get('title', '')}** · {m['sure']:.1f} sn · kaynak: {v.kayit.get('url') or v.kayit.get('dosya')}", "",
        "## Yapılacak",
        f"`is/{v.id}/ceviri.json` dosyasını yaz, sonra `python -I hat.py calistir --id {v.id}`.",
        "", "```json",
        f'{{"kaynak_izi": "{kaynak_izi}", "baslik": "Título corto en español (3-6 palabras)",',
        ' "cumleler": [{"no": 1, "tr": "…", "es": "…"}, {"no": [2, 3], "tr": "…", "es": "…"}]}',
        "```", "",
        "- Her Türkçe numara bir kez ve sırayla geçmeli; doğal İspanyolca için ardışık cümleler birleştirilebilir (`\"no\": [2, 3]`).",
        "- `es` .?!: ile biter. Başlık dosya adı olur (ör. `la-prueba-en-tus-ojos.mp4`).",
        f"- Süre: Charon ~{s['karakter_hizi']} karakter/sn okur, en çok {s['azami_hiz']}x hızlanır. Aşağıdaki 'en çok' sütununu aşma;",
        "  'hedef' civarı en doğal sonucu verir. Uzun cümle sonraki cümleleri görüntüden geriye iter.",
    ]
    if seritler:
        satirlar += ["- Metin Whisper'dan geliyor. Özel isim/terim şüpheliyse ekrandaki Türkçe altyazıya bak: "
                     + ", ".join(f"`is/{v.id}/seritler/{p.name}`" for p in seritler)]
    else:
        satirlar += ["- Videoda gömülü altyazı yok; metin yalnız Whisper'dan."]
    ilk = _ilk_kareler(v)
    satirlar += [f"- **Türkçe başlık / levha**: `is/{v.id}/{ilk}` (videonun 0,3 / 1,5 / 3 / 5. saniyeleri). Altyazı dışında büyük",
                 "  TÜRKÇE yazı (başlık kartı, kalıcı başlık bandı, ayet levhası) varsa ceviri.json'a kapaklar ekle",
                 "  (kutu = tam çözünürlükte x1,y1,x2,y2; bas/son = yazının göründüğü saniyeler):",
                 '  `"kapaklar": [{"bas": 0, "son": 2.8, "kutu": [60, 20, 1020, 480], "satirlar": ["¡CUIDADO!", "QUE TU VIDA NO SE PIERDA"], "stil": "baslik"},`',
                 '  ` {"bas": 59.6, "son": 63.3, "kutu": [150, 330, 950, 860], "satirlar": ["La verdad viene de tu Señor…", "Sura Al-Kahf, aleya 29"], "stil": "levha"}]`',
                 "  baslik: ilk satır kırmızı şeritte beyaz, sonrakiler altın sarısı · levha: taş rengi zemin, son satır künye.",
                 f"  Bütün video boyunca duruyorsa son = {m['sure'] - 0.1:.1f}. Ortadaki/sondaki levhaları kontrol ızgarası gösterir.",
                 "  Türkçe yazı yoksa kapaklar alanını hiç yazma."]
    if sorunlar:
        satirlar += ["", "## ⚠️ Düzeltilecekler (mevcut ceviri.json)", *[f"- {x}" for x in sorunlar]]
    satirlar += ["", "## Üslup", *[f"- {x}" for x in sozluk["uslup"]], "", "## Terimler", "",
                 "| Türkçe | İspanyolca |", "|---|---|", *[f"| {x['tr']} | {x['es']} |" for x in sozluk["terimler"]],
                 "", "## Türkçe cümleler", "", "| no | başlar (sn) | yer (sn) | hedef / en çok (karakter) | Türkçe |",
                 "|---|---|---|---|---|"]
    for i, c in enumerate(cs):
        sonraki = cs[i + 1]["bas"] if i + 1 < len(cs) else m["sure"]
        yer = max(0.3, sonraki - c["bas"] - 0.25)
        supheli = " ".join(f"{k['w']}(?)" if k["p"] < 0.5 else k["w"] for k in c["kelimeler"])
        satirlar.append(f"| {c['no']} | {c['bas']:.1f} | {yer:.1f} | {int(yer * s['karakter_hizi'])} / "
                        f"{int(yer * s['karakter_hizi'] * s['azami_hiz'])} | {supheli} |")
    satirlar += ["", "(?) = Whisper'ın emin olmadığı kelime."]
    v.yol("ceviri_istek.md").write_text("\n".join(satirlar) + "\n", encoding="utf-8")


def calistir(v: Video) -> str:
    t = oku_json(v.yol("tr_transkript.json"))
    kaynak_izi = iz([v.yol("tr_transkript.json")])
    c = oku_json(v.yol("ceviri.json"))
    if not c or c.get("kaynak_izi") != kaynak_izi:
        istek_yaz(v, t, kaynak_izi)
        raise ClaudeBekliyor(f"çeviri bekleniyor → is/{v.id}/ceviri_istek.md")
    sorunlar = denetle(v, c, t)
    if sorunlar:
        istek_yaz(v, t, kaynak_izi, sorunlar)
        raise ClaudeBekliyor(f"ceviri.json düzeltilmeli ({len(sorunlar)} sorun): " + " · ".join(sorunlar[:3]))
    plan = sure_plani(v, t, [(ns, str(u["es"]).strip()) for ns, u in _birimler(c)])
    hizli = sum(1 for p in plan if p["hiz"] > 1.05)
    return f"{len(c['cumleler'])} cümle · '{c['baslik']}' · tahmini bitiş {plan[-1]['son']:.1f}/{v.meta()['sure']:.1f} sn · {hizli} cümle hızlanacak"


def dogrula(v: Video) -> None:
    t = oku_json(v.yol("tr_transkript.json"))
    c = oku_json(v.yol("ceviri.json"))
    if not c:
        raise Hata("ceviri.json yok")
    if c.get("kaynak_izi") != iz([v.yol("tr_transkript.json")]):
        raise Hata("ceviri.json eski transkripte ait")
    sorunlar = denetle(v, c, t)
    if sorunlar:
        raise Hata(" · ".join(sorunlar[:3]))


def ozet(v: Video) -> str:
    """`hat.py denetle ID`: ceviri.json'u hat çalışırken de (kilitsiz, kotasız) denetler; durum.json'a dokunmaz."""
    t = oku_json(v.yol("tr_transkript.json"))
    c = oku_json(v.yol("ceviri.json"))
    if not t or not c:
        return "tr_transkript.json ya da ceviri.json yok"
    if c.get("kaynak_izi") != iz([v.yol("tr_transkript.json")]):
        return "✗ kaynak_izi tutmuyor (ceviri_istek.md'deki değeri kullan)"
    sorunlar = denetle(v, c, t)
    if sorunlar:
        return "✗ DÜZELT:\n  - " + "\n  - ".join(sorunlar)
    plan = sure_plani(v, t, [(ns, str(u["es"]).strip()) for ns, u in _birimler(c)])
    return (f"✓ {len(c['cumleler'])} cümle · '{c['baslik']}' · tahmini bitiş {plan[-1]['son']:.1f}/{v.meta()['sure']:.1f} sn · "
            f"{sum(1 for p in plan if p['hiz'] > 1.05)} cümle hızlanacak")
