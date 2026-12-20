import os
F="📖 Reflexiones a la luz de la Risale-i Nur"
T="#islam #islamenmexico #dios #reflexion #fe #risaleinur #musulmanesenmexico #islamenespañol"
cap={
"V_uWSnAq6XY":("Un té y un poco de queso 🍵","""En Medina, alguien habló mal de nuestro maestro. Yo estaba molesto y quería responderle… pero cuando ese hombre llegó, el maestro me pidió que le preparara té. Y al irse, ¡que le diera también del buen queso de Urfa!

«Así actuaba el Profeta», me dijo. En Uhud, cuando le rompieron un diente, no maldijo a nadie: «Oh Dios, no saben; perdónalos». Responder al mal con bondad: esa es la enseñanza.""","¿Cómo respondes tú a quien te ofende?","#profeta #bondad #perdon #adab"),
"a6xQe_2oXjI":("¿Quién es el dueño del universo? 🌍","""Mientras dormías respiraste miles de veces, tu corazón latió miles de veces y millones de células se renovaron… sin que tú controlaras nada. Afuera, la Tierra gira, las aves vuelan y los peces nadan con una medida exacta.

Si nadie cree que un reloj se armó solo, ¿cómo podría este universo, que funciona como un reloj, no tener dueño?""","¿Qué te dice este orden? 👇","#universo #creador #orden #diseño"),
"bCCV-1_sTmE":("El milagro bajo tus pies 🪱","""La lombriz no tiene manos, pies, huesos ni ojos. Aun así avanza por la tierra dura, encuentra su alimento y se orienta en plena oscuridad. Su corazón late y su cuerpo trabaja sin descanso.

Si el ser humano, con toda su tecnología, no puede crear ni una lombriz, ¿podría hacerlo el azar? Para ver el poder infinito de Dios, a veces basta mirar la tierra bajo tus pies.""","¿Lo habías pensado? 👇","#naturaleza #creacion #milagro #diseño"),
"cs4zkD_gzuY":("¿Un animal o una fábrica perfecta? 🐑","""Una oveja, una cabra, un camello: tres fábricas que no necesitan electricidad, ingenieros ni mantenimiento. Buscan su alimento y lo convierten en leche pura para nosotros.

Ninguna fábrica humana consigue su propia materia prima ni su energía… y menos aún fabrica otra fábrica igual. Detrás de este orden hay un conocimiento y una sabiduría infinitos: Dios, el Señor de los mundos.""","¿Qué opinas? 👇","#animales #leche #creacion #diseño"),
"fZolGZl6p1o":("Que tu vida no se pierda ⏳","""En turco se dice «se fue al güm»: perderse en vano. Viene de los jenízaros, que encerraban a los tramposos del mercado… y a veces también a inocentes.

¿Y si lo que se pierde en vano es tu vida? Se te dio razón, ojos, corazón e incontables bendiciones. Gastarla sin conocer a Dios, solo en el afán de este mundo, es la verdadera pérdida. Esta vida no tiene repuesto.""","¿En qué estás invirtiendo tu vida? 👇","#vida #tiempo #proposito"),
"rya2e4QxGNo":("La prueba en tus ojos 👁️","""Puedes ver este video gracias a cerca de un millón doscientas mil conexiones entre tu ojo y tu cerebro. Se formaron cuando aún estabas en el vientre de tu madre: cada fibra nerviosa llegó a su lugar exacto, con precisión de micras, sin desviarse.

Fibras que ni saben que existen formaron un sistema perfecto. ¿Quién lo planeó?""","¿Qué piensas? 👇","#ojos #cerebro #cuerpohumano #milagro"),
"uDY9Y8mL9FU":("La semilla de arce que vuela 🍁","""La semilla de arce no cae en picada: gira en el aire como la hélice de un helicóptero. Su forma y su centro de gravedad crean remolinos que frenan su caída, para que el viento la lleve lejos del árbol, donde encontrará luz y agua.

¿Hizo estos planes un árbol que ni sabe que existe? Detrás de este diseño está Dios, quien crea todo con sabiduría.""","¿Habías visto volar una? 👇","#naturaleza #arbol #diseño #ingenieria"),
"vdVvwXQekVM":("El guardián nocturno de tu cuerpo 🌙","""Mientras duermes, tu boca sigue produciendo saliva. Si no la tragaras, pasaría a tus vías respiratorias. Pero un sistema se activa solo: los nervios avisan al tronco encefálico y más de veinte músculos te hacen tragar, sin que despiertes.

¿Quién dirige esta armonía? ¿La casualidad? ¿Tú? Es Dios, el Todopoderoso, quien la mantiene en marcha en todo momento.""","¿Conocías este reflejo? 👇","#cuerpohumano #sueño #salud #milagro"),
"yL1I8ADgNq8":("El poder infinito de Dios ✨","""«¿Puede Dios crear un ser más grande que Él?». Parece una pregunta difícil, pero es un juego de palabras. Para un poder infinito no hay fácil ni difícil: crear un átomo o las galaxias, una flor o toda la primavera, es igual.

Todo lo creado tuvo un comienzo y es limitado; nada puede ser más grande que el infinito. Es como pedir un círculo cuadrado: la pregunta se contradice a sí misma.""","¿Te habían hecho esta pregunta? 👇","#poder #infinito #razon #preguntas"),
"qzrkvormBeY":("El milagro de tus manos y pies 🖐️","""Tus dos manos y tus dos pies crecen por separado en el vientre materno, sin verse y sin ningún nervio que los una. Aun así, miden casi lo mismo. Solo diez de cada millón de personas tienen cinco centímetros de diferencia entre sus pies.

Todo fue hecho con medida, equilibrio y un cálculo preciso. ¿Quién creó este orden? Dios, el Señor de los mundos.""","¿Lo habías notado? 👇","#cuerpohumano #simetria #diseño #milagro"),
"R4xm8oD5Uvo":("El tiempo no pasa, tú pasas ⌛","""Todos somos huéspedes en este mundo. Alguien nos envió y este viaje sigue: la tumba, la gran reunión, el puente… y un destino eterno. Es un viaje sin regreso.

Decimos «el tiempo pasa». No: el tiempo sigue ahí; quienes pasamos somos nosotros. La gente de hace cien años ya se fue. Que Dios nos conceda partir con fe.""","¿Estás listo para el viaje? 👇","#tiempo #vida #masalla"),
"GV5vjo777D4":("Una hora en el paraíso 🌿","""Mil años de vida feliz en este mundo, sin una sola pena ni preocupación, no se comparan con una hora en el paraíso. Y mil años del paraíso no se comparan con una hora de contemplar la belleza de Dios.

En esta vida breve y pasajera, somos destinatarios de un significado tan grande. ¡Dios mío!""","¿Qué te hace sentir esto? 👇","#paraiso #eternidad #esperanza"),
}
for v,(b,txt,q,tags) in cap.items():
    os.makedirs(f"reels/{v}",exist_ok=True)
    s=f"# Instagram açıklaması (taslak, onay bekliyor)\n\n{b}\n\n{txt}\n\n{F}\n\n{q}{'' if q.endswith('👇') else ' 👇'}\n\n{T} {tags}\n"
    open(f"reels/{v}/instagram_aciklama.md","w",encoding="utf-8").write(s)
print(len(cap))
