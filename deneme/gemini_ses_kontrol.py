"""Reels seslerini Gemini'ye dinletir: arkada Türkçe (ya da İspanyolca dışı) konuşma, cızırtı/parazit var mı.
Kullanım: python -I deneme/gemini_ses_kontrol.py [dosya.mp4 ...]   (boşsa İspanyolca\\Reels'in hepsi)
Sonuç: reels/ses_kontrol/<ad>.json + ekrana özet. Önceden kontrol edilen dosya atlanır (--yeniden ile tekrar)."""
import sys, os, json, base64, subprocess, tempfile, time, glob, urllib.request, urllib.error
sys.stdout.reconfigure(encoding='utf-8')
KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REELS = r'C:\Users\ASUS\Desktop\İspanyolca\Reels'
CIKTI = os.path.join(KOK, 'reels', 'ses_kontrol'); os.makedirs(CIKTI, exist_ok=True)
MODELLER = ['gemini-3.8-flash', 'gemini-3.6-flash', 'gemini-3.5-flash', 'gemini-2.5-flash']  # günlük ücretsiz kota bitince sıradaki
def _anahtar():  # sırayla: ortam değişkeni (GitHub Actions) · proje .env-gemini (sunucu/Colab) · laptoptaki .env
    if os.environ.get('GEMINI_API_KEY'): return os.environ['GEMINI_API_KEY']
    for yol in (os.path.join(KOK, '.env-gemini'), r'C:\Users\ASUS\Desktop\Projeler\Video Üretme\.env'):
        if os.path.exists(yol):
            return [l.split('=', 1)[1].strip().strip('"') for l in open(yol, encoding='utf-8') if l.startswith('GEMINI_API_KEY')][0]
KEY = _anahtar()
ISTEM = """You are an audio quality inspector. This is the soundtrack of a short video. The intended content is:
a single male narrator speaking Mexican Spanish, plus optional quiet background music or ambience.
Listen to the WHOLE file carefully and report problems:
1. any speech that is NOT the Spanish narrator (e.g. Turkish voices, murmuring, a second voice, ghost/echo speech under the music), even if faint;
2. crackle, static, buzzing, distortion, clicks, warbling/underwater artifacts in the background;
3. anything else that sounds broken (cut-off words, sudden volume jumps).
Answer ONLY with JSON: {"other_speech": true/false, "other_speech_times": ["m:ss-m:ss", ...], "other_speech_desc": "...",
"noise": true/false, "noise_times": [...], "noise_desc": "...", "other_problems": "...", "severity": "none"|"minor"|"serious",
"verdict_tr": "<one short sentence in Turkish>"}"""

def sor(mp3):
    govde = {"contents": [{"parts": [{"inline_data": {"mime_type": "audio/mp3", "data": base64.b64encode(open(mp3, 'rb').read()).decode()}},
                                     {"text": ISTEM}]}],
             "generationConfig": {"responseMimeType": "application/json", "temperature": 0}}
    while MODELLER:
        url = f'https://generativelanguage.googleapis.com/v1beta/models/{MODELLER[0]}:generateContent?key={KEY}'
        for deneme in range(4):
            try:
                req = urllib.request.Request(url, json.dumps(govde).encode(), {'Content-Type': 'application/json'})
                r = json.load(urllib.request.urlopen(req, timeout=300))
                s = json.loads(r['candidates'][0]['content']['parts'][0]['text']); s = s[0] if isinstance(s, list) else s; s['model'] = MODELLER[0]; return s
            except urllib.error.HTTPError as e:
                msg = e.read().decode()
                if e.code == 429 and 'PerDay' in msg: MODELLER.pop(0); break
                if e.code in (429, 500, 503) and deneme < 3: time.sleep(30 * (deneme + 1)); continue
                raise RuntimeError(f'HTTP {e.code}: {msg[:200]}')
    raise RuntimeError('tüm modellerin günlük kotası bitti')

dosyalar = [a for a in sys.argv[1:] if not a.startswith('--')] or sorted(glob.glob(os.path.join(REELS, '*.mp4')))
for f in dosyalar:
    ad = os.path.splitext(os.path.basename(f))[0]; js = os.path.join(CIKTI, ad + '.json')
    if os.path.exists(js) and '--yeniden' not in sys.argv:
        s = json.load(open(js, encoding='utf-8'))
    else:
        mp3 = os.path.join(tempfile.gettempdir(), 'gsk_' + ad + '.mp3')
        subprocess.run(['ffmpeg', '-y', '-v', 'error', '-i', f, '-vn', '-ac', '1', '-ar', '24000', '-b:a', '64k', mp3], check=True)
        try: s = sor(mp3)
        except Exception as e: print(f'{ad:45} HATA {e}'); continue
        finally: os.remove(mp3)
        json.dump(s, open(js, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(f"{ad:45} {s.get('severity','?'):8} konuşma={'VAR' if s.get('other_speech') else 'yok'} {s.get('other_speech_times','')} "
          f"cızırtı={'VAR' if s.get('noise') else 'yok'} {s.get('noise_times','')} | {s.get('verdict_tr','')}", flush=True)
