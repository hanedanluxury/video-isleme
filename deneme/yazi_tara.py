import sys, cv2, numpy as np
sys.path.insert(0, '.')
from asamalar.temizle import yazi_maskesi
vid, y1, y2, x1, x2 = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4]), int(sys.argv[5])
cap = cv2.VideoCapture(vid); fps = cap.get(5); i = 0; rows=[]
while True:
    ok, k = cap.read()
    if not ok: break
    m = yazi_maskesi(k[y1:y2, x1:x2]); rows.append(int(m.sum()))
    i += 1
# print runs where count > 150
run=None
for i,c in enumerate(rows+[0]):
    if c>150 and run is None: run=i
    if c<=150 and run is not None:
        if i-run>=5: print(f"{run/fps:6.2f}-{i/fps:6.2f}  max={max(rows[run:i])}")
        run=None
