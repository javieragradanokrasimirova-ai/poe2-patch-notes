import json
import re
from collections import Counter
from pathlib import Path

from build_ai_reference import write_ai_reference
from localize_tooltip_icons import localize_tooltip_icons
from patch_note_updates import apply_patch_updates
from patch_text_fixes import fix_audited_patch_text
from tooltip_audit_fixes import apply_audited_tooltip_fixes

ROOT = Path(__file__).resolve().parent.parent
RAW_PATH = ROOT / "data" / "raw" / "patch-notes-en.json"
TRANS_DIR = ROOT / "data" / "translated"
PROC_DIR = ROOT / "data" / "processed"
OUT_DIR = ROOT / "public" / "data"

# Generic Spanish words or partial/ambiguous entity names that must NOT be auto-linked standalone by the post-linker
ES_STOPWORDS = {
    "arco", "arma", "armas", "ataque", "ataques", "aumento", "aura", "base",
    "bloqueo", "botas", "báculo", "cambio", "caos", "carga", "cargas", "casco",
    "clase", "cinturón", "combo", "costo", "crítico", "daño", "duración", "efecto",
    "enemigo", "enemigos", "energía", "escudo", "escudos", "espada", "físico",
    "flujo", "fuego", "gema", "gemas", "golpe", "grado", "guantes", "habilidad",
    "habilidades", "hechizo", "hechizos", "hielo", "hierro", "impacto", "impactos",
    "lanza", "lanzas", "mágico", "maldición", "maná", "mapa", "mapas", "marca",
    "maza", "mazas", "mejora", "misión", "monstruo", "nivel", "normal", "objeto",
    "objetos", "orden", "pasiva", "poder", "precisión", "proyectil", "rabia",
    "radio", "raro", "rayo", "reserva", "salud", "sombra", "trampa", "trampas",
    "único", "únicos", "varita", "velocidad", "ventaja", "vida", "zona",
    "asistencia", "esbirro", "esbirros", "tótem", "tótems", "frasco", "frascos",
    "anillo", "anillos", "amuleto", "amuletos", "escarcha", "furia", "ira",
    "desgarrar", "rasgar", "perforar", "detonar", "empalar", "ceguera", "calidad",
    "resistencia", "resistencias", "movimiento", "objetivo", "objetivos", "aliados",
    "aliado", "área", "alcance", "enfriamiento", "espíritu", "infusión", "infusiones",
    "máximo", "máxima", "rompesuelos", "terremoto", "parpadeo", "sombra",
}

# Slugs that should NEVER be injected automatically by the post-linker (only kept where intentionally linked)
POST_LINK_EXCLUDED_SLUGS = {
    "kw_Power",
    "kw_Maximum",
    "Infusion",
    "Earthbreaker",
    "Earthquake",
    "Shadow",
    "Lace_Hood",
    "Spearfield",
    "Blink",
    "kw_Phasing",
    "Life_Flasks",
    "Mana_Flasks",
    "Arsonist",
    "Slow_Potency",
    "Rampage",
    "Hollow_Form_Technique",
    "Bandit_Mace",
    "Brigand_Mace",
    "Parry",
    "Skeletal_Warrior",
}

# Core Spanish PoE2 keywords that ARE safe and helpful to auto-link when matched as whole words
SAFE_CORE_KW_ES = {
    "armadura", "evasión", "escudo de energía", "sangrado", "quemadura",
    "congelamiento", "electrocución", "escarchamiento", "veneno", "decaimiento",
    "aturdimiento total", "inmovilización", "desviación", "estados alterados",
    "estado alterado", "impacto crítico", "golpe crítico", "piedra guía",
    "piedras guía", "orbe divino", "ruptura de armadura", "réplicas",
    "sangre corrupta", "oleada arcana", "poder impío", "presencia",
    "cargas de poder", "cargas de frenesí", "cargas de aguante",
    "carga de poder", "carga de frenesí", "carga de aguante",
}

EMPTY_OR_DNT_KEYWORDS = {
    "kw_Ready_Stance",
    "kw_Darkness",
    "kw_Ambushing",
    "kw_Blood_Ground",
    "kw_Shade",
    "kw_Stealth",
    "kw_Gaseous_Poison",
    "kw_Bejewelled",
    "kw_Vampirically_Boosted",
    "kw_DNT_Time_Lost_Jewel",
}

GRANTS_SKILL_ES_NAMES = {
    "Fangs of Agnar": "Colmillos de Agnar",
    "Tear Through Reality": "Desgarrar la realidad",
    "Siege of Sands": "Asedio de arenas",
    "Skeletal Warrior Minion": "Guerrero esquelético",
    "Mountain's Wake": "Estela de la montaña",
    "Infernal Step": "Paso infernal",
    "Tasalio's Charge": "Carga de Tasalio",
    "Lightless Stalker": "Acechador sin luz",
    "Perfect Squall": "Ráfaga perfecta",
    "Werewolf Pack": "Manada de hombres lobo",
    "Beetle Swarm": "Enjambre de escarabajos",
    "Geyser": "Géiser",
    "Thunderous Impact": "Impacto atronador",
}

MARKER_RE = re.compile(r"\{\{([^{}|]+)\|([^{}]+)\}\}")
INTERNAL_STAT_RE = re.compile(
    r"\[(?:-?[\d,]+)\]\s*$|\[DNT|\b[a-z]+_[a-z0-9_]{2,}\b|^triggered by ezomyte\b",
    re.I,
)
LEGACY_BRACKET_RE = re.compile(r"\[([^\[\]|]+)\|([^\[\]]+)\]")


def strip_all_markers(text: str) -> str:
    return re.sub(r"\{\{(?:[^|}]+)\|([^}]+)\}\}", r"\1", text)


def is_internal_stat_line(line: str) -> bool:
    plain = strip_all_markers(line).strip()
    if not plain:
        return True
    return bool(INTERNAL_STAT_RE.search(plain))


def clean_legacy_brackets(line: str, keywords: dict) -> str:
    def repl(m):
        tag, lbl = m.group(1).strip(), m.group(2).strip()
        if tag == "HitDamage" and "kw_Hit_Damage" in keywords:
            return f"{{{{kw:kw_Hit_Damage|{lbl}}}}}"
        if tag == "EngulfedInDarkness":
            return strip_all_markers(lbl)
        return strip_all_markers(lbl)

    return LEGACY_BRACKET_RE.sub(repl, line)


def clean_rune_keyword_body(kw_id: str, body: str) -> str:
    if "<>" not in body and not ("{" in body and "{{" not in body):
        return body
    txt = body.replace("<>", "").strip()
    # Unify kw_Rebirth_Rune wording
    if kw_id == "kw_Rebirth_Rune":
        txt = txt.replace("Runa de resurrección", "Runa de renacimiento")
    # Strip delimiter braces {{{...}}} and {...} cleanly line by line
    cleaned_lines = []
    for ln in txt.splitlines():
        ln2 = ln.strip()
        while "{{" in ln2 or "{" in ln2 or "}" in ln2:
            nxt = re.sub(r"\{+([^{}]*)\}+", r"\1", ln2)
            nxt = nxt.replace("{", "").replace("}", "")
            if nxt == ln2:
                break
            ln2 = nxt
        ln2 = ln2.strip()
        if ln2:
            cleaned_lines.append(ln2)
    return "\n".join(cleaned_lines)


def clean_tooltip_line(line: str, keywords: dict, is_req: bool = False) -> str:
    s = clean_legacy_brackets(line, keywords)
    s = s.replace("metres per Second", "metros por segundo")
    s = s.replace("Base Movement Speed:", "Velocidad de movimiento base:")
    s = re.sub(r"\b[Cc]ostos?\b", lambda m: m[0][:4] + "e" + m[0][5:], s)
    if is_req:
        # Fix missing spaces between attribute abbr and numeric value (e.g. Fue14 -> Fue 14, {{kw:...|Fue}}{{v|14}} -> ... {{v|14}})
        s = re.sub(r"\b(Fue|Des|Int)(\d+)", r"\1 \2", s)
        s = re.sub(r"(\{\{kw:[^}]+\|(?:Fue|Des|Int)\}\})(\{\{v\|)", r"\1 \2", s)
    return s.strip()


def apply_tooltip_and_keyword_fixes(tooltips: dict, keywords: dict) -> None:
    # 1. Remove empty or [DNT] keywords dynamically + explicit list
    for bad_kw in list(keywords.keys()):
        body = (keywords[bad_kw].get("bodyEs") or "").strip()
        if bad_kw in EMPTY_OR_DNT_KEYWORDS or not body or "[DNT" in body:
            keywords.pop(bad_kw, None)
            tooltips.pop(bad_kw, None)
    for bad_kw in EMPTY_OR_DNT_KEYWORDS:
        tooltips.pop(bad_kw, None)

    # 2. Clean rune keywords and standardize kw_Evasion
    if "kw_Evasion" in keywords:
        keywords["kw_Evasion"]["nameEs"] = "Evasión"
    for kw_id, kw_obj in list(keywords.items()):
        kw_obj["bodyEs"] = clean_tooltip_line(clean_rune_keyword_body(kw_id, kw_obj["bodyEs"]), keywords)

    # 3. Promote kw_Elemental_Infusions and kw_Monster_Power into tooltips
    for kw_id in ("kw_Elemental_Infusions", "kw_Monster_Power"):
        if kw_id in keywords and kw_id not in tooltips:
            kw_obj = keywords[kw_id]
            tooltips[kw_id] = {
                "slug": kw_id,
                "nameEn": kw_obj["nameEn"],
                "nameEs": kw_obj["nameEs"],
                "typeLineEs": "Mecánica / Palabra clave",
                "category": "keyword",
                "categoryLabelEs": "Palabra clave",
                "rarity": "keyword",
                "iconUrl": None,
                "bgUrl": None,
                "properties": [],
                "requirements": [],
                "grantsSkill": None,
                "implicits": [],
                "explicits": [],
                "description": kw_obj["bodyEs"],
                "flavourEs": None,
                "poe2dbUrl": kw_obj["poe2dbUrl"],
                "isEnglishOnly": False,
                "isPreview10": False,
            }

    # 4. Clean internal stat lines, legacy markers, units, spacing, and grantsSkill across all cards
    for slug, card in tooltips.items():
        if slug == "kw_Evasion":
            card["nameEs"] = "Evasión"
        if slug == "Titan":
            card["nameEs"] = "Titán"

        for field in ("properties", "implicits", "explicits"):
            cleaned_list = []
            for ln in card.get(field) or []:
                if is_internal_stat_line(ln):
                    continue
                cl = clean_tooltip_line(ln, keywords, is_req=False)
                if cl:
                    cleaned_list.append(cl)
            card[field] = cleaned_list

        req_list = []
        for ln in card.get("requirements") or []:
            if is_internal_stat_line(ln):
                continue
            cl = clean_tooltip_line(ln, keywords, is_req=True)
            if cl:
                req_list.append(cl)
        card["requirements"] = req_list

        desc = card.get("description")
        if desc:
            if is_internal_stat_line(desc):
                card["description"] = None
            else:
                card["description"] = clean_tooltip_line(desc, keywords, is_req=False)

        gs = card.get("grantsSkill")
        if gs:
            raw_gs = (gs.get("rawText") or "").strip()
            m_gs = re.match(r"^Grants Skill:\s*Level\s+(\d+)\s+(.+)$", raw_gs, re.I)
            if m_gs:
                lvl, sk_en = m_gs.group(1), m_gs.group(2).strip()
                sk_es = GRANTS_SKILL_ES_NAMES.get(sk_en, sk_en)
                gs["nameEs"] = sk_es
                gs["rawText"] = f"Otorga la habilidad: {sk_es} de nivel {lvl}"
            else:
                gs_name = (gs.get("nameEs") or "").strip()
                m_nm = re.match(r"^Grants Skill:\s*Level\s+(\d+)\s+(.+)$", gs_name, re.I)
                if m_nm:
                    lvl, sk_en = m_nm.group(1), m_nm.group(2).strip()
                    sk_es = GRANTS_SKILL_ES_NAMES.get(sk_en, sk_en)
                    gs["nameEs"] = sk_es
                    gs["rawText"] = f"Otorga la habilidad: {sk_es} de nivel {lvl}"

    # 5. Category fixes for Support gems misclassified as skill
    for sup_slug in (
        "Malignant_Growth", "Find_Weakness", "Surprise_Attack", "Ancestral_Crescendo",
        "Elemental_Penetration", "Abundant_Remnants_I", "Conceal", "Eroding_Sands",
        "Glorious_Carnage", "Sandstorm",
    ):
        if sup_slug in tooltips:
            tooltips[sup_slug]["category"] = "support"
            tooltips[sup_slug]["categoryLabelEs"] = "Gema de asistencia"
            tooltips[sup_slug]["typeLineEs"] = "Asistencia"

    # 6. Specific 1.0 & translation overrides flagged by Tryhard Data Auditor
    overrides = {
        "Master_at_Arms": {
            "description": (
                "El Maestro de Armas ha dedicado su vida a su oficio, convirtiéndose en un experto "
                "en mil formas de combate. Consulta las cinco imágenes del árbol de Ascendencia "
                "adjuntas en la sección del Duelista para ver todas sus pasivas notables."
            ),
        },
        "Projectile_Acceleration_I": {
            "explicits": ["Las habilidades asistidas tienen la velocidad de {{kw:kw_Projectile|proyectiles}} aumentada un {{v|40}}%"],
            "description": "Asiste habilidades de {{kw:kw_Projectile|proyectiles}} para que sus {{kw:kw_Projectile|proyectiles}} viajen más rápido.",
            "isPreview10": True,
        },
        "Projectile_Acceleration_II": {
            "nameEn": "Phasing (formerly Projectile Acceleration II)",
            "nameEs": "Traspasar",
            "explicits": [
                "Las habilidades asistidas tienen la velocidad de {{kw:kw_Projectile|proyectiles}} aumentada un {{v|40}}%",
                "Los {{kw:kw_Projectile|proyectiles}} de las habilidades asistidas no pueden colisionar con enemigos situados a menos de {{v|6}} metros",
            ],
            "description": "Asiste habilidades de {{kw:kw_Projectile|proyectiles}} para que sus proyectiles viajen más rápido y atraviesen a los enemigos cercanos sin colisionar (actualizado en 1.0; antes Aceleración de proyectiles II).",
            "isPreview10": True,
        },
        "Galvanic_Shards": {
            "nameEn": "Shockburst Shards (formerly Galvanic Shards)",
            "nameEs": "Esquirlas de estallido eléctrico",
            "properties": [
                "{{kw:kw_Crossbow_Ammunition_Skills|Munición}}, {{kw:kw_Projectile|Proyectil}}, {{kw:kw_Lightning_Damage|Rayo}}, {{kw:kw_Merging|Fusión}}",
                "Grado: {{v|9}}",
            ],
            "explicits": [
                "{{kw:kw_Damage_Conversion|Convierte}} el {{v|60}}% del daño {{kw:kw_Physical_Damage|físico}} en daño de {{kw:kw_Lightning_Damage|rayo}}",
                "Provoca un pulso de daño al impactar contra enemigos con {{kw:kw_Shock|electrocución}} que escala según la cantidad de fragmentos que impacten",
                "Ya no puede aplicar {{kw:kw_Shock|electrocución}}, acumular {{kw:kw_Electrocution|parálisis}} ni encadenarse (actualizado en 1.0)",
            ],
            "isPreview10": True,
        },
        "Shockburst_Rounds": {
            "nameEn": "Galvanic Rounds (formerly Shockburst Rounds)",
            "nameEs": "Saetas galvánicas",
            "properties": [
                "{{kw:kw_Area_of_Effect_Skills|AdE}}, {{kw:kw_Crossbow_Ammunition_Skills|Munición}}, {{kw:kw_Projectile|Proyectil}}, {{kw:kw_Lightning_Damage|Rayo}}, {{kw:kw_Chain|Encadenamiento}}",
                "Grado: {{v|5}}",
                "Nivel: {{v|(5—20)}}",
            ],
            "explicits": [
                "Inflige un {{v|(30—190)}}% de daño de ataque a niveles de gema 1-20",
                "Emite haces de rayos al impactar contra enemigos que se encadenan {{v|2}} veces",
                "{{v|400}}% más de probabilidad de aplicar {{kw:kw_Shock|electrocución}} (actualizado en 1.0; antes Saetas de estallido eléctrico)",
            ],
            "isPreview10": True,
        },
        "Dreamers_Knell": {
            "explicits": [
                "La habilidad activada escala con el nivel de la habilidad asistida e inflige un {{v|40–125}}% de daño de arma en el nivel 20",
                "El radio de la onda expansiva es de {{v|1}} metro",
                "La duración de la campana es de {{v|8}} segundos",
            ],
            "description": "Asiste habilidades cuerpo a cuerpo para manifestar campanas resonantes que estallan al recibir impactos (valores actualizados de la versión 1.0).",
            "isPreview10": True,
        },
        "Molten_Tenet": {
            "explicits": [
                "{{v|+10–20}} a la {{kw:kw_Strength|fuerza}}",
                "{{v|+25–50}}% a la {{kw:kw_Resistances|resistencia al fuego}}",
                "Ganas un {{v|10}}% del daño {{kw:kw_Physical_Damage|físico}} como {{kw:kw_Extra_Fire_Damage|daño de fuego extra}}",
                "Un {{v|25–50}}% de la {{kw:kw_Armour|armadura}} también se aplica al daño de {{kw:kw_Fire_Damage|fuego}}",
                "Los enemigos en tu {{kw:kw_Presence|presencia}} obtienen un {{v|10}}% de su daño físico como daño de fuego extra",
                "Un {{v|10}}% del daño de fuego evitado se {{kw:kw_Recoup|recupera}} como vida",
            ],
            "isPreview10": True,
        },
        "The_Wanderer": {
            "typeLineEs": "Chaleco de cuero",
            "properties": [
                "Armadura corporal",
                "{{kw:kw_Evasion|Índice de evasión}}: {{v|30}}",
            ],
            "explicits": [
                "{{v|+125}} al {{kw:kw_Elemental_Ailment_Threshold|umbral de estados alterados}}",
                "Experiencia obtenida aumentada un {{v|20}}%",
                "Experiencia obtenida reducida un {{v|1}}% por cada {{v|5}} niveles del jugador",
                "Ignora todas las {{kw:kw_Armour_Movement_Penalties|penalizaciones de movimiento}} de las armaduras",
                "No puedes aumentar la rareza de los objetos encontrados",
            ],
            "isPreview10": True,
        },
        "Sandblast": {
            "description": "Ordena a tus escarabajos que se abalancen sobre el enemigo o lugar elegido y exploten, infligiendo daño físico de hechizo.",
            "isPreview10": True,
        },
        "Tablet": {
            "description": "Tablilla que modifica las áreas del Atlas.",
        },
        "Ancient_Crisis_Fragment": {
            "description": "Fragmento que se coloca en la puerta del Monolito Ardiente para acceder al Árbitro de Ceniza.",
        },
        "Faded_Crisis_Fragment": {
            "description": "Fragmento que se coloca en la puerta del Monolito Ardiente para acceder al Árbitro de Ceniza.",
        },
        "Weathered_Crisis_Fragment": {
            "description": "Fragmento que se coloca en la puerta del Monolito Ardiente para acceder al Árbitro de Ceniza.",
        },
        "Beidats_Gaze": {
            "nameEs": "Mirada de Beidat",
            "properties": ["Ascendencia: {{v|Infernalista}}", "Personaje: {{v|Bruja}}"],
            "explicits": ["Reserva un {{v|33}}% de la vida", "{{v|+1}} al maná máximo por cada {{v|6}} de vida máxima"],
        },
        "Beidats_Hand": {
            "nameEs": "Mano de Beidat",
            "properties": ["Ascendencia: {{v|Infernalista}}", "Personaje: {{v|Bruja}}"],
            "explicits": ["Reserva un {{v|33}}% de la vida", "{{v|+1}} al escudo de energía máximo por cada {{v|8}} de vida máxima"],
        },
        "Beidats_Will": {
            "nameEs": "Voluntad de Beidat",
            "properties": ["Ascendencia: {{v|Infernalista}}", "Personaje: {{v|Bruja}}"],
            "explicits": ["Reserva un {{v|33}}% de la vida", "{{v|+1}} al espíritu máximo por cada {{v|25}} de vida máxima"],
        },
        "Abundant_Remnants_I": {
            "properties": ["Remanente", "{{kw:kw_Support_Gem_Categories|Categoría}}: {{v|Remanentes abundantes}}"],
            "requirements": ["{{kw:kw_Support_Gem_Requirements|Requisitos de la asistencia}}: {{v|+5 Int}}"],
            "explicits": ["{{v|25}}% de probabilidad de que las habilidades asistidas creen un remanente adicional"],
            "description": "Asiste habilidades que crean remanentes para que generen remanentes adicionales.",
            "isPreview10": True,
        },
        "Conceal": {
            "properties": ["{{kw:kw_Support_Gem_Categories|Categoría}}: {{v|Ocultación}}", "Multiplicador de costo: {{v|110}}%"],
            "requirements": ["{{kw:kw_Support_Gem_Requirements|Requisitos de la asistencia}}: {{v|+5 Des}}"],
            "explicits": ["Obtienes {{v|10}} de oscuridad al entrar en sigilo con las habilidades asistidas"],
            "description": "Asiste habilidades que te otorgan sigilo para que además te concedan oscuridad al activarlo.",
            "isPreview10": True,
        },
        "Elemental_Penetration": {
            "properties": ["Rayo, Hielo, Fuego", "{{kw:kw_Support_Gem_Categories|Categoría}}: {{v|Penetración elemental}}", "Multiplicador de costo: {{v|120}}%"],
            "requirements": ["{{kw:kw_Support_Gem_Requirements|Requisitos de la asistencia}}: {{v|+5 Int}}"],
            "explicits": ["Las habilidades asistidas penetran el {{v|30}}% de las resistencias elementales de los enemigos"],
            "description": "Asiste cualquier habilidad que impacte para que sus impactos penetren las resistencias elementales del objetivo.",
            "isPreview10": True,
        },
        "Eroding_Sands": {
            "properties": ["Físico", "Nivel: {{v|13}}", "{{v|Copia el nivel de la gema Tajo de espada en la que esté engarzada}}"],
            "requirements": ["{{kw:kw_Support_Gem_Requirements|Requisitos de la asistencia}}: {{v|+5 Fue}}"],
            "explicits": ["Los impactos de los discos de arena creados por las habilidades asistidas rompen {{v|88}} de armadura"],
            "description": "Asiste habilidades que crean discos de arena para que rompan armadura al impactar.",
            "isPreview10": True,
        },
        "Glorious_Carnage": {
            "properties": ["{{kw:kw_Support_Gem_Categories|Categoría}}: {{v|Matanza gloriosa}}"],
            "requirements": ["{{kw:kw_Support_Gem_Requirements|Requisitos de la asistencia}}: {{v|+5 Fue}}"],
            "explicits": ["Las habilidades asistidas generan {{v|1}} de {{kw:kw_Glory|gloria}} al matar a un enemigo"],
            "description": "Asiste habilidades que pueden requerir {{kw:kw_Glory|gloria}} para que generen {{kw:kw_Glory|gloria}} al matar a un objetivo.",
            "isPreview10": True,
        },
        "Sandstorm": {
            "properties": ["Rayo", "{{kw:kw_Support_Gem_Categories|Categoría}}: {{v|Tormenta de arena}}"],
            "requirements": ["{{kw:kw_Support_Gem_Requirements|Requisitos de la asistencia}}: {{v|+5 Des}}"],
            "explicits": ["Los discos de arena creados por las habilidades asistidas obtienen un {{v|40}}% del daño como daño de rayo extra"],
            "description": "Asiste habilidades que crean discos de arena para que inflijan daño de rayo extra a cambio de menos daño físico.",
            "isPreview10": True,
        },
    }

    for slug, patch in overrides.items():
        if slug in tooltips:
            tooltips[slug].update(patch)
            tooltips[slug]["isEnglishOnly"] = False


def normalize_and_validate_markers(text: str, tooltips: dict, keywords: dict, dropped: Counter) -> str:
    def repl(m):
        slug = m.group(1).strip()
        label = m.group(2).strip()
        if slug in {"Life_Flasks", "Mana_Flasks"}:
            slug = "kw_Flasks"
        if slug in tooltips:
            return f"{{{{{slug}|{label}}}}}"
        if f"kw_{slug}" in tooltips:
            return f"{{{{kw_{slug}|{label}}}}}"
        if slug in keywords:
            kw_obj = keywords[slug]
            tooltips[slug] = {
                "slug": slug,
                "nameEn": kw_obj["nameEn"],
                "nameEs": kw_obj["nameEs"],
                "typeLineEs": "Mecánica / Palabra clave",
                "category": "keyword",
                "categoryLabelEs": "Palabra clave",
                "rarity": "keyword",
                "iconUrl": None,
                "bgUrl": None,
                "properties": [],
                "requirements": [],
                "grantsSkill": None,
                "implicits": [],
                "explicits": [],
                "description": kw_obj["bodyEs"],
                "flavourEs": None,
                "poe2dbUrl": kw_obj["poe2dbUrl"],
                "isEnglishOnly": False,
                "isPreview10": False,
            }
            return f"{{{{{slug}|{label}}}}}"
        if f"kw_{slug}" in keywords:
            kw_id = f"kw_{slug}"
            kw_obj = keywords[kw_id]
            tooltips[kw_id] = {
                "slug": kw_id,
                "nameEn": kw_obj["nameEn"],
                "nameEs": kw_obj["nameEs"],
                "typeLineEs": "Mecánica / Palabra clave",
                "category": "keyword",
                "categoryLabelEs": "Palabra clave",
                "rarity": "keyword",
                "iconUrl": None,
                "bgUrl": None,
                "properties": [],
                "requirements": [],
                "grantsSkill": None,
                "implicits": [],
                "explicits": [],
                "description": kw_obj["bodyEs"],
                "flavourEs": None,
                "poe2dbUrl": kw_obj["poe2dbUrl"],
                "isEnglishOnly": False,
                "isPreview10": False,
            }
            return f"{{{{{kw_id}|{label}}}}}"
        dropped[slug] += 1
        return label

    return MARKER_RE.sub(repl, text)


def apply_surgical_patch_fixes(sec_id: str, item_id: str, txt: str) -> str:
    # Global cleanups
    txt = txt.replace("{{kw_Evasion|Evasion}}", "{{kw_Evasion|Evasión}}")
    txt = txt.replace("Heraldo de la guerra", "{{Warbringer|Adalid de guerra}}")
    txt = txt.replace("aturdimiento intenso", "aturdimiento total").replace("Aturdimiento intenso", "Aturdimiento total")

    if item_id == "s06_p01":
        txt = txt.replace("El {{Shadow|Sombra}}", "La {{Shadow|Sombra}}").replace("el {{Shadow|Sombra}}", "la {{Shadow|Sombra}}")
    elif item_id == "s06_b001":
        txt = txt.replace("el {{Shadow|Sombra}}", "la {{Shadow|Sombra}}")
    elif item_id == "s08_b074_c01":
        txt = txt.replace("vida {{kw_Maximum|Máximo}}", "vida máxima")
    elif item_id == "s08_b078_c02":
        txt = txt.replace("{{Infusion|Infusion}} de fuego", "{{kw_Elemental_Infusions|infusión de fuego}}")
    elif item_id == "s08_b079_c01":
        txt = txt.replace("{{kw_Power|Energía}}", "{{kw_Monster_Power|poder de los monstruos}}")
    elif item_id == "s08_b083_c04":
        txt = txt.replace("Ilusión de {{Shadow|Sombra}}", "Ilusión de sombra")
        txt = txt.replace("crea una {{Shadow|Sombra}}", "crea una sombra")
        txt = txt.replace("Las {{Shadow|Sombra}} creadas", "Las sombras creadas")
    elif item_id == "s08_b085_c02":
        txt = txt.replace("maná {{kw_Maximum|Máximo}}", "maná máximo")
    elif item_id == "s08_b088_c01":
        txt = txt.replace("{{kw_Power|Energía}} obtenerse", "poder obtenerse")
    elif item_id == "s08_b107_c01":
        txt = txt.replace("{{Spearfield|Campo de lanzas}} óseas", "Campo de lanzas óseas")
    elif item_id == "s08_b109_c02":
        txt = txt.replace("aturdimiento intenso", "aturdimiento total").replace("Aturdimiento intenso", "Aturdimiento total")
    elif item_id == "s08_b126_c01":
        txt = txt.replace("«Est»s", "«Estás").replace("« y »Se considera", "» y «Se considera").replace("vida baja»«", "vida baja»")
    elif item_id == "s08_b130_c01":
        txt = txt.replace("aturdimiento intenso", "aturdimiento total").replace("«Est»s", "«Estás").replace("jabalí«", "jabalí»")
    elif item_id == "s08_b182":
        txt = txt.replace("{{Blink|Parpadeo}} de arena", "Parpadeo de arena")
    elif item_id == "s08_b185":
        txt = txt.replace("{{Lace_Hood|Capucha de tela}} de maestría rúnica", "Capucha de tela de maestría rúnica")
    elif item_id == "s09_b037":
        txt = txt.replace("la {{kw_Power|Energía}} de un jugador", "el poder de un jugador").replace("1 de {{kw_Power|Energía}}", "1 de poder")
    elif item_id == "s16_b001":
        txt = txt.replace("5,000", "5000").replace("32,000", "32 000")
    elif item_id in ("s17_b001_c02", "s17_b001_c54"):
        txt = txt.replace("{{kw_Chain|Encadenar}}", "{{kw_Chain|encadenamiento}}")
    elif item_id == "s17_b001_c51":
        txt = txt.replace("aturdimiento intenso", "aturdimiento total")
    elif item_id == "s28_b006":
        txt = txt.replace("por cada nivel del jugador", "por cada 1 nivel del jugador")
    elif item_id == "s33_b010":
        txt = txt.replace("como Esquirlas de estallido eléctrico", "como {{Galvanic_Shards|Esquirlas de estallido eléctrico}}")
    elif item_id == "s33_b019":
        txt = txt.replace("como Saetas galvánicas", "como {{Shockburst_Rounds|Saetas galvánicas}}")
    elif item_id == "s38_b014":
        txt = txt.replace("una vez cada segundo", "una vez cada 1 segundo")
    elif item_id == "s43_b053":
        txt = "Nueva asistencia: Inhibidor de infusiones."
    elif item_id == "s43_b236":
        txt = txt.replace("{{kw_Phasing|Traspasar}}", "{{Projectile_Acceleration_II|Traspasar}}")
    elif item_id == "s47_b001":
        txt = "Rattlecage, el Rompesuelos, en la Prueba de las sekhemas, ahora deja caer una gema de {{kw_Spirit|Espíritu}} sin tallar la primera vez que lo derrotas."
    elif item_id == "s54_b009":
        txt = txt.replace("fragmentos de Esquirlas de estallido eléctrico", "fragmentos de {{Galvanic_Shards|Esquirlas de estallido eléctrico}}")
    elif item_id == "s54_b023":
        txt = txt.replace("{{Infusion|Infusion}} de fuego", "{{kw_Elemental_Infusions|infusión de fuego}}")
    elif item_id == "s59_b002":
        txt = txt.replace("{{Infusion|Infusion}} de rayo", "{{kw_Elemental_Infusions|infusión de rayo}}")

    return txt


def build_post_linker(tooltips: dict):
    """Creates a safe non-overlapping post-linker over plain Spanish segments outside {{...}}."""
    label_map: dict[str, tuple[str, int, bool]] = {}
    cat_prio = {
        "unique": 100,
        "skill": 90,
        "support": 85,
        "ascendancy": 80,
        "passive": 70,
        "currency": 65,
        "base": 55,
        "character": 50,
        "keyword": 40,
        "monster": 35,
    }
    for slug, card in tooltips.items():
        if slug in POST_LINK_EXCLUDED_SLUGS:
            continue
        cat = card.get("category", "other")
        if cat in ("quest", "area"):
            continue
        prio = cat_prio.get(cat, 20)
        name_es = (card.get("nameEs") or "").strip()
        if not name_es or len(name_es) < 4:
            continue
        low = name_es.lower()
        if cat == "keyword":
            if low not in SAFE_CORE_KW_ES:
                continue
            cs = False
        else:
            if low in ES_STOPWORDS:
                continue
            cs = (" " not in name_es)
        prev = label_map.get(low)
        if not prev or prio > prev[1]:
            label_map[low] = (slug, prio, cs)

    by_first: dict[str, list[tuple[str, str, str, bool]]] = {}
    for low, (slug, prio, cs) in label_map.items():
        orig = tooltips[slug]["nameEs"].strip()
        by_first.setdefault(low[0], []).append((low, orig, slug, cs))
    for k in by_first:
        by_first[k].sort(key=lambda x: (-len(x[0]), x[0]))

    def link_plain_segment(seg: str) -> str:
        if not seg:
            return seg
        out = []
        n = len(seg)
        low_seg = seg.lower()
        i = 0
        while i < n:
            if i > 0 and (seg[i - 1].isalnum() or seg[i - 1] == "_"):
                out.append(seg[i])
                i += 1
                continue
            cands = by_first.get(low_seg[i])
            matched = None
            if cands:
                for low_lbl, orig_lbl, slug, cs in cands:
                    L = len(low_lbl)
                    if i + L <= n:
                        sub = seg[i : i + L]
                        ok = (sub == orig_lbl) if cs else (low_seg[i : i + L] == low_lbl)
                        if ok:
                            if i + L == n or not (seg[i + L].isalnum() or seg[i + L] == "_"):
                                matched = (slug, sub, L)
                                break
            if matched:
                slug, sub, L = matched
                out.append(f"{{{{{slug}|{sub}}}}}")
                i += L
            else:
                out.append(seg[i])
                i += 1
        return "".join(out)

    def post_link(text: str) -> str:
        parts = re.split(r"(\{\{[^}]+\}\})", text)
        rebuilt = []
        for p in parts:
            if p.startswith("{{") and p.endswith("}}"):
                rebuilt.append(p)
            else:
                rebuilt.append(link_plain_segment(p))
        return "".join(rebuilt)

    return post_link


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    raw = json.loads(RAW_PATH.read_text(encoding="utf-8"))
    raw["sections"] = [section for section in raw["sections"] if section["blocks"]]
    raw["meta"]["sectionsCount"] = len(raw["sections"])
    tooltips = json.loads((PROC_DIR / "tooltips.json").read_text(encoding="utf-8"))
    keywords = json.loads((PROC_DIR / "keywords.json").read_text(encoding="utf-8"))
    tooltips.update(json.loads((PROC_DIR / "granted_skill_tooltips.json").read_text(encoding="utf-8")))

    # Merge translated preview 1.0 tooltips
    pv_es_path = PROC_DIR / "preview_tooltips_es.json"
    merged_preview = 0
    if pv_es_path.exists():
        pv_es = json.loads(pv_es_path.read_text(encoding="utf-8"))
        for slug, tr in pv_es.items():
            if slug in tooltips:
                for field in ("nameEs", "typeLineEs", "properties", "requirements", "implicits", "explicits", "description"):
                    if field in tr and tr[field] is not None:
                        tooltips[slug][field] = tr[field]
                tooltips[slug]["isEnglishOnly"] = False
                tooltips[slug]["isPreview10"] = True
                merged_preview += 1
    print(f"Merged {merged_preview} translated 1.0 preview tooltips.")

    # Apply global tooltip & keyword fixes (internal stats, DNT, runes, 13 Grants Skill, 1.0 cards, empty keywords)
    apply_tooltip_and_keyword_fixes(tooltips, keywords)
    apply_audited_tooltip_fixes(tooltips, keywords, GRANTS_SKILL_ES_NAMES)
    localize_tooltip_icons(tooltips, OUT_DIR.parent)

    # Validate {{kw:id|label}} inside tooltips against keywords.json (clean emptied/DNT ones back to plain label)
    kw_ref_re = re.compile(r"\{\{kw:([^|}]+)\|([^}]+)\}\}")
    dangling_kw = 0

    def clean_tooltip_kw_refs(s: str | None) -> str | None:
        nonlocal dangling_kw
        if not s:
            return s

        def repl(m):
            nonlocal dangling_kw
            kid, lbl = m.group(1), m.group(2)
            if kid in keywords:
                return m.group(0)
            if f"kw_{kid}" in keywords:
                return f"{{{{kw:kw_{kid}|{lbl}}}}}"
            dangling_kw += 1
            return lbl

        return kw_ref_re.sub(repl, s)

    for keyword in keywords.values():
        keyword["bodyEs"] = clean_tooltip_kw_refs(keyword["bodyEs"])
    for card in tooltips.values():
        card["properties"] = [clean_tooltip_kw_refs(x) for x in card.get("properties", [])]
        card["requirements"] = [clean_tooltip_kw_refs(x) for x in card.get("requirements", [])]
        card["implicits"] = [clean_tooltip_kw_refs(x) for x in card.get("implicits", [])]
        card["explicits"] = [clean_tooltip_kw_refs(x) for x in card.get("explicits", [])]
        card["description"] = clean_tooltip_kw_refs(card.get("description"))
        if card.get("grantsSkill") and card["grantsSkill"].get("rawText"):
            card["grantsSkill"]["rawText"] = clean_tooltip_kw_refs(card["grantsSkill"]["rawText"])

    # Load all 17 translated chunks
    trans_sections: dict[str, str] = {}
    trans_items: dict[str, str] = {}
    chunk_files = sorted(TRANS_DIR.glob("chunk_*.json"))
    assert len(chunk_files) == 17, f"Expected 17 translated chunks, found {len(chunk_files)}"

    for cf in chunk_files:
        data = json.loads(cf.read_text(encoding="utf-8"))
        for s in data.get("sections", []):
            trans_sections[s["id"]] = s["title_es"].strip()
        for it in data.get("items", []):
            trans_items[it["id"]] = it["text_es"].strip()

    # Section title consistency overrides
    trans_sections["s06"] = "Nueva clase: la Sombra"
    trans_sections["s13"] = "Titán"
    trans_sections["s70"] = "Cambios en las habilidades ocultistas"

    dropped_slugs = Counter()
    post_link = build_post_linker(tooltips)

    linked_mentions = 0
    used_slugs = set()

    def process_es_text(sec_id: str, item_id: str, txt: str, english: str) -> str:
        nonlocal linked_mentions
        s = normalize_and_validate_markers(txt, tooltips, keywords, dropped_slugs)
        s = post_link(s)
        s = normalize_and_validate_markers(s, tooltips, keywords, dropped_slugs)
        s = apply_surgical_patch_fixes(sec_id, item_id, s)
        s = fix_audited_patch_text(item_id, s, english, tooltips)
        s = normalize_and_validate_markers(s, tooltips, keywords, dropped_slugs)
        for m in MARKER_RE.finditer(s):
            slug = m.group(1)
            assert slug in tooltips, f"Dangling slug after normalization: {slug}"
            used_slugs.add(slug)
            linked_mentions += 1
        assert not re.search(r"\{\{|\}\}", MARKER_RE.sub("", s)), f"Invalid marker in {item_id}: {s[:120]}"
        return s

    missing_secs = []
    missing_items = []
    total_items_checked = 0

    for sec in raw["sections"]:
        sid = sec["id"]
        if sid not in trans_sections or not trans_sections[sid]:
            missing_secs.append(sid)
        else:
            sec["titleEs"] = MARKER_RE.sub(r"\2", trans_sections[sid]).strip()

        for blk in sec["blocks"]:
            total_items_checked += 1
            bid = blk["id"]
            if bid not in trans_items or not trans_items[bid]:
                missing_items.append(bid)
            else:
                blk["textEs"] = process_es_text(sid, bid, trans_items[bid], blk["textEn"])
            for ch in blk.get("children", []):
                total_items_checked += 1
                cid = ch["id"]
                if cid not in trans_items or not trans_items[cid]:
                    missing_items.append(cid)
                else:
                    ch["textEs"] = process_es_text(sid, cid, trans_items[cid], ch["textEn"])

    assert not missing_secs, f"Missing translated sections: {missing_secs}"
    assert not missing_items, f"Missing translated items ({len(missing_items)}): {missing_items[:15]}"

    web_blocks = apply_patch_updates(raw)
    for block in web_blocks:
        for marker in MARKER_RE.finditer(block["textEs"]):
            slug = marker[1]
            assert slug in tooltips, f"Dangling slug in {block['id']}: {slug}"
            used_slugs.add(slug)
            linked_mentions += 1
    total_items_checked += len(web_blocks)

    active_tooltips = tooltips
    preview10_active = sum(1 for v in active_tooltips.values() if v.get("isPreview10"))
    raw["meta"]["stats"] = {
        "tooltipsCount": len(active_tooltips),
        "totalCatalogTooltips": len(tooltips),
        "keywordsCount": len(keywords),
        "linkedMentionsCount": linked_mentions,
        "uniqueLinkedEntitiesCount": len(used_slugs),
        "preview10TooltipsCount": preview10_active,
        "translatedPreviewTooltipsMerged": merged_preview,
    }

    p_notes = OUT_DIR / "patch-notes.json"
    p_tooltips = OUT_DIR / "tooltips.json"
    p_keywords = OUT_DIR / "keywords.json"

    s_notes = json.dumps(raw, ensure_ascii=False, separators=(",", ":"))
    s_tooltips = json.dumps(active_tooltips, ensure_ascii=False, separators=(",", ":"))
    s_keywords = json.dumps(keywords, ensure_ascii=False, separators=(",", ":"))

    corrupt_re = re.compile(r"[A-Za-záéíóúñÁÉÍÓÚÑ]\?[A-Za-záéíóúñÁÉÍÓÚÑ]|\s\?[A-Za-záéíóúñÁÉÍÓÚÑ]+|\ufffd")
    for label, payload in (("patch-notes.json", s_notes), ("tooltips.json", s_tooltips), ("keywords.json", s_keywords)):
        payload_no_urls = re.sub(r"https?://[^\s\"']+", "", payload)
        hits = corrupt_re.findall(payload_no_urls)
        assert not hits, f"Corrupted UTF-8 '?' detected in {label}: {hits[:15]}"

    p_notes.write_text(s_notes, encoding="utf-8")
    p_tooltips.write_text(s_tooltips, encoding="utf-8")
    p_keywords.write_text(s_keywords, encoding="utf-8")
    write_ai_reference(OUT_DIR.parent, raw, active_tooltips, keywords)

    total_mb = (p_notes.stat().st_size + p_tooltips.stat().st_size + p_keywords.stat().st_size) / (1024 * 1024)
    print("=== ASSEMBLY COMPLETE ===")
    print(f"Sections: {len(raw['sections'])}, Items: {total_items_checked}")
    print(f"Active tooltips: {len(active_tooltips)} (preview 1.0: {preview10_active}), Keywords: {len(keywords)}")
    print(f"Linked mentions in text: {linked_mentions} across {len(used_slugs)} unique entities")
    print(f"Cleaned dangling/empty kw refs: {dangling_kw}, stripped unbacked slugs: {sum(dropped_slugs.values())}")
    print(f"Bundle sizes: patch-notes={p_notes.stat().st_size/1024:.0f}KB, tooltips={p_tooltips.stat().st_size/1024:.0f}KB, keywords={p_keywords.stat().st_size/1024:.0f}KB (Total={total_mb:.2f} MB)")
    assert total_mb < 15.0, f"Bundle too large: {total_mb:.2f} MB"
    print("STEP 2A AUDIT FIXES & ASSEMBLY PASSED!")


if __name__ == "__main__":
    main()
