from copilot import llm
from copilot.schema import Offer, Shop

shop = Shop(nom="Café Sidi", categorie="Café", ville="Sidi Bouzid")
offer = Offer(titre="Café croissant", produits=["café", "croissant"],
              prix_ou_remise="4 dinars", date_fin="25 décembre")
print(llm._write_one("fr", shop, offer))