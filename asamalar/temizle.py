"""4) temizle — gömülü Türkçe yazıyı siler (OpenCV inpaint). Video yeniden KODLANMAZ:
yalnız altyazı bandının temizlenmiş hâli kare kare JPEG olarak yazılır, Remotion bunları orijinal görüntünün üstüne koyar.

Kural (SURUM 4, 2026-12-05) — "yazı" = altyazı satırlarında, kısa süre yerinde duran, harf boyunda, RENKSİZ beyaz ve
koyu kenarlı pikseller (yazi_maskesi):
1. Altyazı satırları: altyazi_tespit'in aralıklarının en az yarısında sabit yazı olan satırlar (çekirdek), çekirdek
   yüksekliğinin `satir_genisleme` katı kadar yukarı/aşağı genişletilir → silme yalnız bu satırlarda yapılır.
   Altyazı dışındaki sabit beyaz şekiller (hat, ayet yazısı, logo) dokunulmaz.
2. Her kare için: o kareyle önceki `pencere` kare YA DA sonraki `pencere` kare boyunca görünen yazı pikselleri.
   Hareketli arka plan (koyun yünü, süt köpüğü, gökyüzü) sabit olmadığı için elenir; tespitin kaçırdığı altyazılar
   (beyaz zemin üstünde) da yakalanır. Altyazı değişiminde yeni yazı "sonraki pencere"den hemen yakalanır.
3. Harf boyunu (`azami_harf` × video yüksekliği) aşan bileşenler atılır (büyük hat harfleri, beyaz cisimler).
4. Kalan pikseller kenar/gölge için genişletilip inpaint edilir.
(SURUM 1 = eski akış: bantta beyaza yakın her piksel → yün lekeleniyordu. SURUM 2 = yalnız aralıklar → hat bozuluyor,
 beyaz zemindeki altyazı kaçıyordu. SURUM 3 = bölge "%15 komşu satır" kuralıyla genişliyordu → hareketsiz, parlak
 dokulu arka planda bütün bant bölge oldu, ağaç gövdesi silindi; maske sarımsı parlak pikselleri de yazı sayıyordu.)

Çıktı: yama/<kare_no>.jpg · yama.json {"dizin", "kareler", "kare_sayisi", "metinli", "satirlar", "yama_izi"}
yama/ teslimden sonra silinir (yama.json kalır).
"""
from __future__ import annotations

import shutil
from collections import deque

import cv2
import numpy as np

from .ortak import Hata, Video, iz, oku_json, yaz_json

AD = "temizle"
ONCEKI = ["indir", "altyazi_tespit"]
GIRDILER = ["@video", "bant.json"]
CIKTILAR = ["yama.json", "yama"]
AYAR = ("temizle",)
SURUM = 4


def _harf_boyu(m: np.ndarray, azami_y: int) -> np.ndarray:
    """Yüksekliği azami_y'yi aşan bağlı bileşenleri atar."""
    n, et, st, _ = cv2.connectedComponentsWithStats(m, connectivity=8)
    if n <= 1:
        return m
    iyi = np.zeros(n, bool)
    iyi[1:] = st[1:, cv2.CC_STAT_HEIGHT] <= azami_y
    return (iyi[et] * 255).astype(np.uint8)


def _satirlar(v: Video, ar: list, bant: list, a: dict, maske, azami_y: int) -> tuple[int, int] | None:
    """Tespit edilen aralıklarda sabit kalan harf boyundaki yazının satır aralığı (bant içi, payıyla)."""
    x1, y1, x2, y2 = bant
    cap = cv2.VideoCapture(str(v.video_yolu()))
    fps = cap.get(cv2.CAP_PROP_FPS)
    cekirdek = [(round(x["bas"] * fps), round(x["son"] * fps)) for x in ar]
    sayac = [np.zeros((y2 - y1, x2 - x1), np.uint16) for _ in ar]
    adet = [0] * len(ar)
    i = 0
    while True:
        ok, k = cap.read()
        if not ok:
            break
        m = None
        for ai, (b, s) in enumerate(cekirdek):
            if b <= i < s:
                m = maske(k[y1:y2, x1:x2]) if m is None else m
                sayac[ai] += m
                adet[ai] += 1
        i += 1
    cap.release()
    satir = np.zeros(y2 - y1, int)
    for s, n in zip(sayac, adet):
        sabit = _harf_boyu((s >= max(1, n) * a["sabit_oran"]).astype(np.uint8) * 255, azami_y)
        satir += (sabit.sum(1) > 0)
    # çekirdek: aralıkların en az yarısında yazı olan satırlar (tek satırlık altyazının yeri);
    # oradan, aralıkların en az %15'inde yazı olan komşu satırlara genişle (iki satırlık altyazılar).
    # Hat/ayet yazısı/cisim satırları az aralıkta görünür ve çekirdeğe bitişik değilse bölgeye girmez.
    # SURUM 4: komşu satırlara "%15 kuralı" ile genişlemek hareketsiz arka planlı videolarda bütün bandı kaplıyordu
    # (MgosRQrfFUc: ağaç gövdesi silindi). Artık çekirdek, kendi yüksekliğinin `satir_genisleme` katı kadar
    # yukarı ve aşağı genişler (iki satırlık altyazıya yeter).
    cekirdek_satir = np.where(satir >= len(ar) * 0.5)[0]
    if not len(cekirdek_satir):
        return None
    alt, ust = int(cekirdek_satir[0]), int(cekirdek_satir[-1])
    pay = max(a["satir_payi"], round((ust - alt + 1) * a["satir_genisleme"]))
    return max(0, alt - pay), min(y2 - y1, ust + 1 + pay)


def yazi_maskesi(b: np.ndarray) -> np.ndarray:
    """Altyazı yazısı: RENKSİZ beyaz (her kanal > 200, kanallar arası fark < 35) ve 3 piksel içinde koyu kenar/gölge.
    Sarımsı/parlak doku (güneşli ağaç, köpük gölgesi) renkli ya da koyu kenarsız olduğu için çoğunlukla elenir."""
    mn = b.min(axis=2).astype(np.int16)
    mx = b.max(axis=2).astype(np.int16)
    beyaz = (mn > 200) & ((mx - mn) < 35)
    koyu_yakin = cv2.dilate((mx < 90).astype(np.uint8), np.ones((7, 7), np.uint8)) > 0
    return (beyaz & koyu_yakin).astype(np.uint8)


def renkli_maske(b: np.ndarray) -> np.ndarray:
    """bant.json "renkli": true ise (elle, bant_elle.json): beyaza ek olarak SARI dolgulu, koyu kenarlı harfler
    (2027-01-01 uipXJGtvu_k: vurgulu kelimeler sarıydı, beyaz maske onları bırakıyordu)."""
    b16 = b.astype(np.int16)
    B, G, R = b16[..., 0], b16[..., 1], b16[..., 2]
    mn = b16.min(axis=2)
    mx = b16.max(axis=2)
    beyaz = (mn > 200) & ((mx - mn) < 35)
    sari = (R > 200) & (G > 150) & (B < 120) & (R - B > 100)
    koyu_yakin = cv2.dilate((mx < 90).astype(np.uint8), np.ones((7, 7), np.uint8)) > 0
    return ((beyaz | sari) & koyu_yakin).astype(np.uint8)


def tophat_maske(b: np.ndarray, boy: int) -> np.ndarray:
    """bant.json "tophat": true: zemine göre parlak ince çizgiler (kenarsız/gölgeli, soluk sarı, düşük çözünürlüklü altyazı;
    2027-01-01 fil videosu 384x640). Kenar şartı yok → hareketli zemindeki lekeleri pencere (sabitlik) kuralı eler."""
    v = cv2.cvtColor(b, cv2.COLOR_BGR2HSV)[..., 2]
    th = cv2.morphologyEx(v, cv2.MORPH_TOPHAT, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (boy, boy)))
    return ((th > 35) & (v > 150)).astype(np.uint8)


def calistir(v: Video) -> str:
    a = v.ayar["temizle"]
    bilgi = oku_json(v.yol("bant.json"))
    renkli = bool(bilgi.get("renkli"))
    tophat = bool(bilgi.get("tophat"))
    H = v.meta()["yukseklik"]
    th_boy = max(9, round(27 * H / 640)) | 1   # vurgulanan kelime büyüyerek (pop) çıkıyor → geniş çekirdek
    maske = (lambda b: tophat_maske(b, th_boy)) if tophat else renkli_maske if renkli else yazi_maskesi
    bant, ar = bilgi["bant"], bilgi["araliklar"]
    yd = v.yol("yama")
    shutil.rmtree(yd, ignore_errors=True)
    bos = {"dizin": None, "kareler": [], "kare_sayisi": None, "metinli": 0, "satirlar": None, "yama_izi": None}
    if not bant or not ar:
        yaz_json(v.yol("yama.json"), bos)
        return "altyazı yok — temizlenecek bir şey yok"
    x1, y1, x2, y2 = bant
    azami_y = max(8, round(v.meta()["yukseklik"] * a["azami_harf"]))
    if renkli or tophat:  # büyük puntolu altyazıda çengelli/noktalı harfler (Ş, Ç, İ) sınırı aşıyordu (uipX 40 sn "Ş", 2027-01-01)
        azami_y = round(azami_y * (3 if tophat else 1.6))
    # tam_bant: satır hesabı ikinci satırı dışarıda bırakıyorsa (fil videosu) bandın tamamı silme bölgesi
    satirlar = (0, y2 - y1) if bilgi.get("tam_bant") else _satirlar(v, ar, bant, a, maske, azami_y)
    if not satirlar:
        yaz_json(v.yol("yama.json"), bos)
        return "aralıklarda harf boyunda sabit yazı bulunamadı — silinmedi"
    s1, s2 = satirlar
    yd.mkdir()
    jpeg = [cv2.IMWRITE_JPEG_QUALITY, a["jpeg_kalite"]]
    cek = np.ones((5, 5), np.uint8)
    kb = max(5, round((27 if renkli else 7) * H / 1920 * (1 if renkli else 3))) | 1   # 1920de 27 · tophat 640ta 7
    kalin = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (kb, kb))
    p = a["pencere"]
    # kutu (bant_elle.json "kutu": true ya da piksel payı): APLZ tilki videosu, 2027-01-01
    kutu = bilgi.get("kutu")
    kutu_pay = (int(kutu) if not isinstance(kutu, bool) else round(40 * H / 1920)) if kutu else 0
    kutu_cek = cv2.getStructuringElement(cv2.MORPH_RECT, (azami_y * 3 | 1, azami_y | 1))
    yazilan: list[int] = []

    tampon: deque = deque()  # (kare_no, bant, maske, geri_sabit)
    toplam = np.zeros((s2 - s1, x2 - x1), np.uint8)
    son_maske: deque = deque()

    def karar(i: int, b: np.ndarray, geri: np.ndarray, ileri: np.ndarray, kendi: np.ndarray) -> None:
        # tophat: sabitlik şartı yok (kelime kelime büyüyerek beliren altyazı pencereye takılıyordu); o karenin maskesi
        sabit = _harf_boyu(((kendi if tophat else (geri | ileri)) * 255).astype(np.uint8), azami_y)
        if np.count_nonzero(sabit) < a["en_az_piksel"]:
            return
        m = np.zeros(b.shape[:2], np.uint8)
        # renkli: kalın siyah kenar da silinsin (yoksa yerinde koyu leke kalıyordu)
        m[s1:s2] = cv2.dilate(sabit, kalin) if (renkli or tophat) else cv2.dilate(sabit, cek, iterations=a["genisletme"])
        if kutu:  # yazının arkasındaki yarı saydam zemin kutusu: satırın dikdörtgeni (pay kadar geniş) tamamen silinir
            birl = cv2.morphologyEx(sabit, cv2.MORPH_CLOSE, kutu_cek)
            for c in cv2.findContours(birl, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)[0]:
                x, y, w, h = cv2.boundingRect(c)
                cv2.rectangle(m, (x - kutu_pay, s1 + y - kutu_pay), (x + w + kutu_pay, s1 + y + h + kutu_pay), 255, -1)
        if not cv2.imwrite(str(yd / f"{i}.jpg"), cv2.inpaint(b, m, 5, cv2.INPAINT_TELEA), jpeg):
            raise Hata(f"yama yazılamadı: kare {i}")
        yazilan.append(i)

    cap = cv2.VideoCapture(str(v.video_yolu()))
    i = 0
    while True:
        ok, k = cap.read()
        if not ok:
            break
        b = k[y1:y2, x1:x2].copy()
        m = (maske(b[s1:s2]) > 0).astype(np.uint8)
        toplam += m
        son_maske.append(m)
        if len(son_maske) > p + 1:
            toplam -= son_maske.popleft()
        # p+1 karelik pencerede en az p karede görünen piksel "sabit" (bir karelik kodlama titremesine izin);
        # pencere dolmadan (videonun ilk kareleri) geri pencere yok sayılır, ileri pencere karar verir
        pencere_sabit = toplam >= p if len(son_maske) == p + 1 else np.zeros(m.shape, bool)
        tampon.append((i, b, pencere_sabit, m > 0))  # bu karenin GERİ penceresi; aynı değer (i-p)'nin İLERİ penceresidir
        if len(tampon) > p:
            j, bj, geri_j, kendi_j = tampon[0]
            karar(j, bj, geri_j, pencere_sabit, kendi_j)
            tampon.popleft()
        i += 1
    cap.release()
    for j, bj, geri_j, kendi_j in tampon:  # son kareler: ileri pencere yok
        karar(j, bj, geri_j, geri_j, kendi_j)
    if i == 0:
        raise Hata("video karesi okunamadı")
    yaz_json(v.yol("yama.json"), {"dizin": "yama", "kareler": yazilan, "kare_sayisi": i, "metinli": len(yazilan),
                                  "satirlar": [y1 + s1, y1 + s2], "yama_izi": iz([yd]), "yontem": "tophat" if tophat else "renkli" if renkli else "kisa-sureli-sabit-yazi"})
    return f"{i} kare · {len(yazilan)} karede yazı silindi · altyazı satırları y={y1 + s1}–{y1 + s2}"


def dogrula(v: Video) -> None:
    y = oku_json(v.yol("yama.json"))
    if not y or "kareler" not in y:
        raise Hata("yama.json yok ya da eksik")
    if y["dizin"] is None:
        return
    m = v.meta()
    beklenen = m["sure"] * m["fps"]
    if abs(y["kare_sayisi"] - beklenen) > max(3, beklenen * 0.01):
        raise Hata(f"kare sayısı {y['kare_sayisi']}, beklenen ~{beklenen:.0f}")
    if not v.yol("yama").exists() and v.asama("teslim").get("durum") == "tamam":
        return  # teslimden sonra yamalar silindi (yama.json duruyor)
    dosyalar = {p.stem for p in v.yol("yama").glob("*.jpg")}
    eksik = [k for k in y["kareler"] if str(k) not in dosyalar]
    if eksik:
        raise Hata(f"{len(eksik)} yama dosyası eksik (ilk: {eksik[0]})")
