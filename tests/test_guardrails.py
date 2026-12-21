"""Tests des garde-fous, sans appeler le LLM : python test_guardrails.py"""
from copilot import guardrails as g
from copilot.schema import Offer, Shop

ok = 0


def check(name, cond):
    global ok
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

# --- formulations trompeuses ---
check("gratuit + moins cher", len(g.detect_misleading("café gratuit, le moins cher de Tunisie")) == 2)
check("« pas chère » détecté", g.detect_misleading("pizza margherita pas chère"))
check("« offert » non signalé", not g.detect_misleading("2 achetées, la 3ème offerte"))

# --- textes générés ---
shop = Shop(nom="Café Sidi", categorie="Café", ville="Sidi Bouzid")
offer = Offer(titre="Café et croissant", produits=["café", "croissant"], prix_ou_remise="4 dinars",
              date_fin="25 décembre", conditions="sur place uniquement")
bon = ("لحظة حلوة تنتظركم في Café Sidi في سيدي بوزيد! نقدم لكم قهوة وكرواسون بسعر 4 دنانير. "
       "العرض ساري حتى 25 ديسمبر. العرض في المحل فقط. تفضلوا بزيارتنا.")
check("texte arabe correct sans alerte", g.check_text("ar", bon, shop, offer) == [])
check("mot latin détecté", any("latines" in x for x in g.check_text("ar", bon.replace("قهوة", "café"), shop, offer)))
check("condition oubliée détectée", any("condition" in x for x in g.check_text("ar", bon.replace("العرض في المحل فقط.", ""), shop, offer)))
check("mois oublié détecté", any("date" in x for x in g.check_text("ar", bon.replace("ديسمبر", "يناير"), shop, offer)))
check("chiffre oublié détecté", any("oubliés" in x for x in g.check_text("ar", bon.replace("4 دنانير", "دنانير"), shop, offer)))
check("ajout « جديد » détecté", any("ajout" in x for x in g.check_text("ar", bon + " منتجات جديد", shop, offer)))
fr = ("Un petit plaisir vous attend au Café Sidi ! Notre café et croissant est à 4 dinars. "
      "L'offre est valable jusqu'au 25 décembre. Elle est réservée aux ventes sur place. Passez nous voir.")
check("texte français correct sans alerte", g.check_text("fr", fr, shop, offer) == [])
check("français : condition oubliée", any("condition" in x for x in g.check_text("fr", fr.replace("sur place", "ici"), shop, offer)))
check("texte vide", g.check_text("fr", "", shop, offer) == ["texte vide"])

print(f"\n{ok} tests réussis")