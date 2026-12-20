import json, sys
from pathlib import Path
H = {
 "V_uWSnAq6XY": ["¿Qué hay detrás de", "un té con queso?"],
 "a6xQe_2oXjI": ["¿Quién es el dueño", "del universo?"],
 "bCCV-1_sTmE": ["¿Has visto el milagro", "bajo tus pies?"],
 "cs4zkD_gzuY": ["¿Un animal o", "una fábrica perfecta?"],
 "fZolGZl6p1o": ["¿En qué se te", "está yendo la vida?"],
 "rya2e4QxGNo": ["¿Quieres una prueba?", "Mira tus ojos"],
 "uDY9Y8mL9FU": ["¿Quién enseñó a volar", "a esta semilla?"],
 "vdVvwXQekVM": ["¿Quién te cuida", "mientras duermes?"],
 "yL1I8ADgNq8": ["¿Puede Dios crear algo", "más grande que Él?"],
 "fryJXETj4Cw": ["El óptico hace lentes,", "¿y quién hizo el ojo?"],
}
sys.path.insert(0, ".")
from asamalar.ortak import dosya_adi
for vid in sys.argv[1:]:
    ad = dosya_adi(json.load(open(f"is/{vid}/ceviri.json", encoding="utf-8"))["baslik"])
    a = {"kirp": [0, 0, 1080, 1610], "video_gen": 960, "video_y": 350, "altyazi_y": 1240, "hesap_y": 1800, "keskin": 0.35,
         "hook": H[vid], "cikti": f"C:/Users/ASUS/Desktop/İspanyolca/Reels/{ad}_reels.mp4"}
    p = Path("reels") / vid / "ayar.json"
    if p.exists() and "--zorla" not in sys.argv:
        print("var:", p); continue
    p.write_text(json.dumps(a, ensure_ascii=False, indent=1), encoding="utf-8")
    print(p, a["cikti"])
