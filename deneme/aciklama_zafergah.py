"""Instagram açıklaması = ZAFERGÂH'ın YouTube başlığı (+ varsa açıklaması), İspanyolcaya çevrilmiş (kullanıcı kararı 2026-12-13)."""
import os, re, shutil
T="#islam #islamenmexico #dios #reflexion #fe #risaleinur #musulmanesenmexico #islamenespañol"
A={
"5hvTkiFaV1Y":("¿El lente tiene quien lo hizo, y el ojo no?",""),
"QW5NccT_KXY":("El hombre que preguntó: «¿Quién de ustedes es Muhammad?» (la paz sea con él)",""),
"8r_HXC6dVOU":("¡El secreto de 350 millones de letras en la semilla del higo!","Una semilla de higo tan pequeña que casi no se ve… guarda un programa de 350 millones de letras que codifica todo el futuro de un gran árbol.\n¿Diseñaron este sistema perfecto las casualidades ciegas, o es obra de un conocimiento infinito?"),
"f3pCaP5-hew":("De Bediüzzaman, la Cuarta Palabra: «Las veinticuatro monedas de oro»",""),
"ABp_Bv_Nuqw":("¡Estamos en un camino sin regreso!",""),
"E8NGMTq1V2s":("El diseño incomparable de Dios: el milagro de los ocho huesos.",""),
"LciKxgFRZ1Y":("El ser humano hizo el cuadro… ¿y quién hizo al ser humano?",""),
"D2pewg7aVqE":("¡Las arañas que dicen «Dios»!",""),
"EUYN9xE3MHM":("No pierdas la esperanza en la misericordia de Dios.",""),
"T-uxcrdyqAY":("La cáscara de naranja es una prueba de la existencia de Dios.","Hasta en el aroma de una naranja, millones de moléculas trabajan dentro de un sistema preciso y ordenado.\nEs imposible que las casualidades y la naturaleza ciega formen un orden tan perfecto.\nIncluso este aroma único escondido en la cáscara de naranja es una de las incontables pruebas que señalan la existencia de Dios. 🍊"),
"E4xpExv8aR8":("¿Buscas un milagro que te muestre a Dios?",""),
"Zv0gV8LXuCc":("¡Dos ojos, una sola imagen y el milagro de Dios!","Serás testigo del funcionamiento milagroso de tus ojos y tu cerebro, del que ni siquiera te das cuenta, pero que nos muestra el conocimiento infinito de Dios."),
"MgosRQrfFUc":("¿Por qué los árboles le envían regalos a la gente?","Los árboles no conocen a las personas… pero cada año regalan frutos perfectos a millones de ellas. ¿Por qué lo hacen? ¿Alguna vez pensaste en la sabiduría detrás de este orden maravilloso?"),
"hVeqblQC5oc":("¿Cómo creer en un Creador que no vemos?",""),
"V_uWSnAq6XY":("¡Queso y té! LAS LÁGRIMAS NO MIENTEN.",""),
"a6xQe_2oXjI":("¿De verdad Dios es el dueño de este universo?",""),
"bCCV-1_sTmE":("¿Alguna vez notaste el milagro bajo tus pies?",""),
"cs4zkD_gzuY":("¿Un animal, o una fábrica perfecta?",""),
"fZolGZl6p1o":("¡Cuidado! ¡Que tu vida no se pierda en vano!",""),
"rya2e4QxGNo":("Una prueba contundente de la existencia de Dios…","Solo una de las pruebas contundentes de la existencia de Dios…\nCerca de 1,2 millones de fibras nerviosas de tu retina, desde que estabas en el vientre de tu madre, forman conexiones precisas con las zonas correctas de tu cerebro. Sin que te des cuenta, gracias a este sistema perfecto ves el mundo.\n¿Puede un orden que funciona con cálculos tan finos ser obra de las casualidades y de la naturaleza ciega?"),
"uDY9Y8mL9FU":("¡El arce demuestra la existencia de Dios!",""),
"vdVvwXQekVM":("¿Alguna vez te preguntaste por el «guardián nocturno» de tu cuerpo?",""),
"yL1I8ADgNq8":("¿Puede Dios crear un ser más grande que Él?","Hoy, en las redes sociales, se susurran preguntas así, sobre todo a los jóvenes, para debilitar su fe. Nuestro objetivo es responder con lógica y ciencia a esta pregunta tan peligrosa, que se hace desde hace años, y despejar las dudas de los jóvenes. En lugar de callarla diciendo «es absurda», refutamos este juego de palabras con un lenguaje científico y filosófico.\n\nPor favor, no comentes sin ver el video hasta el final. Gracias a todos los que nos apoyan, nos entienden y aportan con sus comentarios."),
"qzrkvormBeY":("Que nuestras manos y pies crezcan iguales es un gran milagro de Dios.",""),
"R4xm8oD5Uvo":("¡El tiempo no pasa: quien pasa eres tú!",""),
"GV5vjo777D4":("¡Mil años de vida feliz en este mundo y el paraíso!",""),
"fryJXETj4Cw":("El óptico hace los lentes… ¿y quién hace el ojo?",""),
"v_el-JKDk7c":("¡Una vida tirada a la basura!",""),
"mw2jMq4oKGA":("¡Veinte mil milagros que no notas!",""),
"RTvrYI4SbVk":("¡El gran secreto de la alopecia!",""),
"jR-ugc_DAdQ":("¿Eres tú quien ve, o es tu alma?",""),
"gCUomRmva2c":("¡Estatuas hechas de carne y hueso!",""),
}
for v,(b,g) in A.items():
    p=f"reels/{v}/instagram_aciklama.md"
    if os.path.exists(p) and not os.path.exists(f"reels/{v}/instagram_aciklama_eski.md"): shutil.copy(p, f"reels/{v}/instagram_aciklama_eski.md")
    os.makedirs(f"reels/{v}", exist_ok=True)
    open(p,"w",encoding="utf-8").write("# Instagram açıklaması (ZAFERGÂH başlığı/açıklaması çevirisi, onay bekliyor)\n\n"+b+"\n\n"+(g+"\n\n" if g else "")+T+"\n")
print(len(A))
