"""Esmeralda (B) reels: hattın bitmiş işinden 1080x1920 Instagram reels.

Kullanım (proje kökünden):
  python -I reels/scripts/reels_yap.py <is_id> <ust_video> <ayar.json>
ayar.json: {"hook": ["¿Amas de verdad", "a tu hijo?"], "kirp_y": [82, 478],
            "isim": "Ahmet Kavlak", "rozet": [245, 15, 358, 50], "cikti": "..."}
- ust_video: kirp_y ile kırpılmış kaynağın 1080 genişliğe yükseltilmiş hali (Colab Real-ESRGAN), sessiz.
- Ses ve kelime zamanları hattın işinden: is/<id>/cikti.mp4, es_hizalama.json, kurgu.json.
- rozet: kırpılmış 360 px kaynakta x1,y1,x2,y2; üstüne isim etiketi konur (Türkçe unvan silinir).
"""
import json, os, re, subprocess, sys
import cv2, numpy as np
from PIL import Image, ImageDraw, ImageFont

KOK = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
FONT = os.path.join(KOK, "reels", "fonts")
def F(ad, boy): return ImageFont.truetype(os.path.join(FONT, ad + ".ttf"), boy)

W, H, FPS = 1080, 1920, 30
EM = (12, 96, 78); MINT = (168, 230, 207); DEEP = (4, 40, 32)
STOP = {'en','el','la','de','a','su','que','y','los','las','un','una','si','del','no','se','lo','le','es','tu','al','por','con'}

is_id, UST, ayar_yol = sys.argv[1:4]
A = json.load(open(ayar_yol, encoding="utf-8"))
ISD = os.path.join(KOK, "is", is_id)
hz = json.load(open(os.path.join(ISD, "es_hizalama.json"), encoding="utf-8"))
kg = json.load(open(os.path.join(ISD, "kurgu.json"), encoding="utf-8"))
SES = os.path.join(ISD, "cikti.mp4")
DUR = kg["sure"]; OUTD = 4.0

# --- kelimeler: son videodaki zamanlar (kurgu: cümle bas + hız) ---
words = []
for si, (b, c) in enumerate(zip(hz["birimler"], kg["cumleler"])):
    for w in b["kelimeler"]:
        s = c["bas"] + (w["s"] - c["kaynakBas"]) / c["hiz"]
        e = c["bas"] + (w["e"] - c["kaynakBas"]) / c["hiz"]
        words.append([s, e, w["w"], si])

# --- 2-6 kelimelik gruplar ---
phr, cur = [], []
for i, w in enumerate(words):
    cur.append(i)
    if re.search(r"[,.?!;:]$", w[2]) or i == len(words) - 1 or words[i + 1][3] != w[3]:
        phr.append(cur); cur = []
L = lambda ids: len(" ".join(words[j][2] for j in ids))
groups = []
for p in phr:
    if L(p) <= 30: groups.append(p); continue
    n = int(np.ceil(L(p) / 28)); hedef = L(p) / n; c = []
    for j in p:
        c.append(j)
        if L(c) >= hedef and len(groups) >= 0 and j != p[-1]:
            k = len(c)
            while k > 1 and words[c[k - 1]][2].lower().strip("¿¡,") in STOP: k -= 1
            groups.append(c[:k]); c = c[k:]
    if c: groups.append(c)
assert [j for g in groups for j in g] == list(range(len(words)))
gt = []
for gi, g in enumerate(groups):
    s = words[g[0]][0]
    e = min(words[groups[gi + 1][0]][0], words[g[-1]][1] + 0.6) if gi + 1 < len(groups) else words[g[-1]][1] + 0.4
    gt.append((s, e))

fc = F("Baloo-XB", 84); sp = fc.getlength(" ")
BAND_Y, BH = 1220, 360
def render_caption(g, act):
    im = Image.new("RGBA", (W, BH), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    ws = [words[j][2] for j in g]; maxw = 860
    full = sum(fc.getlength(x) for x in ws) + sp * (len(ws) - 1)
    if full <= maxw: lines = [list(range(len(ws)))]
    else:
        best = None
        for cut in range(1, len(ws)):
            w1 = sum(fc.getlength(x) for x in ws[:cut]) + sp * (cut - 1); w2 = full - w1 - sp
            pen = max(w1, w2) + (60 if ws[cut - 1].lower() in STOP else 0)
            if best is None or pen < best[0]: best = (pen, cut)
        lines = [list(range(best[1])), list(range(best[1], len(ws)))]
    lh = 104; y0 = BH // 2 - (len(lines) - 1) * lh / 2 + 30
    for li, ln in enumerate(lines):
        tw = sum(fc.getlength(ws[x]) for x in ln) + sp * (len(ln) - 1); x = (W - tw) / 2; y = y0 + li * lh
        for k in ln:
            wl = fc.getlength(ws[k])
            if k == act: d.rounded_rectangle([x - 16, y - 80, x + wl + 16, y + 24], 20, fill=EM + (255,))
            d.text((x, y), ws[k], font=fc, fill=(255, 255, 255, 255), anchor="ls",
                   stroke_width=5 if k != act else 0, stroke_fill=(0, 0, 0, 255))
            x += wl + sp
    return np.array(im)
cache = {}
def cap_layer(t):
    for gi, (s, e) in enumerate(gt):
        if s <= t < e:
            g = groups[gi]; act = 0
            for j, idx in enumerate(g):
                if words[idx][0] <= t: act = j
            if (gi, act) not in cache: cache[(gi, act)] = render_caption(g, act)
            return cache[(gi, act)]
    return None

def hook_layer():
    im = Image.new("RGBA", (W, 460), (0, 0, 0, 0)); d = ImageDraw.Draw(im); f = F("Baloo-XB", 80); y = 150
    for l in A["hook"]:
        tw = f.getlength(l)
        d.rounded_rectangle([W / 2 - tw / 2 - 34, y - 84, W / 2 + tw / 2 + 34, y + 26], 30, fill=EM + (255,))
        d.text((W // 2, y), l, font=f, fill=(255, 255, 255, 255), anchor="ms"); y += 124
    return np.array(im)
HOOK = hook_layer()
hl = Image.new("RGBA", (W, 80), (0, 0, 0, 0))
ImageDraw.Draw(hl).text((W // 2, 50), "@risalei_nur_mexico", font=F("Poppins-B", 36), fill=MINT + (255,), anchor="ms")
HANDLE = np.array(hl)
TELEFON = A.get("telefon", "+52 1 55 2905 0099")
def outro_layer():
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.rounded_rectangle([110, 560, 970, 1400], 44, fill=EM + (238,))
    d.text((W // 2, 690), "¿Te tocó el corazón?", font=F("Baloo-XB", 70), fill=(255, 255, 255, 255), anchor="ms")
    d.text((W // 2, 800), "Síguenos para más", font=F("Poppins-B", 50), fill=MINT + (255,), anchor="ms")
    d.text((W // 2, 870), "reflexiones de fe", font=F("Poppins-B", 50), fill=MINT + (255,), anchor="ms")
    d.rounded_rectangle([250, 920, 830, 1000], 40, fill=(255, 255, 255, 255))
    d.text((W // 2, 976), "@risalei_nur_mexico", font=F("Poppins-B", 40), fill=EM + (255,), anchor="ms")
    d.line([220, 1060, 860, 1060], fill=MINT + (160,), width=3)
    d.text((W // 2, 1140), "¿Quieres saber más?", font=F("Baloo-XB", 60), fill=(255, 255, 255, 255), anchor="ms")
    d.text((W // 2, 1205), "Escríbenos o llámanos", font=F("Poppins-B", 42), fill=MINT + (255,), anchor="ms")
    d.text((W // 2, 1320), TELEFON, font=F("Baloo-XB", 76), fill=(255, 255, 255, 255), anchor="ms")
    return np.array(im)
OUT = outro_layer()

def comp(dst, lay, y, x=0, k=1.0):
    h, w = lay.shape[:2]; a = (lay[..., 3:4].astype(np.float32) * k).astype(np.uint16)
    rgb = lay[..., :3][..., ::-1].astype(np.uint16); reg = dst[y:y + h, x:x + w].astype(np.uint16)
    dst[y:y + h, x:x + w] = ((rgb * a + reg * (255 - a)) // 255).astype(np.uint8)

cap = cv2.VideoCapture(UST)
SW, SH = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)), int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
KX, KY, KW, KH = A.get("kirp") or [0, 0, SW, SH]          # UST karesinde kırpılacak bölge (logo vb. dışarıda kalır)
CW = A.get("video_gen", W); CH = round(KH * CW / KW / 2) * 2; VX = (W - CW) // 2; VY = A.get("video_y", 360)
BAND_Y = A.get("altyazi_y", BAND_Y); HESAP_Y = A.get("hesap_y", 1600); KESKIN = A.get("keskin", 0)
SIL = A.get("sil", [])   # [{"kutu": [x1,y1,x2,y2] kaynak koordinatı (kırpma içinde), "bas", "son", "esik"}]
OLC = CW / A.get("rozet_olcek", 360)  # rozet koordinatlarının ölçek genişliği (Kavlak: 360 px kaynak)

# isim etiketi (Türkçe rozetin üstüne)
ISIM = None
if A.get("isim") and A.get("rozet"):
    x1, y1, x2, y2 = [int(v * OLC) for v in A["rozet"]]
    pad = 14; x1 -= pad; y1 -= pad; x2 += pad; y2 += pad
    f = F("Baloo-XB", 52); tw = f.getlength(A["isim"])
    kenar = x2 > CW - 40                  # rozet kenara dayalı: etiket kenara yapışık, sağ köşeleri düz
    if kenar: x2 = CW
    bw = max(x2 - x1, int(tw) + 56); bh = max(y2 - y1, 84)
    if x1 + bw > CW: x1 = CW - bw
    im = Image.new("RGBA", (bw, bh), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.rounded_rectangle([0, 0, bw - 1 + (40 if kenar else 0), bh - 1], 26, fill=EM + (255,))
    d.text(((bw - (12 if kenar else 0)) // 2, bh // 2 + 18), A["isim"], font=f, fill=(255, 255, 255, 255), anchor="ms")
    ISIM = (np.array(im), VY + y1, VX + x1)

mask = np.zeros((CH, CW), np.uint8); r = 40
cv2.rectangle(mask, (r, 0), (CW - r - 1, CH - 1), 255, -1); cv2.rectangle(mask, (0, r), (CW - 1, CH - r - 1), 255, -1)
for cx, cy in [(r, r), (CW - r - 1, r), (r, CH - r - 1), (CW - r - 1, CH - r - 1)]: cv2.circle(mask, (cx, cy), r, 255, -1)
mask = cv2.GaussianBlur(mask, (3, 3), 0); mk = mask[..., None].astype(np.uint16)
tint = np.zeros((H, W, 3), np.uint8); tint[:] = DEEP[::-1]
N = int((DUR + OUTD) * FPS)
CIKTI = A["cikti"]
enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
    "-i", SES, "-map", "0:v", "-map", "1:a", "-af", f"apad=pad_dur={OUTD}", "-c:v", "libx264", "-preset", "medium", "-crf", "19",
    "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k", "-t", str(DUR + OUTD), "-movflags", "+faststart", CIKTI], stdin=subprocess.PIPE)
OUTRO_GERI = A.get("outro_geri", 0)   # sn: kapanışta kullanılacak kaynak kare, videonun sonundan bu kadar önce
last = None; outro_kare = None; SFPS = cap.get(cv2.CAP_PROP_FPS) or FPS; okunan = 0   # kaynak 25/50 fps olabilir: kareyi ZAMANA göre seç
for fi in range(N):
    t = fi / FPS
    if t < DUR:
        hedef = int(t * SFPS) + 1
        while okunan < hedef:
            ok, f = cap.read()
            if not ok: break
            last = f; okunan += 1
    if t < DUR and t <= DUR - OUTRO_GERI: outro_kare = last
    if t >= DUR and OUTRO_GERI: last = outro_kare   # kapanış zemini: kapağın hâlâ durduğu kare (son karede Türkçe başlık görünüyorsa)
    c = last[KY:KY + KH, KX:KX + KW]
    for s in SIL:   # kaynaktaki küçük Türkçe etiket/kanal adı: kutudaki parlak pikselleri inpaint (kapakla çakışan süreleri ayrı kutuyla ver)
        if s.get("bas", 0) <= t < s.get("son", 1e9):
            x1, y1, x2, y2 = s["kutu"]; c = c.copy() if c.base is last else c
            p = 8; X1, Y1 = max(x1 - p, KX), max(y1 - p, KY); X2, Y2 = min(x2 + p, KX + KW), min(y2 + p, KY + KH)
            b = last[Y1:Y2, X1:X2]; m = np.zeros(b.shape[:2], np.uint8)   # çevre payı inpaint'e bağlam verir
            ic = last[y1:y2, x1:x2]; m[y1 - Y1:y2 - Y1, x1 - X1:x2 - X1] = (ic.max(axis=2) > s.get("esik", 45)) * 255
            if m.any():
                if s.get("esik", 45) > 0: m = cv2.dilate(m, np.ones((3, 3), np.uint8), iterations=2)
                r = cv2.inpaint(b, m, 4, cv2.INPAINT_TELEA)
                c[y1 - KY:y2 - KY, x1 - KX:x2 - KX] = r[y1 - Y1:y2 - Y1, x1 - X1:x2 - X1]
    small = cv2.GaussianBlur(cv2.resize(c, (54, 96), interpolation=cv2.INTER_AREA), (0, 0), 3)
    bg = cv2.addWeighted(cv2.resize(small, (W, H), interpolation=cv2.INTER_LINEAR), 0.45, tint, 0.55, 0)
    fg = c if c.shape[:2] == (CH, CW) else cv2.resize(c, (CW, CH), interpolation=cv2.INTER_AREA if CW < KW else cv2.INTER_LANCZOS4)
    if KESKIN: fg = cv2.addWeighted(fg, 1 + KESKIN, cv2.GaussianBlur(fg, (0, 0), 1.6), -KESKIN, 0)
    reg = bg[VY:VY + CH, VX:VX + CW].astype(np.uint16)
    bg[VY:VY + CH, VX:VX + CW] = ((fg.astype(np.uint16) * mk + reg * (255 - mk)) // 255).astype(np.uint8)
    if ISIM: comp(bg, ISIM[0], ISIM[1], ISIM[2])
    if t < DUR:
        comp(bg, HOOK, 40, k=min(1, t / 0.35))
        Lr = cap_layer(t)
        if Lr is not None: comp(bg, Lr, BAND_Y)
        comp(bg, HANDLE, HESAP_Y)
    else:
        k = min(1, (t - DUR) / 0.4)
        bg = cv2.GaussianBlur(bg, (0, 0), 1 + 8 * k); comp(bg, OUT, 0, k=k)
    enc.stdin.write(bg.tobytes())
enc.stdin.close(); print("rc", enc.wait(), len(groups), "grup ->", CIKTI)
