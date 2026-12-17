import streamlit as st

from copilot import audit, guardrails, llm
from copilot.schema import Offer, Shop

st.set_page_config(page_title="Copilote ByMap", page_icon="📍")

S = st.session_state
S.setdefault("etape", "saisie")

CATEGORIES = ["Café", "Pizzeria", "Boutique de vêtements", "Librairie", "Autre"]
PLACEHOLDER = "à compléter"


def reset():
    for key in list(S.keys()):
        del S[key]


# ---------- ÉCRAN 1 : saisie ----------
if S["etape"] == "saisie":
    st.title("📍 Copilote ByMap")
    st.caption("Décrivez votre offre en quelques mots, le copilote prépare le reste.")

    nom = st.text_input("Nom du commerce", S.get("nom", ""))
    categorie = st.selectbox("Catégorie", CATEGORIES)
    ville = st.text_input("Ville", S.get("ville", "Sidi Bouzid"))
    texte = st.text_area(
        "Votre offre",
        S.get("texte", ""),
        placeholder="pizza thon 2 achetées 1 offerte ce week-end",
    )

    if st.button("Générer l'offre", type="primary", disabled=not (nom and texte)):
        with st.spinner("Génération en cours..."):
            shop = Shop(nom=nom, categorie=categorie, ville=ville)
            offer = llm.extract_offer(shop, texte)
            offer, invented_alerts = guardrails.remove_invented_values(offer, texte)
            texts = llm.write_texts(shop, offer)

        S.update(
            nom=nom,
            ville=ville,
            texte=texte,
            shop=shop.model_dump(),
            offer=offer.model_dump(),
            texts=texts.model_dump(),
            generated={"offer": offer.model_dump(), "texts": texts.model_dump()},
            invented_alerts=invented_alerts,
            etape="relecture",
        )
        audit.log({
            "event": "generated",
            "status": "brouillon",
            "input": texte,
            "shop": S["shop"],
            "offer": S["offer"],
            "texts": S["texts"],
        })
        st.rerun()

# ---------- ÉCRAN 2 : relecture et validation ----------
elif S["etape"] == "relecture":
    st.title("Relecture et validation")
    offer = Offer(**S["offer"])

    # Bloc A : alertes
    for msg in guardrails.detect_misleading(S["texte"], *S["texts"].values()):
        st.error(f"🔴 {msg}")
    for msg in S["invented_alerts"]:
        st.warning(f"🟠 {msg}")
    missing = guardrails.missing_fields(offer)
    if missing:
        st.warning("🟠 À compléter : " + ", ".join(missing))

    # Bloc B : offre modifiable
    st.subheader("Offre")
    o = S["offer"]
    titre = st.text_input("Titre", o["titre"] or "", placeholder=PLACEHOLDER)
    produits = st.text_input(
        "Produits (séparés par des virgules)", ", ".join(o["produits"]), placeholder=PLACEHOLDER
    )
    prix = st.text_input("Prix / remise", o["prix_ou_remise"] or "", placeholder=PLACEHOLDER)
    debut = st.text_input("Date de début", o["date_debut"] or "", placeholder=PLACEHOLDER)
    fin = st.text_input("Date de fin", o["date_fin"] or "", placeholder=PLACEHOLDER)
    conditions = st.text_input("Conditions", o["conditions"] or "", placeholder=PLACEHOLDER)

    # Bloc C : textes de publication
    st.subheader("Textes de publication")
    tab_fr, tab_ar, tab_dj = st.tabs(["Français", "العربية", "Derja"])
    fr = tab_fr.text_area("Français", S["texts"]["fr"], label_visibility="collapsed")
    ar = tab_ar.text_area("Arabe", S["texts"]["ar"], label_visibility="collapsed")
    dj = tab_dj.text_area("Derja", S["texts"]["derja"], label_visibility="collapsed")

    new_offer = Offer(
        titre=titre or None,
        produits=[p.strip() for p in produits.split(",") if p.strip()],
        prix_ou_remise=prix or None,
        date_debut=debut or None,
        date_fin=fin or None,
        conditions=conditions or None,
    )
    still_missing = guardrails.missing_fields(new_offer)
    if still_missing:
        st.info("Complétez encore : " + ", ".join(still_missing))

    ack = st.checkbox(
        "J'ai relu cette offre et je la valide",
        disabled=bool(still_missing),
    )

    # Bloc D : actions
    col1, col2 = st.columns(2)
    if col1.button("Valider", type="primary", disabled=bool(still_missing) or not ack):
        S["validated"] = {
            "offer": new_offer.model_dump(),
            "texts": {"fr": fr, "ar": ar, "derja": dj},
        }
        audit.log({
            "event": "validated",
            "status": "validé",
            "input": S["texte"],
            "generated": S["generated"],
            "validated": S["validated"],
        })
        S["etape"] = "confirmation"
        st.rerun()
    if col2.button("Régénérer"):
        S["etape"] = "saisie"
        st.rerun()

# ---------- ÉCRAN 3 : confirmation ----------
else:
    st.title("✅ Offre validée")
    st.caption(
        "Statut : brouillon → validé. Rien n'est publié automatiquement "
        "(hypothèse : « publier » = valider et enregistrer)."
    )
    st.json(S["validated"])
    with st.expander("Voir la trace (généré vs validé)"):
        st.json(audit.read_all()[-2:])
    if st.button("Nouvelle offre"):
        reset()
        st.rerun()