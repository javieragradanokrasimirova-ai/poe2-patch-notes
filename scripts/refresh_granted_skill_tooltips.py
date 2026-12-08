"""Refresh existing granted-skill cards from PoE2DB, using its local HTML cache first."""

import json
import re
from urllib.parse import quote

from build_poe2db_catalog import ENTITIES_CACHE, PROC_DIR, ROOT, fetch_cached, parse_popup_card
from localize_tooltip_icons import localize_tooltip_icons


SNAPSHOT = PROC_DIR / "granted_skill_tooltips.json"
# For pages without Spanish translations, keep a checked-in localized summary.
# This also marks the announcement cards whose data is already for 1.0.
LOCALIZED = {
    "Fangs_of_Agnar": ("Colmillos de Agnar", "Ataque", 19, True,
        "Blande la espada a ambos lados para crear dos muros de cristales de hielo. Después, recubre la hoja de hielo y embiste para infligir daño y destruir los cristales de la zona.",
        ["El primer golpe convierte el 50% del daño físico en hielo y tiene un radio de 2.5 metros.",
         "La explosión convierte el 100% del daño físico en hielo y tiene un radio de 5 metros.",
         "Los cristales duran 5 segundos y tienen 10118 de vida máxima. El muro mide 8 metros.",
         "El embate convierte el 70% del daño físico en hielo y tiene un radio de 5 metros. Sus impactos destruyen los cristales."]),
    "Infernal_Step": ("Paso infernal", "Ataque", 19, True,
        "Atraviesas un reino infernal, sufres daño de fuego y te teletransportas para golpear a los enemigos. Cada llama de sacrificio aumenta el daño recibido, el daño infligido y el número de golpes.",
        ["Obtienes 1 llama de sacrificio al usar la habilidad y sufres 400 de daño de fuego por cada llama.",
         "Infliges un 15% más de daño por cada llama de sacrificio.",
         "Te teletransportas y golpeas 2 veces, más 3 veces por llama. Los golpes adicionales tienen un 113% más de velocidad de ataque."]),
    "Lightless_Stalker": ("Acechador sin luz", "Hechizo", 19, True,
        "Invoca un Acechador sin luz inmortal que somete a los enemigos que golpea a la Mirada del vigilante. Al matar a esos enemigos o golpear a uno raro o único, puedes invocar esbirros temporales Ojo vil.",
        ["La Mirada del vigilante dura 6 segundos.",
         "Probabilidad sobrepasable del 75% por cada punto de poder del enemigo de invocar un Ojo vil si tú o tus esbirros lo matáis bajo la mirada.",
         "Probabilidad del 20% de invocar un Ojo vil si tú o tus esbirros golpeáis a un enemigo raro o único bajo la mirada.",
         "Límite de 12 Ojos viles. Duran 10 segundos."]),
    "Mountains_Wake": ("Estela de la montaña", "Ataque", 19, True,
        "Embate físico desencadenado por un objeto único.",
        ["Inflige de 158 a 238 de daño físico base.", "El radio de impacto es de 2 metros."]),
    "Perfect_Squall": ("Ráfaga perfecta", "Ataque", 19, True,
        "Canalizas para cargar el arco. Si sueltas la flecha en el momento justo, se convierte en una ráfaga que estalla en ráfagas pequeñas al impactar o agotarse. Las ráfagas pequeñas consumen torbellinos de tus habilidades para crear ráfagas adicionales que infligen más daño. Los suelos elementales y los torbellinos elementales aportan daño extra de su elemento.",
        ["Los modificadores de velocidad de ataque también afectan al coste. Ciega a los enemigos y perfora todos los objetivos.",
         "La ráfaga principal tiene un 60% menos de velocidad de proyectiles y un radio de 1.5 metros. Su cantidad de proyectiles no se puede modificar.",
         "Dispara 5 ráfagas pequeñas en círculo, con un 70% menos de velocidad de proyectiles y un radio de 0.5 metros.",
         "Las ráfagas duran 3 segundos y pueden impactar a cada objetivo una vez cada 0.66 segundos. Las ráfagas elementales ganan un 58% del daño como daño de su elemento."]),
    "Siege_of_Sands": ("Asedio de arenas", "Ataque", 20, True,
        "Canalizas para reunir arena antigua en tu espada. Atraviesas al enemigo o el lugar elegido e infliges daño al pasar. Los espejismos de arena que aparecen al llegar también se abalanzan sobre el objetivo. Los impactos activan inmediatamente las hojas de viento.",
        ["Las hojas de viento activadas infligen un 25% más de daño.", "Desmiembra a los enemigos con el golpe mortal.",
         "El desplazamiento tiene 1.2 metros de ancho.", "Ganas fases un 100% más deprisa por fase. Máximo de 9 fases."]),
    "Spear_Throw": ("Lanzamiento de lanza", "Ataque", 1, False,
        "Lanzas tu lanza con fuerza. Consume una carga de frenesí, si tienes alguna, para que explote al final del trayecto.",
        ["Velocidad de ataque del 70% de la base.", "Daño de ataque del 125% de la base.", "El radio de explosión es de 2 metros."]),
    "Summon_Infernal_Hound": ("Invocar sabueso infernal", "Esbirro", 20, False,
        "Activa la habilidad para ordenar a uno de tus sabuesos infernales que cargue contra el objetivo, salte sobre él y explote.",
        ["Inflige de 1632 a 2447 de daño de fuego.", "El radio de explosión es de 1.9 metros."]),
    "Tasalios_Charge": ("Carga de Tasalio", "Ataque", 19, True,
        "Te abalanzas sobre un enemigo para ensartarlo. Si está congelado, provocas una implosión que atrae a los enemigos cercanos y una segunda explosión de hielo. La habilidad no puede recibir potenciación ancestral.",
        ["El golpe convierte el 40% del daño físico en hielo e inflige hasta un 100% más de daño según la distancia recorrida. No puede congelar.",
         "La implosión tiene un radio de 3 metros.", "La explosión convierte el 80% del daño físico en hielo, no puede congelar y tiene un radio de 2.3 metros.",
         "Empapa durante 4 segundos al impactar. La explosión inflige un 3% más de daño por cada punto de poder del objetivo."]),
    "Tear_Through_Reality": ("Desgarrar la realidad", "Ataque", 20, True,
        "Atraviesas a un enemigo o el punto seleccionado e infliges daño al pasar. En posición preparada, abres un desgarro en la realidad que derrama llamas caóticas sobre enemigos cercanos hasta que se cierra.",
        ["Convierte el 100% del daño físico en daño de caos y gana un 100% del daño como daño de fuego.",
         "Desmiembra a los enemigos con el golpe mortal. El desplazamiento tiene 1.2 metros de ancho.",
         "El desgarro no impacta, pero quema como si impactara. Tiene 2.4 metros de ancho y dura 7 segundos."]),
    "Skeletal_Warrior": ("Guerrero esquelético", "Esbirro", 20, True,
        "Activa la habilidad para invocar guerreros esqueléticos que reviven.",
        ["Los 2 primeros esbirros invocados no tienen reserva base de espíritu."]),
}
EXTRA_SKILLS = {
    "Lunar_Blessing": "Lunar Blessing",
    "Profane_Decay": "Profane Decay",
    "Voltaic_Fulmination": "Voltaic Fulmination",
}


def main() -> None:
    catalog = json.loads((PROC_DIR / "tooltips.json").read_text(encoding="utf-8"))
    names = {
        grant["slug"]: grant["slug"].replace("_", " ")
        for card in catalog.values()
        if (grant := card.get("grantsSkill")) and grant.get("slug") and grant["slug"] not in catalog
    }
    names.update(EXTRA_SKILLS)
    names["Skeletal_Warrior"] = "Skeletal Warrior"
    names.update(Mountains_Wake="Mountain's Wake", Tasalios_Charge="Tasalio's Charge")
    cards = {}
    for slug, english in sorted(names.items()):
        page = fetch_cached(f"https://poe2db.tw/sp/{quote(slug)}", ENTITIES_CACHE / f"{slug}.html")
        if not page:
            print(f"No page for {slug}")
            continue
        card = parse_popup_card(page, slug, english, english, "skill", "Gema de habilidad", None, {}, {})
        if not card or card["category"] != "skill" or not (card["description"] or card["explicits"]):
            print(f"No skill card for {slug}")
            continue
        if slug in LOCALIZED:
            spanish, type_line, level, preview, description, explicits = LOCALIZED[slug]
            card.update(nameEs=spanish, typeLineEs=type_line, properties=[f"Nivel: {{{{v|{level}}}}}"],
                        requirements=[], implicits=[], explicits=explicits, description=description,
                        isEnglishOnly=False, isPreview10=preview)
        else:
            for field in ("properties", "requirements", "implicits", "explicits", "description"):
                value = card[field]

                def strip_hover(text: str) -> str:
                    return re.sub(r"\{\{kw:hover:[^|]+\|([^}]+)\}\}", r"\1", text)

                card[field] = [strip_hover(line) for line in value] if isinstance(value, list) else (
                    strip_hover(value) if value else value
                )
        cards[slug] = card
    localize_tooltip_icons(cards, ROOT / "public")
    SNAPSHOT.write_text(json.dumps(cards, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Saved {len(cards)} skill cards")


if __name__ == "__main__":
    main()
