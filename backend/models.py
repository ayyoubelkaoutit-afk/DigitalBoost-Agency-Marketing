"""Modèles métier UML de DigitalBoost basés sur @dataclass et encapsulation stricte."""

from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from typing import Optional
import unicodedata


# Listes des valeurs autorisées
TYPES_CLIENT_VALIDES = (
    "Particulier",
    "Entreprise",
)

STATUTS_DEMANDE_VALIDES = (
    "En attente",
    "En cours",
    "Acceptée",
    "Refusée",
)

STATUTS_CAMPAGNE_VALIDES = (
    "Plannifié",
    "En cours",
    "Terminée",
    "Annulée",
)

STATUTS_TACHE_VALIDES = (
    "À faire",
    "En cours",
    "Terminée",
)


# --- Fonctions utilitaires de validation et de nettoyage ---


def _sans_accents(texte: str) -> str:
    """Supprime les accents pour comparer des libellés avec souplesse."""
    normalise = unicodedata.normalize("NFD", texte)
    return "".join(c for c in normalise if unicodedata.category(c) != "Mn")


def _valider_id(valeur: int, nom_champ: str = "id") -> int:
    """Vérifie qu'un identifiant est un entier strictement positif."""
    if isinstance(valeur, bool) or not isinstance(valeur, int):
        raise TypeError(f"{nom_champ} doit être un entier (int).")
    if valeur <= 0:
        raise ValueError(f"{nom_champ} doit être strictement positif.")
    return valeur


def _valider_chaine(valeur: str, nom_champ: str, longueur_min: int = 1) -> str:
    """Vérifie et nettoie une chaîne non vide."""
    if not isinstance(valeur, str):
        raise TypeError(f"{nom_champ} doit être une chaîne de caractères (str).")
    texte = valeur.strip()
    if len(texte) < longueur_min:
        raise ValueError(f"{nom_champ} ne peut pas être vide (min {longueur_min} caractères).")
    return texte


def _valider_email(valeur: str) -> str:
    """Vérifie le format minimal d'une adresse e-mail."""
    email = _valider_chaine(valeur, "email", longueur_min=5).lower()
    if " " in email or email.count("@") != 1:
        raise ValueError("Adresse e-mail invalide.")
    local, domaine = email.split("@")
    if not local or "." not in domaine or domaine.startswith(".") or domaine.endswith("."):
        raise ValueError("Domaine d'adresse e-mail invalide.")
    return email


def _valider_telephone(valeur: str) -> str:
    """Vérifie et nettoie un numéro de téléphone."""
    tel = _valider_chaine(valeur, "telephone", longueur_min=6)
    chiffres = [c for c in tel if c.isdigit()]
    if len(chiffres) < 6:
        raise ValueError("Le numéro de téléphone doit contenir au moins 6 chiffres.")
    return tel


def _valider_date(valeur: date, nom_champ: str) -> date:
    """Vérifie qu'une date est bien une instance de datetime.date."""
    if not isinstance(valeur, date):
        raise TypeError(f"{nom_champ} doit être un objet date.")
    return valeur


def _valider_entier_positif(valeur: int, nom_champ: str) -> int:
    """Vérifie qu'un entier est positif ou nul (exclut les booléens)."""
    if isinstance(valeur, bool) or not isinstance(valeur, int):
        raise TypeError(f"{nom_champ} doit être un entier (int).")
    if valeur < 0:
        raise ValueError(f"{nom_champ} ne peut pas être négatif.")
    return valeur


def _valider_decimal(valeur: Decimal, nom_champ: str, strictement_positif: bool = False) -> Decimal:
    """Vérifie un montant Decimal et l'arrondit à deux décimales."""
    if not isinstance(valeur, Decimal):
        raise TypeError(f"{nom_champ} doit être de type Decimal.")
    if not valeur.is_finite():
        raise ValueError(f"{nom_champ} doit être un nombre fini.")
    if strictement_positif and valeur <= Decimal("0"):
        raise ValueError(f"{nom_champ} doit être strictement supérieur à 0.")
    if not strictement_positif and valeur < Decimal("0"):
        raise ValueError(f"{nom_champ} ne peut pas être négatif.")
    return valeur.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def _valider_choix(
    valeur: str,
    options_valides: tuple[str, ...],
    nom_champ: str,
    alias: Optional[dict[str, str]] = None,
) -> str:
    """Valide un statut ou type sans Enum et renvoie la forme canonique."""
    texte = _valider_chaine(valeur, nom_champ)
    cle = _sans_accents(texte).lower()
    if alias and cle in alias:
        return alias[cle]
    for option in options_valides:
        if _sans_accents(option).lower() == cle:
            return option
    raise ValueError(
        f"{nom_champ} invalide : '{texte}'. Valeurs autorisées : {', '.join(options_valides)}."
    )


def _parser_modifications(information: str | dict) -> dict[str, str]:
    """Transforme une chaîne ('champ=valeur; ...') ou un dict en dictionnaire propre."""
    if isinstance(information, dict):
        if not information:
            raise ValueError("Aucune information fournie pour la mise à jour.")
        return {str(k).strip().lower(): v for k, v in information.items()}
    texte = _valider_chaine(information, "information")
    # Supporte 'cle=valeur; cle2=valeur2' ou 'cle:valeur'
    paires = {}
    if "=" in texte or ":" in texte:
        separateur = "=" if "=" in texte else ":"
        for bloc in texte.split(";"):
            morceau = bloc.strip()
            if not morceau:
                continue
            if separateur not in morceau:
                raise ValueError(f"Format invalide dans '{morceau}', attendu 'champ{separateur}valeur'.")
            cle, val = morceau.split(separateur, 1)
            paires[cle.strip().lower()] = val.strip()
        if paires:
            return paires
    # Si une simple valeur est passée, on déduit le champ le plus probable
    if "@" in texte:
        return {"email": texte}
    return {"nom": texte}


# --- Classes UML ---


@dataclass
class Client:
    """Client de l'agence pouvant formuler des demandes de campagne."""

    __id: int
    __nom: str
    __email: str
    __telephone: str
    __type: str
    __demandes: list["Demande"] = field(default_factory=list, init=False, repr=False)

    def __post_init__(self) -> None:
        self.__id = _valider_id(self.__id)
        self.nom = self.__nom
        self.email = self.__email
        self.telephone = self.__telephone
        self.type = self.__type

    @property
    def id(self) -> int:
        """Identifiant en lecture seule."""
        return self.__id

    @property
    def nom(self) -> str:
        return self.__nom

    @nom.setter
    def nom(self, valeur: str) -> None:
        self.__nom = _valider_chaine(valeur, "nom", longueur_min=2)

    @property
    def email(self) -> str:
        return self.__email

    @email.setter
    def email(self, valeur: str) -> None:
        self.__email = _valider_email(valeur)

    @property
    def telephone(self) -> str:
        return self.__telephone

    @telephone.setter
    def telephone(self, valeur: str) -> None:
        self.__telephone = _valider_telephone(valeur)

    @property
    def type(self) -> str:
        return self.__type

    @type.setter
    def type(self, valeur: str) -> None:
        self.__type = _valider_choix(valeur, TYPES_CLIENT_VALIDES, "type")

    @property
    def demandes(self) -> list["Demande"]:
        """Retourne une copie de la liste privée des demandes du client."""
        return list(self.__demandes)

    def _enregistrer_demande(self, demande: "Demande") -> None:
        """Ajoute une demande à la liste privée du client si absente."""
        if demande not in self.__demandes:
            self.__demandes.append(demande)

    def creerDemande(
        self,
        description: str,
        dateDemande: date,
        demande_id: Optional[int] = None,
    ) -> "Demande":
        """Crée une nouvelle demande associée à ce client."""
        prochain_id = (
            max((d.id for d in self.__demandes), default=0) + 1
            if demande_id is None
            else _valider_id(demande_id, "demande_id")
        )
        return Demande(
            prochain_id,
            description,
            dateDemande,
            "En attente",
            self,
        )

    def modifierInformation(self, information: str | dict) -> None:
        """Met à jour nom, email, telephone ou type du client."""
        champs = _parser_modifications(information)
        for cle, valeur in champs.items():
            if cle == "nom":
                self.nom = valeur
            elif cle == "email":
                self.email = valeur
            elif cle == "telephone":
                self.telephone = valeur
            elif cle == "type":
                self.type = valeur
            else:
                raise ValueError(f"Champ inconnu pour Client : '{cle}'.")

    def to_dict(self) -> dict:
        """Adapte le client en dictionnaire sérialisable en JSON."""
        return {
            "id": self.id,
            "nom": self.nom,
            "email": self.email,
            "telephone": self.telephone,
            "type": self.type,
            "nb_demandes": len(self.__demandes),
        }


@dataclass
class Employe:
    """Employé de l'agence auquel des tâches peuvent être assignées."""

    __id: int
    __nom: str
    __email: str
    __role: str
    __taches: list["Tache"] = field(default_factory=list, init=False, repr=False)

    def __post_init__(self) -> None:
        self.__id = _valider_id(self.__id)
        self.nom = self.__nom
        self.email = self.__email
        self.role = self.__role

    @property
    def id(self) -> int:
        """Identifiant en lecture seule."""
        return self.__id

    @property
    def nom(self) -> str:
        return self.__nom

    @nom.setter
    def nom(self, valeur: str) -> None:
        self.__nom = _valider_chaine(valeur, "nom", longueur_min=2)

    @property
    def email(self) -> str:
        return self.__email

    @email.setter
    def email(self, valeur: str) -> None:
        self.__email = _valider_email(valeur)

    @property
    def role(self) -> str:
        return self.__role

    @role.setter
    def role(self, valeur: str) -> None:
        self.__role = _valider_chaine(valeur, "role", longueur_min=2)

    def modifierInformation(self, information: str | dict) -> None:
        """Met à jour nom, email ou role de l'employé."""
        champs = _parser_modifications(information)
        for cle, valeur in champs.items():
            if cle == "nom":
                self.nom = valeur
            elif cle == "email":
                self.email = valeur
            elif cle == "role":
                self.role = valeur
            else:
                raise ValueError(f"Champ inconnu pour Employe : '{cle}'.")

    def _enregistrer_tache(self, tache: "Tache") -> None:
        """Ajoute une tâche à la liste privée si elle n'y figure pas déjà."""
        if tache not in self.__taches:
            self.__taches.append(tache)

    def _retirer_tache(self, tache: "Tache") -> None:
        """Retire une tâche de la liste privée de l'employé."""
        if tache in self.__taches:
            self.__taches.remove(tache)

    def getTacheAssociee(self) -> list["Tache"]:
        """Retourne une copie de la liste des tâches associées à cet employé."""
        return list(self.__taches)

    def to_dict(self) -> dict:
        """Adapte l'employé en dictionnaire sérialisable en JSON."""
        return {
            "id": self.id,
            "nom": self.nom,
            "email": self.email,
            "role": self.role,
            "nb_taches": len(self.__taches),
        }


@dataclass
class Demande:
    """Demande exprimée par un client pouvant donner lieu à une campagne."""

    __id: int
    __description: str
    __dateDemande: date
    __statut: str = "En attente"
    __client: Optional[Client] = None
    __campagne: Optional["Campagne"] = field(default=None, init=False, repr=False)

    def __post_init__(self) -> None:
        self.__id = _valider_id(self.__id)
        self.description = self.__description
        self.dateDemande = self.__dateDemande
        self.statut = self.__statut
        if self.__client is not None:
            if not isinstance(self.__client, Client):
                raise TypeError("client doit être une instance de Client.")
            self.__client._enregistrer_demande(self)

    @property
    def id(self) -> int:
        return self.__id

    @property
    def description(self) -> str:
        return self.__description

    @description.setter
    def description(self, valeur: str) -> None:
        self.__description = _valider_chaine(valeur, "description", longueur_min=3)

    @property
    def dateDemande(self) -> date:
        return self.__dateDemande

    @dateDemande.setter
    def dateDemande(self, valeur: date) -> None:
        self.__dateDemande = _valider_date(valeur, "dateDemande")

    @property
    def statut(self) -> str:
        return self.__statut

    @statut.setter
    def statut(self, valeur: str) -> None:
        self.__statut = _valider_choix(valeur, STATUTS_DEMANDE_VALIDES, "statut")

    @property
    def client(self) -> Optional[Client]:
        return self.__client

    @property
    def campagne(self) -> Optional["Campagne"]:
        return self.__campagne

    def changerStatut(self, nouveauStatut: str) -> None:
        """Modifie le statut de la demande après validation."""
        self.statut = nouveauStatut

    def associer_campagne(self, campagne: "Campagne") -> None:
        """Relie la demande à la campagne créée (relation 1 -> 0..1)."""
        if not isinstance(campagne, Campagne):
            raise TypeError("campagne doit être une instance de Campagne.")
        self.__campagne = campagne
        self.statut = "Acceptée"

    def to_dict(self) -> dict:
        """Adapte la demande en dictionnaire sérialisable en JSON."""
        return {
            "id": self.id,
            "description": self.description,
            "dateDemande": self.dateDemande.isoformat(),
            "statut": self.statut,
            "client_id": self.__client.id if self.__client else None,
            "client_nom": self.__client.nom if self.__client else None,
            "campagne_id": self.__campagne.id if self.__campagne else None,
        }


@dataclass
class RapportPerformance:
    """Rapport chiffré des résultats d'une campagne publicitaire."""

    __id: int
    __dateRapport: date
    __impressions: int
    __clics: int
    __conversions: int
    __depenses: Decimal
    __taux_conversion: Decimal = field(default=Decimal("0.00"), init=False, repr=False)
    __evaluation: str = field(default="Non évaluée", init=False, repr=False)

    def __post_init__(self) -> None:
        self.__id = _valider_id(self.__id)
        self.__dateRapport = _valider_date(self.__dateRapport, "dateRapport")
        self.__impressions = _valider_entier_positif(self.__impressions, "impressions")
        self.__clics = _valider_entier_positif(self.__clics, "clics")
        self.__conversions = _valider_entier_positif(self.__conversions, "conversions")
        self.__depenses = _valider_decimal(self.__depenses, "depenses", strictement_positif=False)
        self._verifier_coherence_metriques()
        self.calculerTauxConversion()
        self.evaluerPerformance()

    def _verifier_coherence_metriques(self) -> None:
        """Assure la cohérence entonnoir : conversions <= clics <= impressions."""
        if self.__clics > self.__impressions:
            raise ValueError("Les clics ne peuvent pas dépasser les impressions.")
        if self.__conversions > self.__clics:
            raise ValueError("Les conversions ne peuvent pas dépasser les clics.")

    @property
    def id(self) -> int:
        return self.__id

    @property
    def dateRapport(self) -> date:
        return self.__dateRapport

    @dateRapport.setter
    def dateRapport(self, valeur: date) -> None:
        self.__dateRapport = _valider_date(valeur, "dateRapport")

    @property
    def impressions(self) -> int:
        return self.__impressions

    @impressions.setter
    def impressions(self, valeur: int) -> None:
        nouveau = _valider_entier_positif(valeur, "impressions")
        if nouveau < self.__clics:
            raise ValueError("Les impressions ne peuvent pas être inférieures aux clics.")
        self.__impressions = nouveau
        self.calculerTauxConversion()
        self.evaluerPerformance()

    @property
    def clics(self) -> int:
        return self.__clics

    @clics.setter
    def clics(self, valeur: int) -> None:
        nouveau = _valider_entier_positif(valeur, "clics")
        if nouveau > self.__impressions:
            raise ValueError("Les clics ne peuvent pas dépasser les impressions.")
        if nouveau < self.__conversions:
            raise ValueError("Les clics ne peuvent pas être inférieurs aux conversions.")
        self.__clics = nouveau
        self.calculerTauxConversion()
        self.evaluerPerformance()

    @property
    def conversions(self) -> int:
        return self.__conversions

    @conversions.setter
    def conversions(self, valeur: int) -> None:
        nouveau = _valider_entier_positif(valeur, "conversions")
        if nouveau > self.__clics:
            raise ValueError("Les conversions ne peuvent pas dépasser les clics.")
        self.__conversions = nouveau
        self.calculerTauxConversion()
        self.evaluerPerformance()

    @property
    def depenses(self) -> Decimal:
        return self.__depenses

    @depenses.setter
    def depenses(self, valeur: Decimal) -> None:
        self.__depenses = _valider_decimal(valeur, "depenses", strictement_positif=False)
        self.evaluerPerformance()

    @property
    def taux_conversion(self) -> Decimal:
        """Taux de conversion en pourcentage (lecture seule)."""
        return self.__taux_conversion

    @property
    def taux_clic(self) -> Decimal:
        """Taux de clic CTR en pourcentage (lecture seule)."""
        if self.__impressions == 0:
            return Decimal("0.00")
        ctr = (Decimal(self.__clics) / Decimal(self.__impressions)) * Decimal("100")
        return ctr.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    @property
    def evaluation(self) -> str:
        """Appréciation globale de la performance (lecture seule)."""
        return self.__evaluation

    def calculerTauxConversion(self) -> Decimal:
        """Calcule et mémorise le taux de conversion (%) à partir des clics et conversions."""
        if self.__clics == 0:
            self.__taux_conversion = Decimal("0.00")
        else:
            taux = (Decimal(self.__conversions) / Decimal(self.__clics)) * Decimal("100")
            self.__taux_conversion = taux.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        return self.__taux_conversion

    def evaluerPerformance(self) -> str:
        """Évalue la performance globale selon le taux de conversion et le CTR."""
        taux = self.calculerTauxConversion()
        ctr = self.taux_clic
        if taux >= Decimal("8.00") and ctr >= Decimal("2.00"):
            self.__evaluation = "Excellente"
        elif taux >= Decimal("4.00") or (taux >= Decimal("2.50") and ctr >= Decimal("1.50")):
            self.__evaluation = "Bonne"
        elif taux >= Decimal("1.50") or self.__conversions > 0:
            self.__evaluation = "Moyenne"
        else:
            self.__evaluation = "Faible"
        return self.__evaluation

    def to_dict(self) -> dict:
        """Adapte le rapport en dictionnaire sérialisable en JSON."""
        cout_par_conv = (
            (self.__depenses / Decimal(self.__conversions)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            if self.__conversions > 0
            else Decimal("0.00")
        )
        return {
            "id": self.id,
            "dateRapport": self.dateRapport.isoformat(),
            "impressions": self.impressions,
            "clics": self.clics,
            "conversions": self.conversions,
            "depenses": str(self.depenses),
            "taux_clic": str(self.taux_clic),
            "taux_conversion": str(self.taux_conversion),
            "cout_par_conversion": str(cout_par_conv),
            "evaluation": self.evaluation,
        }


@dataclass
class Tache:
    """Tâche opérationnelle d'une campagne pouvant être assignée à un employé."""

    __id: int
    __titre: str
    __description: str
    __dateLimite: date
    __statut: str = "À faire"
    __employe: Optional[Employe] = None

    def __post_init__(self) -> None:
        self.__id = _valider_id(self.__id)
        self.titre = self.__titre
        self.description = self.__description
        self.dateLimite = self.__dateLimite
        self.statut = self.__statut
        if self.__employe is not None:
            employe_initial = self.__employe
            self.__employe = None
            self.assigner(employe_initial)

    @property
    def id(self) -> int:
        return self.__id

    @property
    def titre(self) -> str:
        return self.__titre

    @titre.setter
    def titre(self, valeur: str) -> None:
        self.__titre = _valider_chaine(valeur, "titre", longueur_min=2)

    @property
    def description(self) -> str:
        return self.__description

    @description.setter
    def description(self, valeur: str) -> None:
        self.__description = _valider_chaine(valeur, "description", longueur_min=2)

    @property
    def dateLimite(self) -> date:
        return self.__dateLimite

    @dateLimite.setter
    def dateLimite(self, valeur: date) -> None:
        self.__dateLimite = _valider_date(valeur, "dateLimite")

    @property
    def statut(self) -> str:
        return self.__statut

    @statut.setter
    def statut(self, valeur: str) -> None:
        self.__statut = _valider_choix(valeur, STATUTS_TACHE_VALIDES, "statut")

    @property
    def employe(self) -> Optional[Employe]:
        return self.__employe

    def assigner(self, employe: Employe) -> None:
        """Assigne la tâche à un employé et synchronise sa liste de tâches."""
        if not isinstance(employe, Employe):
            raise TypeError("employe doit être une instance de Employe.")
        if self.__employe is not None and self.__employe is not employe:
            self.__employe._retirer_tache(self)
        self.__employe = employe
        employe._enregistrer_tache(self)

    def changerStatut(self, nouveauStatut: str) -> None:
        """Modifie le statut de la tâche après validation."""
        self.statut = nouveauStatut

    def to_dict(self) -> dict:
        """Adapte la tâche en dictionnaire sérialisable en JSON."""
        return {
            "id": self.id,
            "titre": self.titre,
            "description": self.description,
            "dateLimite": self.dateLimite.isoformat(),
            "statut": self.statut,
            "employe_id": self.__employe.id if self.__employe else None,
            "employe_nom": self.__employe.nom if self.__employe else None,
        }


@dataclass
class Campagne:
    """Campagne marketing contenant ses tâches et ses rapports de performance."""

    __id: int
    __nom: str
    __objectif: str
    __budget: Decimal
    __dateDebut: date
    __dateFin: date
    __statut: str = "Plannifié"
    __demande_id: Optional[int] = None
    __taches: list[Tache] = field(default_factory=list, init=False, repr=False)
    __rapports: list[RapportPerformance] = field(default_factory=list, init=False, repr=False)

    def __post_init__(self) -> None:
        self.__id = _valider_id(self.__id)
        self.nom = self.__nom
        self.objectif = self.__objectif
        self.budget = self.__budget
        self.__dateDebut = _valider_date(self.__dateDebut, "dateDebut")
        self.__dateFin = _valider_date(self.__dateFin, "dateFin")
        if self.__dateFin < self.__dateDebut:
            raise ValueError("dateFin doit être postérieure ou égale à dateDebut.")
        self.statut = self.__statut
        if self.__demande_id is not None:
            self.__demande_id = _valider_id(self.__demande_id, "demande_id")

    @property
    def id(self) -> int:
        return self.__id

    @property
    def nom(self) -> str:
        return self.__nom

    @nom.setter
    def nom(self, valeur: str) -> None:
        self.__nom = _valider_chaine(valeur, "nom", longueur_min=2)

    @property
    def objectif(self) -> str:
        return self.__objectif

    @objectif.setter
    def objectif(self, valeur: str) -> None:
        self.__objectif = _valider_chaine(valeur, "objectif", longueur_min=3)

    @property
    def budget(self) -> Decimal:
        return self.__budget

    @budget.setter
    def budget(self, valeur: Decimal) -> None:
        self.__budget = _valider_decimal(valeur, "budget", strictement_positif=True)

    @property
    def dateDebut(self) -> date:
        return self.__dateDebut

    @dateDebut.setter
    def dateDebut(self, valeur: date) -> None:
        nouvelle = _valider_date(valeur, "dateDebut")
        if nouvelle > self.__dateFin:
            raise ValueError("dateDebut ne peut pas dépasser dateFin.")
        self.__dateDebut = nouvelle

    @property
    def dateFin(self) -> date:
        return self.__dateFin

    @dateFin.setter
    def dateFin(self, valeur: date) -> None:
        nouvelle = _valider_date(valeur, "dateFin")
        if nouvelle < self.__dateDebut:
            raise ValueError("dateFin doit être postérieure ou égale à dateDebut.")
        self.__dateFin = nouvelle

    @property
    def statut(self) -> str:
        return self.__statut

    @statut.setter
    def statut(self, valeur: str) -> None:
        alias = {"planifie": "Plannifié", "planifiee": "Plannifié", "plannifiee": "Plannifié"}
        self.__statut = _valider_choix(valeur, STATUTS_CAMPAGNE_VALIDES, "statut", alias=alias)

    @property
    def demande_id(self) -> Optional[int]:
        return self.__demande_id

    @property
    def taches(self) -> list[Tache]:
        """Copie en lecture seule des tâches de la campagne."""
        return list(self.__taches)

    @property
    def rapports(self) -> list[RapportPerformance]:
        """Copie en lecture seule des rapports de la campagne."""
        return list(self.__rapports)

    @property
    def rapport(self) -> Optional[RapportPerformance]:
        """Dernier rapport de performance généré (ou None)."""
        return self.__rapports[-1] if self.__rapports else None

    def changerStatut(self, nouveauStatut: str) -> None:
        """Modifie le statut de la campagne après validation."""
        self.statut = nouveauStatut

    def replanifier(self, nouvelle_debut: date, nouvelle_fin: date) -> None:
        """Met à jour simultanément les dates de début et de fin après contrôle."""
        debut = _valider_date(nouvelle_debut, "dateDebut")
        fin = _valider_date(nouvelle_fin, "dateFin")
        if fin < debut:
            raise ValueError("dateFin doit être postérieure ou égale à dateDebut.")
        self.__dateDebut = debut
        self.__dateFin = fin

    def ajouterTache(self, nouvelletache: Tache) -> None:
        """Ajoute une tâche validée à la campagne en évitant les doublons."""
        if not isinstance(nouvelletache, Tache):
            raise TypeError("nouvelletache doit être une instance de Tache.")
        if any(t.id == nouvelletache.id for t in self.__taches):
            raise ValueError(f"Une tâche avec l'identifiant {nouvelletache.id} existe déjà.")
        self.__taches.append(nouvelletache)

    def genererRapport(
        self,
        dateRapport: date,
        impressions: int,
        clics: int,
        conversions: int,
        depenses: Decimal,
        rapport_id: Optional[int] = None,
    ) -> RapportPerformance:
        """Crée et rattache un nouveau rapport de performance à la campagne."""
        prochain_id = (
            max((r.id for r in self.__rapports), default=0) + 1
            if rapport_id is None
            else _valider_id(rapport_id, "rapport_id")
        )
        rapport = RapportPerformance(
            prochain_id,
            dateRapport,
            impressions,
            clics,
            conversions,
            depenses,
        )
        self.__rapports.append(rapport)
        return rapport

    def to_dict(self) -> dict:
        """Adapte la campagne et ses éléments agrégés pour le JSON."""
        total_depenses = sum((r.depenses for r in self.__rapports), Decimal("0.00"))
        return {
            "id": self.id,
            "nom": self.nom,
            "objectif": self.objectif,
            "budget": str(self.budget),
            "dateDebut": self.dateDebut.isoformat(),
            "dateFin": self.dateFin.isoformat(),
            "statut": self.statut,
            "demande_id": self.__demande_id,
            "nb_taches": len(self.__taches),
            "nb_rapports": len(self.__rapports),
            "total_depenses": str(total_depenses.quantize(Decimal("0.01"))),
            "taches": [t.to_dict() for t in self.__taches],
            "rapport": self.rapport.to_dict() if self.rapport else None,
            "rapports": [r.to_dict() for r in self.__rapports],
        }
