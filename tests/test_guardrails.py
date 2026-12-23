"""Tests des garde-fous, sans appeler le LLM : python -m tests.test_guardrails (depuis la racine)"""
from copilot import guardrails as g
from copilot.schema import Offer, Shop

ok = 0
total = 0


def check(name, cond):
    global ok, total
    total += 1
    print(("✅" if cond else "❌"), name)
    ok += bool(cond)
    return cond


def clean(offer, source):
    return g.clean_offer(offer, source)


# --- extraction : erreurs réellement observées ---
o, a = clean(Offer(titre="café croissant", produits=["café"], prix_ou_remise="4 dinars",
                   date_fin="25 décembre", conditions="Valable dans la limite des stocks, non cumulable"),
             "café + croissant à 4 dinars jusqu'au 25 décembre")
check("condition inventée supprimée", o.conditions is None and any("conditions" in x for x in a))

o, a = clean(Offer(titre="x", produits=["robes"], prix_ou_remise="-30%",
                   date_debut="lundi 21 décembre", date_fin="dimanche 27 décembre"),
             "soldes -30% sur les robes")
check("dates calculées supprimées", o.date_debut is None and o.date_fin is None)

o, a = clean(Offer(titre="x", produits=["pizza"], date_debut="22", date_fin="27 décembre"),
             "menu famille 25 dinars du 22 au 27 décembre")
check("« 22 » complété en « 22 décembre »", o.date_debut == "22 décembre")

o, a = clean(Offer(titre="x", produits=["lavage"], date_debut="du lundi", date_fin="au vendredi"),
             "lavage 5 kilos 8 dinars du lundi au vendredi")
check("prépositions retirées des dates", (o.date_debut, o.date_fin) == ("lundi", "vendredi"))

o, a = clean(Offer(titre="x", produits=["jus"], date_fin="jusqu'à samedi"), "jus jusqu'à samedi")
check("« jusqu'à samedi » -> « samedi »", o.date_fin == "samedi")

o, a = clean(Offer(titre="x", produits=["livres scolaires"], prix_ou_remise="remise"),
             "remise sur les livres scolaires")
check("« remise » sans valeur supprimée", o.prix_ou_remise is None and a)

for bad, src in [("5000", "pizza margherita pas chère"), ("300", "promo chaussures"),
                 ("4 dinars", "promo sur les cafés")]:
    o, a = clean(Offer(titre="x", produits=["a"], prix_ou_remise=bad), src)
    check(f"prix inventé « {bad} » supprimé", o.prix_ou_remise is None)

o, a = clean(Offer(titre="x", produits=["livre"], prix_ou_remise="le deuxième à moitié prix"),
             "un livre acheté, le deuxième à moitié prix")
check("« moitié prix » conservé", o.prix_ou_remise == "le deuxième à moitié prix")

o, a = clean(Offer(titre="x", produits=["2 pizzas", "1 boisson"], prix_ou_remise="25 dinars"),
             "menu famille 25 dinars : 2 pizzas et 1 boisson")
check("quantités retirées des produits", o.produits == ["pizzas", "boisson"])

o, a = clean(Offer(titre="x", produits=["coupe", "brushing", "étudiantes"], prix_ou_remise="30 dinars",
                   conditions="pour les étudiantes"),
             "coupe + brushing 30 dinars pour les étudiantes")
check("public retiré des produits", o.produits == ["coupe", "brushing"] and o.conditions)

o, a = clean(Offer(titre="x", produits=["vetements"], prix_ou_remise="-30%"), "soldes -30% ce mois-ci")
check("produit inventé supprimé", o.produits == [])

o, a = clean(Offer(titre="Pizza thon 2 achetées 1 offerte", produits=["pizza thon"],
                   prix_ou_remise="2 achetées 1 offerte", date_debut="ce week-end", date_fin="ce week-end"),
             "pizza thon 2 achetées 1 offerte ce week-end")
check("offre correcte intacte", not a and o.prix_ou_remise == "2 achetées 1 offerte"
      and o.date_debut == "ce week-end")

o, a = clean(Offer(titre="كسكسي بـ 6 دينار", produits=["كسكسي"], prix_ou_remise="6 دينار",
                   date_fin="20 ديسمبر"), "كسكسي بـ 6 دينار حتى 20 ديسمبر")
check("demande en arabe acceptée", not a and o.prix_ou_remise == "6 دينار")

o, a = clean(Offer(titre="x", produits=["café"], prix_ou_remise="4 DT"), "café 4dt")
check("« 4dt » reconnu comme « 4 DT »", o.prix_ou_remise == "4 DT")

o, a = clean(Offer(titre="x", produits=["café"], prix_ou_remise="[illisible] dinars", date_fin="[illisible]"),
             "Café Sidi\n[illisible] dinars\nJusqu'au [illisible]")
check("passage [illisible] jamais gardé comme valeur", o.prix_ou_remise is None and o.date_fin is None and len(a) == 2)

# --- extraction : mots arabes entiers (cas réel « كرواسوب ») ---
SRC_AR = "مخبزة النخيل\nكرواسون بـ 2 دينار\nحتى 30 جانفي"
check("mot arabe corrompu refusé", g._grounded("كرواسوب", SRC_AR) is False)
check("mot arabe exact accepté", g._grounded("كرواسون", SRC_AR) is True)
check("mot arabe avec « ال » accepté", g._grounded("الكرواسون", SRC_AR) is True)
check("pluriel du dinar accepté", g._grounded("2 دنانير", SRC_AR) is True)
check("mois arabe inventé refusé", g._grounded("30 فيفري", SRC_AR) is False)
o, a = clean(Offer(titre="x", produits=["كرواسوب"], prix_ou_remise="2 دينار", date_fin="30 جانفي"), SRC_AR)
check("produit arabe corrompu supprimé et signalé", o.produits == [] and any("Produit" in x for x in a))

# --- formulations trompeuses ---
check("gratuit + moins cher", len(g.detect_misleading("café gratuit, le moins cher de Tunisie")) == 2)
check("« pas chère » détecté", g.detect_misleading("pizza margherita pas chère"))
check("« offert » non signalé", not g.detect_misleading("2 achetées, la 3ème offerte"))
check("« garantie 2 ans » non signalé", not g.detect_misleading("smartphone 650 dinars, garantie 2 ans"))
check("« qualité garantie » signalé", g.detect_misleading("qualité garantie"))
check("arabe avec ou sans hamza", g.detect_misleading("أفضل قهوة") and g.detect_misleading("افضل قهوة"))
check("« ببلاش » détecté", g.detect_misleading("بيتزا تونة 2 تشري 1 ببلاش"))

# --- mois et unités ---
check("mois arabe -> français", g.to_french_months("30 جانفي") == "30 janvier")
check("unité arabe -> français", g.to_french_months("2 دينار حتى 30 جانفي") == "2 dinars حتى 30 janvier")
check("date française inchangée", g.to_french_months("ce week-end") == "ce week-end")

# --- textes générés : nom latin (Café Sidi) ---
shop = Shop(nom="Café Sidi", categorie="Café", ville="Sidi Bouzid")
offer = Offer(titre="Café et croissant", produits=["café", "croissant"], prix_ou_remise="4 dinars",
              date_fin="25 décembre", conditions="sur place uniquement")
ar_ok = ("لحظة حلوة تنتظركم في مقهى سيدي في سيدي بوزيد! نقدم لكم قهوة وكرواسون بسعر 4 دنانير. "
         "العرض ساري حتى 25 ديسمبر. العرض في المحل فقط. تفضلوا بزيارتنا.")
check("texte arabe 100 % arabe accepté", g.check_text("ar", ar_ok, shop, offer) == [])
check("nom en lettres latines refusé en arabe",
      any("latine" in x for x in g.check_text("ar", ar_ok.replace("مقهى سيدي", "Café Sidi"), shop, offer)))
check("mot latin refusé en derja",
      any("latine" in x for x in g.check_text("derja", ar_ok.replace("قهوة", "café"), shop, offer)))
check("condition oubliée détectée", any("condition" in x for x in g.check_text("ar", ar_ok.replace("العرض في المحل فقط.", ""), shop, offer)))
check("mois oublié détecté", any("date" in x for x in g.check_text("ar", ar_ok.replace("ديسمبر", "يناير"), shop, offer)))
check("chiffre oublié détecté", any("oubliés" in x for x in g.check_text("ar", ar_ok.replace("4 دنانير", "دنانير"), shop, offer)))
check("ajout « جديد » détecté", any("ajout" in x for x in g.check_text("ar", ar_ok + " منتجات جديد", shop, offer)))
check("ville arabe exigée", any("ville" in x for x in g.check_text("ar", ar_ok.replace("سيدي بوزيد", "هنا"), shop, offer)))
fr_ok = ("Un petit plaisir vous attend au Café Sidi ! Notre café et croissant est à 4 dinars. "
         "L'offre est valable jusqu'au 25 décembre. Elle est réservée aux ventes sur place. Passez nous voir.")
check("texte français correct sans alerte", g.check_text("fr", fr_ok, shop, offer) == [])
check("français : nom du commerce absent", any("nom du commerce" in x for x in g.check_text("fr", fr_ok.replace("Café Sidi", "notre café"), shop, offer)))
check("français : nom insensible à la casse", not any("nom du commerce" in x for x in g.check_text("fr", fr_ok.replace("Café Sidi", "café sidi"), shop, offer)))
check("français : lettres arabes refusées", any("arabe" in x for x in g.check_text("fr", fr_ok.replace("4 dinars", "4 دينار"), shop, offer)))
check("français : condition oubliée", any("condition" in x for x in g.check_text("fr", fr_ok.replace("sur place", "ici"), shop, offer)))
check("texte vide", g.check_text("fr", "", shop, offer) == ["texte vide"])

# --- textes générés : nom arabe (مخبزة النخيل), offre venue d'une affiche arabe ---
shop2 = Shop(nom="مخبزة النخيل", categorie="Autre", ville="Tunis")
offer2 = Offer(titre="x", produits=["كرواسون"], prix_ou_remise="2 دينار", date_fin="30 جانفي")
ar2 = "في مخبزة النخيل بتونس: كرواسون بـ 2 دينار حتى 30 جانفي."
fr2 = "Chez la boulangerie Nakhil à Tunis : le croissant est à 2 dinars, jusqu'au 30 janvier."
check("nom arabe : texte arabe accepté", g.check_text("ar", ar2.replace("بتونس", "في تونس"), shop2, offer2) == [])
check("nom arabe : nom absent refusé", any("nom du commerce" in x for x in g.check_text("ar", ar2.replace("مخبزة النخيل", "مخبزة"), shop2, offer2)))
check("nom arabe : texte français latin accepté", g.check_text("fr", fr2, shop2, offer2) == [])
check("nom arabe : « janvier » exigé en français", any("janvier" in x for x in g.check_text("fr", fr2.replace("janvier", "mars"), shop2, offer2)))
check("nom arabe : français avec arabe refusé",
      any("arabe" in x for x in g.check_text("fr", "Le كرواسون est à 2 دينار jusqu'au 30 جانفي", shop2, offer2)))


check("24 gouvernorats, tous avec un nom arabe",
      len(g.GOUVERNORATS) == 24 and all(g._norm(v) in g.VILLES_AR for v in g.GOUVERNORATS))
print(f"\n{ok}/{total} tests réussis")