import re


SUPPORTS = (
    "Amplification", "From_the_Icy_Brink", "Gouge", "Impaling_Blade_II",
    "Infernal_Empowerment", "Open_Wound", "Open_Wound_II", "Overchannel",
    "Shattering_Parry", "Vampirism", "Volatile_Shades", "Wind_Blades", "Wardbound_Minions",
)

FLAVOUR_ES = {
    "Alphas_Howl": "La naturaleza respeta a los fuertes\ny tiñe la nieve de rojo\ncon la sangre de los débiles.",
    "Abyssus": "Cuando hayas matado a todos tus enemigos,\n¿qué te quedará por temer?",
    "Agnar": "«¡Nos une una magia más antigua que la humanidad! La de los Primeros\ny la de las Estrellas. Con la fuerza del Gran Lobo, bendecida por\nlas runas de Agnar, ¡arrancaremos la Corrupción humana de la propia tierra!».\n— Varric, el primer thane",
    "Ashcaller": "«No dominamos el fuego.\nNgamahu lo presta y Hinekora lo devuelve».\n— Lavianga, consejero de Kaom",
    "Benevolence": "Los Guardianes forjaron para su señor\nun símbolo de su devoción inquebrantable.\nEl Soñador tomó la espada\ny abrió una brecha en la propia realidad.",
    "Elysium": "«Como arena al viento, el tiempo se deforma bajo cada golpe.\nGrabarás la gloria de los faridun en el tejido del destino».\n— Zarokh, el Temporal",
    "Hand_of_Weeping_Black": "«He desafiado a la muerte y la he doblegado a mi voluntad.\n¿Crees que mi destino es una maldición? Sobre ti pesa una existencia\nefímera y patética que algún día te traicionará».\n— Saresh",
    "Hiltless": "La muerte marchaba sobre Highgate. La Sekhema Negra observaba\nmientras arrancaba la hoja de la empuñadura. La sangre le manaba\nentre los nudillos blancos. Pagaría cualquier precio por detener el tiempo.",
    "Kaoms_Roots": "«El cielo se quiebra. El viento se doblega. El agua se inclina ante nosotros.\nSomos de tierra y fuego. Cuando avanzamos, todo lo demás se detiene».\n— Kaom, el Conquistador",
    "Oros_Sacrifice": "Oro dio un paso. El campo ante él se convirtió en una caldera hirviente.\nDio otro. Una docena de hombres yacía calcinada a sus pies.\nSonrió. La llama robada que le abrasaba las palmas le sería de gran ayuda.",
    "Riptide": "Rompe la superficie. Lánzate a las profundidades.\nDeja que las aguas se alcen y rompan sobre ti.\nEmerge renovado, fundido con el Flujo imparable.",
    "Siegebreaker": "«Los ezomitas sucumbirán al peso de la supremacía de los Eternos.\nLa victoria será nuestra… cueste lo que cueste».\n— Gaius Sentari",
    "The_Leviathan": "Forjado con las escamas de aquella gran bestia que todos creían\ninmortal, hasta que el rayo de Valako le atravesó la piel.",
    "The_Wanderer": "«¿Ves cómo los hombres de escasa ambición se aferran a los bordes\nde su pergamino? Me encontrarás más allá, en tierras sin cartografiar,\ntrazando nuevos límites para el mundo».\n— Serle, hacia el año 399 a. C. I.",
    "The_Watcher_in_the_Dark": "Destruido Kulemak y derrotados los abisales, al Amo Bajo Todo\nsolo le quedaba esperar… y hacer planes.\nMientras el frío se extendía, comenzó una era de dioses y héroes.",
    "Windripper": "«Reliquias azmeri de valor incalculable languidecen en casas de los Eternos.\nSirrius apresó al propio viento al tallar este arco. ¡Tiene que ser mío!».\n— El Escriba Carmesí",
    "Apron_of_Emiran": "«Prepara el potro, muchacho. ¡Y ten cuidado con esos ganchos!».\n— Últimas palabras del maestro torturador",
    "Beetlebite": "Reptan y crepitan. Se arremolinan\na la sombra de su presencia.",
    "Deathblow": "Su temeraria marcha hacia Utzaal acabaría con todos ellos.\nAquella noche, Irvin afiló un hacha. ¿Traición o muerte?\nUn golpe en el momento justo los libraría de su insensatez.",
    "Keelhaul": "Mientras arreciaba la tormenta, la tripulación de Kishara arrojó\nsus pertenencias por la borda, en un intento desesperado de aplacar\nal Rey de la Salmuera. Solo Kishara aceptó su destino\ny entregó voluntariamente su cuerpo y su alma a las profundidades.",
    "Thunderstep": "Radya cayó sobre ellos como una tempestad furiosa. El impacto se oyó\nen todo Vastiri. Los cuerpos de los ladrones quedaron esparcidos por un cráter\nde arena y las nubes de tormenta se disiparon tan deprisa como habían surgido.",
    "Xophs_Blood": "Somos su sangre.\nA través de nosotros transmite su mensaje ardiente.",
    "Edyrns_Tusks": "Tras su muerte, los colmillos del legendario jabalí sirvieron\npara dar muerte a los Eternos que oprimían Phaaryl.",
    "Ezomyte_Peak": "Siglos de servidumbre, un día\nde gloria, una eternidad de muerte.",
    "The_Jade_Isles": "Valako los retuvo aquí para que perfeccionaran su arte de la guerra… pero la Fiebre de la Sangre los consumió.",
    "Sacred_Reservoir": "Las palabras del Temporal cautivan a quienes se disputan el poder.",
    "Derelict_Mansion": "La oscuridad siempre se abre paso hasta la mente de los débiles.",
}

MARKER = re.compile(r"(\{\{[^{}]+\}\})")
DIGITS = r"\d+(?:[.,]\d+)*"
NUMBER = re.compile(
    rf"(?<![\w.,])[+−-]?(?:\({DIGITS}\s*[–—−-]\s*[+−-]?{DIGITS}\)"
    rf"|{DIGITS}%?(?:\s*[–—−-]\s*[+−-]?{DIGITS})?)%?"
)


def highlight_values(line: str) -> str:
    parts = MARKER.split(line)
    for index in range(0, len(parts), 2):
        parts[index] = NUMBER.sub(lambda m: "{{v|" + m[0] + "}}", parts[index])
    return "".join(parts)


def fix_card_categories(tooltips: dict) -> None:
    for slug in SUPPORTS:
        if slug in tooltips:
            tooltips[slug].update(category="support", categoryLabelEs="Gema de asistencia", typeLineEs="Asistencia")
    for slug in ("Mighty_Silverfist", "The_Aberration"):
        if slug in tooltips:
            tooltips[slug].update(category="monster", categoryLabelEs="Jefe / Monstruo", rarity="monster")


def apply_audited_tooltip_fixes(tooltips: dict, keywords: dict, grant_names: dict) -> None:
    fix_card_categories(tooltips)
    silverfist = tooltips["Mighty_Silverfist"]
    silverfist["properties"] = [line.replace(", Boss Rush Area 2", "") for line in silverfist["properties"]]
    for slug, flavour in FLAVOUR_ES.items():
        tooltips[slug]["flavourEs"] = flavour

    knight = tooltips["Knight"]
    if "Assassin" not in tooltips:
        tooltips["Assassin"] = {
            **knight,
            "slug": "Assassin",
            "nameEn": "The Assassin",
            "nameEs": "El Asesino",
            "typeLineEs": "Clase de ascendencia (Sombra)",
            "iconUrl": None,
            "bgUrl": None,
            "properties": ["Personaje: {{kw:kw_Shadow|Sombra}}"],
            "explicits": ["Nueva clase de ascendencia de la Sombra en Path of Exile 2 (1.0)."],
            "description": "Las dos imágenes del árbol de ascendencia de la Sombra muestran las pasivas del Asesino.",
            "poe2dbUrl": "https://poe2db.tw/sp/Assassin",
        }

    gatecrasher = tooltips["Gatecrasher"]
    if not (gatecrasher.get("implicits") or gatecrasher.get("explicits")):
        gatecrasher.update(
            description="Objeto único nuevo de la versión 1.0; sus estadísticas detalladas aún están pendientes de publicarse en PoE2DB.",
            isPreview10=True,
        )

    tooltips["Brigand_Mace"]["nameEs"] = "Maza de salteador"
    tooltips["Hollow_Form_Technique"]["nameEs"] = "Técnica de la forma hueca"
    tooltips["Legacy_of_The_Unleashed"]["nameEs"] = "Legado del desatado"
    for slug in ("Werewolf_Pack", "Beetle_Swarm", "Geyser", "Thunderous_Impact"):
        card = tooltips[slug]
        card["nameEs"] = grant_names[card["nameEn"]]
    tooltips["Werewolf_Pack"]["description"] = tooltips["Werewolf_Pack"]["description"].replace("Lunar Blessing", "Bendición lunar")
    gouge = tooltips["Gouge"]
    gouge["explicits"] = [line.replace("Flesh Chunks", "Trozos de carne") for line in gouge["explicits"]]
    trap = tooltips["Electrocution_Trap"]
    trap["nameEs"] = "Trampa paralizante"
    trap["description"] = trap["description"].replace("electrocuta", "paraliza").replace("electrocuten", "paralicen")
    trap["explicits"] = [
        line.replace("acumulación de electrocución", "acumulación de {{kw:kw_Electrocution|parálisis}}")
        for line in trap["explicits"]
    ]

    grants = {
        "Hand_of_Weeping_Black": "Skeletal_Warrior",
    }
    gender = {"M": "Masculino", "F": "Femenino"}
    for slug, card in tooltips.items():
        if card["category"] == "character":
            card["properties"] = [
                re.sub(r"^Gender: (?:\{\{v\|)?([MF])(?:\}\})?$", lambda m: "Género: " + gender[m[1]], line)
                for line in card["properties"]
            ]
        if card["category"] == "keyword" and slug in keywords:
            card["description"] = keywords[slug]["bodyEs"]
        if card.get("isPreview10"):
            for field in ("implicits", "explicits"):
                card[field] = [highlight_values(line) for line in card[field]]
        if grant := card.get("grantsSkill"):
            target = grants.get(slug, grant.get("slug"))
            destination = tooltips.get(target)
            grant["slug"] = target if destination and destination["category"] == "skill" else None
            old_name = grant["nameEs"]
            new_name = destination["nameEs"] if grant["slug"] else grant_names.get(old_name, old_name)
            grant["nameEs"] = new_name
            raw = grant.get("rawText")
            if raw and old_name:
                grant["rawText"] = raw.replace(old_name, new_name)
