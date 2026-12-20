import json
tr={}
for l in open("is/mw2jMq4oKGA/ceviri_istek.md",encoding="utf-8"):
    p=[x.strip() for x in l.split("|")]
    if len(p)>6 and p[1].isdigit(): tr[int(p[1])]=p[5].replace("(?)","")
es=[(1,"Espera un momento: te vamos a hablar de un milagro que harás hasta morir, sin darte cuenta."),
 (2,"Las prisas de la vida te ciegan tanto que te levantas, vas al trabajo, te cansas todo el día, y ni siquiera notas el sistema perfecto que te mantiene vivo."),
 (3,"Hoy, entre todos tus pendientes, respiraste unas veinte mil veces."),
 ([4,5],"¿Cuántas controlaste tú? Ninguna."),
 (6,"Porque en lo profundo de tu cerebro hay un centro que regula la respiración."),
 (7,"Mide sin parar el oxígeno y el dióxido de carbono en tu sangre."),
 (8,"Y ajusta tu respiración."),
 (9,"La acelera cuando te mueves y la frena cuando duermes."),
 (10,"Detente e imagínalo."),
 (11,"Un sistema tan preciso trabaja para ti sin pausa, aunque ni lo notes."),
 (12,"Lo que más distingue al ser humano de los demás seres es la razón."),
 (13,"¿Alguna vez usaste esa razón para cuestionar este sistema?"),
 (14,"¿Quién programó un orden tan perfecto?"),
 (15,"¿Quién fijó el nivel de oxígeno justo para que puedas vivir?"),
 ([16,17,18],"¿El azar? ¿La naturaleza ciega? Claro que no."),
 (19,"Es un milagro único de Dios."),
 (20,"Y la prueba de que en cada respiro estás en Sus manos."),
 (21,"Hoy respiraste veinte mil veces."),
 (22,"¿Y cuántas veces diste gracias?"),
 (23,"Respira hondo y di: Alhamdulillah, gracias a Dios.")]
c={"kaynak_izi":"8ce14d19f960b6ba","baslik":"Veinte mil milagros al día","cumleler":[]}
for no,s in es:
    ns=no if isinstance(no,list) else [no]
    c["cumleler"].append({"no":no,"tr":" ".join(tr[n] for n in ns),"es":s})
json.dump(c,open("is/mw2jMq4oKGA/ceviri.json","w",encoding="utf-8"),ensure_ascii=False,indent=1)
