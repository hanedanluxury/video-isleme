import json
tr={}
for l in open("is/fryJXETj4Cw/ceviri_istek.md",encoding="utf-8"):
    p=[x.strip() for x in l.split("|")]
    if len(p)>6 and p[1].isdigit(): tr[int(p[1])]=p[5].replace("(?)","")
es=[(1,"Por ejemplo, Aristóteles dijo que para que algo exista se necesitan cuatro cosas."),
 (2,"Y eso, antes de Cristo."),
 (3,"Primero, materia: los átomos."),
 (4,"Luego, esos átomos y elementos deben entrar en un molde."),
 (5,"A eso lo llamó forma."),
 (6,"Es decir, los átomos deben tomar una forma, una figura, un aspecto."),
 ([7,8],"Los lentes: forma. Luego, un propósito."),
 ([9,10],"¿Por qué son así? Para ponérmelos."),
 (11,"Y dijo que debe haber un agente."),
 (12,"Alguien que lo haga."),
 (13,"Alguien que lo piense, lo ajuste, y planee su forma, su diseño y su propósito."),
 (14,"Algo así no se ajusta solo a mi vista."),
 ([15,16],"Alguien lo pensó y lo hizo para mis ojos."),
 (17,"Ajustó los cristales."),
 (18,"Según el defecto de mi vista, ¿verdad?"),
 ([19,20],"Hay un óptico que ajustó esto."),
 (21,"¿Y quién ajustó mi ojo?"),
 (22,"Si hasta estos lentes los tuvo que hacer alguien:"),
 (23,"¿quién hizo este ojo?"),
 (24,"¿Cómo se ajusta tan bien?"),
 (25,"Ve de lejos y ve de cerca."),
 (26,"Así que Aristóteles, con su propia razón, descubrió que debe haber un agente, es decir, un Creador.")]
c={"kaynak_izi":"4c45753f2156c55a","baslik":"El óptico y el ojo","cumleler":[]}
for no,s in es:
    ns=no if isinstance(no,list) else [no]
    c["cumleler"].append({"no":no,"tr":" ".join(tr[n] for n in ns),"es":s})
json.dump(c,open("is/fryJXETj4Cw/ceviri.json","w",encoding="utf-8"),ensure_ascii=False,indent=1)
