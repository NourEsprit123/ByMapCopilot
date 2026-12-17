from typing import Optional
from pydantic import BaseModel, Field

A_COMPLETER = "à compléter"


class Shop(BaseModel):
    """Fiche du commerce (saisie par le commerçant)."""
    nom: str
    categorie: str
    ville: str


class Offer(BaseModel):
    """Offre structurée.

    Règle clé : si une information n'est pas dans la demande du
    commerçant, le champ vaut None (donc « à compléter » dans l'interface).
    """
    titre: Optional[str] = None
    produits: list[str] = Field(default_factory=list)
    prix_ou_remise: Optional[str] = None
    date_debut: Optional[str] = None
    date_fin: Optional[str] = None
    conditions: Optional[str] = None


class Texts(BaseModel):
    """Les trois versions du texte de publication."""
    fr: str = ""
    ar: str = ""
    derja: str = ""