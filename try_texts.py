from copilot import llm
from copilot.schema import Offer, Shop

shop = Shop(nom="Pizza Roma", categorie="Pizzeria", ville="Sidi Bouzid")
offer = Offer(
    titre="Pizza thon 2 achetées 1 offerte",
    produits=["pizza thon"],
    prix_ou_remise="2 achetées 1 offerte",
    date_debut="ce week-end",
    date_fin="ce week-end",
)

texts = llm.write_texts(shop, offer)
print("FR   :", texts.fr)
print("AR   :", texts.ar)
print("DERJA:", texts.derja)