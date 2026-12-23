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
1. Enregistrement ou importation d'un fichier audio.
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
│   └── write_v5_derja.txt
│
├── data/
│   └── outputs/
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

---

## 4. Technologies utilisées

| Technologie | Utilisation |
|---|---|
| Python | Langage principal |
| Streamlit | Interface web |
| LLM via API compatible OpenAI | Extraction et génération de textes |
| Gemini | Modèle LLM utilisé dans la configuration actuelle |
| Groq Whisper | Reconnaissance vocale |
| Vision IA / OCR | Analyse des images |
| JSON | Structuration des offres et traçabilité |
| python-dotenv | Gestion de la configuration locale |

## 5. Installation et lancement

### Prérequis

- Python 3.10 ou version compatible avec les dépendances.
- Git.
- Une clé API pour le fournisseur LLM.
- Une clé API Groq pour la reconnaissance vocale, si cette fonctionnalité est activée.

### Étape 1 : Cloner le dépôt

```bash
git clone https://github.com/USERNAME/bymap-copilot.git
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

Créer un fichier `.env` à partir de `.env.example`.

Exemple de configuration (adapter les noms aux variables réellement utilisées dans les modules) :

```env
LLM_PROVIDER=openai_compat
LLM_BASE_URL=
LLM_API_KEY=
LLM_MODEL=gemini-3.5-flash-lite

GROQ_API_KEY=

VISION_MODEL=
VISION_BASE_URL=
VISION_API_KEY=
```

**Important :** les clés API ne doivent jamais être publiées sur GitHub.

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

Le projet utilise une architecture permettant de configurer le fournisseur LLM à travers des variables d'environnement.

Dans la configuration actuelle, le modèle utilisé est `gemini-3.5-flash-lite`, via une interface compatible OpenAI.

Ce choix permet de réaliser les tâches suivantes :
- Extraction des informations commerciales depuis une description.
- Structuration des offres au format attendu.
- Génération des publications en français, arabe et derja.

Pour la reconnaissance vocale, le projet utilise Whisper via Groq.

Les prompts sont externalisés dans des fichiers versionnés afin de faciliter leur modification, leur comparaison et leur maintenance sans disperser les instructions dans le code Python.

---

## 7. Évaluation du système

L'évaluation doit s'appuyer sur un jeu de données synthétiques comprenant :

- 20 demandes fictives.
- 10 commerces fictifs.
- Plusieurs catégories : café, pizzeria, boutique de vêtements, librairie et autres commerces.
- Des valeurs attendues pour chaque demande.

### 7.1. Indicateurs d'évaluation

| Indicateur | Objectif |
|---|---|
| Exactitude de l'extraction | Mesurer les champs correctement extraits. |
| Valeurs inventées | Identifier les prix, dates ou conditions ajoutés sans justification. |
| Détection des formulations trompeuses | Évaluer les alertes pertinentes. |
| Temps de réponse moyen | Mesurer le temps nécessaire à la génération d'une offre. |
| Coût estimé par offre | Estimer le coût des appels aux modèles IA. |

### 7.2. Résultats expérimentaux

Les résultats seront renseignés après l'exécution des 20 scénarios de test.

| Métrique | Résultat |
|---|---|
| Nombre de demandes testées | 20 |
| Nombre de commerces fictifs | 10 |
| Champs correctement extraits | À mesurer |
| Valeurs inventées détectées | À mesurer |
| Formulations trompeuses détectées | À mesurer |
| Temps moyen de réponse | À mesurer |
| Coût moyen par offre | À mesurer |

**Note :** les résultats doivent provenir de l'exécution réelle du script d'évaluation. Aucune performance n'est supposée ou inventée.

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

Des assistants d'intelligence artificielle, notamment ChatGPT, ont été utilisés comme outils d'assistance durant le développement du projet.

Leur utilisation a concerné notamment :
- L'aide à la conception et à l'amélioration des prompts.
- L'assistance à la structuration du code.
- L'identification et la correction de certaines erreurs.
- La réflexion sur les mécanismes de garde-fous et les scénarios de test.

Les choix techniques, l'intégration des différents modules, les tests et la validation du comportement du système restent sous la responsabilité de la développeuse.

Les résultats générés par les modèles sont contrôlés et soumis à une validation humaine.

---

## 10. Captures d'écran

Les captures suivantes illustreront le parcours utilisateur :

| Capture | Description |
|---|---|
| `screenshots/01-saisie.png` | Interface de saisie du commerce et de l'offre. |
| `screenshots/02-image.png` | Importation et traitement d'une image. |
| `screenshots/03-vocal.png` | Transcription d'une note vocale. |
| `screenshots/04-offre.png` | Offre structurée et informations extraites. |
| `screenshots/05-guardrails.png` | Alertes et informations à compléter. |
| `screenshots/06-publications.png` | Publications en français, arabe et derja. |
| `screenshots/07-validation.png` | Validation finale par le commerçant. |

*Les captures seront ajoutées au dépôt après finalisation de l'interface.*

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