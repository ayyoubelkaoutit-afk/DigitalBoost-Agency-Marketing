"""Connexion SQLite, schéma relationnel et hydratation simple des objets UML."""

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
    """Ouvre une connexion SQLite avec clés étrangères, commit/rollback et fermeture sûre."""
    conn = sqlite3.connect(str(db_path or DEFAULT_DB_PATH))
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
    """Crée les 6 tables SQLite si besoin et insère les données initiales."""
    with get_connection(db_path) as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS clients (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                nom TEXT NOT NULL, email TEXT NOT NULL UNIQUE,
                telephone TEXT NOT NULL, type TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS demandes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                description TEXT NOT NULL, date_demande TEXT NOT NULL,
                statut TEXT NOT NULL DEFAULT 'En attente', client_id INTEGER NOT NULL,
                FOREIGN KEY (client_id) REFERENCES clients(id) ON DELETE CASCADE
            );
            CREATE TABLE IF NOT EXISTS campagnes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                nom TEXT NOT NULL, objectif TEXT NOT NULL, budget TEXT NOT NULL,
                date_debut TEXT NOT NULL, date_fin TEXT NOT NULL,
                statut TEXT NOT NULL DEFAULT 'Plannifié', demande_id INTEGER UNIQUE,
                FOREIGN KEY (demande_id) REFERENCES demandes(id) ON DELETE SET NULL
            );
            CREATE TABLE IF NOT EXISTS employes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                nom TEXT NOT NULL, email TEXT NOT NULL UNIQUE, role TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS taches (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                titre TEXT NOT NULL, description TEXT NOT NULL, date_limite TEXT NOT NULL,
                statut TEXT NOT NULL DEFAULT 'À faire',
                campagne_id INTEGER NOT NULL, employe_id INTEGER,
                FOREIGN KEY (campagne_id) REFERENCES campagnes(id) ON DELETE CASCADE,
                FOREIGN KEY (employe_id) REFERENCES employes(id) ON DELETE SET NULL
            );
            CREATE TABLE IF NOT EXISTS rapports_performance (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                date_rapport TEXT NOT NULL, impressions INTEGER NOT NULL,
                clics INTEGER NOT NULL, conversions INTEGER NOT NULL,
                depenses TEXT NOT NULL, campagne_id INTEGER NOT NULL,
                FOREIGN KEY (campagne_id) REFERENCES campagnes(id) ON DELETE CASCADE
            );
            """
        )
        if seed:
            _seed_si_vide(conn)


def _seed_si_vide(conn: sqlite3.Connection) -> None:
    if conn.execute("SELECT COUNT(*) FROM clients").fetchone()[0] > 0:
        return
    if conn.execute("SELECT COUNT(*) FROM employes").fetchone()[0] > 0:
        return

    conn.executemany(
        "INSERT INTO clients (nom, email, telephone, type) VALUES (?, ?, ?, ?)",
        [
            ("Atlas Bio", "contact@atlasbio.ma", "0522489120", "Entreprise"),
            ("NovaTech Solutions", "marketing@novatech.ma", "0537610455", "Entreprise"),
            ("Maison Kenza", "studio@maisonkenza.com", "0661239874", "Entreprise"),
            ("Fondation Espoir", "com@fondationespoir.org", "0524317780", "Particulier"),
        ],
    )
    conn.executemany(
        "INSERT INTO employes (nom, email, role) VALUES (?, ?, ?)",
        [
            ("Salma Benali", "salma.benali@digitalboost.ma", "Traffic Manager"),
            ("Youssef Idrissi", "youssef.idrissi@digitalboost.ma", "Content Strategist"),
            ("Nadia Chraibi", "nadia.chraibi@digitalboost.ma", "Data & Performance Analyst"),
        ],
    )
    conn.executemany(
        "INSERT INTO demandes (description, date_demande, statut, client_id) VALUES (?, ?, ?, ?)",
        [
            ("Lancement gamme cosmétique bio sur Instagram & TikTok", "2026-11-10", "Acceptée", 1),
            ("Campagne Google Search B2B pour logiciel ERP", "2026-11-24", "Acceptée", 2),
            ("Refonte tunnel d'acquisition e-commerce hiver", "2026-12-08", "Acceptée", 3),
            ("Collecte de dons fin d'année sur Meta Ads", "2026-12-16", "En attente", 4),
        ],
    )
    conn.executemany(
        "INSERT INTO campagnes (nom, objectif, budget, date_debut, date_fin, statut, demande_id) VALUES (?, ?, ?, ?, ?, ?, ?)",
        [
            ("Atlas Bio — Social Ads Hiver", "Générer 350 commandes e-commerce", "18000.00", "2026-11-15", "2027-01-15", "En cours", 1),
            ("NovaTech — Search B2B Maroc", "Obtenir 120 démos qualifiées", "24000.00", "2026-12-01", "2027-02-01", "En cours", 2),
            ("Maison Kenza — Pré-lancement", "Notoriété collection capsule", "12500.00", "2027-01-05", "2027-02-20", "Plannifié", None),
        ],
    )
    conn.executemany(
        "INSERT INTO taches (titre, description, date_limite, statut, campagne_id, employe_id) VALUES (?, ?, ?, ?, ?, ?)",
        [
            ("Paramétrage Pixel & CAPI", "Configurer le suivi des conversions Meta", "2026-12-22", "Terminée", 1, 3),
            ("Production 6 Reels UGC", "Monter et sous-titrer les vidéos courtes", "2026-12-26", "En cours", 1, 2),
            ("Optimisation mots-clés Search", "Affiner les requêtes B2B à forte intention", "2026-12-24", "En cours", 2, 1),
            ("Audit page de destination", "Vérifier la vitesse mobile et le formulaire", "2026-12-30", "À faire", 2, 2),
            ("Plan média pré-lancement", "Définir audiences Lookalike et budget", "2027-01-03", "À faire", 3, 1),
        ],
    )
    conn.executemany(
        "INSERT INTO rapports_performance (date_rapport, impressions, clics, conversions, depenses, campagne_id) VALUES (?, ?, ?, ?, ?, ?)",
        [
            ("2026-12-05", 84500, 2360, 142, "4850.00", 1),
            ("2026-12-18", 112000, 3420, 298, "6920.00", 1),
            ("2026-12-17", 46000, 1180, 54, "5400.00", 2),
        ],
    )


# --- Hydratation SQLite -> Objets UML ---


def row_to_objet(modele: str, row: sqlite3.Row, ref=None):
    """Convertit une ligne SQLite en objet UML correspondant."""
    if modele == "client":
        return Client(row["id"], row["nom"], row["email"], row["telephone"], row["type"])
    if modele == "employe":
        return Employe(row["id"], row["nom"], row["email"], row["role"])
    if modele == "demande":
        return Demande(row["id"], row["description"], date.fromisoformat(row["date_demande"]), row["statut"], ref)
    if modele == "campagne":
        return Campagne(
            row["id"], row["nom"], row["objectif"], Decimal(row["budget"]),
            date.fromisoformat(row["date_debut"]), date.fromisoformat(row["date_fin"]),
            row["statut"], ref,
        )
    if modele == "tache":
        return Tache(row["id"], row["titre"], row["description"], date.fromisoformat(row["date_limite"]), row["statut"], ref)
    if modele == "rapport":
        return RapportPerformance(
            row["id"], date.fromisoformat(row["date_rapport"]), row["impressions"], row["clics"], row["conversions"], Decimal(row["depenses"]), ref
        )
    raise ValueError(f"Modèle inconnu : {modele}")


def charger_employes(conn: sqlite3.Connection) -> tuple[dict[int, Employe], list[Tache]]:
    """Charge les employés et leurs tâches assignées en une seule passe."""
    employes = {r["id"]: row_to_objet("employe", r) for r in conn.execute("SELECT * FROM employes ORDER BY id DESC")}
    taches = [
        row_to_objet("tache", rt, employes[rt["employe_id"]])
        for rt in conn.execute("SELECT * FROM taches WHERE employe_id IS NOT NULL ORDER BY date_limite ASC, id DESC")
        if rt["employe_id"] in employes
    ]
    return employes, taches


def charger_campagnes(
    conn: sqlite3.Connection,
    campagne_id: Optional[int] = None,
) -> tuple[list[Campagne], dict[int, Employe]]:
    """Charge les campagnes (avec demande liée), leurs tâches et leurs rapports sans requêtes N+1."""
    employes = {r["id"]: row_to_objet("employe", r) for r in conn.execute("SELECT * FROM employes ORDER BY id DESC")}
    clients = {r["id"]: row_to_objet("client", r) for r in conn.execute("SELECT * FROM clients")}
    demandes = {
        rd["id"]: row_to_objet("demande", rd, clients.get(rd["client_id"]))
        for rd in conn.execute("SELECT * FROM demandes")
    }
    sql_camp = "SELECT * FROM campagnes WHERE id = ?" if campagne_id is not None else "SELECT * FROM campagnes ORDER BY id DESC"
    params = (campagne_id,) if campagne_id is not None else ()

    campagnes = {
        rc["id"]: row_to_objet("campagne", rc, demandes.get(rc["demande_id"]))
        for rc in conn.execute(sql_camp, params)
    }
    if not campagnes:
        return [], employes

    filtre = "WHERE campagne_id = ?" if campagne_id is not None else ""
    for rt in conn.execute(f"SELECT * FROM taches {filtre} ORDER BY date_limite ASC, id DESC", params):
        if rt["campagne_id"] in campagnes:
            campagnes[rt["campagne_id"]].ajouterTache(row_to_objet("tache", rt, employes.get(rt["employe_id"])))

    for rr in conn.execute(f"SELECT * FROM rapports_performance {filtre} ORDER BY date_rapport ASC, id ASC", params):
        if rr["campagne_id"] in campagnes:
            campagnes[rr["campagne_id"]].genererRapport(
                date.fromisoformat(rr["date_rapport"]), rr["impressions"], rr["clics"],
                rr["conversions"], Decimal(rr["depenses"]), rapport_id=rr["id"],
            )

    return list(campagnes.values()), employes
