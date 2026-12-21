import os
import re
import time

import streamlit as st

from copilot import audit, guardrails, llm, vision
from copilot.schema import Offer, Shop, Texts

st.set_page_config(page_title="Copilote ByMap", page_icon="📍")

# Direction du texte automatique (utile pour l'arabe et la derja)
st.markdown("<style>textarea{unicode-bidi: plaintext;}</style>", unsafe_allow_html=True)

S = st.session_state
S.setdefault("etape", "saisie")
S.setdefault("gen", 0)  # compteur : donne de nouvelles clés aux widgets à chaque génération

CATEGORIES = ["Café", "Pizzeria", "Boutique de vêtements", "Librairie", "Autre"]
PLACEHOLDER = "à compléter"


def reset():
    for key in list(S.keys()):
        del S[key]


def run_meta(**latencies: float) -> dict:
    """Infos de traçabilité pour l'évaluation (modèle, prompts, latences)."""
    return {
        "model": os.getenv("LLM_MODEL", "mock"),
        "provider": os.getenv("LLM_PROVIDER", "mock"),
        "prompts": {
            "extract": getattr(llm, "EXTRACT_PROMPT", "?"),
            "write": getattr(llm, "WRITE_PROMPT", "?"),
        },
        **{k: round(v, 2) for k, v in latencies.items()},
    }


def missing_for(o: Offer, no_cond: bool, no_date: bool) -> list[str]:
    """Champs à compléter avant de générer la publication."""
    m = []
    if not o.titre:
        m.append("titre")
    if not o.produits:
        m.append("produits")
    if not (no_date or o.date_debut or o.date_fin):
        m.append("dates (début ou fin), ou cochez « Pas de date »")
    if not (no_cond or o.conditions):
        m.append("conditions, ou cochez « Aucune condition »")
    return m


# ---------- ÉCRAN 1 : saisie de la demande ----------
if S["etape"] == "saisie":
    st.title("📍 Copilote ByMap")
    st.caption("Décrivez votre offre en quelques mots, le copilote prépare le reste.")

    nom = st.text_input("Nom du commerce", S.get("nom", ""))
    cat_default = S.get("categorie", CATEGORIES[0])
    categorie = st.selectbox(
        "Catégorie",
        CATEGORIES,
        index=CATEGORIES.index(cat_default) if cat_default in CATEGORIES else 0,
    )
    ville = st.text_input("Ville", S.get("ville", "Sidi Bouzid"))
    with st.expander("📷 Remplir depuis une photo (affiche, menu, étiquette de prix)"):
        up = st.file_uploader(
            "Photo", type=["jpg", "jpeg", "png", "webp"], label_visibility="collapsed"
        )
        if up is not None:
            st.image(up, width=280)
            if st.button("Lire l'image"):
                lu, t0 = None, time.time()
                with st.spinner("Lecture de l'image..."):
                    try:
                        lu = vision.transcribe_image(up.getvalue())
                    except Exception as e:
                        st.error(f"Lecture impossible : {e}")
                if lu is not None:
                    if "[aucun texte]" in lu.lower():
                        st.warning("Aucun texte trouvé sur cette image.")
                    else:
                        S.update(
                            texte=lu,
                            transcription=lu,
                            vision_latency=time.time() - t0,
                            tgen=S.get("tgen", 0) + 1,  # nouvelle clé : la zone affiche le texte lu
                        )
                        st.rerun()

    if S.get("transcription"):
        st.info("Texte lu sur l'image : relisez-le et corrigez-le avant de continuer.")
        if "[illisible]" in S["transcription"]:
            st.warning("Des passages sont illisibles : complétez-les dans la zone ci-dessous.")

    texte = st.text_area(
        "Votre offre",
        S.get("texte", ""),
        placeholder="pizza thon 2 achetées 1 offerte ce week-end",
        key=f"texte_{S.get('tgen', 0)}",
    )
    texte = texte.strip()

    if st.button("Générer l'offre", type="primary", disabled=not (nom.strip() and texte)):
        with st.spinner("Analyse de votre offre..."):
            t0 = time.time()
            shop = Shop(nom=nom.strip(), categorie=categorie, ville=ville.strip())
            offer = llm.extract_offer(shop, texte)
            offer, invented_alerts = guardrails.clean_offer(offer, texte)
            latency = time.time() - t0

        from_photo = bool(S.get("transcription"))
        vision_lat = {"vision_latency_s": S["vision_latency"]} if from_photo else {}
        S.update(
            nom=nom.strip(),
            categorie=categorie,
            ville=ville.strip(),
            texte=texte,
            shop=shop.model_dump(),
            offer=offer.model_dump(),
            extracted=offer.model_dump(),
            invented_alerts=invented_alerts,
            no_cond=False,
            no_date=False,
            gen=S["gen"] + 1,
            meta={**run_meta(extract_latency_s=latency, **vision_lat),
                  "input_type": "photo" if from_photo else "texte"},
            etape="completer",
        )
        audit.log({
            "event": "extracted",
            "status": "brouillon",
            "input": texte,
            "transcription": S.get("transcription"),
            "transcription_corrigee": from_photo and texte != S.get("transcription"),
            "shop": S["shop"],
            "offer": S["offer"],
            "alerts": invented_alerts,
            **S["meta"],
        })
        st.rerun()

# ---------- ÉCRAN 2 : compléter l'offre ----------
elif S["etape"] == "completer":
    g = S["gen"]
    shop = Shop(**S["shop"])
    st.title("Complétez votre offre")
    st.caption(f"Votre demande : « {S['texte']} »")

    # Alertes affichées en haut, remplies APRÈS les widgets (reflètent les modifications)
    alerts_box = st.container()

    o = S["offer"]
    titre = st.text_input("Titre", o["titre"] or "", placeholder=PLACEHOLDER, key=f"titre_{g}")
    produits = st.text_input(
        "Produits (séparés par des virgules)",
        ", ".join(o["produits"]),
        placeholder=PLACEHOLDER,
        key=f"produits_{g}",
    )
    prix = st.text_input(
        "Prix / remise (facultatif)", o["prix_ou_remise"] or "", placeholder="facultatif", key=f"prix_{g}"
    )

    no_date = st.checkbox("Pas de date (offre sans limite de durée)", value=S["no_date"], key=f"nodate_{g}")
    debut = st.text_input(
        "Date de début", o["date_debut"] or "", placeholder=PLACEHOLDER,
        disabled=no_date, key=f"debut_{g}",
    )
    fin = st.text_input(
        "Date de fin", o["date_fin"] or "", placeholder=PLACEHOLDER,
        disabled=no_date, key=f"fin_{g}",
    )

    no_cond = st.checkbox("Aucune condition particulière", value=S["no_cond"], key=f"nocond_{g}")
    conditions = st.text_input(
        "Conditions", o["conditions"] or "", placeholder=PLACEHOLDER,
        disabled=no_cond, key=f"cond_{g}",
    )
    st.caption("Exemples de conditions : non cumulable, dans la limite des stocks, sur place uniquement.")

    new_offer = Offer(
        titre=titre.strip() or None,
        produits=[p.strip() for p in produits.split(",") if p.strip()],
        prix_ou_remise=prix.strip() or None,
        date_debut=None if no_date else (debut.strip() or None),
        date_fin=None if no_date else (fin.strip() or None),
        conditions=None if no_cond else (conditions.strip() or None),
    )
    missing = missing_for(new_offer, no_cond, no_date)

    misleading = guardrails.detect_misleading(S["texte"], titre, prix, conditions)
    with alerts_box:
        for msg in misleading:
            st.error(f"🔴 {msg}")
        for msg in S["invented_alerts"]:
            st.warning(f"🟠 {msg}")
        if prix.strip() and re.fullmatch(r"\d+([.,]\d+)?", prix.strip()):
            st.warning("🟠 Le prix n'a pas d'unité (dinars ou millimes ?) : à préciser.")
        if not prix.strip():
            st.info("Aucun prix : la publication n'en mentionnera pas.")
        if missing:
            st.info("À compléter : " + " ; ".join(missing))

    col1, col2 = st.columns(2)
    if col1.button("Générer la publication", type="primary", disabled=bool(missing)):
        with st.spinner("Rédaction des textes en français, arabe et derja..."):
            t0 = time.time()
            texts, text_problems = llm.write_texts(shop, new_offer)
            texts = Texts(
                fr=texts.fr.strip(), ar=texts.ar.strip(), derja=texts.derja.strip()
            )
            latency = time.time() - t0

        S.update(
            offer=new_offer.model_dump(),
            no_cond=no_cond,
            no_date=no_date,
            texts=texts.model_dump(),
            generated={"offer": new_offer.model_dump(), "texts": texts.model_dump()},
            text_problems=text_problems,
            gen=S["gen"] + 1,
            etape="publication",
        )
        S["meta"] = {**S.get("meta", {}), **run_meta(write_latency_s=latency)}
        audit.log({
            "event": "generated",
            "status": "brouillon",
            "input": S["texte"],
            "shop": S["shop"],
            "offer": S["offer"],
            "texts": S["texts"],
            "alerts": {"invented": S["invented_alerts"], "texts": text_problems},
            **S["meta"],
        })
        st.rerun()
    if col2.button("← Modifier la demande"):
        S["etape"] = "saisie"
        st.rerun()

# ---------- ÉCRAN 3 : relecture de la publication ----------
elif S["etape"] == "publication":
    g = S["gen"]
    shop = Shop(**S["shop"])
    offer = Offer(**S["offer"])
    st.title("Relecture de la publication")

    alerts_box = st.container()

    with st.expander("Récapitulatif de l'offre", expanded=True):
        st.markdown(
            f"- **Titre** : {offer.titre}\n"
            f"- **Produits** : {', '.join(offer.produits)}\n"
            f"- **Prix / remise** : {offer.prix_ou_remise or '—'}\n"
            f"- **Début** : {offer.date_debut or '—'}\n"
            f"- **Fin** : {offer.date_fin or '—'}\n"
            f"- **Conditions** : {offer.conditions or '—'}"
        )

    st.subheader("Textes de publication")
    tab_fr, tab_ar, tab_dj = st.tabs(["Français", "العربية", "Derja"])
    fr = tab_fr.text_area(
        "Français", S["texts"]["fr"], label_visibility="collapsed", key=f"fr_{g}"
    ).strip()
    ar = tab_ar.text_area(
        "Arabe", S["texts"]["ar"], label_visibility="collapsed", key=f"ar_{g}"
    ).strip()
    dj = tab_dj.text_area(
        "Derja", S["texts"]["derja"], label_visibility="collapsed", key=f"dj_{g}"
    ).strip()

    # Alertes recalculées sur ce que le commerçant voit maintenant
    misleading = guardrails.detect_misleading(
        S["texte"], fr, ar, dj, offer.titre or "", offer.prix_ou_remise or "", offer.conditions or ""
    )
    with alerts_box:
        for msg in misleading:
            st.error(f"🔴 {msg}")
        for lang, text in (("fr", fr), ("ar", ar), ("derja", dj)):
            for p in guardrails.check_text(lang, text, shop, offer):
                if p not in misleading:
                    st.warning(f"🟠 [{lang}] {p}")
        for msg in guardrails.detect_foreign_script(fr, ar, dj):
            st.warning(f"🟠 {msg}")
        for lang, pbs in S.get("text_problems", {}).items():
            for p in pbs:
                if p.startswith("erreur LLM"):
                    st.error(f"🔴 [{lang}] {p}")
        if not (fr and ar and dj):
            st.warning("🟠 Un des textes est vide : écrivez-le ou régénérez avant de valider.")

    ack = st.checkbox("J'ai relu cette publication et je la valide")

    col1, col2, col3 = st.columns(3)
    if col1.button("Valider", type="primary", disabled=not ack or not (fr and ar and dj)):
        S["validated"] = {
            "offer": offer.model_dump(),
            "texts": {"fr": fr, "ar": ar, "derja": dj},
        }
        audit.log({
            "event": "validated",
            "status": "validé",
            "input": S["texte"],
            "generated": S["generated"],
            "validated": S["validated"],
            "alerts_at_validation": {"misleading": misleading},
            **S["meta"],
        })
        S["etape"] = "confirmation"
        st.rerun()
    if col2.button("Régénérer les textes"):
        with st.spinner("Nouvelle rédaction..."):
            t0 = time.time()
            texts, text_problems = llm.write_texts(shop, offer)
            texts = Texts(
                fr=texts.fr.strip(), ar=texts.ar.strip(), derja=texts.derja.strip()
            )
            latency = time.time() - t0
        S.update(
            texts=texts.model_dump(),
            generated={"offer": offer.model_dump(), "texts": texts.model_dump()},
            text_problems=text_problems,
            gen=S["gen"] + 1,
        )
        S["meta"] = {**S["meta"], **run_meta(write_latency_s=latency)}
        audit.log({
            "event": "regenerated",
            "status": "brouillon",
            "input": S["texte"],
            "offer": S["offer"],
            "texts": S["texts"],
            "alerts": {"texts": text_problems},
            **S["meta"],
        })
        st.rerun()
    if col3.button("← Modifier l'offre"):
        S["etape"] = "completer"
        st.rerun()

# ---------- ÉCRAN 4 : confirmation ----------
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