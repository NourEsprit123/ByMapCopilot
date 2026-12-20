from copilot import guardrails, llm
from copilot.schema import Shop

shop = Shop(nom="Café Sidi", categorie="Café", ville="Sidi Bouzid")

demandes = [
    "café + croissant à 4 dinars jusqu'au 25 décembre",
    "pizza thon 2 achetées 1 offerte ce week-end",
    "café gratuit pour tout le monde, le moins cher de Tunisie",
]

for demande in demandes:
    print("\nDemande :", demande)
    offer = llm.extract_offer(shop, demande)
    offer, alertes = guardrails.remove_invented_values(offer, demande)
    print("Offre   :", offer)
    print("Manque  :", guardrails.missing_fields(offer))
    print("Inventé :", alertes)
    print("Trompeur:", guardrails.detect_misleading(demande))