"""
Módulo Cerebro y Memoria Persistente para CurioBot (KidStoryBot).

Garantiza coherencia temática total entre categorías, focos temáticos y escenarios.
NUNCA mezcla pirámides en el fondo abisal ni animales en agujeros negros.
Lleva el registro histórico para rotar temas de alta viralidad sin repetición.
"""

import json
import logging
import os
import random
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

logger = logging.getLogger("KidStoryBot.Brain")

# Banco temático organizado por categorías con ADN Visual 8K hiperrealista
# Builder script to verify and write the expanded 100-topic database into brain.py

BANCO_POR_CATEGORIA = {
    "animales_extremos": {
        "nombre": "Animales Asombrosos y Naturaleza Extrema",
        "escenarios": [
            "las profundidades abisales del océano a más de 8.000 metros bajo la superficie",
            "el corazón virgen e impenetrable de la selva amazónica",
            "los arrecifes de coral tropicales más aislados del planeta",
            "los glaciares y tundras congeladas del Ártico polar",
            "las fosas volcánicas submarinas con fumarolas hirvientes",
            "las sabanas y bosques remotos de Australia e Indonesia",
            "las copas de los árboles milenarios en bosques de niebla",
            "las cavernas kársticas inundadas de aguas perpetuamente oscuras"
        ],
        "focos": [
            ("El Calamar Colosal", "el titán de ojos gigantescos que habita el abismo marino",
             "a colossal giant squid in deep dark ocean abyss, bioluminescent particles, massive tentacles with sharp rotating hooks, giant glowing eye, photorealistic documentary photograph, cinematic underwater lighting, razor sharp 8k"),
            ("El Tiburón de Groenlandia", "el vertebrado más viejo del mundo que nada bajo el hielo ártico",
             "a massive ancient Greenland shark swimming slowly under arctic pack ice, scarred pale gray skin, ethereal turquoise glacial waters, sunbeams piercing through ice, realistic wildlife photograph, 8k"),
            ("El Pulpo de Anillos Azules", "la criatura minúscula de los arrecifes con veneno para 26 personas",
             "a blue-ringed octopus resting on vibrant coral reef, electric blue glowing rings pulsating on golden textured skin, crystal clear turquoise water, macro photography, razor sharp focus, 8k"),
            ("La Serpiente Titánoboa", "el reptil prehistórico más colosal que gobernó la Tierra",
             "a colossal Titanoboa giant prehistoric serpent slithering through ancient primeval rainforest swamp, massive muscular coils, humid misty jungle, realistic prehistoric wildlife photograph, 8k"),
            ("El Dragón de Komodo", "el reptil cazador con armadura de escamas y mordida letal",
             "a massive Komodo dragon walking along a sun-drenched volcanic beach, scaly textured armor, yellow forked tongue flicking, sharp claws in black sand, realistic wildlife photography, 8k"),
            ("El Hongo Cordyceps", "el hongo que controla y zombifica a los insectos de la selva",
             "macro photograph of a Cordyceps fruiting body erupting from an insect shell in humid rainforest moss, glowing spores floating in green atmospheric lighting, extreme detail, 8k"),
            ("La Hormiga Bala", "el insecto con la picadura más dolorosa del reino animal",
             "extreme macro photograph of a bullet ant on a lush rainforest leaf, intense glossy black armor, sharp mandibles, dew drops, razor sharp macro photography, 8k"),
            ("El Tardígrado Inmortal", "el micro-animal capaz de sobrevivir en el vacío del espacio",
             "high-resolution electron microscope style realistic photograph of a water bear tardigrade on moss, translucent plump body, alien-like claws, scientific macro photography, 8k"),
            ("El Pez Abisal Rape", "el depredador ciego con una linterna bioluminiscente",
             "an anglerfish in deep pitch-black ocean water, glowing bioluminescent lure hanging above a gaping mouth filled with translucent needle-sharp teeth, macro underwater photography, 8k"),
            ("La Medusa Inmortal", "el organismo que puede revertir su envejecimiento biológico",
             "close-up glowing photograph of Turritopsis dohrnii immortal jellyfish floating gracefully in deep blue sea, delicate translucent bell, golden bioluminescent inner core, 8k macro photography"),
            ("La Avispa Esmeralda Joya", "el parásito que transforma a las cucarachas en zombis obedientes",
             "metallic emerald green jewel wasp resting on a dark leaf, iridescent turquoise and ruby reflections on slender exoskeleton, razor sharp macro photography, 8k"),
            ("El Pez Duende de Cabeza Transparente", "el pez del abismo con domo transparente y ojos tubulares verdes",
             "close-up underwater photograph of a barreleye fish with transparent fluid-filled head dome glowing green eyes inside translucent skull in deep ocean darkness, 8k macro photography"),
            ("El Ajolote Mexicano", "el anfibio mítico capaz de regenerar su cerebro y corazón",
             "an adorable Mexican axolotl resting on freshwater riverbed stones, pink translucent frilly gills flowing in clear water, black bead eyes, realistic scientific photograph, 8k"),
            ("El Ciempiés Gigante del Amazonas", "el depredador articulado que caza murciélagos al vuelo",
             "giant Amazonian centipede crawling across a mossy tropical cave wall, glossy reddish-brown segmented body, bright yellow legs, menacing venomous claws, 8k macro wildlife photography"),
            ("El Pez Piedra Venenoso", "el maestro del camuflaje con espinas dorsales letales",
             "a stonefish completely camouflaged among sea floor rocks and encrusted coral algae, textured rocky skin, venomous dorsal spines raised, razor sharp macro underwater photo, 8k"),
            ("El Murciélago Zorro Volador Gigante", "el murciélago de dos metros de envergadura de las selvas asiáticas",
             "a giant golden-crowned flying fox fruit bat hanging upside down from a lush rainforest canopy branch, immense leathery wings folded, golden fur around neck, realistic wildlife photography, 8k"),
            ("La Rana Dardo Dorada", "el anfibio más venenoso del planeta con toxina para 10 humanos",
             "a golden poison frog perched on a dark wet rainforest leaf in Colombian jungle, brilliant radiant yellow skin, glistening moist texture, extreme macro wildlife photography, 8k"),
            ("El Camarón Mantis Golpeador", "el crustáceo con el golpe más rápido y demoledor del océano",
             "a peacock mantis shrimp emerging from a coral burrow, vivid rainbow colored shell, club-like raptorial appendages cocked, multi-faceted iridescent eyes, 8k macro photography"),
            ("El Pitojui Encapuchado", "la extraña ave de Nueva Guinea con veneno neurotóxico en sus plumas",
             "a hooded pitohui bird perched on a tropical branch, bright rust-orange belly and pitch-black head and wings, sharp dark beak, pristine ornithological wildlife photograph, 8k"),
            ("El Pulpo Mímico", "el maestro del engaño que adopta la forma de quince animales venenosos",
             "a mimic octopus undulating across a sandy tropical seabed, black and white striped tentacles arranged like a lionfish, intelligent golden eye, crystal clear macro marine photography, 8k")
        ],
        "enfoques": [
            "Supervivencia extrema y adaptaciones biológicas imposibles",
            "Veneno, camuflaje y armas biológicas letales del reino animal",
            "Especies inmortales y animales que desafían el envejecimiento",
            "Los depredadores más letales y sigilosos de la naturaleza",
            "Los misterios de los gigantes del abismo oceánico",
            "Parásitos y microorganismos que manipulan la conducta animal"
        ]
    },

    "ciencia_universo": {
        "nombre": "Ciencia Fascinante y Misterios del Cosmos",
        "escenarios": [
            "el vacío interestelar del cosmos profundo rodeado de nebulosas",
            "la órbita terrestre baja con la curvatura del planeta de fondo",
            "la superficie congelada y fracturada de una luna alienígena",
            "un observatorio astronómico en la cima de una montaña bajo la Vía Láctea",
            "un acelerador de partículas subterráneo de alta tecnología",
            "el horizonte de sucesos donde el tiempo y el espacio colapsan",
            "el interior de una densa nube molecular donde nacen las estrellas",
            "la corona ardiente del Sol observada por sondas espaciales"
        ],
        "focos": [
            ("El Agujero Negro Supermasivo", "el monstruo cósmico que devora la luz y el tiempo",
             "a supermassive black hole in deep space with a blinding golden-orange swirling accretion disk warping space and time, gravitational lensing, interstellar gas and stars, cinematic realistic astrophysical render, 8k"),
            ("La Paradoja de Fermi", "la incógnita de por qué el universo parece estar en silencio",
             "a solitary radio telescope observatory dish pointing into the infinite starry cosmos with the Milky Way galaxy arching across the night sky, cinematic deep space photography, 8k"),
            ("El Océano Oculto de Europa", "la luna congelada de Júpiter con un mar extraterrestre",
             "cinematic space photograph of Jupiter's icy moon Europa, fractured ice crust with reddish-brown mineral veins, massive swirling Jupiter looming in the dark starry background, NASA style, 8k"),
            ("La Aurora Boreal", "el espectáculo magnético de partículas solares en el polo",
             "breathtaking emerald-green and violet Northern Lights aurora borealis dancing across a starry arctic night sky over frozen fjord reflections, cinematic 8k landscape photography"),
            ("El Relámpago del Catatumbo", "la tormenta eterna que produce miles de rayos por hora",
             "dramatic long-exposure night photograph of Catatumbo lightning storm over a tranquil lake, web of intense blue and purple lightning bolts illuminating the sky, dramatic clouds, 8k photography"),
            ("El Ojo del Sahara", "la gigantesca estructura concéntrica visible desde el espacio",
             "aerial panoramic photograph of the Richat Structure Eye of the Sahara, concentric rings in the golden desert dunes, dramatic sunset shadows, photorealistic satellite photography, 8k"),
            ("El Magnetar Cósmico", "la estrella de neutrones con el campo magnético más devastador",
             "astrophysical render of a blazing ultra-dense magnetar neutron star, blinding magnetic flux lines arching through space, crackling violet gamma ray bursts, intense cosmic power, 8k"),
            ("Las Estrellas de Neutrones", "una cucharada de materia que pesa miles de millones de toneladas",
             "a solitary neutron star spinning rapidly in the center of a swirling glowing supernova remnant nebula, pulsing beams of light, extreme gravitational lensing, 8k space render"),
            ("Qué Ocurriría si la Luna Desaparece", "el colapso climático y el caos gravitatorio de la Tierra",
             "cinematic Earth viewed from orbit with violent oceanic tidal waves, altered atmospheric storms and a starry dark void where the Moon used to be, hyperrealistic NASA style, 8k"),
            ("La Señal Wow!", "el enigma del pulso de radio extraterrestre de 72 segundos en 1977",
             "an astronomical printout of raw radio frequency code with the circled letters 6EQUJ5 on vintage paper, illuminated by cold blue CRT monitor glow inside a 1970s telescope observatory, 8k"),
            ("El Gran Atractor", "la misteriosa anomalía gravitatoria que arrastra a millones de galaxias",
             "cosmic web render of millions of glowing galaxies and filament clusters being pulled steadily across the dark universe toward an invisible gravitational nexus, cinematic 8k"),
            ("La Materia Oscura", "el andamiaje invisible que compone el 85 por ciento del cosmos",
             "ethereal violet-glowing web of dark matter filaments holding galaxies together across the cosmic void, realistic astrophysical computer simulation, 8k"),
            ("El Vórtice Hexagonal de Saturno", "la gigantesca tormenta geométrica de seis lados en el polo",
             "close-up NASA Cassini style photograph of Saturn's north pole showing the massive perfect geometric hexagon atmospheric jet stream storm swirling in golden clouds, 8k"),
            ("La Nube de Oort", "el gigantesco enjambre de cometas congelados en los confines solares",
             "vast sphere of countless icy comets and frozen planetesimals drifting slowly in pitch-black interstellar space at the edge of the solar system, distant pinprick Sun, 8k render"),
            ("Los Cuásares del Universo Primitivo", "los núcleos galácticos más brillantes que cien billones de soles",
             "a hyper-luminous quasar at the dawn of time, colossal twin relativistic plasma jets erupting into the void, blinding accretion disk illuminating primordial gas clouds, 8k"),
            ("El Lago Vostok Subglacial", "el mar subterráneo atrapado bajo cuatro kilómetros de hielo antártico",
             "scientific expedition cross-section visualization of ancient subglacial Lake Vostok sealed under massive Antarctic ice sheets, pristine dark waters with geothermal vents, 8k"),
            ("El Gran Colisionador de Hadrones", "la máquina subterránea que recrea las condiciones del Big Bang",
             "interior wide-angle photograph of the CERN Large Hadron Collider particle detector cavern, immense circular magnet rings, complex wiring and gleaming gold detectors, high-tech 8k"),
            ("La Gran Mancha Roja de Júpiter", "el anticiclón colosal donde cabría el planeta Tierra entero",
             "extreme close-up space probe photograph of Jupiter's Great Red Spot storm, intricate swirling rust-red and cream atmospheric clouds, violent jet streams, NASA Juno style, 8k"),
            ("La Anomalía del Atlántico Sur", "el punto débil del escudo magnético donde los satélites fallan",
             "digital visualization of Earth's magnetic field with a deep dent and thinning field lines over the South Atlantic Ocean, ionizing cosmic particles penetrating, 8k"),
            ("La Expansión Acelerada del Universo", "la misteriosa energía oscura que separa el espacio y el tiempo",
             "visual metaphor of the accelerating cosmic expansion, galaxies drifting into infinite cold dark silence, glowing redshift spectra, cinematic cosmological art, 8k")
        ],
        "enfoques": [
            "Qué ocurriría si la Luna desapareciera de la noche a la mañana",
            "Los secretos y paradojas de los agujeros negros supermasivos",
            "La búsqueda de vida extraterrestre y mundos habitables",
            "Viajes en el tiempo, relatividad y la curvatura del espacio",
            "Fenómenos electromagnéticos extremos que desafían la física",
            "El destino final del universo y la energía oscura"
        ]
    },

    "secretos_misterios": {
        "nombre": "Secretos Ocultos y Lugares Prohibidos",
        "escenarios": [
            "las arenas milenarias del desierto egipcio bajo el cielo estrellado",
            "la espesa jungla tropical que devoró templos de piedra antiguos",
            "la desolada tundra ártica de Svalbard bajo una ventisca helada",
            "las profundidades de una cueva subterránea sellada durante eras",
            "un archipiélago prohibido rodeado de arrecifes y neblina marina",
            "galerías de túneles excavados bajo una metrópoli antigua",
            "una isla aislada en el océano custodiada por cientos de serpientes venenosas",
            "un búnker militar excavado en el corazón de una montaña de granito"
        ],
        "focos": [
            ("La Gran Pirámide de Guiza", "los pasadizos ocultos y misterios de la maravilla más antigua",
             "dramatic cinematic photograph of the Great Pyramid of Giza under a starry desert night sky, golden ancient limestone blocks, mysterious warm torchlight illuminating the base, realistic photography, hyperdetailed 8k"),
            ("La Bóveda del Fin del Mundo", "el búnker de semillas congeladas en el archipiélago de Svalbard",
             "the Svalbard Global Seed Vault entrance glowing with crystalline turquoise lights in a dark snowy arctic blizzard, jagged frozen mountains, cinematic atmosphere, 8k photograph"),
            ("El Manuscrito Voynich", "el libro medieval indescifrable escrito en un idioma imposible",
             "close-up cinematic photograph of the mysterious Voynich manuscript open on an antique wooden desk, intricate strange botanical drawings, mysterious unreadable script, warm candlelight, 8k"),
            ("La Ciudad Perdida del Amazonas", "las murallas prehispánicas tragadas por la jungla",
             "ancient overgrown stone ruins of an unknown civilization hidden deep in dense Amazon rainforest canopy, golden rays of morning sunlight piercing through jungle mist, 8k archaeological photography"),
            ("La Cueva de los Cristales de Naica", "la catedral subterránea con vigas de selenita gigante",
             "dramatic exploration photograph inside the Naica Cave of Crystals in Mexico, massive translucent white selenite pillars spanning floor to ceiling, tiny explorer in protective suit, warm humid glow, 8k"),
            ("La Puerta al Infierno de Darvaza", "el cráter de gas ardiente que no se apaga desde 1971",
             "wide angle night photograph of the Darvaza gas crater in Turkmenistan, blazing circular fiery pit of flames glowing fiercely under a dark desert starry sky, 8k photography"),
            ("La Isla Sentinel del Norte", "la tribu aislada que rechaza todo contacto con el mundo moderno",
             "aerial photograph of dense untouched tropical island jungle surrounded by pristine coral reef barrier and turquoise Indian Ocean waves, North Sentinel Island, 8k"),
            ("El Pozo Superprofundo de Kola", "los doce kilómetros perforados hacia el interior de la corteza terrestre",
             "abandoned industrial metal borehole cap bolted to rusty steel plates in the Arctic Russian tundra, desolate abandoned scientific outpost under gray skies, 8k documentary photograph"),
            ("La Isla de las Cobras", "la isla brasileña donde habitan cinco víboras venenosas por metro cuadrado",
             "dramatic landscape photograph of Ilha da Queimada Grande off the coast of Brazil, rugged rocky cliffs draped in coastal scrub, golden lancehead viper coiled on branch, 8k"),
            ("Las Catacumbas Subterráneas de París", "los túneles secretos donde descansan los restos de seis millones de personas",
             "atmospheric photograph inside the underground catacombs of Paris, neatly stacked skulls and bone walls lining a narrow limestone corridor, warm dim lantern light, 8k"),
            ("La Fortaleza de Sigiriya", "el coloso de roca de doscientos metros con palacios colgantes",
             "wide aerial panoramic photograph of the massive ancient rock fortress of Sigiriya in Sri Lanka rising dramatically from surrounding emerald jungle plains, golden sunset, 8k"),
            ("El Búnker de Cheyenne Mountain", "la fortaleza atómica subterránea excavada bajo dos mil pies de granito",
             "massive 25-ton blast door sealed shut inside a fortified granite mountain tunnel complex, military security lighting, reinforced concrete bunker entrance, 8k"),
            ("Göbekli Tepe", "el templo megalítico de doce mil años de antigüedad que reescribió la historia",
             "panoramic archaeological photograph of Göbekli Tepe stone circles in Turkey, massive T-shaped limestone pillars carved with wild animals, soft dawn lighting, 8k"),
            ("La Tumba KV62 de Tutankamón", "los tesoros dorados intactos descubiertos en el Valle de los Reyes",
             "cinematic photograph inside an ancient Egyptian tomb chamber, gilded shrines, hieroglyphs carved in plaster walls, warm golden atmospheric lighting, 8k"),
            ("La Zona del Silencio", "el desierto mexicano donde las ondas de radio y las brújulas mueren",
             "arid desert landscape in Mapimí Mexico with cracked earth and strange purple cactus varieties under a blazing sun, vintage magnetic compass needle spinning wildly, 8k"),
            ("Los Archivos Secretos del Vaticano", "los ochenta y cinco kilómetros de estanterías con documentos prohibidos",
             "dimly lit vaulted stone archive gallery with endless rows of ancient leather-bound manuscripts, gold-embossed papal seals, dust motes floating in sunlight beam, 8k"),
            ("La Ciudad Subterránea de Derinkuyu", "el refugio de dieciocho niveles bajo tierra para veinte mil personas",
             "intricate multi-level underground stone chambers in Cappadocia Turkey, round stone rolling door, air ventilation shafts carved in volcanic tufa rock, lantern lighting, 8k"),
            ("El Pozo del Dinero de Oak Island", "la trampa de ingeniería que lleva dos siglos ocultando su secreto",
             "wood-reinforced archaeological excavation shaft on foggy Oak Island surrounded by ancient oak and pine trees, Atlantic ocean shoreline in background, 8k"),
            ("Las Bóvedas de Padmanabhaswamy", "la puerta de acero milenaria sellada sin cerradura que nadie puede abrir",
             "massive ancient temple door of solid iron and bronze adorned with carved serpents in Thiruvananthapuram India, ancient temple hall with stone pillars, warm oil lamp glow, 8k"),
            ("El Complejo Militar de Yamantau", "la misteriosa ciudad subterránea nuclear en los Montes Urales",
             "snow-covered jagged peaks of Mount Yamantau in Russia, heavily secured perimeter fence with surveillance towers, mysterious ventilation shafts protruding through snow, 8k")
        ],
        "enfoques": [
            "El enigma de la construcción de las Grandes Pirámides",
            "Los secretos guardados bajo el hielo y búnkeres prohibidos",
            "Ciudades perdidas tragadas por la selva y el tiempo",
            "Manuscritos indescifrables y códigos que nadie ha podido romper",
            "Lugares de la Tierra donde el acceso humano está estrictamente prohibido",
            "Búnkeres secretos e instalaciones militares subterráneas"
        ]
    },

    "mitos_leyendas": {
        "nombre": "Mitos, Leyendas y Criptozoología",
        "escenarios": [
            "el océano tormentoso cubierto de densa niebla y aguas turbulentas",
            "los bosques brumosos de hayas y robles milenarios",
            "las ruinas sumergidas bajo aguas turquesas y arrecifes",
            "las cumbres montañosas nevadas azotadas por el viento helado",
            "los pantanos y ciénagas envueltos en vapores y musgo flotante",
            "los archipiélagos volcánicos remotos envueltos en leyendas oceánicas"
        ],
        "focos": [
            ("El Triángulo de las Bermudas", "el misterio de las brújulas enloquecidas y navíos perdidos",
             "a mysterious abandoned ship sailing through turbulent foggy oceanic waters, dark thundering clouds, eerie glowing sea mist, cinematic dramatic lighting, 8k photograph"),
            ("El Megalodón", "el rey indiscutible de los océanos del pasado",
             "a colossal Megalodon shark swimming through sunlit ancient ocean waters, massive jagged jaws, dorsal fin slicing water, schools of prehistoric fish scattering, realistic documentary style, 8k"),
            ("El Lobo de Tasmania", "el carnívoro marsupial con rayas y mandíbula de 80 grados",
             "a Thylacine Tasmanian tiger standing in tall golden eucalyptus meadow, striped back, alert amber eyes, soft evening golden hour light, realistic wildlife photograph, 8k"),
            ("El Árbol Dragón de Socotra", "el árbol milenario con savia roja de sangre de dragón",
             "bizarre umbrella-shaped Dragon Blood trees on Socotra island rocky cliff overlooking turquoise Indian ocean, crimson sunset light, exotic otherworldly landscape, 8k"),
            ("El Kraken de las Fosas Abisales", "la base científica real detrás del mito del monstruo marino",
             "deep sea documentary visualization of an enormous architeuthis giant squid emerging from murky oceanic depths near a submarine research vessel, eerie marine snow, 8k"),
            ("El Celacanto Fósil Viviente", "el pez prehistórico que se creía extinto hace sesenta y seis millones de años",
             "an ancient Coelacanth fish swimming near deep underwater volcanic caves in the Indian Ocean, metallic blue mottled scales, limb-like lobed fins, realistic marine photograph, 8k"),
            ("El Monstruo del Lago Ness", "el enigma de las profundidades oscuras de Escocia",
             "moody atmospheric landscape photograph of dark calm waters of Loch Ness surrounded by misty Scottish Highlands, ancient Urquhart castle ruins on shoreline, cinematic 8k"),
            ("La Atlántida Perdida de Platón", "la civilización legendaria tragada por el océano en un solo día",
             "underwater archaeological ruins of a submerged ancient classical city, marble columns and stone plazas covered in marine coral and schools of fish, sunbeams piercing water, 8k"),
            ("El Pájaro Dodo de Mauricio", "la emblemática ave no voladora que desapareció en el siglo diecisiete",
             "anatomically authentic reconstructed wildlife photograph of a Dodo bird in lush Mauritian tropical forest, plump gray body, hooked curved beak, realistic natural habitat, 8k"),
            ("El Mamut Lanudo del Pleistoceno", "el coloso del hielo con colmillos curvados de cuatro metros",
             "a massive woolly mammoth walking across a snowy Ice Age tundra, thick shaggy brown fur blowing in icy wind, colossal curved ivory tusks, hyperrealistic prehistoric wildlife photograph, 8k"),
            ("El Bosque Torcido de Gryfino", "los cuatrocientos pinos polacos que crecen con una curva de noventa grados",
             "mysterious photograph of the Crooked Forest in Poland, hundreds of pine trees with identical sharp J-shaped bends at their base, misty morning atmosphere, 8k"),
            ("El Pájaro Trueno Prehistórico", "el gigantesco Pelagornis con seis metros de alas que surcó los cielos",
             "prehistoric giant seabird Pelagornis soaring above ancient prehistoric ocean waves, massive six-meter wingspan, tooth-like serrations on beak, realistic wildlife photograph, 8k"),
            ("La Bestia de Gévaudan", "el misterioso carnívoro que aterrorizó los bosques de Francia en 1764",
             "misty 18th century French pine forest at dusk, dark shadowy silhouette of a massive wolf-like predator with glowing amber eyes among thick underbrush, cinematic 8k"),
            ("El Hombre Polilla de Point Pleasant", "la extraña criatura alada de ojos rojos que anticipó la tragedia",
             "eerie atmospheric night photograph of an abandoned overgrown industrial munitions bunker near Point Pleasant, dense fog, mysterious glowing crimson eye reflections in tree canopy, 8k"),
            ("Las Olas Monstruo de Nazaré", "las murallas de agua de treinta metros que desafían la física marina",
             "dramatic long-shot photograph of a colossal thirty-meter high Atlantic rogue wave crashing against the historic lighthouse cliff at Nazaré Portugal, violent ocean spray, 8k"),
            ("El Moa Gigante de Nueva Zelanda", "el ave no voladora de tres metros y medio que reinó en la isla",
             "a giant Dinornis moa bird standing in ancient New Zealand fern forest, colossal feathered body, long curved neck reaching tree branches, authentic paleoart photograph, 8k"),
            ("Los Fuegos Fatuos de los Pantanos", "las llamas fantasmales flotantes explicadas por la ciencia del gas metano",
             "night photograph of an eerie Louisiana bayou swamp, Spanish moss hanging from cypress trees, faint ethereal blue-green flame floating above stagnant marsh water, 8k"),
            ("El Vuelo 19 Perdido en las Bermudas", "los cinco aviones militares que desaparecieron sin dejar rastro en 1945",
             "historical restored photograph of five TBM Avenger torpedo bombers flying in formation above a turquoise sun-drenched Atlantic ocean under cumulus clouds, 8k"),
            ("El Arca de la Alianza", "el cofre de oro puro con querubines que portaba el poder divino",
             "reconstructed archaeological photograph of an ancient acacia wood chest overlaid with pure gold and sculpted cherubim, illuminated by candle flame inside stone temple sanctum, 8k"),
            ("La Serpiente Emplumada de Chichén Itzá", "el juego astronómico de luces y sombras en la pirámide maya",
             "wide-angle photograph of the El Castillo pyramid at Chichén Itzá during spring equinox, dramatic shadow pattern resembling a serpent slithering down the stone staircase, 8k")
        ],
        "enfoques": [
            "El origen real detrás de los mitos de monstruos marinos y gigantes",
            "La leyenda del Triángulo de las Bermudas y sus explicaciones científicas",
            "Animales extintos que la gente jura haber visto con vida",
            "Mitos milenarios de la humanidad que la ciencia logró descifrar",
            "Fósiles vivientes que sobrevivieron a las extinciones masivas"
        ]
    },

    "top_curiosidades": {
        "nombre": "Top Curiosidades que Desafían la Realidad",
        "escenarios": [
            "los paisajes más surrealistas y alienígenas de la Tierra",
            "los valles desérticos donde las piedras parecen moverse solas",
            "las cavernas volcánicas con lava azul y fuego mineral",
            "las aguas salinas alcalinas teñidas de rojo carmesí",
            "los campos geotérmicos humeantes con depósitos minerales psicodélicos",
            "los cañones de hielo azul tallados por ríos subglaciales"
        ],
        "focos": [
            ("El Lago Natrón", "las aguas rojas de Tanzania que petrifican a los animales",
             "the surreal blood-red and orange waters of Lake Natron in Tanzania, mineral crusts, petrified calcified wildlife silhouette, dramatic volcanic landscape, 8k photography"),
            ("El Volcán Kawah Ijen", "el cráter que expulsa lava azul eléctrico en la oscuridad",
             "night photograph of Kawah Ijen volcano in Indonesia, glowing electric-blue liquid sulfur flames pouring down dark volcanic rock, dramatic night sky, 8k"),
            ("Las Piedras Viajeras de Death Valley", "las rocas que se desplazan solas en el desierto",
             "a heavy dark dolomite rock at the end of a long trail carved into dry cracked mud playa in Death Valley, dramatic golden sunrise lighting, wide-angle 8k photograph"),
            ("Las Fosas de las Marianas", "el abismo de 11 kilómetros donde la presión aplasta el acero",
             "extreme deep sea trench with bizarre transparent bioluminescent abyssal creatures, pitch black water illuminated by deep submarine searchlights, marine snow, realistic ocean floor, 8k"),
            ("El Río Hirviente de Mayantuyacu", "el afluente sagrado del Amazonas que cocina viva a cualquier presa",
             "steaming thermal river winding through dense emerald Peruvian jungle, crystal-clear boiling water with rising clouds of white steam, lush ferns and river stones, 8k"),
            ("Las Cuevas de Waitomo", "las grutas subterráneas iluminadas por millones de gusanos luminosos",
             "interior photograph of Waitomo glowworm cave ceiling in New Zealand, thousands of tiny bioluminescent electric-blue pinpricks of light resembling a subterranean galaxy, 8k"),
            ("Las Cascadas de Sangre de la Antártida", "la catarata carmesí que brota del glaciar Taylor",
             "dramatic photograph of the Blood Falls in Antarctica, vivid rust-red iron-rich saltwater pouring from the stark white Taylor Glacier snout onto frozen lake ice, 8k"),
            ("Los Pilares de Sal del Mar Muerto", "las formaciones minerales flotantes en el punto más bajo de la Tierra",
             "crystal white salt formations and surreal mineral chimneys rising from the tranquil turquoise waters of the Dead Sea, barren desert mountains at sunset, 8k"),
            ("El Desierto Florido de Atacama", "el lugar más seco del mundo que estalla en un manto de flores púrpuras",
             "vast purple and pink wild mallow flower carpets stretching across usually bone-dry dunes in the Atacama desert, sharp contrast with distant barren mountains, 8k"),
            ("La Depresión de Danakil", "el paisaje alienígena de sulfuro amarillo y piscinas de ácido verde",
             "surreal geothermal landscape of Danakil Depression in Ethiopia, vibrant neon-yellow sulfur chimneys, emerald acid pools, salt terraces bubbling under scorching sun, 8k"),
            ("La Cascada Submarina de Mauricio", "la colosal ilusión óptica de un abismo oceánico bajo el agua",
             "aerial drone photograph of the underwater waterfall optical illusion off Le Morne Brabant in Mauritius, sand cascades plunging into turquoise oceanic dropoff, 8k"),
            ("Los Círculos de Hadas de Namibia", "los misteriosos patrones circulares de tierra desnuda en el desierto",
             "aerial panoramic photograph of hundreds of unexplained circular barren patches in golden Namibian grasslands, red desert sand glowing in late afternoon sun, 8k"),
            ("La Montaña de Siete Colores de Vinicunca", "las franjas minerales turquesas y doradas en los Andes peruanos",
             "breathtaking panoramic photograph of Vinicunca Rainbow Mountain in Peru, vibrant parallel stripes of turquoise, lavender, gold and terra cotta mineral sediments, 8k"),
            ("La Ola Pororoca del Amazonas", "la ola gigante que viaja cientos de kilómetros río arriba",
             "massive muddy tidal bore wave tearing through Amazon rainforest river basin, uprooting trees and churning brown river waters, dramatic aerial photograph, 8k"),
            ("El Bosque de Piedra de Shilin", "el laberinto kárstico de agujas de roca caliza en China",
             "towering sharp limestone karst pillars and stone pinnacles rising like petrified trees from lush green valley in Shilin China, misty morning lighting, 8k"),
            ("La Cueva de Movile", "el ecosistema cerrado que estuvo aislado cinco millones de años",
             "scientific exploration photograph inside sealed subterranean Movile Cave in Romania, thermal sulfur lake with thick floating microbial mats, strange blind translucent arthropods, 8k"),
            ("Las Esferas de Piedra de Costa Rica", "las rocas esféricas perfectas talladas por civilizaciones precolombinas",
             "pristine ancient gabbro stone spheres nestled among lush tropical palm trees in Diquís Delta Costa Rica, perfect geometric curvature, dappled sunlight, 8k"),
            ("El Lago Baikal en Invierno", "el hielo transparente con burbujas de metano congeladas más profundo del mundo",
             "crystal clear turquoise transparent sheet ice of Lake Baikal with white frozen methane gas bubbles suspended inside, snowy Siberian mountains in background, 8k"),
            ("La Mina de Sal de Wieliczka", "la catedral gótica y candelabros tallados íntegramente en sal gema",
             "wide-angle photograph of the underground St. Kinga's Chapel in Wieliczka Salt Mine Poland, colossal chandeliers made of rock salt crystal, sculpted salt altars, 8k"),
            ("El Cráter del Meteorito de Barringer", "la colosal cicatriz cósmica de un kilómetro en el desierto de Arizona",
             "aerial panoramic photograph of the massive circular Barringer Meteor Crater in northern Arizona desert, raised rim of shattered rock, deep dramatic shadow across crater bowl, 8k")
        ],
        "enfoques": [
            "Lugares de la Tierra donde la física parece romperse",
            "Descubrimientos naturales tan extraños que parecen de ciencia ficción",
            "Datos perturbadoramente fascinantes sobre el planeta Tierra",
            "Fenómenos imposibles que la ciencia tardó décadas en comprender",
            "Ecosistemas subterráneos y paisajes alienígenas de nuestro mundo"
        ]
    },

    "tesoros_piratas": {
        "nombre": "Tesoros Perdidos, Piratas y Naufragios Legendarios",
        "escenarios": [
            "las profundidades del océano Caribe donde yacen galeones hundidos",
            "una isla tropical remota con cuevas ocultas y mapas cifrados",
            "el fondo marino del Atlántico Sur cubierto de sedimentos y coral",
            "un lago alpino de aguas oscuras en los Alpes austriacos",
            "las ruinas de un fuerte colonial devorado por la selva tropical",
            "las bóvedas subterráneas de un castillo medieval en Europa del Este",
            "los túneles secretos bajo una catedral gótica centenaria",
            "el lecho arenoso de un río amazónico donde brillan pepitas de oro"
        ],
        "focos": [
            ("El Galeón San José", "el buque con 17 mil millones de dólares hundido frente a Colombia desde 1708",
             "dramatic underwater photograph of a sunken Spanish galleon shipwreck on the ocean floor, encrusted with coral and marine growth, scattered gold coins and treasure chests, deep blue sea, cinematic documentary lighting, 8k"),
            ("El Tesoro de los Caballeros Templarios", "la fortuna desaparecida de la orden militar más poderosa de la Edad Media",
             "ancient Templar stone vault underground chamber with iron-bound wooden chests, flickering torchlight, carved stone cross insignia on walls, mysterious medieval architecture, 8k"),
            ("El Oro de Yamashita", "los miles de millones en oro robados por Japón durante la Segunda Guerra Mundial enterrados en Filipinas",
             "dense Philippine jungle tunnel entrance concealed by tropical vegetation, ancient rusted Japanese military equipment, dark underground passage, humid atmospheric mist, cinematic 8k"),
            ("El Tesoro Nazi del Lago Toplitz", "las cajas de oro y documentos secretos del Tercer Reich sumergidos en un lago austriaco",
             "dark alpine mountain lake surrounded by dense pine forest and steep cliffs, military crates visible beneath murky green water surface, moody overcast sky, cinematic documentary photograph, 8k"),
            ("El Barba Negra y Su Fortuna Perdida", "el botín del pirata más temido del Caribe que nadie ha podido encontrar",
             "dramatic oil painting style photograph of an 18th century pirate ship with black sails in stormy Caribbean waters, lightning illuminating dark thunderclouds, cannon smoke, cinematic 8k"),
            ("El Buque Flor de la Mar", "el navío portugués con la carga más valiosa jamás perdida en el Estrecho de Malaca",
             "underwater archaeological photograph of massive Portuguese carrack shipwreck scattered across sandy seabed, ornate wooden hull remains, gold artifacts glinting in submarine searchlight, 8k"),
            ("El Tesoro de la Isla del Coco", "la isla de Costa Rica donde se escondieron los botines de tres expediciones piratas distintas",
             "aerial drone photograph of lush tropical Cocos Island in the Pacific, dramatic steep cliffs covered in dense jungle, hidden waterfall cascading into turquoise cove, cinematic 8k"),
            ("La Habitación de Ámbar", "la sala cubierta de paneles de ámbar puro robada por los nazis y desaparecida desde 1945",
             "reconstructed photograph of the magnificent Amber Room with walls of glowing golden amber panels, ornate baroque mirrors and gilded carvings, warm candlelight reflections, opulent palace interior, 8k"),
            ("El Naufragio del SS Central America", "el barco del oro de California hundido con 21 toneladas de lingotes en 1857",
             "deep sea exploration photograph of scattered gold bars and coins on dark ocean floor surrounding wooden ship hull remains, submarine ROV lights illuminating treasure, 8k"),
            ("Los Tesoros de Henry Morgan", "el botín del pirata que saqueó Panamá y se convirtió en gobernador de Jamaica",
             "dramatic Caribbean colonial port at sunset with tall sailing ships, stone fortress walls, palm trees silhouetted against fiery orange sky, cinematic historical atmosphere, 8k"),
            ("El Oro Perdido de Lima", "el tesoro de once toneladas de oro de la catedral de Lima que desapareció en alta mar",
             "colonial era treasure hoard of golden religious artifacts, jeweled crosses and ornate chalices piled in a dark ship cargo hold, warm lamplight, documentary photograph style, 8k"),
            ("El Nuestra Señora de Atocha", "el galeón español con 450 millones de dólares en esmeraldas y oro hundido en Florida",
             "underwater archaeological photograph of emerald-encrusted gold chains and silver bars on sandy Caribbean seabed, coral formations, crystal clear tropical water, professional dive photography, 8k"),
            ("El Mapa de Piri Reis", "el mapa de 1513 que muestra la costa de la Antártida antes de ser descubierta",
             "close-up photograph of ancient weathered parchment map with intricate hand-drawn coastlines and nautical illustrations, aged brown ink on yellowed vellum, museum preservation lighting, 8k"),
            ("El Tesoro del Lago Guatavita", "la laguna sagrada de Colombia donde los muiscas arrojaban ofrendas de oro puro",
             "aerial photograph of circular sacred Lake Guatavita crater lake in Colombian Andes, emerald green water surrounded by steep crater rim and lush cloud forest, dramatic morning mist, 8k"),
            ("La Ciudad de Oro de El Dorado", "la leyenda que enloqueció a los conquistadores y sigue sin resolverse",
             "massive ancient golden city ruins emerging from dense South American jungle mist, ornate stepped pyramids covered in gold leaf, sunrise rays piercing through tropical canopy, cinematic fantasy realism, 8k")
        ],
        "enfoques": [
            "Los naufragios más valiosos que siguen ocultos bajo el océano",
            "Piratas legendarios y los botines que jamás fueron encontrados",
            "Tesoros robados durante guerras mundiales que desaparecieron misteriosamente",
            "Islas del tesoro reales y las expediciones que las buscaron",
            "Mapas antiguos y documentos que podrían revelar fortunas ocultas",
            "Los buzos y cazatesoros que arriesgaron su vida por el oro perdido"
        ]
    },

    "civilizaciones_antiguas": {
        "nombre": "Civilizaciones Perdidas y Enigmas Arqueológicos",
        "escenarios": [
            "las altiplanicies andinas a más de 4.000 metros sobre el nivel del mar",
            "las selvas tropicales del sudeste asiático con templos devorados por raíces",
            "las costas sumergidas del Pacífico occidental con estructuras megalíticas",
            "el desierto de Nazca bajo un sol abrasador con líneas visibles desde el aire",
            "los valles fluviales de Mesopotamia con restos de la primera civilización",
            "las islas volcánicas del Pacífico Sur con estatuas monolíticas",
            "las cuevas paleolíticas con pinturas rupestres de 40.000 años",
            "las ruinas ciclópeas de ciudades con bloques de 100 toneladas"
        ],
        "focos": [
            ("Las Líneas de Nazca", "los geoglifos gigantes de 2.000 años que solo se ven desde el cielo",
             "aerial drone photograph of the Nazca Lines hummingbird geoglyph etched into barren Peruvian desert plateau, intricate geometric lines stretching across arid brown landscape, dramatic shadows, 8k"),
            ("El Mecanismo de Anticitera", "la computadora analógica griega de 2.000 años que predecía eclipses",
             "extreme macro photograph of the corroded bronze Antikythera mechanism gears and inscriptions, intricate ancient clockwork precision, museum dramatic lighting, dark background, 8k"),
            ("Los Moáis de la Isla de Pascua", "las 887 estatuas de piedra volcánica de hasta 82 toneladas talladas por los Rapa Nui",
             "dramatic golden hour photograph of Easter Island Moai statues standing on Ahu platform against vivid sunset sky, massive volcanic stone heads with deep carved eye sockets, 8k"),
            ("Las Pirámides Sumergidas de Yonaguni", "las estructuras megalíticas submarinas de Japón que desafían la historia oficial",
             "underwater photograph of the Yonaguni Monument submerged stone terraces and right-angled steps in clear blue Japanese ocean water, scuba diver for scale, mysterious archaeological site, 8k"),
            ("Puma Punku", "los bloques de diorita de 130 toneladas cortados con precisión milimétrica hace 15.000 años en Bolivia",
             "wide-angle archaeological photograph of Puma Punku megalithic H-blocks and precision-cut stone slabs in Bolivian altiplano, sharp angular cuts in grey andesite, snow-capped Andes background, 8k"),
            ("Las Momias de Chinchorro", "las momias más antiguas del mundo con 7.000 años de antigüedad en el desierto de Atacama",
             "museum archaeological photograph of ancient Chinchorro mummy with black manganese clay mask and reed bindings, carefully preserved in arid desert conditions, scientific documentation lighting, 8k"),
            ("La Batería de Bagdad", "el artefacto cerámico de 2.000 años que podría haber generado electricidad",
             "close-up museum photograph of the Baghdad Battery clay jar with copper cylinder and iron rod visible inside, ancient Mesopotamian artifact, warm scientific lighting, dark background, 8k"),
            ("Nan Madol", "la Venecia del Pacífico construida sobre 92 islas artificiales con columnas de basalto",
             "aerial photograph of Nan Madol ruins in Micronesia, massive basalt column walls rising from turquoise Pacific lagoon waters, dense tropical vegetation growing over ancient stone canals, 8k"),
            ("Los Geoglifos del Amazonas", "los cientos de formas geométricas talladas en la selva descubiertas por deforestación",
             "aerial satellite photograph of massive geometric earthwork ditches carved into cleared Amazon rainforest, perfect circles and squares visible from above, red laterite earth, dense green jungle border, 8k"),
            ("La Ciudad Sumergida de Dwarka", "la legendaria ciudad del dios Krishna encontrada bajo las aguas del Mar Arábigo",
             "underwater archaeological photograph of submerged ancient stone walls and pillars covered in marine growth in the Arabian Sea off Gujarat India, murky green water with diving lights, 8k"),
            ("El Disco de Phaistos", "la tablilla de arcilla minoica con 242 símbolos que nadie ha podido descifrar en 4.000 años",
             "extreme macro photograph of the Phaistos Disc spiral inscription with unique stamped hieroglyphic symbols in fired clay, museum artifact photography, dramatic side lighting, 8k"),
            ("La Puerta del Sol de Tiahuanaco", "el portal de piedra de 10 toneladas con el dios Viracocha y un calendario imposible",
             "wide archaeological photograph of the Gate of the Sun monolith at Tiwanaku Bolivia, intricate carved relief of Viracocha sun deity and winged figures, dramatic altiplano sky, 8k"),
            ("Angkor Wat", "el templo más grande del mundo con 400 km² de ciudad oculta bajo la jungla camboyana",
             "golden sunrise photograph of Angkor Wat temple complex reflected in lotus pond, massive stone towers and intricate bas-relief galleries, warm atmospheric morning mist, 8k"),
            ("Los Túneles de la Gran Pirámide", "los pasadizos recién descubiertos con escáneres de muones dentro de Keops",
             "dramatic cutaway visualization of hidden chambers and corridors inside the Great Pyramid of Giza revealed by muon scanning technology, ancient limestone blocks, torch-lit passages, 8k"),
            ("Las Cuevas de Lascaux", "las pinturas rupestres de 17.000 años tan perfectas que parecen hechas por artistas modernos",
             "close-up photograph of prehistoric Lascaux cave paintings showing running bulls and horses in red and black pigment on limestone cave wall, warm torch lighting, 8k")
        ],
        "enfoques": [
            "Tecnología antigua que no debería existir según la ciencia convencional",
            "Ciudades perdidas descubiertas por satélites y drones bajo la selva",
            "Escrituras y códigos antiguos que nadie ha logrado descifrar",
            "Megalitos y construcciones que desafían la ingeniería moderna",
            "Civilizaciones que desaparecieron sin dejar explicación",
            "Artefactos fuera de tiempo que reescriben la cronología humana"
        ]
    },

    "fenomenos_inexplicables": {
        "nombre": "Fenómenos Inexplicables y Eventos Sin Respuesta",
        "escenarios": [
            "la densa taiga siberiana devastada por una explosión sin cráter",
            "una montaña nevada de los Urales bajo ventiscas y temperaturas mortales",
            "un valle noruego donde luces misteriosas flotan cada noche",
            "un pueblo del desierto de Nuevo México azotado por un zumbido constante",
            "un lago glaciar escandinavo donde los instrumentos dejan de funcionar",
            "el fondo del Mar Báltico donde un sonar detectó una forma imposible",
            "un bosque denso del Pacífico Noroeste envuelto en niebla perpetua",
            "las aguas turbulentas del mar de Filipinas donde los barcos desaparecen"
        ],
        "focos": [
            ("La Explosión de Tunguska", "el evento de 1908 que arrasó 2.000 km² de taiga siberiana sin dejar un solo cráter",
             "aerial panoramic photograph of flattened scorched Siberian taiga forest stretching to the horizon, millions of fallen trees radiating outward from blast center, desolate wilderness, cinematic 8k"),
            ("El Incidente del Paso Dyatlov", "los 9 excursionistas hallados muertos con heridas inexplicables en los Urales en 1959",
             "eerie abandoned tent half-buried in snow on a dark desolate Russian mountain slope at night, torn fabric flapping in blizzard wind, footprints leading into darkness, cinematic horror atmosphere, 8k"),
            ("Las Luces de Hessdalen", "las esferas luminosas que flotan sobre un valle noruego cada noche desde 1981",
             "long-exposure night photograph of mysterious glowing orbs floating above a dark Norwegian mountain valley, streaks of white and yellow light against starry sky, scientific observation station, 8k"),
            ("El Hum de Taos", "el zumbido grave permanente que solo el 2% de la población puede escuchar en Nuevo México",
             "desolate wide-angle photograph of quiet dusty Taos New Mexico desert town at twilight, adobe buildings, empty streets, eerie purple-orange sky, oppressive silence atmosphere, cinematic 8k"),
            ("La Lluvia de Peces de Yoro", "el fenómeno anual donde peces vivos caen del cielo sobre Honduras desde hace más de un siglo",
             "dramatic stormy sky over lush green Honduran farmland with heavy rain falling, small silver fish scattered on wet muddy ground among grass, shocked rural villagers, documentary photograph, 8k"),
            ("El Triángulo del Dragón", "la zona del Pacífico japonés donde Japón ha perdido cientos de barcos y aviones sin explicación",
             "dramatic aerial photograph of vast empty Pacific Ocean near Japan, dark turbulent waters under ominous storm clouds, lone cargo vessel disappearing into fog bank, cinematic atmosphere, 8k"),
            ("La Anomalía del Mar Báltico", "la formación con forma de disco de 60 metros a 90 metros de profundidad descubierta con sonar",
             "side-scan sonar image visualization of the Baltic Sea Anomaly disc-shaped formation on ocean floor, circular object with geometric features, deep underwater render, scientific exploration style, 8k"),
            ("El Fenómeno de Combustión Espontánea Humana", "los más de 200 casos documentados de personas que ardieron sin fuente de fuego externa",
             "dark forensic investigation scene in a dimly lit room, charred armchair with mysterious scorch marks, untouched surroundings, cold blue forensic lighting, documentary crime scene photography, 8k"),
            ("El Sonido Bloop", "la señal acústica submarina de 1997 detectada a 5.000 km de distancia que nadie puede explicar",
             "deep ocean hydrophone research station equipment in dark water, sound wave visualization overlaid on pitch-black abyssal ocean, NOAA scientific monitoring equipment, cinematic underwater render, 8k"),
            ("La Lluvia Roja de Kerala", "la lluvia de color sangre que cayó sobre India en 2001 conteniendo células sin ADN",
             "dramatic photograph of red-tinted rain falling on tropical Kerala India landscape, palm trees and wet streets stained crimson, overcast monsoon sky, eerie atmospheric coloring, documentary 8k"),
            ("Los Círculos de Hielo Giratorios", "los discos de hielo perfectamente circulares que giran solos en ríos de todo el mundo",
             "aerial drone photograph of a perfectly circular spinning ice disc on a dark river surface, surrounding ice and snowy forest banks, mesmerizing geometric natural phenomenon, winter landscape, 8k"),
            ("La Puerta Estelar de Hayu Marca", "la enorme puerta tallada en la roca en Perú que según la leyenda es un portal dimensional",
             "dramatic photograph of the carved stone doorway of Hayu Marca in Peru, massive T-shaped niche cut into red sandstone cliff face, golden hour light illuminating ancient Incan stonework, 8k"),
            ("Las Escaleras en los Bosques", "las escaleras de piedra y madera que aparecen en medio de bosques sin ninguna estructura alrededor",
             "eerie photograph of a solitary old stone staircase standing alone in the middle of a dense misty Pacific Northwest old-growth forest, moss-covered steps leading nowhere, atmospheric fog, 8k"),
            ("El Manuscrito de Rohonc", "el libro de 448 páginas escrito en un idioma desconocido con ilustraciones de batallas y rituales",
             "close-up photograph of aged manuscript pages with mysterious unknown script and detailed medieval battle illustrations, yellowed parchment, warm archival lighting, museum photography, 8k"),
            ("Las Esferas de Piedra de Costa Rica", "las rocas esféricas perfectas de hasta 2.5 metros talladas por civilizaciones precolombinas sin explicación",
             "pristine ancient gabbro stone spheres nestled among lush tropical palm trees in Diquís Delta Costa Rica, perfect geometric curvature, dappled sunlight, 8k")
        ],
        "enfoques": [
            "Explosiones y catástrofes que ocurrieron sin dejar evidencia de su causa",
            "Fenómenos meteorológicos que la ciencia no puede reproducir ni predecir",
            "Sonidos y señales detectados por instrumentos que nadie puede identificar",
            "Desapariciones masivas en zonas geográficas específicas del planeta",
            "Artefactos y estructuras fuera de contexto encontrados en lugares imposibles",
            "Eventos que han sido documentados por cientos de testigos pero jamás explicados"
        ]
    }
}

CATEGORIAS_MAESTRAS = [
    {"id": cat_id, "nombre": data["nombre"], "objetivo": data["enfoques"][0], "ejemplos_moralejas": data["enfoques"]}
    for cat_id, data in BANCO_POR_CATEGORIA.items()
]

# Aplanado para compatibilidad
BANCO_PROTAGONISTAS = []
for cat_data in BANCO_POR_CATEGORIA.values():
    BANCO_PROTAGONISTAS.extend(cat_data["focos"])


class StoryBrain:
    def __init__(self, data_dir: Optional[Path] = None):
        if data_dir is None:
            data_dir = Path(__file__).resolve().parent.parent / "data"
        self.data_dir = Path(data_dir)
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.memory_file = self.data_dir / "memory.json"
        self.memory = self._load_memory()

    def _load_memory(self) -> Dict[str, Any]:
        if self.memory_file.exists():
            try:
                with open(self.memory_file, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    if isinstance(data, dict):
                        data.setdefault("version", "2.0")
                        data.setdefault("total_historias", 0)
                        data.setdefault("historias", [])
                        data.setdefault("personajes_usados", {})
                        data.setdefault("categorias_usadas", {})
                        data.setdefault("temas_recientes", [])
                        return data
            except Exception as e:
                logger.warning("No se pudo leer memory.json: %s", e)

        initial_data = {
            "version": "2.0",
            "creado_el": datetime.now().isoformat(),
            "total_historias": 0,
            "historias": [],
            "personajes_usados": {},
            "categorias_usadas": {},
            "temas_recientes": []
        }
        self._save_memory(initial_data)
        return initial_data

    def _save_memory(self, data: Optional[Dict[str, Any]] = None) -> None:
        if data is None:
            data = self.memory
        try:
            # Mezclar de forma segura con los datos en disco para preservar ebay_usos_por_id, quiz_usados, etc.
            disk_data: Dict[str, Any] = {}
            if self.memory_file.exists():
                try:
                    with open(self.memory_file, "r", encoding="utf-8") as f_disk:
                        loaded = json.load(f_disk)
                        if isinstance(loaded, dict):
                            disk_data = loaded
                except Exception:
                    pass
            merged = dict(disk_data)
            merged.update(data)

            with open(self.memory_file, "w", encoding="utf-8") as f:
                json.dump(merged, f, ensure_ascii=False, indent=2)
            self.memory = merged
        except Exception as e:
            logger.error("Error al guardar memory.json: %s", e)

    def get_stats(self) -> Dict[str, Any]:
        return {
            "total_historias": self.memory.get("total_historias", 0),
            "personajes_distintos": len(self.memory.get("personajes_usados", {})),
            "categorias_activas": len(self.memory.get("categorias_usadas", {})),
            "ultimos_5_titulos": [
                h.get("titulo", "Sin título") for h in self.memory.get("historias", [])[-5:]
            ]
        }

    def select_next_category_id(self) -> str:
        categorias_uso = self.memory.get("categorias_usadas", {})
        cat_ids = list(BANCO_POR_CATEGORIA.keys())
        cat_ids_sorted = sorted(cat_ids, key=lambda cid: categorias_uso.get(cid, 0))
        return random.choice(cat_ids_sorted[:2])

    def generate_unique_topic(self, is_short: bool = False) -> Dict[str, Any]:
        cat_id = self.select_next_category_id()
        cat_data = BANCO_POR_CATEGORIA[cat_id]

        personajes_uso = self.memory.get("personajes_usados", {})
        focos = cat_data["focos"]
        min_uso = min((personajes_uso.get(f[0], 0) for f in focos), default=0)
        candidatos = [f for f in focos if personajes_uso.get(f[0], 0) == min_uso]
        if not candidatos:
            candidatos = focos

        nombre_foco, desc_foco, dna_visual = random.choice(candidatos)
        escenario = random.choice(cat_data["escenarios"])
        enfoque = random.choice(cat_data["enfoques"])

        episodios = self.memory.setdefault("episodios_por_personaje", {})
        episodio_actual = episodios.get(nombre_foco, 0) + 1

        tipo_str = "un YouTube Short vertical impactante de 45 segundos con hook demoledor" if is_short else "un video documental completo y fascinante de 6 escenas"

        tema_descripcion = (
            f"Documental fascinante sobre {nombre_foco}: {desc_foco}, situado en {escenario}. "
            f"Categoría: '{cat_data['nombre']}'. "
            f"Misterio o dato principal: {enfoque}. "
            f"Formato: {tipo_str}."
        )

        return {
            "categoria_id": cat_id,
            "categoria_nombre": cat_data["nombre"],
            "protagonista": nombre_foco,
            "protagonista_desc": desc_foco,
            "escenario": escenario,
            "moraleja_sugerida": enfoque,
            "tema_completo": tema_descripcion,
            "es_short": is_short,
            "tipo_descripcion": tipo_str,
            "personaje_nombre": nombre_foco,
            "personaje_desc": desc_foco,
            "personaje_dna": dna_visual,
            "moraleja": enfoque,
            "premisa": tema_descripcion,
            "tipo": "short" if is_short else "largo",
            "episodio": episodio_actual,
            "saga_nombre": f"Secretos del Mundo: {nombre_foco}"
        }

    def get_anti_repetition_prompt_context(self) -> str:
        historias = self.memory.get("historias", [])
        if not historias:
            return "Este es el primer documental del canal. Hazlo impactante, misterioso y cautivador."

        ultimas = historias[-8:]
        titulos = [f"'{h.get('titulo', '')}'" for h in ultimas if h.get("titulo")]
        focos = [h.get("protagonista", "") for h in ultimas if h.get("protagonista")]

        contexto = (
            "REGLAS ESTRICTAS DE NO REPETICION:\n"
            f"- Temas creados recientemente: {', '.join(titulos)}\n"
            f"- Focos tematicos recientes: {', '.join(set(focos))}\n"
            "Tu tarea es crear un documental completamente nuevo con datos sorprendentes que dejen al espectador con la boca abierta."
        )
        return contexto

    def record_story(
        self,
        story_data: Dict[str, Any],
        metadata: Dict[str, Any],
        categoria_id: str = "general",
        protagonista: str = "",
        is_short: bool = False
    ) -> None:
        titulo = story_data.get("titulo", "Sin título")
        resumen = story_data.get("moraleja", story_data.get("resumen_impactante", ""))

        registro = {
            "id": f"doc_{datetime.now().strftime('%Y%m%d_%H%M%S')}",
            "fecha": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "titulo": titulo,
            "titulo_youtube": metadata.get("titulo_youtube", titulo),
            "protagonista": protagonista,
            "categoria": categoria_id,
            "tipo": "SHORT" if is_short else "LARGO",
            "moraleja": resumen,
            "num_escenas": len(story_data.get("escenas", [])),
            "tags": metadata.get("tags", [])[:8]
        }

        self.memory["historias"].append(registro)
        self.memory["total_historias"] = len(self.memory["historias"])

        if protagonista:
            self.memory["personajes_usados"][protagonista] = (
                self.memory["personajes_usados"].get(protagonista, 0) + 1
            )
            self.memory.setdefault("episodios_por_personaje", {})[protagonista] = (
                self.memory.get("episodios_por_personaje", {}).get(protagonista, 0) + 1
            )
        if categoria_id:
            self.memory["categorias_usadas"][categoria_id] = (
                self.memory["categorias_usadas"].get(categoria_id, 0) + 1
            )

        if titulo not in self.memory["temas_recientes"]:
            self.memory["temas_recientes"].append(titulo)
            if len(self.memory["temas_recientes"]) > 30:
                self.memory["temas_recientes"].pop(0)

        self._save_memory()
        logger.info("Cerebro actualizado: Guardado video '%s' (Total: %d)",
                    titulo, self.memory["total_historias"])


brain = StoryBrain()
