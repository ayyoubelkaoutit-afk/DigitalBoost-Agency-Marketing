"""Routes API REST Flask 3 : les classes UML décident, Flask transmet."""

from datetime import date
from decimal import Decimal, InvalidOperation
import sqlite3

from flask import Blueprint, current_app, jsonify, request

from database import (
    charger_campagne,
    charger_employes_dict,
    get_connection,
    row_to_client,
    row_to_demande,
    row_to_employe,
    row_to_rapport,
    row_to_tache,
)
from models import (
    Campagne,
    Client,
    Employe,
    STATUTS_CAMPAGNE_VALIDES,
    STATUTS_DEMANDE_VALIDES,
    STATUTS_TACHE_VALIDES,
    TYPES_CLIENT_VALIDES,
    Tache,
)


api_bp = Blueprint("api", __name__, url_prefix="/api")


# --- Helpers de lecture sécurisée des entrées ---


def _db_path() -> str:
    return current_app.config["DATABASE"]


def _lire_json() -> dict:
    """Lit le corps JSON de manière sécurisée et garantit un dictionnaire."""
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise ValueError("Corps JSON invalide ou manquant.")
    return data


def _parser_date(valeur, nom_champ: str) -> date:
    """Convertit une chaîne ISO (AAAA-MM-JJ) en objet date."""
    if not isinstance(valeur, str) or not valeur.strip():
        raise ValueError(f"{nom_champ} doit être une date au format AAAA-MM-JJ.")
    try:
        return date.fromisoformat(valeur.strip())
    except ValueError as err:
        raise ValueError(f"Format de date invalide pour {nom_champ} (attendu AAAA-MM-JJ).") from err


def _parser_decimal(valeur, nom_champ: str) -> Decimal:
    """Convertit un nombre ou texte en Decimal strict (jamais bool ou float imprécis)."""
    if isinstance(valeur, bool) or valeur is None or str(valeur).strip() == "":
        raise ValueError(f"{nom_champ} doit être un montant décimal valide.")
    try:
        return Decimal(str(valeur).strip())
    except InvalidOperation as err:
        raise ValueError(f"Valeur décimale invalide pour {nom_champ}.") from err


def _parser_int(valeur, nom_champ: str) -> int:
    """Convertit une entrée en entier sans accepter les booléens."""
    if isinstance(valeur, bool) or valeur is None or str(valeur).strip() == "":
        raise ValueError(f"{nom_champ} doit être un entier valide.")
    try:
        if isinstance(valeur, float) and not valeur.is_integer():
            raise ValueError(f"{nom_champ} doit être un entier.")
        return int(str(valeur).strip())
    except ValueError as err:
        raise ValueError(f"Valeur entière invalide pour {nom_champ}.") from err


def _erreur(message: str, code: int = 400):
    return jsonify({"erreur": message}), code


# --- Référentiels & Tableau de bord ---


@api_bp.get("/options")
def obtenir_options():
    """Expose les valeurs autorisées des statuts et types au frontend."""
    return jsonify(
        {
            "types_client": list(TYPES_CLIENT_VALIDES),
            "statuts_demande": list(STATUTS_DEMANDE_VALIDES),
            "statuts_campagne": list(STATUTS_CAMPAGNE_VALIDES),
            "statuts_tache": list(STATUTS_TACHE_VALIDES),
        }
    ), 200


@api_bp.get("/dashboard")
def obtenir_dashboard():
    """Agrège les indicateurs clés à partir des objets métiers."""
    with get_connection(_db_path()) as conn:
        clients = [row_to_client(r) for r in conn.execute("SELECT * FROM clients").fetchall()]
        employes = charger_employes_dict(conn)

        demandes_rows = conn.execute("SELECT * FROM demandes ORDER BY date_demande DESC, id DESC").fetchall()
        clients_par_id = {c.id: c for c in clients}
        demandes = [row_to_demande(r, clients_par_id.get(r["client_id"])) for r in demandes_rows]

        campagnes_rows = conn.execute("SELECT * FROM campagnes ORDER BY id DESC").fetchall()
        campagnes = [charger_campagne(conn, rc, employes) for rc in campagnes_rows]

    toutes_taches = [t for c in campagnes for t in c.taches]
    tous_rapports = [r for c in campagnes for r in c.rapports]

    budget_total = sum((c.budget for c in campagnes), Decimal("0.00"))
    depenses_totales = sum((r.depenses for r in tous_rapports), Decimal("0.00"))
    total_impressions = sum(r.impressions for r in tous_rapports)
    total_clics = sum(r.clics for r in tous_rapports)
    total_conversions = sum(r.conversions for r in tous_rapports)

    taux_conversion_moyen = (
        round((total_conversions / total_clics) * 100, 2) if total_clics > 0 else 0.0
    )

    return jsonify(
        {
            "kpis": {
                "nb_clients": len(clients),
                "nb_demandes": len(demandes),
                "nb_demandes_attente": sum(1 for d in demandes if d.statut == "En attente"),
                "nb_campagnes": len(campagnes),
                "nb_campagnes_actives": sum(1 for c in campagnes if c.statut == "En cours"),
                "nb_employes": len(employes),
                "nb_taches": len(toutes_taches),
                "nb_taches_terminees": sum(1 for t in toutes_taches if t.statut == "Terminée"),
                "budget_total": str(budget_total.quantize(Decimal("0.01"))),
                "depenses_totales": str(depenses_totales.quantize(Decimal("0.01"))),
                "total_impressions": total_impressions,
                "total_clics": total_clics,
                "total_conversions": total_conversions,
                "taux_conversion_moyen": f"{taux_conversion_moyen:.2f}",
            },
            "demandes_recentes": [d.to_dict() for d in demandes[:5]],
            "campagnes_resume": [c.to_dict() for c in campagnes[:5]],
            "derniers_rapports": [
                {**c.rapport.to_dict(), "campagne_id": c.id, "campagne_nom": c.nom, "budget": str(c.budget)}
                for c in campagnes
                if c.rapport is not None
            ],
        }
    ), 200


# --- Clients ---


@api_bp.get("/clients")
def lister_clients():
    with get_connection(_db_path()) as conn:
        rows = conn.execute("SELECT * FROM clients ORDER BY id DESC").fetchall()
        demandes_rows = conn.execute("SELECT * FROM demandes").fetchall()
        clients = {r["id"]: row_to_client(r) for r in rows}
        for rd in demandes_rows:
            c = clients.get(rd["client_id"])
            if c:
                row_to_demande(rd, client=c)
        return jsonify([c.to_dict() for c in clients.values()]), 200


@api_bp.get("/clients/<int:client_id>")
def obtenir_client(client_id: int):
    with get_connection(_db_path()) as conn:
        row = conn.execute("SELECT * FROM clients WHERE id = ?", (client_id,)).fetchone()
        if not row:
            return _erreur("Client introuvable.", 404)
        client = row_to_client(row)
        demandes_rows = conn.execute("SELECT * FROM demandes WHERE client_id = ?", (client_id,)).fetchall()
        for rd in demandes_rows:
            row_to_demande(rd, client=client)
        data = client.to_dict()
        data["demandes"] = [d.to_dict() for d in client.demandes]
        return jsonify(data), 200


@api_bp.post("/clients")
def creer_client():
    try:
        data = _lire_json()
        # L'objet Client valide toutes les règles avant l'écriture en base
        client_valide = Client(
            _id=1,
            _nom=data.get("nom", ""),
            _email=data.get("email", ""),
            _telephone=data.get("telephone", ""),
            _type=data.get("type", ""),
        )
        with get_connection(_db_path()) as conn:
            cur = conn.execute(
                "INSERT INTO clients (nom, email, telephone, type) VALUES (?, ?, ?, ?)",
                (client_valide.nom, client_valide.email, client_valide.telephone, client_valide.type),
            )
            nouveau = conn.execute("SELECT * FROM clients WHERE id = ?", (cur.lastrowid,)).fetchone()
        return jsonify(row_to_client(nouveau).to_dict()), 201
    except (ValueError, TypeError) as err:
        return _erreur(str(err), 400)
    except sqlite3.IntegrityError:
        return _erreur("Un client avec cette adresse e-mail existe déjà.", 400)


@api_bp.put("/clients/<int:client_id>")
def modifier_client(client_id: int):
    try:
        data = _lire_json()
        champs_autorises = {k: data[k] for k in ("nom", "email", "telephone", "type") if k in data}
        with get_connection(_db_path()) as conn:
            row = conn.execute("SELECT * FROM clients WHERE id = ?", (client_id,)).fetchone()
            if not row:
                return _erreur("Client introuvable.", 404)
            client = row_to_client(row)
            client.modifierInformation(champs_autorises)
            conn.execute(
                "UPDATE clients SET nom = ?, email = ?, telephone = ?, type = ? WHERE id = ?",
                (client.nom, client.email, client.telephone, client.type, client.id),
            )
        return jsonify(client.to_dict()), 200
    except (ValueError, TypeError) as err:
        return _erreur(str(err), 400)
    except sqlite3.IntegrityError:
        return _erreur("Cette adresse e-mail est déjà utilisée.", 400)


@api_bp.delete("/clients/<int:client_id>")
def supprimer_client(client_id: int):
    with get_connection(_db_path()) as conn:
        cur = conn.execute("DELETE FROM clients WHERE id = ?", (client_id,))
        if cur.rowcount == 0:
            return _erreur("Client introuvable.", 404)
    return jsonify({"message": "Client supprimé avec succès."}), 200


# --- Demandes ---


@api_bp.get("/demandes")
def lister_demandes():
    with get_connection(_db_path()) as conn:
        clients = {r["id"]: row_to_client(r) for r in conn.execute("SELECT * FROM clients").fetchall()}
        campagnes_par_demande = {
            r["demande_id"]: r["id"]
            for r in conn.execute("SELECT id, demande_id FROM campagnes WHERE demande_id IS NOT NULL").fetchall()
        }
        rows = conn.execute("SELECT * FROM demandes ORDER BY date_demande DESC, id DESC").fetchall()
        resultat = []
        for rd in rows:
            demande = row_to_demande(rd, clients.get(rd["client_id"]))
            item = demande.to_dict()
            item["campagne_id"] = campagnes_par_demande.get(demande.id)
            resultat.append(item)
        return jsonify(resultat), 200


@api_bp.post("/demandes")
def creer_demande():
    try:
        data = _lire_json()
        client_id = _parser_int(data.get("client_id"), "client_id")
        date_dem = _parser_date(data.get("dateDemande"), "dateDemande")
        description = data.get("description", "")

        with get_connection(_db_path()) as conn:
            row_client = conn.execute("SELECT * FROM clients WHERE id = ?", (client_id,)).fetchone()
            if not row_client:
                return _erreur("Client introuvable.", 404)
            client = row_to_client(row_client)
            demande = client.creerDemande(description=description, dateDemande=date_dem)
            if "statut" in data and str(data["statut"]).strip():
                demande.changerStatut(data["statut"])

            cur = conn.execute(
                "INSERT INTO demandes (description, date_demande, statut, client_id) VALUES (?, ?, ?, ?)",
                (demande.description, demande.dateDemande.isoformat(), demande.statut, client.id),
            )
            row_nouvelle = conn.execute("SELECT * FROM demandes WHERE id = ?", (cur.lastrowid,)).fetchone()
            return jsonify(row_to_demande(row_nouvelle, client=client).to_dict()), 201
    except (ValueError, TypeError) as err:
        return _erreur(str(err), 400)


@api_bp.put("/demandes/<int:demande_id>")
def modifier_demande(demande_id: int):
    try:
        data = _lire_json()
        with get_connection(_db_path()) as conn:
            row = conn.execute("SELECT * FROM demandes WHERE id = ?", (demande_id,)).fetchone()
            if not row:
                return _erreur("Demande introuvable.", 404)
            row_client = conn.execute("SELECT * FROM clients WHERE id = ?", (row["client_id"],)).fetchone()
            demande = row_to_demande(row, client=row_to_client(row_client) if row_client else None)
            if "description" in data:
                demande.description = data["description"]
            if "dateDemande" in data:
                demande.dateDemande = _parser_date(data["dateDemande"], "dateDemande")
            if "statut" in data:
                demande.changerStatut(data["statut"])
            conn.execute(
                "UPDATE demandes SET description = ?, date_demande = ?, statut = ? WHERE id = ?",
                (demande.description, demande.dateDemande.isoformat(), demande.statut, demande.id),
            )
            return jsonify(demande.to_dict()), 200
    except (ValueError, TypeError) as err:
        return _erreur(str(err), 400)


@api_bp.patch("/demandes/<int:demande_id>/statut")
def changer_statut_demande(demande_id: int):
    try:
        data = _lire_json()
        with get_connection(_db_path()) as conn:
            row = conn.execute("SELECT * FROM demandes WHERE id = ?", (demande_id,)).fetchone()
            if not row:
                return _erreur("Demande introuvable.", 404)
            row_client = conn.execute("SELECT * FROM clients WHERE id = ?", (row["client_id"],)).fetchone()
            client = row_to_client(row_client) if row_client else None
            demande = row_to_demande(row, client=client)
            demande.changerStatut(data.get("statut", ""))
            conn.execute("UPDATE demandes SET statut = ? WHERE id = ?", (demande.statut, demande.id))
            return jsonify(demande.to_dict()), 200
    except (ValueError, TypeError) as err:
        return _erreur(str(err), 400)


@api_bp.post("/demandes/<int:demande_id>/campagne")
def convertir_demande_en_campagne(demande_id: int):
    """Réalise la relation UML : Demande '1' --> '0..1' Campagne : donne lieu a."""
    try:
        data = _lire_json()
        with get_connection(_db_path()) as conn:
            row_dem = conn.execute("SELECT * FROM demandes WHERE id = ?", (demande_id,)).fetchone()
            if not row_dem:
                return _erreur("Demande introuvable.", 404)
            deja = conn.execute("SELECT id FROM campagnes WHERE demande_id = ?", (demande_id,)).fetchone()
            if deja:
                return _erreur("Cette demande a déjà donné lieu à une campagne.", 400)

            row_client = conn.execute("SELECT * FROM clients WHERE id = ?", (row_dem["client_id"],)).fetchone()
            demande = row_to_demande(row_dem, row_to_client(row_client) if row_client else None)

            campagne_valide = Campagne(
                _id=1,
                _nom=data.get("nom", ""),
                _objectif=data.get("objectif", demande.description),
                _budget=_parser_decimal(data.get("budget"), "budget"),
                _dateDebut=_parser_date(data.get("dateDebut"), "dateDebut"),
                _dateFin=_parser_date(data.get("dateFin"), "dateFin"),
                _statut=data.get("statut", "Plannifie") or "Plannifie",
                _demande_id=demande.id,
            )
            demande.associer_campagne(campagne_valide)

            cur = conn.execute(
                """
                INSERT INTO campagnes (nom, objectif, budget, date_debut, date_fin, statut, demande_id)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    campagne_valide.nom,
                    campagne_valide.objectif,
                    str(campagne_valide.budget),
                    campagne_valide.dateDebut.isoformat(),
                    campagne_valide.dateFin.isoformat(),
                    campagne_valide.statut,
                    demande.id,
                ),
            )
            conn.execute("UPDATE demandes SET statut = ? WHERE id = ?", (demande.statut, demande.id))
            row_camp = conn.execute("SELECT * FROM campagnes WHERE id = ?", (cur.lastrowid,)).fetchone()
            return jsonify(charger_campagne(conn, row_camp).to_dict()), 201
    except (ValueError, TypeError) as err:
        return _erreur(str(err), 400)


@api_bp.delete("/demandes/<int:demande_id>")
def supprimer_demande(demande_id: int):
    with get_connection(_db_path()) as conn:
        cur = conn.execute("DELETE FROM demandes WHERE id = ?", (demande_id,))
        if cur.rowcount == 0:
            return _erreur("Demande introuvable.", 404)
    return jsonify({"message": "Demande supprimée avec succès."}), 200


# --- Campagnes ---


@api_bp.get("/campagnes")
def lister_campagnes():
    with get_connection(_db_path()) as conn:
        employes = charger_employes_dict(conn)
        rows = conn.execute("SELECT * FROM campagnes ORDER BY id DESC").fetchall()
        return jsonify([charger_campagne(conn, r, employes).to_dict() for r in rows]), 200


@api_bp.get("/campagnes/<int:campagne_id>")
def obtenir_campagne(campagne_id: int):
    with get_connection(_db_path()) as conn:
        row = conn.execute("SELECT * FROM campagnes WHERE id = ?", (campagne_id,)).fetchone()
        if not row:
            return _erreur("Campagne introuvable.", 404)
        return jsonify(charger_campagne(conn, row).to_dict()), 200


@api_bp.post("/campagnes")
def creer_campagne():
    try:
        data = _lire_json()
        demande_id = (
            _parser_int(data["demande_id"], "demande_id")
            if data.get("demande_id") not in (None, "")
            else None
        )
        campagne_valide = Campagne(
            _id=1,
            _nom=data.get("nom", ""),
            _objectif=data.get("objectif", ""),
            _budget=_parser_decimal(data.get("budget"), "budget"),
            _dateDebut=_parser_date(data.get("dateDebut"), "dateDebut"),
            _dateFin=_parser_date(data.get("dateFin"), "dateFin"),
            _statut=data.get("statut", "Plannifie") or "Plannifie",
            _demande_id=demande_id,
        )
        with get_connection(_db_path()) as conn:
            if demande_id is not None:
                row_dem = conn.execute("SELECT * FROM demandes WHERE id = ?", (demande_id,)).fetchone()
                if not row_dem:
                    return _erreur("Demande associée introuvable.", 404)
                deja = conn.execute("SELECT id FROM campagnes WHERE demande_id = ?", (demande_id,)).fetchone()
                if deja:
                    return _erreur("Cette demande est déjà liée à une autre campagne.", 400)

            cur = conn.execute(
                """
                INSERT INTO campagnes (nom, objectif, budget, date_debut, date_fin, statut, demande_id)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    campagne_valide.nom,
                    campagne_valide.objectif,
                    str(campagne_valide.budget),
                    campagne_valide.dateDebut.isoformat(),
                    campagne_valide.dateFin.isoformat(),
                    campagne_valide.statut,
                    demande_id,
                ),
            )
            if demande_id is not None:
                conn.execute("UPDATE demandes SET statut = 'Convertie' WHERE id = ?", (demande_id,))
            row = conn.execute("SELECT * FROM campagnes WHERE id = ?", (cur.lastrowid,)).fetchone()
            return jsonify(charger_campagne(conn, row).to_dict()), 201
    except (ValueError, TypeError) as err:
        return _erreur(str(err), 400)


@api_bp.put("/campagnes/<int:campagne_id>")
def modifier_campagne(campagne_id: int):
    try:
        data = _lire_json()
        with get_connection(_db_path()) as conn:
            row = conn.execute("SELECT * FROM campagnes WHERE id = ?", (campagne_id,)).fetchone()
            if not row:
                return _erreur("Campagne introuvable.", 404)
            campagne = charger_campagne(conn, row)
            if "nom" in data:
                campagne.nom = data["nom"]
            if "objectif" in data:
                campagne.objectif = data["objectif"]
            if "budget" in data:
                campagne.budget = _parser_decimal(data["budget"], "budget")
            nouvelle_debut = _parser_date(data["dateDebut"], "dateDebut") if "dateDebut" in data else campagne.dateDebut
            nouvelle_fin = _parser_date(data["dateFin"], "dateFin") if "dateFin" in data else campagne.dateFin
            campagne.replanifier(nouvelle_debut, nouvelle_fin)
            if "statut" in data:
                campagne.changerStatut(data["statut"])

            conn.execute(
                """
                UPDATE campagnes
                SET nom = ?, objectif = ?, budget = ?, date_debut = ?, date_fin = ?, statut = ?
                WHERE id = ?
                """,
                (
                    campagne.nom,
                    campagne.objectif,
                    str(campagne.budget),
                    campagne.dateDebut.isoformat(),
                    campagne.dateFin.isoformat(),
                    campagne.statut,
                    campagne.id,
                ),
            )
            return jsonify(campagne.to_dict()), 200
    except (ValueError, TypeError) as err:
        return _erreur(str(err), 400)


@api_bp.patch("/campagnes/<int:campagne_id>/statut")
def changer_statut_campagne(campagne_id: int):
    try:
        data = _lire_json()
        with get_connection(_db_path()) as conn:
            row = conn.execute("SELECT * FROM campagnes WHERE id = ?", (campagne_id,)).fetchone()
            if not row:
                return _erreur("Campagne introuvable.", 404)
            campagne = charger_campagne(conn, row)
            campagne.changerStatut(data.get("statut", ""))
            conn.execute("UPDATE campagnes SET statut = ? WHERE id = ?", (campagne.statut, campagne.id))
            return jsonify(campagne.to_dict()), 200
    except (ValueError, TypeError) as err:
        return _erreur(str(err), 400)


@api_bp.delete("/campagnes/<int:campagne_id>")
def supprimer_campagne(campagne_id: int):
    with get_connection(_db_path()) as conn:
        cur = conn.execute("DELETE FROM campagnes WHERE id = ?", (campagne_id,))
        if cur.rowcount == 0:
            return _erreur("Campagne introuvable.", 404)
    return jsonify({"message": "Campagne supprimée avec succès."}), 200


# --- Employés ---


@api_bp.get("/employes")
def lister_employes():
    with get_connection(_db_path()) as conn:
        employes = charger_employes_dict(conn)
        resultat = []
        for emp in employes.values():
            d = emp.to_dict()
            d["taches"] = [t.to_dict() for t in emp.getTacheAssociee()]
            resultat.append(d)
        return jsonify(resultat), 200


@api_bp.get("/employes/<int:employe_id>")
def obtenir_employe(employe_id: int):
    with get_connection(_db_path()) as conn:
        employes = charger_employes_dict(conn)
        emp = employes.get(employe_id)
        if not emp:
            return _erreur("Employé introuvable.", 404)
        data = emp.to_dict()
        data["taches"] = [t.to_dict() for t in emp.getTacheAssociee()]
        return jsonify(data), 200


@api_bp.post("/employes")
def creer_employe():
    try:
        data = _lire_json()
        emp_valide = Employe(
            _id=1,
            _nom=data.get("nom", ""),
            _email=data.get("email", ""),
            _role=data.get("role", ""),
        )
        with get_connection(_db_path()) as conn:
            cur = conn.execute(
                "INSERT INTO employes (nom, email, role) VALUES (?, ?, ?)",
                (emp_valide.nom, emp_valide.email, emp_valide.role),
            )
            row = conn.execute("SELECT * FROM employes WHERE id = ?", (cur.lastrowid,)).fetchone()
        return jsonify(row_to_employe(row).to_dict()), 201
    except (ValueError, TypeError) as err:
        return _erreur(str(err), 400)
    except sqlite3.IntegrityError:
        return _erreur("Un employé avec cette adresse e-mail existe déjà.", 400)


@api_bp.put("/employes/<int:employe_id>")
def modifier_employe(employe_id: int):
    try:
        data = _lire_json()
        champs = {k: data[k] for k in ("nom", "email", "role") if k in data}
        with get_connection(_db_path()) as conn:
            row = conn.execute("SELECT * FROM employes WHERE id = ?", (employe_id,)).fetchone()
            if not row:
                return _erreur("Employé introuvable.", 404)
            emp = row_to_employe(row)
            emp.modifierInformation(champs)
            conn.execute(
                "UPDATE employes SET nom = ?, email = ?, role = ? WHERE id = ?",
                (emp.nom, emp.email, emp.role, emp.id),
            )
        return jsonify(emp.to_dict()), 200
    except (ValueError, TypeError) as err:
        return _erreur(str(err), 400)
    except sqlite3.IntegrityError:
        return _erreur("Cette adresse e-mail est déjà utilisée.", 400)


@api_bp.delete("/employes/<int:employe_id>")
def supprimer_employe(employe_id: int):
    with get_connection(_db_path()) as conn:
        cur = conn.execute("DELETE FROM employes WHERE id = ?", (employe_id,))
        if cur.rowcount == 0:
            return _erreur("Employé introuvable.", 404)
    return jsonify({"message": "Employé supprimé avec succès."}), 200


# --- Tâches ---


@api_bp.get("/taches")
def lister_taches():
    with get_connection(_db_path()) as conn:
        employes = charger_employes_dict(conn)
        campagnes_noms = {
            r["id"]: r["nom"] for r in conn.execute("SELECT id, nom FROM campagnes").fetchall()
        }
        rows = conn.execute("SELECT * FROM taches ORDER BY date_limite ASC, id DESC").fetchall()
        resultat = []
        for rt in rows:
            emp = employes.get(rt["employe_id"]) if rt["employe_id"] else None
            tache = row_to_tache(rt, employe=emp)
            item = tache.to_dict()
            item["campagne_id"] = rt["campagne_id"]
            item["campagne_nom"] = campagnes_noms.get(rt["campagne_id"], "")
            resultat.append(item)
        return jsonify(resultat), 200


@api_bp.post("/taches")
@api_bp.post("/campagnes/<int:campagne_id>/taches")
def creer_tache(campagne_id: int | None = None):
    try:
        data = _lire_json()
        cid = campagne_id if campagne_id is not None else _parser_int(data.get("campagne_id"), "campagne_id")
        employe_id = (
            _parser_int(data["employe_id"], "employe_id")
            if data.get("employe_id") not in (None, "")
            else None
        )
        with get_connection(_db_path()) as conn:
            row_camp = conn.execute("SELECT * FROM campagnes WHERE id = ?", (cid,)).fetchone()
            if not row_camp:
                return _erreur("Campagne introuvable.", 404)
            employes = charger_employes_dict(conn)
            campagne = charger_campagne(conn, row_camp, employes)

            emp = None
            if employe_id is not None:
                emp = employes.get(employe_id)
                if not emp:
                    return _erreur("Employé introuvable.", 404)

            prochain_tmp = max((t.id for t in campagne.taches), default=0) + 1
            tache = Tache(
                _id=prochain_tmp,
                _titre=data.get("titre", ""),
                _description=data.get("description", ""),
                _dateLimite=_parser_date(data.get("dateLimite"), "dateLimite"),
                _statut=data.get("statut", "In progress") or "In progress",
                _employe=emp,
            )
            campagne.ajouterTache(tache)

            cur = conn.execute(
                """
                INSERT INTO taches (titre, description, date_limite, statut, campagne_id, employe_id)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    tache.titre,
                    tache.description,
                    tache.dateLimite.isoformat(),
                    tache.statut,
                    campagne.id,
                    emp.id if emp else None,
                ),
            )
            row_new = conn.execute("SELECT * FROM taches WHERE id = ?", (cur.lastrowid,)).fetchone()
            item = row_to_tache(row_new, employe=emp).to_dict()
            item["campagne_id"] = campagne.id
            item["campagne_nom"] = campagne.nom
            return jsonify(item), 201
    except (ValueError, TypeError) as err:
        return _erreur(str(err), 400)


@api_bp.put("/taches/<int:tache_id>")
def modifier_tache(tache_id: int):
    try:
        data = _lire_json()
        with get_connection(_db_path()) as conn:
            row = conn.execute("SELECT * FROM taches WHERE id = ?", (tache_id,)).fetchone()
            if not row:
                return _erreur("Tâche introuvable.", 404)
            employes = charger_employes_dict(conn)
            emp = employes.get(row["employe_id"]) if row["employe_id"] else None
            tache = row_to_tache(row, employe=emp)
            if "titre" in data:
                tache.titre = data["titre"]
            if "description" in data:
                tache.description = data["description"]
            if "dateLimite" in data:
                tache.dateLimite = _parser_date(data["dateLimite"], "dateLimite")
            if "statut" in data:
                tache.changerStatut(data["statut"])
            if "employe_id" in data and data["employe_id"] not in (None, ""):
                nouvel_emp = employes.get(_parser_int(data["employe_id"], "employe_id"))
                if not nouvel_emp:
                    return _erreur("Employé introuvable.", 404)
                tache.assigner(nouvel_emp)
            conn.execute(
                """
                UPDATE taches
                SET titre = ?, description = ?, date_limite = ?, statut = ?, employe_id = ?
                WHERE id = ?
                """,
                (
                    tache.titre,
                    tache.description,
                    tache.dateLimite.isoformat(),
                    tache.statut,
                    tache.employe.id if tache.employe else None,
                    tache.id,
                ),
            )
            item = tache.to_dict()
            item["campagne_id"] = row["campagne_id"]
            return jsonify(item), 200
    except (ValueError, TypeError) as err:
        return _erreur(str(err), 400)


@api_bp.patch("/taches/<int:tache_id>/statut")
def changer_statut_tache(tache_id: int):
    try:
        data = _lire_json()
        with get_connection(_db_path()) as conn:
            row = conn.execute("SELECT * FROM taches WHERE id = ?", (tache_id,)).fetchone()
            if not row:
                return _erreur("Tâche introuvable.", 404)
            employes = charger_employes_dict(conn)
            emp = employes.get(row["employe_id"]) if row["employe_id"] else None
            tache = row_to_tache(row, employe=emp)
            tache.changerStatut(data.get("statut", ""))
            conn.execute("UPDATE taches SET statut = ? WHERE id = ?", (tache.statut, tache.id))
            item = tache.to_dict()
            item["campagne_id"] = row["campagne_id"]
            return jsonify(item), 200
    except (ValueError, TypeError) as err:
        return _erreur(str(err), 400)


@api_bp.patch("/taches/<int:tache_id>/assigner")
def assigner_tache(tache_id: int):
    try:
        data = _lire_json()
        employe_id = _parser_int(data.get("employe_id"), "employe_id")
        with get_connection(_db_path()) as conn:
            row = conn.execute("SELECT * FROM taches WHERE id = ?", (tache_id,)).fetchone()
            if not row:
                return _erreur("Tâche introuvable.", 404)
            employes = charger_employes_dict(conn)
            emp = employes.get(employe_id)
            if not emp:
                return _erreur("Employé introuvable.", 404)
            ancien_emp = employes.get(row["employe_id"]) if row["employe_id"] else None
            tache = row_to_tache(row, employe=ancien_emp)
            tache.assigner(emp)
            conn.execute("UPDATE taches SET employe_id = ? WHERE id = ?", (emp.id, tache.id))
            item = tache.to_dict()
            item["campagne_id"] = row["campagne_id"]
            return jsonify(item), 200
    except (ValueError, TypeError) as err:
        return _erreur(str(err), 400)


@api_bp.delete("/taches/<int:tache_id>")
def supprimer_tache(tache_id: int):
    with get_connection(_db_path()) as conn:
        cur = conn.execute("DELETE FROM taches WHERE id = ?", (tache_id,))
        if cur.rowcount == 0:
            return _erreur("Tâche introuvable.", 404)
    return jsonify({"message": "Tâche supprimée avec succès."}), 200


# --- Rapports de performance ---


@api_bp.get("/rapports")
def lister_rapports():
    with get_connection(_db_path()) as conn:
        campagnes = {
            r["id"]: {"nom": r["nom"], "budget": r["budget"]}
            for r in conn.execute("SELECT id, nom, budget FROM campagnes").fetchall()
        }
        rows = conn.execute("SELECT * FROM rapports_performance ORDER BY date_rapport DESC, id DESC").fetchall()
        resultat = []
        for rr in rows:
            rapport = row_to_rapport(rr)
            info_camp = campagnes.get(rr["campagne_id"], {"nom": "", "budget": "0.00"})
            item = rapport.to_dict()
            item["campagne_id"] = rr["campagne_id"]
            item["campagne_nom"] = info_camp["nom"]
            item["budget"] = info_camp["budget"]
            resultat.append(item)
        return jsonify(resultat), 200


@api_bp.post("/rapports")
@api_bp.post("/campagnes/<int:campagne_id>/rapports")
def creer_rapport(campagne_id: int | None = None):
    try:
        data = _lire_json()
        cid = campagne_id if campagne_id is not None else _parser_int(data.get("campagne_id"), "campagne_id")
        with get_connection(_db_path()) as conn:
            row_camp = conn.execute("SELECT * FROM campagnes WHERE id = ?", (cid,)).fetchone()
            if not row_camp:
                return _erreur("Campagne introuvable.", 404)
            campagne = charger_campagne(conn, row_camp)
            rapport = campagne.genererRapport(
                dateRapport=_parser_date(data.get("dateRapport"), "dateRapport"),
                impressions=_parser_int(data.get("impressions"), "impressions"),
                clics=_parser_int(data.get("clics"), "clics"),
                conversions=_parser_int(data.get("conversions"), "conversions"),
                depenses=_parser_decimal(data.get("depenses"), "depenses"),
            )
            cur = conn.execute(
                """
                INSERT INTO rapports_performance (date_rapport, impressions, clics, conversions, depenses, campagne_id)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    rapport.dateRapport.isoformat(),
                    rapport.impressions,
                    rapport.clics,
                    rapport.conversions,
                    str(rapport.depenses),
                    campagne.id,
                ),
            )
            row_new = conn.execute("SELECT * FROM rapports_performance WHERE id = ?", (cur.lastrowid,)).fetchone()
            item = row_to_rapport(row_new).to_dict()
            item["campagne_id"] = campagne.id
            item["campagne_nom"] = campagne.nom
            item["budget"] = str(campagne.budget)
            return jsonify(item), 201
    except (ValueError, TypeError) as err:
        return _erreur(str(err), 400)


@api_bp.delete("/rapports/<int:rapport_id>")
def supprimer_rapport(rapport_id: int):
    with get_connection(_db_path()) as conn:
        cur = conn.execute("DELETE FROM rapports_performance WHERE id = ?", (rapport_id,))
        if cur.rowcount == 0:
            return _erreur("Rapport introuvable.", 404)
    return jsonify({"message": "Rapport supprimé avec succès."}), 200
