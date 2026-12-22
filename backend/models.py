"""Modèles métier UML de DigitalBoost : POO claire, encapsulation et validation sobre."""

from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from typing import Optional


# Valeurs autorisées (verrouillées avec l'interface et la base SQLite)
TYPES_CLIENT_VALIDES = ("Particulier", "Entreprise")
STATUTS_DEMANDE_VALIDES = ("En attente", "En cours", "Acceptée", "Refusée")
STATUTS_CAMPAGNE_VALIDES = ("Plannifié", "En cours", "Terminée", "Annulée")
STATUTS_TACHE_VALIDES = ("À faire", "En cours", "Terminée")

# Normalisation légère (accepte aussi les libellés du diagramme UML et formes sans accent)
_ALIAS_CHOIX = {
    "acceptee": "Acceptée",
    "refusee": "Refusée",
    "plannifie": "Plannifié",
    "planifie": "Plannifié",
    "plannifiee": "Plannifié",
    "planifié": "Plannifié",
    "terminee": "Terminée",
    "annulee": "Annulée",
    "a faire": "À faire",
}


# --- Fonctions utilitaires simples ---


def _valider_id(valeur: Optional[int], nom_champ: str = "id") -> Optional[int]:
    if valeur is None:
        return None
    if isinstance(valeur, bool) or not isinstance(valeur, int):
        raise TypeError(f"{nom_champ} doit être un entier.")
    if valeur <= 0:
        raise ValueError(f"{nom_champ} doit être strictement positif.")
    return valeur


def _texte(valeur: str, nom_champ: str) -> str:
    if not isinstance(valeur, str) or not valeur.strip():
        raise ValueError(f"{nom_champ} ne peut pas être vide.")
    return valeur.strip()


def _email(valeur: str) -> str:
    mail = _texte(valeur, "email").lower()
    if "@" not in mail or "." not in mail.split("@", 1)[1]:
        raise ValueError("Adresse e-mail invalide.")
    return mail


def _date(valeur: date, nom_champ: str) -> date:
    if not isinstance(valeur, date):
        raise TypeError(f"{nom_champ} doit être un objet date.")
    return valeur


def _entier(valeur: int, nom_champ: str) -> int:
    if isinstance(valeur, bool) or not isinstance(valeur, int):
        raise TypeError(f"{nom_champ} doit être un entier.")
    if valeur < 0:
        raise ValueError(f"{nom_champ} ne peut pas être négatif.")
    return valeur


def _decimal(valeur: Decimal, nom_champ: str, strict_positif: bool = False) -> Decimal:
    if not isinstance(valeur, Decimal):
        raise TypeError(f"{nom_champ} doit être de type Decimal.")
    if (strict_positif and valeur <= 0) or (not strict_positif and valeur < 0):
        raise ValueError(f"{nom_champ} doit être {'supérieur à 0' if strict_positif else 'positif ou nul'}.")
    return valeur.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def _choix(valeur: str, options: tuple[str, ...], nom_champ: str) -> str:
    texte = _texte(valeur, nom_champ)
    cle = texte.lower()
    if options == STATUTS_TACHE_VALIDES and cle == "in progress":
        return "En cours"
    if cle in _ALIAS_CHOIX and _ALIAS_CHOIX[cle] in options:
        return _ALIAS_CHOIX[cle]
    for opt in options:
        if opt.lower() == cle:
            return opt
    raise ValueError(f"{nom_champ} invalide : '{texte}'. Valeurs autorisées : {', '.join(options)}.")


def _appliquer_modifications(objet, information: str | dict, champs: tuple[str, ...]) -> None:
    """Met à jour les attributs autorisés depuis une chaîne simple ('champ=val; ...') ou un dict."""
    if isinstance(information, dict):
        if not information:
            raise ValueError("Aucune information fournie.")
        paires = {str(k).strip().lower(): v for k, v in information.items()}
    else:
        texte = _texte(information, "information")
        if "=" in texte:
            paires = {}
            for bloc in texte.split(";"):
                if "=" not in bloc:
                    raise ValueError(f"Format invalide dans '{bloc.strip()}', attendu 'champ=valeur'.")
                cle, val = bloc.split("=", 1)
                paires[cle.strip().lower()] = val.strip()
        else:
            # Chaîne simple : e-mail si '@' présent, sinon nom
            paires = {"email": texte} if "@" in texte else {"nom": texte}

    for cle, val in paires.items():
        if cle not in champs:
            raise ValueError(f"Champ inconnu pour {objet.__class__.__name__} : '{cle}'.")
        setattr(objet, cle, val)


# --- Classes UML ---


@dataclass
class Client:
    """Annonceur client pouvant formuler des demandes de campagne."""

    _id: Optional[int]
    _nom: str
    _email: str
    _telephone: str
    _type: str
    _demandes: list["Demande"] = field(default_factory=list, init=False, repr=False, compare=False)

    def __post_init__(self) -> None:
        self._id = _valider_id(self._id)
        self.nom = self._nom
        self.email = self._email
        self.telephone = self._telephone
        self.type = self._type

    @property
    def id(self) -> Optional[int]:
        return self._id

    @property
    def nom(self) -> str:
        return self._nom

    @nom.setter
    def nom(self, valeur: str) -> None:
        self._nom = _texte(valeur, "nom")

    @property
    def email(self) -> str:
        return self._email

    @email.setter
    def email(self, valeur: str) -> None:
        self._email = _email(valeur)

    @property
    def telephone(self) -> str:
        return self._telephone

    @telephone.setter
    def telephone(self, valeur: str) -> None:
        self._telephone = _texte(valeur, "telephone")

    @property
    def type(self) -> str:
        return self._type

    @type.setter
    def type(self, valeur: str) -> None:
        self._type = _choix(valeur, TYPES_CLIENT_VALIDES, "type")

    @property
    def demandes(self) -> list["Demande"]:
        return list(self._demandes)

    def _ajouter_demande(self, demande: "Demande") -> None:
        if demande not in self._demandes:
            self._demandes.append(demande)

    def creerDemande(self, description: str, dateDemande: date) -> "Demande":
        return Demande(None, description, dateDemande, "En attente", self)

    def modifierInformation(self, information: str | dict) -> None:
        _appliquer_modifications(self, information, ("nom", "email", "telephone", "type"))

    def to_dict(self) -> dict:
        return {
            "id": self._id,
            "nom": self._nom,
            "email": self._email,
            "telephone": self._telephone,
            "type": self._type,
            "nb_demandes": len(self._demandes),
        }


@dataclass
class Employe:
    """Membre de l'agence auquel des tâches sont assignées."""

    _id: Optional[int]
    _nom: str
    _email: str
    _role: str
    _taches: list["Tache"] = field(default_factory=list, init=False, repr=False, compare=False)

    def __post_init__(self) -> None:
        self._id = _valider_id(self._id)
        self.nom = self._nom
        self.email = self._email
        self.role = self._role

    @property
    def id(self) -> Optional[int]:
        return self._id

    @property
    def nom(self) -> str:
        return self._nom

    @nom.setter
    def nom(self, valeur: str) -> None:
        self._nom = _texte(valeur, "nom")

    @property
    def email(self) -> str:
        return self._email

    @email.setter
    def email(self, valeur: str) -> None:
        self._email = _email(valeur)

    @property
    def role(self) -> str:
        return self._role

    @role.setter
    def role(self, valeur: str) -> None:
        self._role = _texte(valeur, "role")

    def modifierInformation(self, information: str | dict) -> None:
        _appliquer_modifications(self, information, ("nom", "email", "role"))

    def _ajouter_tache(self, tache: "Tache") -> None:
        if tache not in self._taches:
            self._taches.append(tache)

    def _retirer_tache(self, tache: "Tache") -> None:
        if tache in self._taches:
            self._taches.remove(tache)

    def getTacheAssociee(self) -> list["Tache"]:
        return list(self._taches)

    def to_dict(self) -> dict:
        return {
            "id": self._id,
            "nom": self._nom,
            "email": self._email,
            "role": self._role,
            "nb_taches": len(self._taches),
        }


@dataclass
class Demande:
    """Demande d'un client pouvant donner lieu à une campagne."""

    _id: Optional[int]
    _description: str
    _dateDemande: date
    _statut: str = "En attente"
    _client: Optional[Client] = field(default=None, repr=False, compare=False)
    _campagne: Optional["Campagne"] = field(default=None, init=False, repr=False, compare=False)

    def __post_init__(self) -> None:
        self._id = _valider_id(self._id)
        self.description = self._description
        self.dateDemande = self._dateDemande
        self.statut = self._statut
        if self._client is not None:
            if not isinstance(self._client, Client):
                raise TypeError("client doit être une instance de Client.")
            self._client._ajouter_demande(self)

    @property
    def id(self) -> Optional[int]:
        return self._id

    @property
    def description(self) -> str:
        return self._description

    @description.setter
    def description(self, valeur: str) -> None:
        self._description = _texte(valeur, "description")

    @property
    def dateDemande(self) -> date:
        return self._dateDemande

    @dateDemande.setter
    def dateDemande(self, valeur: date) -> None:
        self._dateDemande = _date(valeur, "dateDemande")

    @property
    def statut(self) -> str:
        return self._statut

    @statut.setter
    def statut(self, valeur: str) -> None:
        self._statut = _choix(valeur, STATUTS_DEMANDE_VALIDES, "statut")

    @property
    def client(self) -> Optional[Client]:
        return self._client

    @property
    def campagne(self) -> Optional["Campagne"]:
        return self._campagne

    def changerStatut(self, nouveauStatut: str) -> None:
        self.statut = nouveauStatut

    def associer_campagne(self, campagne: "Campagne") -> None:
        if not isinstance(campagne, Campagne):
            raise TypeError("campagne doit être une instance de Campagne.")
        self._campagne = campagne
        self.statut = "Acceptée"

    def to_dict(self) -> dict:
        return {
            "id": self._id,
            "description": self._description,
            "dateDemande": self._dateDemande.isoformat(),
            "statut": self._statut,
            "client_id": self._client.id if self._client else None,
            "client_nom": self._client.nom if self._client else None,
            "campagne_id": self._campagne.id if self._campagne else None,
        }


@dataclass
class RapportPerformance:
    """Rapport chiffré mesurant les résultats d'une campagne."""

    _id: Optional[int]
    _dateRapport: date
    _impressions: int
    _clics: int
    _conversions: int
    _depenses: Decimal
    _campagne: Optional["Campagne"] = field(default=None, repr=False, compare=False)
    _taux_conversion: Decimal = field(default=Decimal("0.00"), init=False, repr=False, compare=False)
    _evaluation: str = field(default="Faible", init=False, repr=False, compare=False)

    def __post_init__(self) -> None:
        self._id = _valider_id(self._id)
        self._dateRapport = _date(self._dateRapport, "dateRapport")
        self._impressions = _entier(self._impressions, "impressions")
        self._clics = _entier(self._clics, "clics")
        self._conversions = _entier(self._conversions, "conversions")
        self._depenses = _decimal(self._depenses, "depenses")
        if self._campagne is not None and not isinstance(self._campagne, Campagne):
            raise TypeError("campagne doit être une instance de Campagne.")
        if self._clics > self._impressions:
            raise ValueError("Les clics ne peuvent pas dépasser les impressions.")
        if self._conversions > self._clics:
            raise ValueError("Les conversions ne peuvent pas dépasser les clics.")
        self.calculerTauxConversion()
        self._evaluation = self.evaluerPerformance

    @property
    def id(self) -> Optional[int]:
        return self._id

    @property
    def dateRapport(self) -> date:
        return self._dateRapport

    @property
    def impressions(self) -> int:
        return self._impressions

    @property
    def clics(self) -> int:
        return self._clics

    @property
    def conversions(self) -> int:
        return self._conversions

    @property
    def depenses(self) -> Decimal:
        return self._depenses

    @property
    def campagne(self) -> Optional["Campagne"]:
        return self._campagne

    @property
    def taux_conversion(self) -> Decimal:
        return self._taux_conversion

    @property
    def cout_par_conversion(self) -> Decimal:
        if self._conversions == 0:
            return Decimal("0.00")
        return (self._depenses / Decimal(self._conversions)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    @property
    def evaluation(self) -> str:
        return self.evaluerPerformance

    def calculerTauxConversion(self) -> float:
        """Calcule (conversions / clics) * 100, mémorise à 2 décimales et retourne un float."""
        if self._clics == 0:
            self._taux_conversion = Decimal("0.00")
            return 0.0
        taux = (Decimal(self._conversions) / Decimal(self._clics)) * Decimal("100")
        self._taux_conversion = taux.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        return float(self._taux_conversion)

    @property
    def evaluerPerformance(self) -> str:
        """Évalue via taux de conversion (seuils projet 8/4/1.5%), respect du budget (<= 100%) et volume (100/30 conversions)."""
        taux = self.calculerTauxConversion()
        budget_respecte = self._campagne is None or self._depenses <= self._campagne.budget
        if self._conversions == 0 or (taux < 1.5 and not budget_respecte):
            self._evaluation = "Faible"
        elif taux >= 8.0 and self._conversions >= 100 and budget_respecte:
            self._evaluation = "Excellente"
        elif taux >= 4.0 and self._conversions >= 30 and budget_respecte:
            self._evaluation = "Bonne"
        elif taux >= 1.5 or (self._conversions > 0 and budget_respecte):
            self._evaluation = "Moyenne"
        else:
            self._evaluation = "Faible"
        return self._evaluation

    def to_dict(self) -> dict:
        eval_perf = self.evaluerPerformance
        return {
            "id": self._id,
            "dateRapport": self._dateRapport.isoformat(),
            "impressions": self._impressions,
            "clics": self._clics,
            "conversions": self._conversions,
            "depenses": str(self._depenses),
            "taux_conversion": str(self._taux_conversion),
            "cout_par_conversion": str(self.cout_par_conversion),
            "evaluation": eval_perf,
        }


@dataclass
class Tache:
    """Tâche opérationnelle d'une campagne pouvant être assignée à un employé."""

    _id: Optional[int]
    _titre: str
    _description: str
    _dateLimite: date
    _statut: str = "À faire"
    _employe: Optional[Employe] = field(default=None, repr=False, compare=False)

    def __post_init__(self) -> None:
        self._id = _valider_id(self._id)
        self.titre = self._titre
        self.description = self._description
        self.dateLimite = self._dateLimite
        self.statut = self._statut
        if self._employe is not None:
            emp = self._employe
            self._employe = None
            self.assigner(emp)

    @property
    def id(self) -> Optional[int]:
        return self._id

    @property
    def titre(self) -> str:
        return self._titre

    @titre.setter
    def titre(self, valeur: str) -> None:
        self._titre = _texte(valeur, "titre")

    @property
    def description(self) -> str:
        return self._description

    @description.setter
    def description(self, valeur: str) -> None:
        self._description = _texte(valeur, "description")

    @property
    def dateLimite(self) -> date:
        return self._dateLimite

    @dateLimite.setter
    def dateLimite(self, valeur: date) -> None:
        self._dateLimite = _date(valeur, "dateLimite")

    @property
    def statut(self) -> str:
        return self._statut

    @statut.setter
    def statut(self, valeur: str) -> None:
        self._statut = _choix(valeur, STATUTS_TACHE_VALIDES, "statut")

    @property
    def employe(self) -> Optional[Employe]:
        return self._employe

    def assigner(self, employe: Employe) -> None:
        if not isinstance(employe, Employe):
            raise TypeError("employe doit être une instance de Employe.")
        if self._employe is not None and self._employe is not employe:
            self._employe._retirer_tache(self)
        self._employe = employe
        employe._ajouter_tache(self)

    def changerStatut(self, nouveauStatut: str) -> None:
        self.statut = nouveauStatut

    def to_dict(self) -> dict:
        return {
            "id": self._id,
            "titre": self._titre,
            "description": self._description,
            "dateLimite": self._dateLimite.isoformat(),
            "statut": self._statut,
            "employe_id": self._employe.id if self._employe else None,
            "employe_nom": self._employe.nom if self._employe else None,
        }


@dataclass
class Campagne:
    """Campagne marketing contenant ses tâches et ses rapports de performance."""

    _id: Optional[int]
    _nom: str
    _objectif: str
    _budget: Decimal
    _dateDebut: date
    _dateFin: date
    _statut: str = "Plannifié"
    _demande_id: Optional[int] = None
    _taches: list[Tache] = field(default_factory=list, init=False, repr=False, compare=False)
    _rapports: list[RapportPerformance] = field(default_factory=list, init=False, repr=False, compare=False)

    def __post_init__(self) -> None:
        self._id = _valider_id(self._id)
        self.nom = self._nom
        self.objectif = self._objectif
        self.budget = self._budget
        debut = _date(self._dateDebut, "dateDebut")
        fin = _date(self._dateFin, "dateFin")
        if fin < debut:
            raise ValueError("dateFin doit être postérieure ou égale à dateDebut.")
        self._dateDebut = debut
        self._dateFin = fin
        self.statut = self._statut
        self._demande_id = _valider_id(self._demande_id, "demande_id")

    @property
    def id(self) -> Optional[int]:
        return self._id

    @property
    def nom(self) -> str:
        return self._nom

    @nom.setter
    def nom(self, valeur: str) -> None:
        self._nom = _texte(valeur, "nom")

    @property
    def objectif(self) -> str:
        return self._objectif

    @objectif.setter
    def objectif(self, valeur: str) -> None:
        self._objectif = _texte(valeur, "objectif")

    @property
    def budget(self) -> Decimal:
        return self._budget

    @budget.setter
    def budget(self, valeur: Decimal) -> None:
        self._budget = _decimal(valeur, "budget", strict_positif=True)

    @property
    def dateDebut(self) -> date:
        return self._dateDebut

    @dateDebut.setter
    def dateDebut(self, valeur: date) -> None:
        debut = _date(valeur, "dateDebut")
        if self._dateFin < debut:
            raise ValueError("dateFin doit être postérieure ou égale à dateDebut.")
        self._dateDebut = debut

    @property
    def dateFin(self) -> date:
        return self._dateFin

    @dateFin.setter
    def dateFin(self, valeur: date) -> None:
        fin = _date(valeur, "dateFin")
        if fin < self._dateDebut:
            raise ValueError("dateFin doit être postérieure ou égale à dateDebut.")
        self._dateFin = fin

    @property
    def statut(self) -> str:
        return self._statut

    @statut.setter
    def statut(self, valeur: str) -> None:
        self._statut = _choix(valeur, STATUTS_CAMPAGNE_VALIDES, "statut")

    @property
    def demande_id(self) -> Optional[int]:
        return self._demande_id

    @property
    def taches(self) -> list[Tache]:
        return list(self._taches)

    @property
    def rapports(self) -> list[RapportPerformance]:
        return list(self._rapports)

    @property
    def rapport(self) -> Optional[RapportPerformance]:
        return self._rapports[-1] if self._rapports else None

    @property
    def total_depenses(self) -> Decimal:
        return sum((r.depenses for r in self._rapports), Decimal("0.00")).quantize(Decimal("0.01"))

    def changerStatut(self, nouveauStatut: str) -> None:
        self.statut = nouveauStatut

    def ajouterTache(self, nouvelletache: Tache) -> None:
        if not isinstance(nouvelletache, Tache):
            raise TypeError("nouvelletache doit être une instance de Tache.")
        if nouvelletache in self._taches or (
            nouvelletache.id is not None and any(t.id == nouvelletache.id for t in self._taches)
        ):
            raise ValueError("Cette tâche existe déjà dans la campagne.")
        self._taches.append(nouvelletache)

    def genererRapport(
        self,
        dateRapport: date,
        impressions: int,
        clics: int,
        conversions: int,
        depenses: Decimal,
        rapport_id: Optional[int] = None,
    ) -> RapportPerformance:
        rapport = RapportPerformance(rapport_id, dateRapport, impressions, clics, conversions, depenses, self)
        self._rapports.append(rapport)
        return rapport

    def to_dict(self) -> dict:
        return {
            "id": self._id,
            "nom": self._nom,
            "objectif": self._objectif,
            "budget": str(self._budget),
            "dateDebut": self._dateDebut.isoformat(),
            "dateFin": self._dateFin.isoformat(),
            "statut": self._statut,
            "demande_id": self._demande_id,
            "nb_taches": len(self._taches),
            "nb_rapports": len(self._rapports),
            "total_depenses": str(self.total_depenses),
            "taches": [t.to_dict() for t in self._taches],
            "rapport": self.rapport.to_dict() if self.rapport else None,
            "rapports": [r.to_dict() for r in self._rapports],
        }
