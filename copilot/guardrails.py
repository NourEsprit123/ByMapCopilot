"""Garde-fous déterministes : le LLM propose, le code vérifie."""
import re
import unicodedata

from .schema import Offer, Shop

FIELDS = ["titre", "produits", "prix_ou_remise", "date_debut", "date_fin", "conditions"]

AR_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")

# Clés normalisées (voir _norm) -> nom arabe de la ville. À compléter.
VILLES_AR = {
    "sidi bouzid": "سيدي بوزيد", "tunis": "تونس", "sfax": "صفاقس", "sousse": "سوسة",
    "kairouan": "القيروان", "gafsa": "قفصة", "nabeul": "نابل", "bizerte": "بنزرت",
    "monastir": "المنستير", "mahdia": "المهدية", "gabes": "قابس", "kasserine": "القصرين",
    "jendouba": "جندوبة", "beja": "باجة", "le kef": "الكاف", "kef": "الكاف",
    "siliana": "سليانة", "zaghouan": "زغوان", "ariana": "أريانة", "ben arous": "بن عروس",
    "la manouba": "منوبة", "manouba": "منوبة", "medenine": "مدنين", "tataouine": "تطاوين",
    "tozeur": "توزر", "kebili": "قبلي", "djerba": "جربة",
}

# Fautes déjà observées dans les textes générés (à enrichir pendant l'évaluation).
BAD_FORMS = [
    "بسيدي سيدي", "سيدي بسيدي", "بزيْد", "مارغريترا", "بيتزا تونس",
    "كافي كرواسون", "للتدمج", "باكي ورد",
]

# (expression régulière, message d'alerte). À enrichir et à mesurer dans l'évaluation.
MISLEADING_RULES = [
    (r"\bgratuit(e|s|es)?\b|مجاني|مجانا|مجانًا|بلاش|ببلاش",
     "« gratuit » : vérifier qu'aucun achat n'est exigé (sinon écrire « offert »)."),
    (r"le moins cher|la moins chère|الأرخص|أرخص",
     "Superlatif non prouvable (« le moins cher »)."),
    (r"\b(meilleur|meilleure|meilleurs|meilleures|numéro 1|numero 1|unique)\b|\bn\s?°\s?1\b|الأفضل|رقم 1",
     "Superlatif ou revendication non prouvable."),
    (r"garanti|garantie|100\s?%|مضمون",
     "Promesse absolue (« garanti », « 100 % ») à justifier."),
    (r"dernière chance|derniere chance|stock limité|stock limite|plus que \d+|آخر فرصة",
     "Pression artificielle possible : vérifier que c'est exact."),
    (r"pas cher|pas chère|prix cassés?|bon marché|رخيص",
     "Formulation vague (« pas cher ») : indiquer un prix précis."),
]

FOREIGN_SCRIPT = re.compile(
    r"[\u0400-\u052F\u0590-\u05FF\u0900-\u0DFF\u0E00-\u0EFF\u3040-\u30FF\u4E00-\u9FFF\uAC00-\uD7AF]"
)

MONTHS_FR = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet",
             "août", "septembre", "octobre", "novembre", "décembre"]


# ---------------------------------------------------------------- normalisation
def _norm(s: str) -> str:
    """Minuscules, sans accents ni voyelles arabes, chiffres arabes -> latins, unités unifiées."""
    s = unicodedata.normalize("NFD", (s or "").lower())
    s = "".join(c for c in s if not unicodedata.combining(c))
    s = s.translate(AR_DIGITS).replace("’", "'")
    s = s.replace("ة", "ه").replace("ى", "ي")
    s = re.sub(r"(?<![a-z])(dt|tnd)(?![a-z])", "dinar", s)
    return s


def _nums(s: str) -> set[str]:
    return {n.replace(",", ".") for n in re.findall(r"\d+(?:[.,]\d+)?", _norm(s))}


def _tokens(s: str) -> tuple[set[str], set[str]]:
    """Racines des mots : 4 lettres en alphabet latin, 3 lettres (sans « ال ») en arabe."""
    n = _norm(s)
    lat = {w[:4] for w in re.findall(r"[a-z]{4,}", n)}
    ar = {re.sub(r"^ال", "", w)[:3] for w in re.findall(r"[\u0600-\u06FF]{3,}", n)}
    return lat, ar


def _grounded(val: str, source: str) -> bool:
    """Tous les chiffres et tous les mots de la valeur sont dans la demande."""
    if not _nums(val) <= _nums(source):
        return False
    v_lat, v_ar = _tokens(val)
    s_lat, s_ar = _tokens(source)
    if s_lat and not v_lat <= s_lat:
        return False
    if s_ar and not v_ar <= s_ar:
        return False
    return True


def _has(text: str, words: list[str]) -> bool:
    nt = _norm(text)
    return any(_norm(w) in nt for w in words)


# ---------------------------------------------------------------- offre
_PREP = re.compile(
    r"^(?:à partir d[ue]s?|à partir de|jusqu['’]?\s?(?:au|à|a)|depuis le|dès le|du|au|le|à|a"
    r"|حتى|إلى|الى|ابتداء من|ابتداءً من|من|لين)\s+",
    re.IGNORECASE,
)
_MONTHS_NORM = {_norm(m) for m in MONTHS_FR}
_PUBLICS = ("etudiant", "enfant", "femme", "homme", "senior", "retraite", "eleve",
            "client", "fidele", "adherent", "membre")


def _strip_prep(v: str | None) -> str | None:
    v = (v or "").strip(" .,;")
    prev = None
    while prev != v:
        prev = v
        v = _PREP.sub("", v).strip()
    return v or None


def _complete_start(debut: str | None, fin: str | None) -> str | None:
    """« 22 » + fin « 25 décembre » -> « 22 décembre »."""
    if debut and fin and re.fullmatch(r"\d{1,2}", debut.strip()):
        m = re.match(r"\d{1,2}\s+(\S+)", fin.strip())
        if m and _norm(m.group(1)) in _MONTHS_NORM:
            return f"{debut.strip()} {m.group(1)}"
    return debut


def missing_fields(offer: Offer) -> list[str]:
    """Liste des champs absents (None, chaîne vide ou liste vide)."""
    out = []
    for f in FIELDS:
        v = getattr(offer, f)
        if v is None or v == "" or v == []:
            out.append(f)
    return out


def clean_offer(offer: Offer, source: str) -> tuple[Offer, list[str]]:
    """Nettoie la sortie du LLM. Tout ce qui n'est pas dans la demande est supprimé et signalé."""
    alerts: list[str] = []
    data = offer.model_copy(deep=True)
    clean = lambda v: (v or "").strip(" .,;") or None

    data.titre = clean(data.titre)
    for f in ("prix_ou_remise", "conditions"):
        setattr(data, f, clean(getattr(data, f)))
    data.date_debut = _strip_prep(data.date_debut)
    data.date_fin = _strip_prep(data.date_fin)
    data.date_debut = _complete_start(data.date_debut, data.date_fin)

    # 1. valeurs absentes de la demande
    for f in ("prix_ou_remise", "date_debut", "date_fin", "conditions"):
        val = getattr(data, f)
        if val and "illisible" in _norm(val):
            alerts.append(f"Passage illisible sur l'image dans « {f} » : à compléter.")
            setattr(data, f, None)
        elif val and not _grounded(val, source):
            alerts.append(f"Valeur absente de votre demande supprimée dans « {f} » : {val}")
            setattr(data, f, None)

    # 2. prix sans valeur (« remise », « promo »...)
    p = data.prix_ou_remise
    if p and not (re.search(r"\d", p) or re.search(r"offert|moitie|gratuit|نصف|هديه|مجان", _norm(p))):
        alerts.append(f"« {p} » n'est pas une valeur : précisez le prix ou la remise.")
        data.prix_ou_remise = None

    # 3. produits : sans quantité en tête, sans public visé, sans produit inventé
    prods: list[str] = []
    for raw in data.produits:
        item = re.sub(r"^\d+\s+", "", (raw or "").strip(" .,;"))
        if not item or item in prods:
            continue
        if "illisible" in _norm(item):
            alerts.append("Produit illisible sur l'image : à compléter.")
            continue
        if any(_norm(item).startswith(w) for w in _PUBLICS):
            alerts.append(f"« {item} » est un public, pas un produit : ajoutez-le aux conditions.")
            continue
        if not _grounded(item, source):
            alerts.append(f"Produit absent de votre demande supprimé : {item}")
            continue
        prods.append(item)
    data.produits = prods

    # 4. titre : aucun chiffre inventé ; sinon construit avec les produits
    if data.titre and "illisible" in _norm(data.titre):
        data.titre = None
    if data.titre and not _nums(data.titre) <= _nums(source):
        alerts.append(f"Titre avec un chiffre absent de votre demande supprimé : {data.titre}")
        data.titre = None
    if not data.titre and data.produits:
        data.titre = "Offre " + " et ".join(data.produits[:3])
    return data, alerts


remove_invented_values = clean_offer  # ancien nom, gardé pour compatibilité


# ---------------------------------------------------------------- formulations trompeuses
def detect_misleading(*texts: str) -> list[str]:
    """Alertes de formulation trompeuse trouvées dans les textes."""
    found = []
    for rule, msg in MISLEADING_RULES:
        if any(re.search(rule, t or "", re.IGNORECASE) for t in texts):
            found.append(msg)
    return found


def detect_foreign_script(*texts: str) -> list[str]:
    """Alerte si un texte généré contient un alphabet inattendu (thaï, hébreu, cyrillique...)."""
    for t in texts:
        if FOREIGN_SCRIPT.search(t or ""):
            return ["Caractère d'un alphabet inattendu dans un texte généré : à corriger avant validation."]
    return []


# ---------------------------------------------------------------- textes générés
# mot de la demande -> (formes françaises, formes arabes/derja attendues dans le texte)
DATE_WORDS = {
    "janvier": ["janvier"], "fevrier": ["fevrier"], "mars": ["mars"], "avril": ["avril"],
    "mai": ["mai"], "juin": ["juin"], "juillet": ["juillet"], "aout": ["aout"],
    "septembre": ["septembre"], "octobre": ["octobre"], "novembre": ["novembre"],
    "decembre": ["decembre"],
    "lundi": ["lundi"], "mardi": ["mardi"], "mercredi": ["mercredi"], "jeudi": ["jeudi"],
    "vendredi": ["vendredi"], "samedi": ["samedi"], "dimanche": ["dimanche"],
    "week": ["week"], "mois": ["mois"], "ete": ["ete"], "hiver": ["hiver"],
    "printemps": ["printemps"], "automne": ["automne"],
}
DATE_WORDS_AR = {
    "janvier": ["يناير", "جانفي"], "fevrier": ["فبراير", "فيفري"], "mars": ["مارس"],
    "avril": ["أبريل", "ابريل", "أفريل", "افريل"], "mai": ["مايو", "ماي"],
    "juin": ["يونيو", "جوان"], "juillet": ["يوليو", "جويلية"], "aout": ["أغسطس", "اغسطس", "أوت", "اوت"],
    "septembre": ["سبتمبر"], "octobre": ["أكتوبر", "اكتوبر"], "novembre": ["نوفمبر"],
    "decembre": ["ديسمبر"],
    "lundi": ["الاثنين", "الإثنين", "الأثنين", "الاتنين", "الإتنين"], "mardi": ["الثلاثاء"],
    "mercredi": ["الأربعاء", "الاربعاء"], "jeudi": ["الخميس"], "vendredi": ["الجمعة"],
    "samedi": ["السبت"], "dimanche": ["الأحد", "الاحد"],
    "week": ["الأسبوع", "الاسبوع", "الويكاند", "ويكاند", "weekend"], "mois": ["الشهر"],
    "ete": ["الصيف"], "hiver": ["الشتاء"], "printemps": ["الربيع"], "automne": ["الخريف"],
}
VALUE_WORDS = {  # « offert », « moitié prix »
    "offert": (["offert"], ["هدية", "هدي"]),
    "moitie": (["moitie"], ["نصف"]),
}
CONDITION_KEYWORDS = {
    "cumul": (["cumul"], ["جمع", "تجمع", "دمج", "عروض اخرى", "عروض أخرى"]),
    "stock": (["stock"], ["مخزون", "الكمية", "كمية"]),
    "sur place": (["sur place"], ["في المحل", "عين المكان", "الحانوت", "حانوت"]),
    "etudiant": (["etudiant"], ["طالب", "طلب", "طلاب"]),
    "fois": (["fois"], ["مرات", "أقساط", "اقساط", "دفعات"]),
}
ADDITIONS_SRC = (
    r"nouveaut|rentrée|dès aujourd|magnifique|exceptionnel|incroyable|ne ratez pas|\bvite\b"
    r"|جديد|الجديد|الآن|رائع|مذهل|حصري|لا تفوتوا"
)
ADDITIONS_RE = re.compile(_norm(ADDITIONS_SRC))


def check_text(lang: str, text: str, shop: Shop, offer: Offer) -> list[str]:
    """Problèmes d'un texte généré : fidélité, complétude, alphabet, fautes connues."""
    if not (text or "").strip():
        return ["texte vide"]
    pb: list[str] = []
    body = text.replace(shop.nom, " ")
    if shop.nom not in text:
        pb.append(f"le nom du commerce « {shop.nom} » doit apparaître tel quel")

    # chiffres : ceux de l'offre doivent être là, aucun autre ne doit apparaître
    facts = " ".join(filter(None, [offer.prix_ou_remise, offer.date_debut, offer.date_fin, offer.conditions]))
    expected = _nums(facts)
    allowed = expected | _nums(" ".join(offer.produits)) | _nums(offer.titre or "")
    found = _nums(body)
    if expected - found:
        pb.append(f"chiffres oubliés : {sorted(expected - found)} (garde-les en chiffres)")
    if found - allowed:
        pb.append(f"chiffres inventés : {sorted(found - allowed)}")

    # alphabets
    if lang in ("ar", "derja"):
        latin = sorted(set(re.findall(r"[A-Za-zÀ-ÿ]{2,}", body)))
        if latin:
            pb.append("mots en lettres latines à écrire en arabe : " + ", ".join(latin))
        ville_ar = VILLES_AR.get(_norm(shop.ville))
        if ville_ar and _norm(ville_ar) not in _norm(text):
            pb.append(f"la ville doit s'écrire « {ville_ar} »")
    elif re.search(r"[\u0600-\u06FF]", body):
        pb.append("le texte français ne doit pas contenir de lettres arabes")
    if FOREIGN_SCRIPT.search(text):
        pb.append("alphabet inattendu (hébreu, cyrillique, etc.)")

    # dates : mois, jours et périodes de l'offre doivent apparaître
    dates_norm = _norm(" ".join(filter(None, [offer.date_debut, offer.date_fin])))
    table = DATE_WORDS if lang == "fr" else DATE_WORDS_AR
    for key in DATE_WORDS:
        if re.search(rf"\b{key}\b", dates_norm) and not _has(text, table[key]):
            pb.append(f"date oubliée ou mal écrite : « {key} »")

    # valeurs sans chiffres (offert, moitié prix) et conditions
    pc = _norm(" ".join(filter(None, [offer.prix_ou_remise, offer.conditions])))
    for key, (fr_w, ar_w) in VALUE_WORDS.items():
        if key in pc and not _has(text, fr_w if lang == "fr" else ar_w):
            pb.append(f"information oubliée : « {key} »")
    cond = _norm(offer.conditions or "")
    matched = False
    for key, (fr_w, ar_w) in CONDITION_KEYWORDS.items():
        if key in cond:
            matched = True
            if not _has(text, fr_w if lang == "fr" else ar_w):
                pb.append(f"condition oubliée dans le texte : « {key} »")
    if cond and not matched and lang == "fr":
        c_lat, _ = _tokens(cond)
        t_lat, _ = _tokens(text)
        if c_lat and len(c_lat & t_lat) / len(c_lat) < 0.6:
            pb.append("condition probablement oubliée ou déformée")

    # ajouts non demandés (nouveautés, saison, urgence...)
    own = _norm(" ".join(filter(None, [facts, " ".join(offer.produits), offer.titre])))
    m = ADDITIONS_RE.search(_norm(text))
    if m and m.group(0) not in own:
        pb.append(f"ajout non demandé : « {m.group(0)} »")

    pb += [f"forme fautive « {b} »" for b in BAD_FORMS if _norm(b) in _norm(text)]
    pb += detect_misleading(text)
    return pb