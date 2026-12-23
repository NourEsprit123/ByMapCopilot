
import os
import re
import time
import json
from datetime import datetime

import streamlit as st

from copilot import audit, guardrails, llm, vision, speech
from copilot.schema import Offer, Shop, Texts


# ============================================================
# CONFIGURATION
# ============================================================

st.set_page_config(
    page_title="Copilote ByMap",
    page_icon="📍",
)

st.markdown(
    "<style>textarea{unicode-bidi: plaintext;}</style>",
    unsafe_allow_html=True,
)

S = st.session_state

S.setdefault("etape", "saisie")
S.setdefault("gen", 0)
S.setdefault("tgen", 0)
S.setdefault("vocal_record_id", None)

CATEGORIES = [
    "Café",
    "Pizzeria",
    "Boutique de vêtements",
    "Librairie",
    "Autre",
]

PLACEHOLDER = "à compléter"


# ============================================================
# FONCTIONS UTILITAIRES
# ============================================================

def reset():
    for key in list(S.keys()):
        del S[key]


def run_meta(**latencies: float) -> dict:
    return {
        "model": os.getenv("LLM_MODEL", "non configuré"),
        "provider": "openai_compat",
        "prompts": {
            "extract": getattr(llm, "EXTRACT_PROMPT", "?"),
            "write": getattr(llm, "WRITE_PROMPT", "?"),
        },
        **{k: round(v, 2) for k, v in latencies.items()},
    }


def missing_for(o: Offer, no_cond: bool, no_date: bool) -> list[str]:

    missing = []

    if not o.titre:
        missing.append("titre")

    if not o.produits:
        missing.append("produits")

    if not (no_date or o.date_debut or o.date_fin):
        missing.append(
            "dates (début ou fin), ou cochez « Pas de date »"
        )

    if not (no_cond or o.conditions):
        missing.append(
            "conditions, ou cochez « Aucune condition »"
        )

    return missing


def offer_from_image(data: dict) -> Offer:

    produits = data.get("produits") or []

    if isinstance(produits, str):
        produits = [
            p.strip()
            for p in produits.split(",")
            if p.strip()
        ]

    return Offer(
        titre=(data.get("titre") or "").strip() or None,
        produits=produits,
        prix_ou_remise=(
            data.get("prix_ou_remise") or ""
        ).strip() or None,
        date_debut=(
            data.get("date_debut") or ""
        ).strip() or None,
        date_fin=(
            data.get("date_fin") or ""
        ).strip() or None,
        conditions=(
            data.get("conditions") or ""
        ).strip() or None,
    )


# ============================================================
# SAUVEGARDE LOCALE DES RESULTATS VOCAUX
# ============================================================

VOCAL_OUTPUT_DIR = os.path.join(
    "data",
    "outputs",
)

VOCAL_OUTPUT_FILE = os.path.join(
    VOCAL_OUTPUT_DIR,
    "vocal_results.json",
)


def load_vocal_history():

    os.makedirs(VOCAL_OUTPUT_DIR, exist_ok=True)

    if not os.path.exists(VOCAL_OUTPUT_FILE):
        return []

    try:
        with open(
            VOCAL_OUTPUT_FILE,
            "r",
            encoding="utf-8",
        ) as f:

            history = json.load(f)

        return history if isinstance(history, list) else []

    except (json.JSONDecodeError, OSError):

        return []


def write_vocal_history(history):

    os.makedirs(VOCAL_OUTPUT_DIR, exist_ok=True)

    # Écriture temporaire pour éviter un JSON incomplet
    temp_file = VOCAL_OUTPUT_FILE + ".tmp"

    with open(
        temp_file,
        "w",
        encoding="utf-8",
    ) as f:

        json.dump(
            history,
            f,
            ensure_ascii=False,
            indent=4,
        )

    os.replace(
        temp_file,
        VOCAL_OUTPUT_FILE,
    )


def save_vocal_result(
    transcription,
    corrected_text=None,
    offer=None,
    texts=None,
    metadata=None,
    status="transcribed",
):

    history = load_vocal_history()

    record_id = datetime.now().strftime(
        "%Y%m%d_%H%M%S_%f"
    )

    result = {
        "id": record_id,
        "timestamp": datetime.now().isoformat(),
        "input_type": "audio",

        # Résultat original de Whisper
        "transcription_whisper": transcription,

        # Texte corrigé par l'utilisateur
        "corrected_text": corrected_text or transcription,

        # Offre extraite
        "offer": offer,

        # Publications générées
        "publications": texts,

        # Informations techniques
        "metadata": metadata or {},

        # Étape actuelle du traitement
        "status": status,
    }

    history.append(result)

    write_vocal_history(history)

    return record_id, VOCAL_OUTPUT_FILE


def update_vocal_result(
    record_id,
    corrected_text=None,
    offer=None,
    texts=None,
    metadata=None,
    status=None,
):

    if not record_id:
        return False

    history = load_vocal_history()

    for result in history:

        if result.get("id") == record_id:

            if corrected_text is not None:
                result["corrected_text"] = corrected_text

            if offer is not None:
                result["offer"] = offer

            if texts is not None:
                result["publications"] = texts

            if metadata is not None:

                result.setdefault("metadata", {}).update(
                    metadata
                )

            if status is not None:
                result["status"] = status

            result["updated_at"] = datetime.now().isoformat()

            write_vocal_history(history)

            return True

    return False


# ============================================================
# ÉCRAN 1 : SAISIE DE LA DEMANDE
# ============================================================

if S["etape"] == "saisie":

    st.title("📍 Copilote ByMap")

    st.caption(
        "Décrivez votre offre, importez une photo "
        "ou enregistrez une note vocale : "
        "le copilote prépare le reste."
    )

    # --------------------------------------------------------
    # INFORMATIONS DU COMMERCE
    # --------------------------------------------------------

    nom = st.text_input(
        "Nom du commerce",
        value=S.get("nom", ""),
    )

    cat_default = S.get("categorie", CATEGORIES[0])

    categorie = st.selectbox(
        "Catégorie",
        CATEGORIES,
        index=(
            CATEGORIES.index(cat_default)
            if cat_default in CATEGORIES
            else 0
        ),
    )

    ville_default = S.get("ville", "Sidi Bouzid")

    ville = st.selectbox(
        "Ville (gouvernorat)",
        guardrails.GOUVERNORATS,
        index=(
            guardrails.GOUVERNORATS.index(ville_default)
            if ville_default in guardrails.GOUVERNORATS
            else guardrails.GOUVERNORATS.index("Sidi Bouzid")
        ),
    )

    # --------------------------------------------------------
    # OPTION 1 : PHOTO
    # --------------------------------------------------------

    up = None

    with st.expander(
        "📷 Remplir depuis une photo "
        "(affiche, menu, étiquette de prix)",
        expanded=False,
    ):

        up = st.file_uploader(
            "Photo",
            type=["jpg", "jpeg", "png", "webp"],
            label_visibility="collapsed",
            key="photo_upload",
        )

        if up is not None:

            st.image(up, width=280)

            st.caption(
                "Vous pouvez lire le texte de la photo "
                "ou générer directement une offre à partir "
                "de son contenu visuel."
            )

            col_ocr, col_info = st.columns(2)

            with col_ocr:

                if st.button(
                    "📖 Lire l'image",
                    key="read_image",
                    use_container_width=True,
                ):

                    t0 = time.time()

                    with st.spinner(
                        "Lecture du texte de l'image..."
                    ):

                        try:

                            lu = vision.transcribe_image(
                                up.getvalue()
                            )

                            if lu is None or not lu.strip():

                                st.warning(
                                    "Aucun texte n'a pu être extrait."
                                )

                            elif "[aucun texte]" in lu.lower():

                                st.warning(
                                    "Aucun texte trouvé sur cette image. "
                                    "Vous pouvez utiliser la génération "
                                    "directe depuis la photo."
                                )

                            else:

                                S.update(
                                    texte=lu,
                                    transcription=lu,
                                    input_type="photo_ocr",
                                    vision_latency=(
                                        time.time() - t0
                                    ),
                                    tgen=S.get("tgen", 0) + 1,
                                )

                                st.rerun()

                        except Exception as e:

                            st.error(
                                f"Lecture impossible : {e}"
                            )

            with col_info:

                st.write(
                    "La génération visuelle reconnaît "
                    "également les produits et les plats."
                )

    # --------------------------------------------------------
    # OPTION 2 : NOTE VOCALE AVEC MICROPHONE
    # --------------------------------------------------------

    with st.expander(
        "🎤 Enregistrer une note vocale",
        expanded=True,
    ):

        st.write(
            "Décrivez votre offre oralement en français, "
            "en arabe ou en derja tunisienne."
        )

        st.info(
            "Cliquez sur le microphone pour commencer "
            "votre enregistrement."
        )

        audio_file = st.audio_input(
            "Enregistrer votre voix",
            key="audio_offer_recording",
        )

        if audio_file is not None:

            st.success(
                "Enregistrement reçu ! Vous pouvez l'écouter "
                "avant de le transcrire."
            )

            st.audio(audio_file)

            if st.button(
                "🎙️ Transcrire ma voix avec Whisper",
                type="primary",
                key="transcribe_audio",
                use_container_width=True,
            ):

                t0 = time.time()

                with st.spinner(
                    "Whisper analyse votre note vocale..."
                ):

                    try:

                        transcription = speech.transcribe_audio(
                            audio_data=audio_file.getvalue(),
                            filename=getattr(
                                audio_file,
                                "name",
                                "note_vocale.wav",
                            ),
                        )

                        if (
                            not transcription
                            or not transcription.strip()
                        ):

                            st.warning(
                                "Aucune parole n'a été détectée. "
                                "Veuillez réessayer."
                            )

                        else:

                            transcription = transcription.strip()

                            audio_latency = round(
                                time.time() - t0,
                                2,
                            )

                            S.update(
                                texte=transcription,
                                transcription_vocale=transcription,
                                input_type="audio",
                                audio_latency=audio_latency,
                                tgen=S.get("tgen", 0) + 1,
                            )

                            # Sauvegarde initiale dans le JSON
                            record_id, output_file = save_vocal_result(
                                transcription=transcription,
                                corrected_text=transcription,
                                metadata={
                                    "audio_latency_s": audio_latency,
                                    "model": "whisper-1",
                                    "provider": "openai",
                                    "filename": getattr(
                                        audio_file,
                                        "name",
                                        "note_vocale.wav",
                                    ),
                                },
                                status="transcribed",
                            )

                            S["vocal_record_id"] = record_id

                            st.success(
                                f"Transcription sauvegardée : {output_file}"
                            )

                            st.info(
                                "Vous pouvez maintenant corriger "
                                "la transcription dans la zone de texte."
                            )

                            st.rerun()

                    except Exception as e:

                        st.error(
                            f"Erreur de transcription : {e}"
                        )

    # --------------------------------------------------------
    # INFORMATIONS SUR LA SOURCE
    # --------------------------------------------------------

    if S.get("input_type") == "photo_ocr":

        st.info(
            "📷 Texte extrait de la photo : "
            "relisez-le et corrigez-le avant de continuer."
        )

    elif S.get("input_type") == "audio":

        st.info(
            "🎤 Transcription vocale terminée : "
            "relisez et corrigez le texte avant de continuer."
        )

    # --------------------------------------------------------
    # ZONE DE TEXTE PRINCIPALE
    # --------------------------------------------------------

    texte = st.text_area(
        "Votre offre",
        value=S.get("texte", ""),
        placeholder=(
            "Exemple : pizza thon, 2 achetées = 1 offerte "
            "ce week-end."
        ),
        key=f"texte_{S.get('tgen', 0)}",
        height=150,
    )

    texte = texte.strip()

    # Sauvegarder les corrections manuelles
    if S.get("input_type") == "audio" and S.get("vocal_record_id"):

        if texte != S.get("transcription_vocale", ""):

            update_vocal_result(
                record_id=S["vocal_record_id"],
                corrected_text=texte,
            )

    st.divider()

    # --------------------------------------------------------
    # BOUTONS DE GÉNÉRATION
    # --------------------------------------------------------

    col_text, col_photo = st.columns(2)

    with col_text:

        generer_texte = st.button(
            "✍️ Générer depuis le texte",
            type="primary",
            disabled=not (nom.strip() and texte),
            use_container_width=True,
        )

    with col_photo:

        generer_photo = st.button(
            "🖼️ Générer depuis la photo",
            disabled=not (nom.strip() and up is not None),
            use_container_width=True,
        )

    # --------------------------------------------------------
    # CAS 1 : GÉNÉRATION DEPUIS LE TEXTE OU LA VOIX
    # --------------------------------------------------------

    if generer_texte:

        with st.spinner("Analyse de votre offre..."):

            t0 = time.time()

            shop = Shop(
                nom=nom.strip(),
                categorie=categorie,
                ville=ville.strip(),
            )

            offer = llm.extract_offer(
                shop,
                texte,
            )

            offer, invented_alerts = guardrails.clean_offer(
                offer,
                texte,
            )

            latency = time.time() - t0

        input_type = S.get("input_type", "texte")

        vision_lat = (
            {"vision_latency_s": S["vision_latency"]}
            if input_type == "photo_ocr"
            and S.get("vision_latency")
            else {}
        )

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
            meta={
                **run_meta(
                    extract_latency_s=latency,
                    **vision_lat,
                ),
                "input_type": input_type,
                "audio_latency_s": (
                    S.get("audio_latency")
                    if input_type == "audio"
                    else None
                ),
            },
            etape="completer",
        )

        # Mettre à jour le JSON vocal
        if input_type == "audio":

            update_vocal_result(
                record_id=S.get("vocal_record_id"),
                corrected_text=texte,
                offer=offer.model_dump(),
                metadata={
                    "extract_latency_s": round(latency, 2),
                    "llm_model": os.getenv("LLM_MODEL", "non configuré"),
                },
                status="extracted",
            )

        audit.log({
            "event": "extracted",
            "status": "brouillon",
            "input": texte,
            "transcription": S.get(
                "transcription_vocale"
                if input_type == "audio"
                else "transcription"
            ),
            "input_type": input_type,
            "shop": S["shop"],
            "offer": S["offer"],
            "alerts": invented_alerts,
            **S["meta"],
        })

        st.rerun()

    # --------------------------------------------------------
    # CAS 2 : GÉNÉRATION DIRECTE DEPUIS LA PHOTO
    # --------------------------------------------------------

    if generer_photo:

        with st.spinner(
            "Analyse visuelle : reconnaissance des produits, "
            "lecture du texte et détection des informations..."
        ):

            t0 = time.time()

            try:

                shop = Shop(
                    nom=nom.strip(),
                    categorie=categorie,
                    ville=ville.strip(),
                )

                image_data = vision.analyze_image(
                    up.getvalue()
                )

                if not isinstance(image_data, dict):

                    raise ValueError(
                        "Le résultat de l'analyse visuelle "
                        "n'est pas un dictionnaire."
                    )

                offer = offer_from_image(image_data)

                texte_visible = (
                    image_data.get("texte_visible") or ""
                ).strip()

                source_text = "\n".join(
                    part
                    for part in (texte_visible, texte)
                    if part
                )

                invented_alerts = [
                    "Les produits ont été proposés à partir "
                    "de la reconnaissance visuelle : "
                    "vérifiez qu'ils correspondent à la photo.",
                    "Vérifiez les prix, dates et conditions "
                    "avant de générer la publication.",
                ]

                if not offer.produits:

                    invented_alerts.append(
                        "Aucun produit n'a été reconnu avec "
                        "suffisamment de précision. "
                        "Complétez le champ Produits."
                    )

                latency = time.time() - t0

                S.update(
                    nom=nom.strip(),
                    categorie=categorie,
                    ville=ville.strip(),
                    texte=source_text,
                    transcription=texte_visible,
                    input_type="photo_vision",
                    vision_analysis=image_data,
                    shop=shop.model_dump(),
                    offer=offer.model_dump(),
                    extracted=offer.model_dump(),
                    invented_alerts=invented_alerts,
                    no_cond=False,
                    no_date=False,
                    gen=S["gen"] + 1,
                    meta={
                        **run_meta(
                            vision_analysis_latency_s=latency
                        ),
                        "input_type": "photo_vision",
                        "vision_confidence": image_data.get(
                            "confiance",
                            "non précisée",
                        ),
                    },
                    etape="completer",
                )

                audit.log({
                    "event": "extracted_from_image",
                    "status": "brouillon",
                    "input": source_text,
                    "image_analysis": image_data,
                    "shop": S["shop"],
                    "offer": S["offer"],
                    "alerts": invented_alerts,
                    **S["meta"],
                })

                st.rerun()

            except Exception as e:

                st.error(
                    f"Impossible d'analyser la photo : {e}"
                )


# ============================================================
# ÉCRAN 2 : COMPLÉTER L'OFFRE
# ============================================================

elif S["etape"] == "completer":

    g = S["gen"]

    shop = Shop(**S["shop"])

    st.title("Complétez votre offre")

    st.caption(
        f"Votre demande : « {S['texte']} »"
    )

    if S.get("vision_analysis"):

        with st.expander(
            "🔍 Résultat de la reconnaissance visuelle",
            expanded=True,
        ):

            data = S["vision_analysis"]

            if data.get("description"):
                st.write(data["description"])

            if data.get("texte_visible"):

                st.write("**Texte visible :**")
                st.text(data["texte_visible"])

            st.caption(
                "Confiance annoncée par le modèle : "
                + str(data.get("confiance", "non précisée"))
            )

            st.warning(
                "Les résultats visuels sont des propositions. "
                "Vérifiez les informations avant de continuer."
            )

    alerts_box = st.container()

    o = S["offer"]

    titre = st.text_input(
        "Titre",
        o["titre"] or "",
        placeholder=PLACEHOLDER,
        key=f"titre_{g}",
    )

    produits = st.text_input(
        "Produits (séparés par des virgules)",
        ", ".join(o["produits"]),
        placeholder=PLACEHOLDER,
        key=f"produits_{g}",
    )

    prix = st.text_input(
        "Prix / remise (facultatif)",
        o["prix_ou_remise"] or "",
        placeholder="facultatif",
        key=f"prix_{g}",
    )

    no_date = st.checkbox(
        "Pas de date (offre sans limite de durée)",
        value=S["no_date"],
        key=f"nodate_{g}",
    )

    debut = st.text_input(
        "Date de début",
        o["date_debut"] or "",
        placeholder=PLACEHOLDER,
        disabled=no_date,
        key=f"debut_{g}",
    )

    fin = st.text_input(
        "Date de fin",
        o["date_fin"] or "",
        placeholder=PLACEHOLDER,
        disabled=no_date,
        key=f"fin_{g}",
    )

    no_cond = st.checkbox(
        "Aucune condition particulière",
        value=S["no_cond"],
        key=f"nocond_{g}",
    )

    conditions = st.text_input(
        "Conditions",
        o["conditions"] or "",
        placeholder=PLACEHOLDER,
        disabled=no_cond,
        key=f"cond_{g}",
    )

    st.caption(
        "Exemples de conditions : non cumulable, "
        "dans la limite des stocks, sur place uniquement."
    )

    new_offer = Offer(
        titre=titre.strip() or None,
        produits=[
            p.strip()
            for p in produits.split(",")
            if p.strip()
        ],
        prix_ou_remise=prix.strip() or None,
        date_debut=(
            None if no_date else debut.strip() or None
        ),
        date_fin=(
            None if no_date else fin.strip() or None
        ),
        conditions=(
            None if no_cond else conditions.strip() or None
        ),
    )

    missing = missing_for(
        new_offer,
        no_cond,
        no_date,
    )

    misleading = guardrails.detect_misleading(
        S["texte"],
        titre,
        prix,
        conditions,
    )

    with alerts_box:

        for msg in misleading:
            st.error(f"🔴 {msg}")

        for msg in S["invented_alerts"]:
            st.warning(f"🟠 {msg}")

        if prix.strip() and re.fullmatch(
            r"\d+([.,]\d+)?",
            prix.strip(),
        ):

            st.warning(
                "🟠 Le prix n'a pas d'unité "
                "(dinars ou millimes ?) : à préciser."
            )

        if not prix.strip():

            st.info(
                "Aucun prix : la publication n'en mentionnera pas."
            )

        if missing:

            st.info(
                "À compléter : " + " ; ".join(missing)
            )

    col1, col2 = st.columns(2)

    if col1.button(
        "Générer la publication",
        type="primary",
        disabled=bool(missing),
    ):

        with st.spinner(
            "Rédaction des textes en français, arabe et derja..."
        ):

            t0 = time.time()

            texts, text_problems = llm.write_texts(
                shop,
                new_offer,
            )

            texts = Texts(
                fr=texts.fr.strip(),
                ar=texts.ar.strip(),
                derja=texts.derja.strip(),
            )

            latency = time.time() - t0

        S.update(
            offer=new_offer.model_dump(),
            no_cond=no_cond,
            no_date=no_date,
            texts=texts.model_dump(),
            generated={
                "offer": new_offer.model_dump(),
                "texts": texts.model_dump(),
            },
            text_problems=text_problems,
            gen=S["gen"] + 1,
            etape="publication",
        )

        S["meta"] = {
            **S.get("meta", {}),
            **run_meta(write_latency_s=latency),
        }

        # Mettre à jour le JSON vocal avec l'offre
        # et les trois publications
        if S.get("input_type") == "audio":

            update_vocal_result(
                record_id=S.get("vocal_record_id"),
                corrected_text=S.get("texte"),
                offer=new_offer.model_dump(),
                texts=texts.model_dump(),
                metadata={
                    "write_latency_s": round(latency, 2),
                    "llm_model": os.getenv("LLM_MODEL", "non configuré"),
                    "llm_provider": "openai_compat",
                },
                status="generated",
            )

        audit.log({
            "event": "generated",
            "status": "brouillon",
            "input": S["texte"],
            "shop": S["shop"],
            "offer": S["offer"],
            "texts": S["texts"],
            "alerts": {
                "invented": S["invented_alerts"],
                "texts": text_problems,
            },
            **S["meta"],
        })

        st.rerun()

    if col2.button("← Modifier la demande"):

        S["etape"] = "saisie"
        st.rerun()


# ============================================================
# ÉCRAN 3 : RELECTURE DE LA PUBLICATION
# ============================================================

elif S["etape"] == "publication":

    g = S["gen"]

    shop = Shop(**S["shop"])
    offer = Offer(**S["offer"])

    st.title("Relecture de la publication")

    alerts_box = st.container()

    with st.expander(
        "Récapitulatif de l'offre",
        expanded=True,
    ):

        st.markdown(
            f"- **Titre** : {offer.titre}\n"
            f"- **Produits** : {', '.join(offer.produits)}\n"
            f"- **Prix / remise** : "
            f"{offer.prix_ou_remise or '—'}\n"
            f"- **Début** : {offer.date_debut or '—'}\n"
            f"- **Fin** : {offer.date_fin or '—'}\n"
            f"- **Conditions** : {offer.conditions or '—'}"
        )

    st.subheader("Textes de publication")

    tab_fr, tab_ar, tab_dj = st.tabs(
        ["Français", "العربية", "Derja"]
    )

    fr = tab_fr.text_area(
        "Français",
        S["texts"]["fr"],
        label_visibility="collapsed",
        key=f"fr_{g}",
    ).strip()

    ar = tab_ar.text_area(
        "Arabe",
        S["texts"]["ar"],
        label_visibility="collapsed",
        key=f"ar_{g}",
    ).strip()

    dj = tab_dj.text_area(
        "Derja",
        S["texts"]["derja"],
        label_visibility="collapsed",
        key=f"dj_{g}",
    ).strip()

    misleading = guardrails.detect_misleading(
        S["texte"],
        fr,
        ar,
        dj,
        offer.titre or "",
        offer.prix_ou_remise or "",
        offer.conditions or "",
    )

    with alerts_box:

        for msg in misleading:
            st.error(f"🔴 {msg}")

        for lang, content in (
            ("fr", fr),
            ("ar", ar),
            ("derja", dj),
        ):

            for problem in guardrails.check_text(
                lang,
                content,
                shop,
                offer,
            ):

                if problem not in misleading:
                    st.warning(
                        f"🟠 [{lang}] {problem}"
                    )

        for msg in guardrails.detect_foreign_script(
            fr,
            ar,
            dj,
        ):
            st.warning(f"🟠 {msg}")

        for lang, problems in S.get(
            "text_problems",
            {},
        ).items():

            for problem in problems:

                if problem.startswith("erreur LLM"):
                    st.error(
                        f"🔴 [{lang}] {problem}"
                    )

        if not (fr and ar and dj):

            st.warning(
                "🟠 Un des textes est vide : "
                "écrivez-le ou régénérez avant de valider."
            )

    ack = st.checkbox(
        "J'ai relu cette publication et je la valide"
    )

    col1, col2, col3 = st.columns(3)

    if col1.button(
        "Valider",
        type="primary",
        disabled=not ack or not (fr and ar and dj),
    ):

        final_texts = {
            "fr": fr,
            "ar": ar,
            "derja": dj,
        }

        S["validated"] = {
            "offer": offer.model_dump(),
            "texts": final_texts,
        }

        # Sauvegarder les publications finales
        # dans le JSON vocal
        if S.get("input_type") == "audio":

            update_vocal_result(
                record_id=S.get("vocal_record_id"),
                corrected_text=S.get("texte"),
                offer=offer.model_dump(),
                texts=final_texts,
                status="validated",
            )

        audit.log({
            "event": "validated",
            "status": "validé",
            "input": S["texte"],
            "generated": S["generated"],
            "validated": S["validated"],
            "alerts_at_validation": {
                "misleading": misleading,
            },
            **S["meta"],
        })

        S["etape"] = "confirmation"
        st.rerun()

    if col2.button("Régénérer les textes"):

        with st.spinner("Nouvelle rédaction..."):

            t0 = time.time()

            texts, text_problems = llm.write_texts(
                shop,
                offer,
            )

            texts = Texts(
                fr=texts.fr.strip(),
                ar=texts.ar.strip(),
                derja=texts.derja.strip(),
            )

            latency = time.time() - t0

        S.update(
            texts=texts.model_dump(),
            generated={
                "offer": offer.model_dump(),
                "texts": texts.model_dump(),
            },
            text_problems=text_problems,
            gen=S["gen"] + 1,
        )

        S["meta"] = {
            **S["meta"],
            **run_meta(write_latency_s=latency),
        }

        if S.get("input_type") == "audio":

            update_vocal_result(
                record_id=S.get("vocal_record_id"),
                corrected_text=S.get("texte"),
                offer=offer.model_dump(),
                texts=texts.model_dump(),
                metadata={
                    "write_latency_s": round(latency, 2),
                },
                status="generated",
            )

        audit.log({
            "event": "regenerated",
            "status": "brouillon",
            "input": S["texte"],
            "offer": S["offer"],
            "texts": S["texts"],
            "alerts": {
                "texts": text_problems,
            },
            **S["meta"],
        })

        st.rerun()

    if col3.button("← Modifier l'offre"):

        S["etape"] = "completer"
        st.rerun()


# ============================================================
# ÉCRAN 4 : CONFIRMATION
# ============================================================

else:

    st.title("✅ Offre validée")

    st.caption(
        "Statut : brouillon → validé. "
        "Rien n'est publié automatiquement."
    )

    st.json(S["validated"])

    if S.get("input_type") == "audio":

        st.success(
            "Les résultats de cette note vocale "
            "ont été enregistrés dans le fichier JSON."
        )

        st.code(
            VOCAL_OUTPUT_FILE,
            language="text",
        )

    with st.expander(
        "Voir la trace (généré vs validé)"
    ):

        st.json(audit.read_all()[-2:])

    if st.button("Nouvelle offre"):

        reset()
        st.rerun()