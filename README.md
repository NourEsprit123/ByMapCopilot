# 📍 Copilote ByMap – Mini copilote intelligent d'offres pour commerçants

**Projet PFE 2027 – IA-02 : Copilote Pro, l'IA au service des commerçants**

## 1. Présentation du projet

Copilote ByMap est une application intelligente destinée à accompagner les petits commerçants dans la création de leurs offres commerciales.

Développée avec Python et Streamlit, elle transforme une simple description, une photo ou une note vocale en une offre commerciale structurée et en publications prêtes à être partagées.

L'application prend en charge trois langues :
- 🇫🇷 Français
- 🇹🇳 Arabe
- 🇹🇳 Derja tunisienne

L'objectif est de simplifier le travail des commerçants tout en garantissant la fiabilité des informations générées. Le système ne doit jamais inventer un prix, une date ou une condition absente des informations fournies.

**Principe fondamental : aucune offre n'est considérée comme validée ou publiée sans l'accord du commerçant.**

## 2. Fonctionnalités principales

### 2.1. Transformation du texte en offre structurée

Le commerçant renseigne les informations de son commerce :
- Nom du commerce.
- Catégorie.
- Ville.
- Description de l'offre en langage naturel.

Exemple :

> Pizza thon : 2 achetées, 1 offerte ce week-end.

Le système transforme cette description en une offre structurée au format JSON comprenant :

- Titre.
- Produits concernés.
- Prix ou remise.
- Date de début.
- Date de fin.
- Conditions de l'offre.

Les informations manquantes sont identifiées et signalées comme étant à compléter.

### 2.2. Génération de publications multilingues

À partir de l'offre structurée, le copilote génère trois versions de publication :

| Langue | Description |
|---|---|
| Français | Publication naturelle et commerciale en français. |
| Arabe | Publication en arabe, sans mélange avec des caractères latins. |
| Derja tunisienne | Publication adaptée au langage quotidien tunisien. |

Les publications conservent les informations essentielles de l'offre et évitent l'ajout de promesses commerciales non confirmées.

### 2.3. Photo vers offre (Vision IA)

Le commerçant peut importer une photographie :
- D'une affiche promotionnelle.
- D'un menu.
- D'une étiquette de prix.

Le module de vision analyse le contenu de l'image et récupère les informations exploitables afin de faciliter la création de l'offre.

La transcription obtenue peut être vérifiée et corrigée avant son utilisation.

### 2.4. Note vocale vers offre (Speech-to-Text)

Le système intègre un module de reconnaissance vocale basé sur Whisper via l'API Groq.

Le commerçant peut décrire oralement son offre. La reconnaissance vocale transforme son enregistrement en texte exploitable par le pipeline de génération.

Le parcours comprend :
1. Enregistrement audio.
2. Transcription automatique.
3. Vérification et correction du texte transcrit.
4. Extraction des informations de l'offre.
5. Génération des publications en français, arabe et derja.

**Limites :** la reconnaissance de la derja tunisienne peut présenter des difficultés, notamment avec les expressions locales, les noms de produits, les nombres, les mots français mélangés à l'arabe et les enregistrements bruités. Une vérification humaine reste donc nécessaire.

### 2.5. Garde-fous et fiabilité

Le module de garde-fous vise à garantir la cohérence entre les informations fournies et les publications générées.

Il permet notamment de :

- Identifier les informations manquantes.
- Éviter l'invention de prix et de dates.
- Vérifier la cohérence des informations commerciales.
- Détecter certaines formulations trompeuses.
- Éviter les promesses commerciales non justifiées.
- Contrôler la cohérence linguistique des publications.

Exemples de formulations à surveiller :
- « Gratuit » lorsqu'un achat est obligatoire.
- « Le moins cher de Tunisie » sans preuve.
- Une date ou une réduction qui n'a pas été fournie.

### 2.6. Validation humaine et traçabilité

Le commerçant conserve le contrôle sur son offre.

Le parcours est organisé en plusieurs étapes :

1. Saisie : description textuelle, image ou note vocale.
2. Compléter : affichage de l'offre structurée, des alertes et des informations manquantes.
3. Publication : génération et modification des textes en trois langues.
4. Confirmation : validation finale par le commerçant.

Les propositions générées et les validations sont suivies à travers le mécanisme de traçabilité de l'application.

---

## 3. Architecture technique

L'application suit une architecture modulaire afin de séparer les responsabilités entre l'interface, le traitement des données, les modèles IA et les mécanismes de contrôle.

### Architecture générale

```text
                    COMMERÇANT
                         |
                         v
               APPLICATION STREAMLIT
                         |
              +----------+----------+
              |          |          |
            Texte      Image      Audio
              |          |          |
              v          v          v
          Extraction   Vision    Whisper
              |          |          |
              +----------+----------+
                         |
                         v
                 OFFRE STRUCTURÉE
                      (JSON)
                         |
                         v
                 MODULE GUARDRAILS
                         |
                 Vérification et
                 informations manquantes
                         |
                         v
                 GÉNÉRATION LLM
                         |
              +----------+----------+
              |          |          |
             FR         AR        DERJA
              |          |          |
              +----------+----------+
                         |
                         v
                 VALIDATION HUMAINE
                         |
                         v
                  CONFIRMATION
                         |
                         v
                AUDIT ET TRAÇABILITÉ
```

### Organisation du projet

```text
bymap-copilot/
│
├── app.py
│
├── copilot/
│   ├── __init__.py
│   ├── schema.py
│   ├── llm.py
│   ├── vision.py
│   ├── speech.py
│   ├── guardrails.py
│   └── audit.py
│
├── prompts/
│   ├── extract_v4.txt
│   ├── write_v5_fr.txt
│   ├── write_v5_ar.txt
│   ├── write_v5_derja.txt
│   └── vision_v1.txt
│
├── data/
│   ├── audit.jsonl              # journal généré automatiquement
│   └── outputs/
│       └── vocal_results.json   # historique vocal généré automatiquement
│
├── eval/
│   ├── dataset_photos.jsonl
│   ├── run_eval_photos.py
│   └── images/
│
├── tests/
│   └── test_guardrails.py
│
├── .env.example
├── .gitignore
├── requirements.txt
└── README.md
```

- `app.py` : interface utilisateur et orchestration du parcours.
- `schema.py` : définition des structures de données, notamment l'offre commerciale.
- `llm.py` : extraction des informations et génération des publications.
- `vision.py` : traitement des images et récupération des informations.
- `speech.py` : reconnaissance vocale et transcription des notes audio.
- `guardrails.py` : contrôle de cohérence et détection des formulations problématiques.
- `audit.py` : suivi et traçabilité des opérations.
- `prompts/` : instructions versionnées utilisées par les modèles IA.
- `eval/` : jeu d'évaluation photo et script de mesure.
- `tests/` : tests automatisés des garde-fous.

---

## 4. Technologies utilisées

| Technologie | Utilisation |
|---|---|
| Python | Langage principal |
| Streamlit | Interface web |
| LLM via API compatible OpenAI | Extraction et génération de textes |
| Groq / autres fournisseurs compatibles OpenAI | Fournisseurs LLM configurables |
| Groq Whisper | Reconnaissance vocale |
| Vision IA / OCR | Analyse des images |
| JSON | Structuration des offres et traçabilité |
| python-dotenv | Gestion de la configuration locale |

## 5. Installation et lancement

### Prérequis

- Python 3.10 ou version compatible avec les dépendances.
- Git.
- Une clé API pour le fournisseur LLM.
- Une clé API Groq pour la reconnaissance vocale.

### Étape 1 : Cloner le dépôt

```bash
git clone https://github.com/NourEsprit123/ByMapCopilot
cd bymap-copilot
```

### Étape 2 : Créer un environnement virtuel

```bash
python -m venv venv
```

Sous Windows :

```bash
venv\Scripts\activate
```

### Étape 3 : Installer les dépendances

```bash
pip install -r requirements.txt
```

### Étape 4 : Configurer les variables d'environnement

Créer un fichier `.env` à partir de `.env.example`, puis compléter les
variables optionnelles selon les fonctionnalités que vous utilisez.

La configuration fournie par défaut utilise Groq pour le LLM :

```env
LLM_PROVIDER=openai_compat
LLM_BASE_URL=https://generativelanguage.googleapis.com/v1beta/openai/
LLM_MODEL=gemini-3.5-flash-lite
LLM_API_KEY=

VISION_MODEL=gemini-3.5-flash-lite


GROQ_API_KEY=

```

`LLM_BASE_URL`, `LLM_MODEL` et `LLM_API_KEY` sont obligatoires pour l'extraction
et la génération de textes. `GROQ_API_KEY` est nécessaire uniquement pour la
reconnaissance vocale.

Pour la vision, `VISION_MODEL` est obligatoire.

### Étape 5 : Lancer l'application

```bash
streamlit run app.py
```

L'application sera accessible depuis :

```text
http://localhost:8501
```

---

## 6. Choix du modèle IA

Le projet utilise une architecture permettant de configurer le fournisseur LLM
à travers des variables d'environnement.

Le fichier `.env.example` configure actuellement `llama-3.3-70b-versatile` via
Groq et une interface compatible OpenAI. Une autre API compatible peut être
utilisée en adaptant `LLM_BASE_URL`, `LLM_MODEL` et `LLM_API_KEY`.

Ce choix permet de réaliser les tâches suivantes :
- Extraction des informations commerciales depuis une description.
- Structuration des offres au format attendu.
- Génération des publications en français, arabe et derja.

Pour la reconnaissance vocale, le projet utilise Whisper via Groq.

Les prompts sont externalisés dans des fichiers versionnés afin de faciliter leur modification, leur comparaison et leur maintenance sans disperser les instructions dans le code Python.

---

## 7. Évaluation du système

Le dépôt contient actuellement une évaluation dédiée à l'extension photo.
Elle utilise `eval/dataset_photos.jsonl`, qui comprend 11 cas synthétiques
avec des affiches, menus, étiquettes et images dégradées.

Le script `eval/run_eval_photos.py` compare la transcription visuelle,
l'extraction structurée et les garde-fous aux valeurs attendues.

L'exécution se fait depuis la racine du projet :

```bash
python eval/run_eval_photos.py
```

Le script affiche les résultats dans le terminal et produit
`eval/results_photos.json`.

### 7.1. Indicateurs d'évaluation

| Indicateur | Résultat obtenu |
|---|---|
| Exactitude de l'extraction | 52/55 champs corrects, soit 95 %, avant et après les garde-fous. |
| Valeurs inventées | 0 valeur inventée avant les garde-fous et 0 après. |
| Qualité de la lecture visuelle | 11/11 images : prix et dates attendus lus dans la transcription ; 2/2 images dégradées réussies. |
| Temps de lecture/extraction | 4,2 s en moyenne pour la lecture ; 3,1 s pour l'extraction. |

### 7.2. Résultats expérimentaux

Les résultats ci-dessous ont été obtenus en exécutant
`python eval/run_eval_photos.py` sur les 11 images du jeu
`eval/dataset_photos.jsonl`. La sortie détaillée est stockée dans
`eval/results_photos.json`.

| Métrique | Résultat |
|---|---|
| Images évaluées | 11 |
| Prix et dates attendus lus dans la transcription | 11/11 (100 %) |
| Champs corrects, extraction brute | 52/55 (95 %) |
| Champs corrects, après garde-fous | 52/55 (95 %) |
| Valeurs inventées, avant garde-fous | 0 |
| Valeurs inventées, après garde-fous | 0 |
| Images dégradées : prix et dates lus | 2/2 (100 %) |
| Temps moyen de lecture | 4,2 s |
| Temps moyen d'extraction | 3,1 s |
| Jetons de vision par image | 1301 en entrée / 23 en sortie |




---

## 8. Limites du système

Malgré ses fonctionnalités, le copilote présente certaines limites :

- La qualité des résultats dépend de la précision des informations fournies par le commerçant.
- Les images floues ou contenant des informations ambiguës peuvent réduire la qualité de l'extraction.
- La reconnaissance vocale de la derja tunisienne n'est pas toujours fiable, particulièrement lorsque plusieurs langues sont mélangées.
- Les modèles LLM peuvent produire des formulations incorrectes ; les garde-fous et la validation humaine restent essentiels.
- L'utilisation des API externes dépend de leur disponibilité, de leurs limites et de leurs coûts.
- Les données enregistrées localement nécessitent une solution de stockage persistant pour un déploiement cloud durable.

Le copilote est un outil d'assistance à la rédaction et non un système de publication autonome.

---

## 9. Usage de l'IA

Des assistants d'intelligence artificielle, notamment ChatGPT et Claude, ont été utilisés comme outils d'assistance durant le développement du projet.

Leur utilisation a concerné notamment :
- L'aide à la conception et à l'amélioration des prompts.
- L'assistance à la structuration du code.
- L'identification et la correction de certaines erreurs.
- La réflexion sur les mécanismes de garde-fous et les scénarios de test.

Les choix techniques, l'intégration des différents modules, les tests et la validation du comportement du système restent sous la responsabilité de la développeuse.

Les résultats générés par les modèles sont contrôlés et soumis à une validation humaine.

---

## 10. Captures d'écran

Les captures suivantes présentent le parcours utilisateur réel de l'application :

| Capture | Description |
|---|---|
| <img src="screenshots/01-saisie.png" alt="Interface de saisie" width="500"> | Saisie du commerce, de l'offre textuelle, de la photo ou de la note vocale. |
| <img src="screenshots/02-completer-offre.png" alt="Compléter l'offre" width="500"> | Vérification et complétion des champs de l'offre. |
| <img src="screenshots/03-publication-fr.png" alt="Publication française" width="500"> | Relecture de la publication en français. |
| <img src="screenshots/04-publication-ar.png" alt="Publication arabe" width="500"> | Relecture de la publication en arabe. |
| <img src="screenshots/05-publication-derja.png" alt="Publication en derja" width="500"> | Relecture de la publication en derja tunisienne. |
| <img src="screenshots/06-resultat-visuel.png" alt="Résultat de la reconnaissance visuelle" width="500"> | Résultat de la reconnaissance visuelle et alertes de vérification. |
| <img src="screenshots/07-publication-fr-photo.png" alt="Publication française depuis une photo" width="500"> | Publication française générée depuis une photo. |
| <img src="screenshots/08-publication-ar-photo.png" alt="Publication arabe depuis une photo" width="500"> | Publication arabe générée depuis une photo. |
| <img src="screenshots/09-publication-derja-photo.png" alt="Publication en derja depuis une photo" width="500"> | Publication en derja générée depuis une photo. |
| <img src="screenshots/10-enregistrement-vocal.png" alt="Enregistrement vocal" width="500"> | Enregistrement et transcription d'une note vocale avec Whisper. |
| <img src="screenshots/11-publication-fr-vocale.png" alt="Publication française depuis une note vocale" width="500"> | Publication française générée depuis une note vocale. |
| <img src="screenshots/12-publication-derja-vocale.png" alt="Publication en derja depuis une note vocale" width="500"> | Publication en derja générée depuis une note vocale. |

---

## 11. Sécurité et confidentialité

- Les clés API sont conservées dans des variables d'environnement.
- Le fichier `.env` est exclu du dépôt Git.
- Les données utilisées pour l'évaluation sont synthétiques.
- Aucune publication n'est considérée comme validée sans confirmation humaine.

---

## 12. Perspectives d'amélioration

Plusieurs améliorations peuvent être envisagées :

- Améliorer la compréhension de la derja tunisienne dans les notes vocales.
- Renforcer l'extraction multimodale à partir des images.
- Développer un jeu d'évaluation plus large pour mesurer la robustesse du système.
- Ajouter un stockage persistant pour les offres et l'historique.
- Optimiser le coût des appels aux modèles IA.
- Ajouter une intégration future avec la plateforme ByMap pour faciliter la publication après validation du commerçant.

---

## 13. Auteur

**Projet :** Copilote ByMap – IA-02  
**Cadre :** Test de sélection – Stage PFE 2027 chez ByMap  
**Développement :** Nour Jenhani  
**Technologies principales :** Python, Streamlit, LLM, Vision IA, Whisper et Guardrails.

---

*Copilote ByMap : aider les commerçants à transformer leurs idées en offres claires, attractives et prêtes à publier, tout en gardant le contrôle entre leurs mains.*