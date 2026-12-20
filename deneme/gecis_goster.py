"""python -I deneme/gecis_goster.py <id> <cikti.png> a1 a2 ... : her a için a-1..a+2 bant karelerini yan yana gösterir."""
import sys, json, cv2, numpy as np
vid, out = sys.argv[1], sys.argv[2]; bas = [int(x) for x in sys.argv[3:]]
x1, y1, x2, y2 = json.load(open(f'is/{vid}/bant.json', encoding='utf-8'))['bant']
want = {a + d for a in bas for d in (-1, 0, 1, 2)}; fr = {}; c = cv2.VideoCapture(f'reels/{vid}/temiz.mp4'); i = 0
while True:
    ok, k = c.read()
    if not ok or i > max(want): break
    if i in want:
        b = cv2.resize(k[y1:y2, x1:x2], (400, int(400 * (y2 - y1) / (x2 - x1))))
        cv2.putText(b, str(i), (5, 18), 0, 0.5, (0, 255, 255), 1); fr[i] = b
    i += 1
cv2.imwrite(out, np.vstack([np.hstack([fr[a + d] for d in (-1, 0, 1, 2)]) for a in bas]))
