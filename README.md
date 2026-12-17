# Copilote d'offres ByMap (IA-02)

Test de sélection PFE 2027 chez ByMap. Un commerçant décrit son offre en quelques
mots (« pizza thon 2 achetées 1 offerte ce week-end ») et le copilote produit :

- une **offre structurée** (JSON validé par un schéma Pydantic) : titre, produits,
  prix ou remise, dates, conditions ;
- un **texte de publication en trois versions** : français, arabe et derja ;
- des **alertes** : champs absents marqués « à compléter », valeurs inventées
  supprimées, formulations trompeuses signalées.

**Principe : le LLM propose, le code vérifie, le commerçant décide.**
Rien n'est considéré comme validé avant la relecture du commerçant, et le dépôt
garde la trace de ce qui a été généré et de ce qui a été validé.

## Stack

Python · Pydantic · Streamlit · LLM via API compatible OpenAI (ou modèle local) · pytest