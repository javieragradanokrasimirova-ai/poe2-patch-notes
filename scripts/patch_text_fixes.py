import re


MARKER = re.compile(r"\{\{([^{}|]+)\|([^{}]+)\}\}")

# These headers name entities which share the Spanish name of an unrelated card.
UNLINKED_NAMES = {
    "s05_b018": {"kw_Intimidate"},
    "s08_b036": {"Penance"},
    "s08_b040": {"Requiem"},
    "s08_b070_c01": {"Oaksworn"},
    "s08_b078_c02": {"Incinerate", "Candlemaker"},
    "s43_b009": {"Malice"},
    "s43_b029": {"Decay"},
    "s43_b030": {"Defensive_Stance"},
    "s43_b061": {"kw_Pinned"},
    "s43_b074": {"Sitting_Duck"},
    "s43_b151": {"Decay"},
    "s43_b166": {"Fulmination"},
    "s43_b173": {"Fan_the_Flames"},
    "s44_b158": {"kw_Shock"},
}

REPLACEMENTS = {
    "s06_p01": {"sin ser visto": "sin ser vista"},
    "s06_b016": {"{{Electrocution_Trap|Electrocution Trap}}": "{{Electrocution_Trap|Trampa paralizante}}"},
    "s08_b070_c01": {"raíces volcánicas de Juramento del roble": "raíces volcánicas del juramento del roble"},
    "s08_b078_c02": {"Incinerar de Fabricante de velas": "Incineración del Fabricante de velas"},
    "s08_b080_c01": {"vida y maná máximo": "vida máxima y maná máximo"},
    "s08_b126_c01": {"{{kw_Low_Life|Vida baja}}«": "{{kw_Low_Life|Vida baja}}»"},
    "s28_b001": {"{{Hollow_Form_Technique|Técnica de la palma hueca}}":
                 "{{Hollow_Form_Technique|Técnica de la forma hueca}}"},
    "s31_b001": {"en bruto": "sin tallar"},
    "s31_b016": {"Invocar esqueleto {{Arsonist|Pirómano}}": "{{Skeletal_Arsonist|Invocar esqueleto pirómano}}",
                 "Invocar esqueleto pirómano": "{{Skeletal_Arsonist|Invocar esqueleto pirómano}}",
                 "Invocar esqueleto bruto": "{{Skeletal_Brute|Invocar esqueleto bruto}}",
                 "Invocar esqueleto clérigo": "{{Skeletal_Cleric|Invocar esqueleto clérigo}}",
                 "Invocar esqueleto mago de escarcha": "{{Skeletal_Frost_Mage|Invocar esqueleto mago de escarcha}}",
                 "Invocar esqueleto saqueador": "{{Skeletal_Reaver|Invocar esqueleto saqueador}}",
                 "Invocar esqueleto mago de tormentas": "{{Skeletal_Storm_Mage|Invocar esqueleto mago de tormentas}}",
                 "Invocar esqueleto guerrero": "{{Skeletal_Warrior|Invocar esqueleto guerrero}}"},
    "s42_b002": {"{{kw_Parry|Parada}}": "{{Parry|Parada}}"},
    "s42_b003": {"{{kw_Parry|Parada}}": "{{Parry|Parada}}"},
    "s43_b009": {"Sevira's Malicia": "Malicia de Sevira"},
    "s43_b063": {"Prolonged Electrocution": "Parálisis prolongada"},
    "s43_b085": {"provocarle {{kw_Shock|electrocución}}": "aplicarle {{kw_Electrocution|Parálisis}}"},
    "s43_b116": {"Bounty:": "Recompensa:", "amuletos": "{{kw_Charms|viales}}"},
    "s43_b151": {"Profane Decaimiento": "{{Profane_Decay|Decaimiento profano}}",
                 "una penalización que no inflige daño y que inflige Decaimiento a lo largo del tiempo":
                 "una penalización que provoca decaimiento con el tiempo sin infligir daño"},
    "s43_b166": {"Voltaic Fulminación": "{{Voltaic_Fulmination|Fulminación voltaica}}",
                 "acumulación de {{kw_Shock|electrocución}}": "acumulación de {{kw_Electrocution|parálisis}}"},
    "s43_b203": {"electrocutar o aplicar {{kw_Shock|Electrocución}} acumulada":
                 "electrocutar o {{kw_Electrocution|paralizar}}"},
    "s44_b013": {"Legado de El desatado": "Legado del desatado"},
    "s44_b019": {"{{Slow_Potency|Potencia lenta}}": "magnitud de ralentización", "Potencia lenta": "magnitud de ralentización"},
    "s44_b056": {"{{Brigand_Mace|Maza de bandido}}": "{{Brigand_Mace|Maza de salteador}}"},
    "s44_b111": {"{{Brigand_Mace|Maza de bandido}}": "{{Brigand_Mace|Maza de salteador}}"},
    "s44_b158": {"modificador de electrocución, que agrega": "modificador «Electrocutante», que añade"},
    "s53_b001": {"{{Slow_Potency|Potencia lenta}}": "magnitud de ralentización", "Potencia lenta": "magnitud de ralentización"},
    "s54_b024": {"Rompeterra": "{{Earthshatter|Quebrantatierra}}"},
    "s57_b003": {"del Discípulo de Varashta": "de la {{Disciple_of_Varashta|Discípula de Varashta}}"},
    "s62_b008": {"de {{Crux_of_Nothingness|El quid de la nada}}": "del {{Crux_of_Nothingness|quid de la nada}}"},
    "s67_b006": {"Vow of Noama": "Voto de Noama"},
}

SINGULAR = {
    "podéis": "puedes", "vuestros": "tus", "vuestro": "tu", "vuestras": "tus",
    "vuestra": "tu", "regresad": "regresa", "abríos": "ábrete", "acabad": "acaba",
    "visitad": "visita", "uníos": "únete", "conquistad": "conquista", "explorad": "explora",
    "impedid": "impide", "rescatad": "rescata", "localizad": "localiza", "desplegad": "despliega",
    "conducid": "conduce", "engrosad": "engrosa", "elegid": "elige", "apoyad": "apoya",
    "encontraréis": "encontrarás", "matad": "mata", "recoged": "recoge", "avancéis": "avances",
    "descubriréis": "descubrirás", "ayudaos": "ayúdate", "realicéis": "realices",
    "asignad": "asigna", "capturad": "captura", "conseguiréis": "conseguirás",
    "recibiréis": "recibirás", "completasteis": "completaste", "morís": "mueres",
    "podréis": "podrás", "os": "te",
}

LOCALIZED_LINK_LABELS = {
    ("Beetle_Swarm", "Beetle Swarm"): "Enjambre de escarabajos",
    ("Geyser", "Geyser"): "Géiser",
    ("Thunderous_Impact", "Thunderous Impact"): "Impacto atronador",
    ("Werewolf_Pack", "Werewolf Pack"): "Manada de hombres lobo",
}


def fix_audited_patch_text(item_id: str, text: str, english: str, tooltips: dict) -> str:
    blocked = UNLINKED_NAMES.get(item_id, set())
    category = None
    if english.startswith(("New Unique item:", "Reworked Unique item:", "Rebalanced Unique item:")):
        category = "unique"
    elif english.startswith(("New Support:", "New Lineage Support:")):
        category = "support"
    elif english.startswith("New Skill:"):
        category = "skill"

    def fix_link(match: re.Match) -> str:
        slug, label = match.groups()
        in_heading = ". " not in text[:match.start()]
        if slug in blocked or (category and in_heading and tooltips.get(slug, {}).get("category") != category):
            return label
        if translated := LOCALIZED_LINK_LABELS.get((slug, label)):
            return "{{" + slug + "|" + translated + "}}"
        return match[0]

    text = MARKER.sub(fix_link, text)
    if item_id == "s06_b002":
        return "Nueva ascendencia: {{Assassin|El Asesino}}"
    text = re.sub(r"\b(vida|maná|energía\}\}) \{\{kw_Maximum\|Máximo\}\}",
                  lambda m: m[1] + (" máxima" if m[1] == "vida" else " máximo"), text)
    replacements = REPLACEMENTS.get(item_id)
    if replacements:
        pattern = "|".join(re.escape(old) for old in replacements)
        text = re.sub(pattern, lambda m: replacements[m[0]], text)
    if item_id[:3] in ("s01", "s02", "s03"):
        def singular(match: re.Match) -> str:
            word = match[0]
            translated = SINGULAR.get(word.lower(), word)
            return translated.capitalize() if word[0].isupper() else translated

        text = re.sub(r"\b[^\W\d_]+\b", singular, text)
        text = text.replace("te animamos encarecidamente a participar", "te animamos a participar")
    return re.sub(r"\b[Cc]ostos?\b", lambda m: m[0][:4] + "e" + m[0][5:], text)
