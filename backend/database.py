"""Gestion de la base de données SQLite et hydratation des modèles DigitalBoost."""

from contextlib import contextmanager
from datetime import date
from decimal import Decimal
from pathlib import Path
import sqlite3
from typing import Iterator, Optional

from models import Campagne, Client, Demande, Employe, RapportPerformance, Tache


DEFAULT_DB_PATH = Path(__file__).resolve().parent.parent / "database.db"


@contextmanager
def get_connection(db_path: Optional[str | Path] = None) -> Iterator[sqlite3.Connection]:
    """Ouvre, valide et ferme proprement une connexion SQLite avec clés étrangères."""
    chemin = str(db_path or DEFAULT_DB_PATH)
    conn = sqlite3.connect(chemin)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db(db_path: Optional[str | Path] = None, seed: bool = True) -> None:
    """Crée les tables SQLite si besoin et insère un jeu de démonstration initial."""
    with get_connection(db_path) as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS clients (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                nom TEXT NOT NULL,
                email TEXT NOT NULL UNIQUE,
                telephone TEXT NOT NULL,
                type TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS demandes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                description TEXT NOT NULL,
                date_demande TEXT NOT NULL,
                statut TEXT NOT NULL DEFAULT 'En attente',
                client_id INTEGER NOT NULL,
                FOREIGN KEY (client_id) REFERENCES clients(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS campagnes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                nom TEXT NOT NULL,
                objectif TEXT NOT NULL,
                budget TEXT NOT NULL,
                date_debut TEXT NOT NULL,
                date_fin TEXT NOT NULL,
                statut TEXT NOT NULL DEFAULT 'Plannifie',
                demande_id INTEGER UNIQUE,
                FOREIGN KEY (demande_id) REFERENCES demandes(id) ON DELETE SET NULL
            );

            CREATE TABLE IF NOT EXISTS employes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                nom TEXT NOT NULL,
                email TEXT NOT NULL UNIQUE,
                role TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS taches (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                titre TEXT NOT NULL,
                description TEXT NOT NULL,
                date_limite TEXT NOT NULL,
                statut TEXT NOT NULL DEFAULT 'In progress',
                campagne_id INTEGER NOT NULL,
                employe_id INTEGER,
                FOREIGN KEY (campagne_id) REFERENCES campagnes(id) ON DELETE CASCADE,
                FOREIGN KEY (employe_id) REFERENCES employes(id) ON DELETE SET NULL
            );

            CREATE TABLE IF NOT EXISTS rapports_performance (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                date_rapport TEXT NOT NULL,
                impressions INTEGER NOT NULL,
                clics INTEGER NOT NULL,
                conversions INTEGER NOT NULL,
                depenses TEXT NOT NULL,
                campagne_id INTEGER NOT NULL,
                FOREIGN KEY (campagne_id) REFERENCES campagnes(id) ON DELETE CASCADE
            );
            """
        )
        if seed:
            _seed_si_vide(conn)


def _seed_si_vide(conn: sqlite3.Connection) -> None:
    """Insère des données réalistes uniquement lors de la toute première création."""
    nb_clients = conn.execute("SELECT COUNT(*) FROM clients").fetchone()[0]
    nb_employes = conn.execute("SELECT COUNT(*) FROM employes").fetchone()[0]
    if nb_clients > 0 or nb_employes > 0:
        return

    clients_init = [
        ("Atlas Bio", "contact@atlasbio.ma", "0522489120", "PME"),
        ("NovaTech Solutions", "marketing@novatech.ma", "0537610455", "Startup"),
        ("Maison Kenza", "studio@maisonkenza.com", "0661239874", "Entreprise"),
        ("Fondation Espoir", "com@fondationespoir.org", "0524317780", "Association"),
    ]
    conn.executemany(
        "INSERT INTO clients (nom, email, telephone, type) VALUES (?, ?, ?, ?)",
        clients_init,
    )

    employes_init = [
        ("Salma Benali", "salma.benali@digitalboost.ma", "Traffic Manager"),
        ("Youssef Idrissi", "youssef.idrissi@digitalboost.ma", "Content Strategist"),
        ("Nadia Chraibi", "nadia.chraibi@digitalboost.ma", "Data & Performance Analyst"),
    ]
    conn.executemany(
        "INSERT INTO employes (nom, email, role) VALUES (?, ?, ?)",
        employes_init,
    )

    demandes_init = [
        ("Lancement gamme cosmétique bio sur Instagram & TikTok", "2026-11-10", "Convertie", 1),
        ("Campagne Google Search B2B pour logiciel ERP", "2026-11-24", "Convertie", 2),
        ("Refonte tunnel d'acquisition e-commerce hiver", "2026-12-08", "Acceptée", 3),
        ("Collecte de dons fin d'année sur Meta Ads", "2026-12-16", "En attente", 4),
    ]
    conn.executemany(
        "INSERT INTO demandes (description, date_demande, statut, client_id) VALUES (?, ?, ?, ?)",
        demandes_init,
    )

    campagnes_init = [
        ("Atlas Bio — Social Ads Hiver", "Générer 350 commandes e-commerce", "18000.00", "2026-11-15", "2027-01-15", "En cours", 1),
        ("NovaTech — Search B2B Maroc", "Obtenir 120 démos qualifiées", "24000.00", "2026-12-01", "2027-02-01", "En cours", 2),
        ("Maison Kenza — Pré-lancement", "Notoriété collection capsule", "12500.00", "2027-01-05", "2027-02-20", "Plannifie", None),
    ]
    conn.executemany(
        """
        INSERT INTO campagnes (nom, objectif, budget, date_debut, date_fin, statut, demande_id)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        campagnes_init,
    )

    taches_init = [
        ("Paramétrage Pixel & CAPI", "Configurer le suivi des conversions Meta", "2026-12-22", "Terminée", 1, 3),
        ("Production 6 Reels UGC", "Monter et sous-titrer les vidéos courtes", "2026-12-26", "In progress", 1, 2),
        ("Optimisation mots-clés Search", "Affiner les requêtes B2B à forte intention", "2026-12-24", "In progress", 2, 1),
        ("Audit page de destination", "Vérifier la vitesse mobile et le formulaire", "2026-12-30", "À faire", 2, 2),
        ("Plan média pré-lancement", "Définir audiences Lookalike et budget", "2027-01-03", "À faire", 3, 1),
    ]
    conn.executemany(
        """
        INSERT INTO taches (titre, description, date_limite, statut, campagne_id, employe_id)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        taches_init,
    )

    rapports_init = [
        ("2026-12-05", 84500, 2360, 142, "4850.00", 1),
        ("2026-12-18", 112000, 3420, 298, "6920.00", 1),
        ("2026-12-17", 46000, 1180, 54, "5400.00", 2),
    ]
    conn.executemany(
        """
        INSERT INTO rapports_performance (date_rapport, impressions, clics, conversions, depenses, campagne_id)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        rapports_init,
    )


# --- Fonctions d'hydratation SQLite -> Objets UML ---


def row_to_client(row: sqlite3.Row) -> Client:
    return Client(
        _id=row["id"],
        _nom=row["nom"],
        _email=row["email"],
        _telephone=row["telephone"],
        _type=row["type"],
    )


def row_to_employe(row: sqlite3.Row) -> Employe:
    return Employe(
        _id=row["id"],
        _nom=row["nom"],
        _email=row["email"],
        _role=row["role"],
    )


def row_to_demande(row: sqlite3.Row, client: Optional[Client] = None) -> Demande:
    return Demande(
        _id=row["id"],
        _description=row["description"],
        _dateDemande=date.fromisoformat(row["date_demande"]),
        _statut=row["statut"],
        _client=client,
    )


def row_to_tache(row: sqlite3.Row, employe: Optional[Employe] = None) -> Tache:
    return Tache(
        _id=row["id"],
        _titre=row["titre"],
        _description=row["description"],
        _dateLimite=date.fromisoformat(row["date_limite"]),
        _statut=row["statut"],
        _employe=employe,
    )


def row_to_rapport(row: sqlite3.Row) -> RapportPerformance:
    return RapportPerformance(
        _id=row["id"],
        _dateRapport=date.fromisoformat(row["date_rapport"]),
        _impressions=row["impressions"],
        _clics=row["clics"],
        _conversions=row["conversions"],
        _depenses=Decimal(row["depenses"]),
    )


def charger_employes_dict(conn: sqlite3.Connection) -> dict[int, Employe]:
    """Charge tous les employés et associe leurs tâches existantes."""
    rows_emp = conn.execute("SELECT * FROM employes ORDER BY id DESC").fetchall()
    employes = {r["id"]: row_to_employe(r) for r in rows_emp}
    rows_taches = conn.execute("SELECT * FROM taches WHERE employe_id IS NOT NULL").fetchall()
    for rt in rows_taches:
        emp = employes.get(rt["employe_id"])
        if emp:
            row_to_tache(rt, employe=emp)
    return employes


def charger_campagne(conn: sqlite3.Connection, row_camp: sqlite3.Row, employes: Optional[dict[int, Employe]] = None) -> Campagne:
    """Hydrate une campagne complète avec ses tâches et rapports de performance."""
    campagne = Campagne(
        _id=row_camp["id"],
        _nom=row_camp["nom"],
        _objectif=row_camp["objectif"],
        _budget=Decimal(row_camp["budget"]),
        _dateDebut=date.fromisoformat(row_camp["date_debut"]),
        _dateFin=date.fromisoformat(row_camp["date_fin"]),
        _statut=row_camp["statut"],
        _demande_id=row_camp["demande_id"],
    )
    if employes is None:
        employes = charger_employes_dict(conn)

    rows_taches = conn.execute(
        "SELECT * FROM taches WHERE campagne_id = ? ORDER BY date_limite ASC, id DESC",
        (campagne.id,),
    ).fetchall()
    for rt in rows_taches:
        emp = employes.get(rt["employe_id"]) if rt["employe_id"] else None
        tache = row_to_tache(rt, employe=emp)
        campagne.ajouterTache(tache)

    rows_rapports = conn.execute(
        "SELECT * FROM rapports_performance WHERE campagne_id = ? ORDER BY date_rapport ASC, id ASC",
        (campagne.id,),
    ).fetchall()
    for rr in rows_rapports:
        campagne.genererRapport(
            dateRapport=date.fromisoformat(rr["date_rapport"]),
            impressions=rr["impressions"],
            clics=rr["clics"],
            conversions=rr["conversions"],
            depenses=Decimal(rr["depenses"]),
            rapport_id=rr["id"],
        )

    return campagne
