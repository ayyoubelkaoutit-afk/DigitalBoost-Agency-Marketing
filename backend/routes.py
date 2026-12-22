"""Routes API REST Flask 3 : les classes UML décident, Flask transmet."""

from datetime import date
from decimal import Decimal, InvalidOperation
import sqlite3

from flask import Blueprint, current_app, jsonify, request

from database import charger_campagnes, charger_employes, get_connection, row_to_objet
from models import (
    Campagne, Client, Employe, Tache,
    STATUTS_CAMPAGNE_VALIDES, STATUTS_DEMANDE_VALIDES, STATUTS_TACHE_VALIDES, TYPES_CLIENT_VALIDES,
)


api_bp = Blueprint("api", __name__, url_prefix="/api")


# --- Helpers et gestion centralisée des erreurs API ---


def _db() -> str:
    return current_app.config["DATABASE"]


def _json() -> dict:
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise ValueError("Corps JSON invalide ou manquant.")
    return data


def _champ(valeur, champ: str, type_cible: str):
    if isinstance(valeur, bool) or valeur is None or not str(valeur).strip():
        raise ValueError(f"{champ} est requis ({type_cible}).")
    txt = str(valeur).strip()
    if type_cible == "date":
        return date.fromisoformat(txt)
    if type_cible == "decimal":
        try:
            return Decimal(txt)
        except InvalidOperation as err:
            raise ValueError(f"Montant invalide pour {champ}.") from err
    if type_cible == "int":
        if isinstance(valeur, float) and not valeur.is_integer():
            raise ValueError(f"{champ} doit être un entier.")
        return int(txt)
    raise ValueError(f"Type inconnu : {type_cible}")


def _err(message: str, code: int = 400):
    return jsonify({"erreur": message}), code


@api_bp.errorhandler(ValueError)
@api_bp.errorhandler(TypeError)
def erreur_validation(err):
    return _err(str(err), 400)


@api_bp.errorhandler(sqlite3.IntegrityError)
def erreur_unicite(_err):
    return _err("Cette adresse e-mail ou association existe déjà.", 400)


# --- Référentiels & Tableau de bord ---


@api_bp.get("/options")
def obtenir_options():
    return jsonify({
        "types_client": list(TYPES_CLIENT_VALIDES),
        "statuts_demande": list(STATUTS_DEMANDE_VALIDES),
        "statuts_campagne": list(STATUTS_CAMPAGNE_VALIDES),
        "statuts_tache": list(STATUTS_TACHE_VALIDES),
    }), 200


@api_bp.get("/dashboard")
def obtenir_dashboard():
    with get_connection(_db()) as conn:
        clients = {r["id"]: row_to_objet("client", r) for r in conn.execute("SELECT * FROM clients")}
        demandes = [
            row_to_objet("demande", r, clients.get(r["client_id"]))
            for r in conn.execute("SELECT * FROM demandes ORDER BY date_demande DESC, id DESC")
        ]
        campagnes, employes = charger_campagnes(conn)

    taches = [t for c in campagnes for t in c.taches]
    rapports = [r for c in campagnes for r in c.rapports]
    budget_total = sum((c.budget for c in campagnes), Decimal("0.00"))
    depenses_totales = sum((r.depenses for r in rapports), Decimal("0.00"))
    impressions = sum(r.impressions for r in rapports)
    clics = sum(r.clics for r in rapports)
    conversions = sum(r.conversions for r in rapports)
    taux_moyen = round((conversions / clics) * 100, 2) if clics > 0 else 0.0

    return jsonify({
        "kpis": {
            "nb_clients": len(clients),
            "nb_demandes": len(demandes),
            "nb_demandes_attente": sum(1 for d in demandes if d.statut == "En attente"),
            "nb_campagnes": len(campagnes),
            "nb_campagnes_actives": sum(1 for c in campagnes if c.statut == "En cours"),
            "nb_employes": len(employes),
            "nb_taches": len(taches),
            "nb_taches_terminees": sum(1 for t in taches if t.statut == "Terminée"),
            "budget_total": str(budget_total.quantize(Decimal("0.01"))),
            "depenses_totales": str(depenses_totales.quantize(Decimal("0.01"))),
            "total_impressions": impressions,
            "total_clics": clics,
            "total_conversions": conversions,
            "taux_conversion_moyen": f"{taux_moyen:.2f}",
        },
        "demandes_recentes": [d.to_dict() for d in demandes[:5]],
        "campagnes_resume": [c.to_dict() for c in campagnes[:5]],
        "derniers_rapports": [
            {**c.rapport.to_dict(), "campagne_id": c.id, "campagne_nom": c.nom, "budget": str(c.budget)}
            for c in campagnes if c.rapport is not None
        ],
    }), 200


# --- Clients ---


@api_bp.get("/clients")
def lister_clients():
    with get_connection(_db()) as conn:
        clients = {r["id"]: row_to_objet("client", r) for r in conn.execute("SELECT * FROM clients ORDER BY id DESC")}
        for rd in conn.execute("SELECT * FROM demandes"):
            if rd["client_id"] in clients:
                row_to_objet("demande", rd, clients[rd["client_id"]])
        return jsonify([c.to_dict() for c in clients.values()]), 200


@api_bp.get("/clients/<int:client_id>")
def obtenir_client(client_id: int):
    with get_connection(_db()) as conn:
        row = conn.execute("SELECT * FROM clients WHERE id = ?", (client_id,)).fetchone()
        if not row:
            return _err("Client introuvable.", 404)
        client = row_to_objet("client", row)
        for rd in conn.execute("SELECT * FROM demandes WHERE client_id = ?", (client_id,)):
            row_to_objet("demande", rd, client)
        return jsonify({**client.to_dict(), "demandes": [d.to_dict() for d in client.demandes]}), 200


@api_bp.post("/clients")
def creer_client():
    d = _json()
    client = Client(None, d.get("nom", ""), d.get("email", ""), d.get("telephone", ""), d.get("type", ""))
    with get_connection(_db()) as conn:
        cur = conn.execute(
            "INSERT INTO clients (nom, email, telephone, type) VALUES (?, ?, ?, ?)",
            (client.nom, client.email, client.telephone, client.type),
        )
    return jsonify({**client.to_dict(), "id": cur.lastrowid}), 201


@api_bp.put("/clients/<int:client_id>")
def modifier_client(client_id: int):
    d = _json()
    champs = {k: d[k] for k in ("nom", "email", "telephone", "type") if k in d}
    with get_connection(_db()) as conn:
        row = conn.execute("SELECT * FROM clients WHERE id = ?", (client_id,)).fetchone()
        if not row:
            return _err("Client introuvable.", 404)
        client = row_to_objet("client", row)
        client.modifierInformation(champs)
        conn.execute(
            "UPDATE clients SET nom = ?, email = ?, telephone = ?, type = ? WHERE id = ?",
            (client.nom, client.email, client.telephone, client.type, client.id),
        )
    return jsonify(client.to_dict()), 200


@api_bp.delete("/clients/<int:client_id>")
def supprimer_client(client_id: int):
    with get_connection(_db()) as conn:
        if conn.execute("DELETE FROM clients WHERE id = ?", (client_id,)).rowcount == 0:
            return _err("Client introuvable.", 404)
    return jsonify({"message": "Client supprimé avec succès."}), 200


# --- Demandes ---


@api_bp.get("/demandes")
def lister_demandes():
    with get_connection(_db()) as conn:
        clients = {r["id"]: row_to_objet("client", r) for r in conn.execute("SELECT * FROM clients")}
        camps = {r["demande_id"]: r["id"] for r in conn.execute("SELECT id, demande_id FROM campagnes WHERE demande_id IS NOT NULL")}
        resultat = []
        for rd in conn.execute("SELECT * FROM demandes ORDER BY date_demande DESC, id DESC"):
            item = row_to_objet("demande", rd, clients.get(rd["client_id"])).to_dict()
            item["campagne_id"] = camps.get(rd["id"])
            resultat.append(item)
        return jsonify(resultat), 200


@api_bp.post("/demandes")
def creer_demande():
    d = _json()
    client_id = _champ(d.get("client_id"), "client_id", "int")
    date_dem = _champ(d.get("dateDemande"), "dateDemande", "date")
    with get_connection(_db()) as conn:
        row_c = conn.execute("SELECT * FROM clients WHERE id = ?", (client_id,)).fetchone()
        if not row_c:
            return _err("Client introuvable.", 404)
        client = row_to_objet("client", row_c)
        demande = client.creerDemande(d.get("description", ""), date_dem)
        if d.get("statut"):
            demande.changerStatut(d["statut"])
        cur = conn.execute(
            "INSERT INTO demandes (description, date_demande, statut, client_id) VALUES (?, ?, ?, ?)",
            (demande.description, demande.dateDemande.isoformat(), demande.statut, client.id),
        )
        return jsonify({**demande.to_dict(), "id": cur.lastrowid}), 201


@api_bp.put("/demandes/<int:demande_id>")
def modifier_demande(demande_id: int):
    d = _json()
    with get_connection(_db()) as conn:
        row = conn.execute("SELECT * FROM demandes WHERE id = ?", (demande_id,)).fetchone()
        if not row:
            return _err("Demande introuvable.", 404)
        rc = conn.execute("SELECT * FROM clients WHERE id = ?", (row["client_id"],)).fetchone()
        demande = row_to_objet("demande", row, row_to_objet("client", rc) if rc else None)
        if "description" in d:
            demande.description = d["description"]
        if "dateDemande" in d:
            demande.dateDemande = _champ(d["dateDemande"], "dateDemande", "date")
        if "statut" in d:
            demande.changerStatut(d["statut"])
        conn.execute(
            "UPDATE demandes SET description = ?, date_demande = ?, statut = ? WHERE id = ?",
            (demande.description, demande.dateDemande.isoformat(), demande.statut, demande.id),
        )
        return jsonify(demande.to_dict()), 200


@api_bp.patch("/demandes/<int:demande_id>/statut")
def changer_statut_demande(demande_id: int):
    d = _json()
    with get_connection(_db()) as conn:
        row = conn.execute("SELECT * FROM demandes WHERE id = ?", (demande_id,)).fetchone()
        if not row:
            return _err("Demande introuvable.", 404)
        rc = conn.execute("SELECT * FROM clients WHERE id = ?", (row["client_id"],)).fetchone()
        demande = row_to_objet("demande", row, row_to_objet("client", rc) if rc else None)
        demande.changerStatut(d.get("statut", ""))
        conn.execute("UPDATE demandes SET statut = ? WHERE id = ?", (demande.statut, demande.id))
        return jsonify(demande.to_dict()), 200


@api_bp.post("/demandes/<int:demande_id>/campagne")
def convertir_demande_en_campagne(demande_id: int):
    d = _json()
    with get_connection(_db()) as conn:
        row_dem = conn.execute("SELECT * FROM demandes WHERE id = ?", (demande_id,)).fetchone()
        if not row_dem:
            return _err("Demande introuvable.", 404)
        if conn.execute("SELECT id FROM campagnes WHERE demande_id = ?", (demande_id,)).fetchone():
            return _err("Cette demande a déjà donné lieu à une campagne.")
        rc = conn.execute("SELECT * FROM clients WHERE id = ?", (row_dem["client_id"],)).fetchone()
        demande = row_to_objet("demande", row_dem, row_to_objet("client", rc) if rc else None)
        campagne = Campagne(
            None, d.get("nom", ""), d.get("objectif", demande.description),
            _champ(d.get("budget"), "budget", "decimal"), _champ(d.get("dateDebut"), "dateDebut", "date"),
            _champ(d.get("dateFin"), "dateFin", "date"), d.get("statut") or "Plannifié", demande,
        )
        demande.changerStatut("Acceptée")
        cur = conn.execute(
            "INSERT INTO campagnes (nom, objectif, budget, date_debut, date_fin, statut, demande_id) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (campagne.nom, campagne.objectif, str(campagne.budget), campagne.dateDebut.isoformat(), campagne.dateFin.isoformat(), campagne.statut, demande.id),
        )
        conn.execute("UPDATE demandes SET statut = ? WHERE id = ?", (demande.statut, demande.id))
        return jsonify({**campagne.to_dict(), "id": cur.lastrowid}), 201


@api_bp.delete("/demandes/<int:demande_id>")
def supprimer_demande(demande_id: int):
    with get_connection(_db()) as conn:
        if conn.execute("DELETE FROM demandes WHERE id = ?", (demande_id,)).rowcount == 0:
            return _err("Demande introuvable.", 404)
    return jsonify({"message": "Demande supprimée avec succès."}), 200


# --- Campagnes ---


@api_bp.get("/campagnes")
def lister_campagnes():
    with get_connection(_db()) as conn:
        campagnes, _ = charger_campagnes(conn)
        return jsonify([c.to_dict() for c in campagnes]), 200


@api_bp.get("/campagnes/<int:campagne_id>")
def obtenir_campagne(campagne_id: int):
    with get_connection(_db()) as conn:
        campagnes, _ = charger_campagnes(conn, campagne_id)
        if not campagnes:
            return _err("Campagne introuvable.", 404)
        return jsonify(campagnes[0].to_dict()), 200


@api_bp.post("/campagnes")
def creer_campagne():
    d = _json()
    demande_id = _champ(d["demande_id"], "demande_id", "int") if d.get("demande_id") not in (None, "") else None
    nom = d.get("nom", "")
    objectif = d.get("objectif", "")
    budget = _champ(d.get("budget"), "budget", "decimal")
    date_debut = _champ(d.get("dateDebut"), "dateDebut", "date")
    date_fin = _champ(d.get("dateFin"), "dateFin", "date")
    statut = d.get("statut") or "Plannifié"
    with get_connection(_db()) as conn:
        demande = None
        if demande_id is not None:
            row_dem = conn.execute("SELECT * FROM demandes WHERE id = ?", (demande_id,)).fetchone()
            if not row_dem:
                return _err("Demande associée introuvable.", 404)
            if conn.execute("SELECT id FROM campagnes WHERE demande_id = ?", (demande_id,)).fetchone():
                return _err("Cette demande est déjà liée à une autre campagne.")
            rc = conn.execute("SELECT * FROM clients WHERE id = ?", (row_dem["client_id"],)).fetchone()
            demande = row_to_objet("demande", row_dem, row_to_objet("client", rc) if rc else None)
        campagne = Campagne(None, nom, objectif, budget, date_debut, date_fin, statut, demande)
        cur = conn.execute(
            "INSERT INTO campagnes (nom, objectif, budget, date_debut, date_fin, statut, demande_id) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (campagne.nom, campagne.objectif, str(campagne.budget), campagne.dateDebut.isoformat(), campagne.dateFin.isoformat(), campagne.statut, demande.id if demande else None),
        )
        if demande is not None:
            demande.changerStatut("Acceptée")
            conn.execute("UPDATE demandes SET statut = ? WHERE id = ?", (demande.statut, demande.id))
        return jsonify({**campagne.to_dict(), "id": cur.lastrowid}), 201


@api_bp.put("/campagnes/<int:campagne_id>")
def modifier_campagne(campagne_id: int):
    d = _json()
    with get_connection(_db()) as conn:
        camps, _ = charger_campagnes(conn, campagne_id)
        if not camps:
            return _err("Campagne introuvable.", 404)
        c = camps[0]
        if "nom" in d:
            c.nom = d["nom"]
        if "objectif" in d:
            c.objectif = d["objectif"]
        if "budget" in d:
            c.budget = _champ(d["budget"], "budget", "decimal")
        debut = _champ(d["dateDebut"], "dateDebut", "date") if "dateDebut" in d else c.dateDebut
        fin = _champ(d["dateFin"], "dateFin", "date") if "dateFin" in d else c.dateFin
        if debut > c.dateFin:
            c.dateFin = fin
            c.dateDebut = debut
        else:
            c.dateDebut = debut
            c.dateFin = fin
        if "statut" in d:
            c.changerStatut(d["statut"])
        conn.execute(
            "UPDATE campagnes SET nom = ?, objectif = ?, budget = ?, date_debut = ?, date_fin = ?, statut = ? WHERE id = ?",
            (c.nom, c.objectif, str(c.budget), c.dateDebut.isoformat(), c.dateFin.isoformat(), c.statut, c.id),
        )
        return jsonify(c.to_dict()), 200


@api_bp.patch("/campagnes/<int:campagne_id>/statut")
def changer_statut_campagne(campagne_id: int):
    d = _json()
    with get_connection(_db()) as conn:
        camps, _ = charger_campagnes(conn, campagne_id)
        if not camps:
            return _err("Campagne introuvable.", 404)
        camps[0].changerStatut(d.get("statut", ""))
        conn.execute("UPDATE campagnes SET statut = ? WHERE id = ?", (camps[0].statut, campagne_id))
        return jsonify(camps[0].to_dict()), 200


@api_bp.delete("/campagnes/<int:campagne_id>")
def supprimer_campagne(campagne_id: int):
    with get_connection(_db()) as conn:
        if conn.execute("DELETE FROM campagnes WHERE id = ?", (campagne_id,)).rowcount == 0:
            return _err("Campagne introuvable.", 404)
    return jsonify({"message": "Campagne supprimée avec succès."}), 200


# --- Employés ---


@api_bp.get("/employes")
def lister_employes():
    with get_connection(_db()) as conn:
        employes, taches = charger_employes(conn)
        resultat = []
        for e in employes.values():
            associees = e.getTacheAssociee(taches)
            resultat.append({**e.to_dict(), "nb_taches": len(associees), "taches": [t.to_dict() for t in associees]})
        return jsonify(resultat), 200


@api_bp.get("/employes/<int:employe_id>")
def obtenir_employe(employe_id: int):
    with get_connection(_db()) as conn:
        employes, taches = charger_employes(conn)
        emp = employes.get(employe_id)
        if not emp:
            return _err("Employé introuvable.", 404)
        associees = emp.getTacheAssociee(taches)
        return jsonify({**emp.to_dict(), "nb_taches": len(associees), "taches": [t.to_dict() for t in associees]}), 200


@api_bp.post("/employes")
def creer_employe():
    d = _json()
    emp = Employe(None, d.get("nom", ""), d.get("email", ""), d.get("role", ""))
    with get_connection(_db()) as conn:
        cur = conn.execute("INSERT INTO employes (nom, email, role) VALUES (?, ?, ?)", (emp.nom, emp.email, emp.role))
    return jsonify({**emp.to_dict(), "id": cur.lastrowid, "nb_taches": 0}), 201


@api_bp.put("/employes/<int:employe_id>")
def modifier_employe(employe_id: int):
    d = _json()
    champs = {k: d[k] for k in ("nom", "email", "role") if k in d}
    with get_connection(_db()) as conn:
        row = conn.execute("SELECT * FROM employes WHERE id = ?", (employe_id,)).fetchone()
        if not row:
            return _err("Employé introuvable.", 404)
        emp = row_to_objet("employe", row)
        emp.modifierInformation(champs)
        conn.execute("UPDATE employes SET nom = ?, email = ?, role = ? WHERE id = ?", (emp.nom, emp.email, emp.role, emp.id))
    return jsonify(emp.to_dict()), 200


@api_bp.delete("/employes/<int:employe_id>")
def supprimer_employe(employe_id: int):
    with get_connection(_db()) as conn:
        if conn.execute("DELETE FROM employes WHERE id = ?", (employe_id,)).rowcount == 0:
            return _err("Employé introuvable.", 404)
    return jsonify({"message": "Employé supprimé avec succès."}), 200


# --- Tâches ---


@api_bp.get("/taches")
def lister_taches():
    with get_connection(_db()) as conn:
        employes = {r["id"]: row_to_objet("employe", r) for r in conn.execute("SELECT * FROM employes")}
        noms_camp = {r["id"]: r["nom"] for r in conn.execute("SELECT id, nom FROM campagnes")}
        resultat = []
        for rt in conn.execute("SELECT * FROM taches ORDER BY date_limite ASC, id DESC"):
            item = row_to_objet("tache", rt, employes.get(rt["employe_id"])).to_dict()
            item["campagne_id"] = rt["campagne_id"]
            item["campagne_nom"] = noms_camp.get(rt["campagne_id"], "")
            resultat.append(item)
        return jsonify(resultat), 200


@api_bp.post("/taches")
@api_bp.post("/campagnes/<int:campagne_id>/taches")
def creer_tache(campagne_id: int | None = None):
    d = _json()
    cid = campagne_id if campagne_id is not None else _champ(d.get("campagne_id"), "campagne_id", "int")
    employe_id = _champ(d["employe_id"], "employe_id", "int") if d.get("employe_id") not in (None, "") else None
    with get_connection(_db()) as conn:
        camps, employes = charger_campagnes(conn, cid)
        if not camps:
            return _err("Campagne introuvable.", 404)
        emp = employes.get(employe_id) if employe_id is not None else None
        if employe_id is not None and not emp:
            return _err("Employé introuvable.", 404)
        tache = Tache(
            None, d.get("titre", ""), d.get("description", ""),
            _champ(d.get("dateLimite"), "dateLimite", "date"), d.get("statut") or "À faire", emp,
        )
        camps[0].ajouterTache(tache)
        cur = conn.execute(
            "INSERT INTO taches (titre, description, date_limite, statut, campagne_id, employe_id) VALUES (?, ?, ?, ?, ?, ?)",
            (tache.titre, tache.description, tache.dateLimite.isoformat(), tache.statut, cid, emp.id if emp else None),
        )
        return jsonify({**tache.to_dict(), "id": cur.lastrowid, "campagne_id": cid, "campagne_nom": camps[0].nom}), 201


@api_bp.put("/taches/<int:tache_id>")
def modifier_tache(tache_id: int):
    d = _json()
    with get_connection(_db()) as conn:
        row = conn.execute("SELECT * FROM taches WHERE id = ?", (tache_id,)).fetchone()
        if not row:
            return _err("Tâche introuvable.", 404)
        employes = {r["id"]: row_to_objet("employe", r) for r in conn.execute("SELECT * FROM employes")}
        tache = row_to_objet("tache", row, employes.get(row["employe_id"]))
        if "titre" in d:
            tache.titre = d["titre"]
        if "description" in d:
            tache.description = d["description"]
        if "dateLimite" in d:
            tache.dateLimite = _champ(d["dateLimite"], "dateLimite", "date")
        if "statut" in d:
            tache.changerStatut(d["statut"])
        if d.get("employe_id") not in (None, ""):
            nouvel_emp = employes.get(_champ(d["employe_id"], "employe_id", "int"))
            if not nouvel_emp:
                return _err("Employé introuvable.", 404)
            tache.assigner(nouvel_emp)
        conn.execute(
            "UPDATE taches SET titre = ?, description = ?, date_limite = ?, statut = ?, employe_id = ? WHERE id = ?",
            (tache.titre, tache.description, tache.dateLimite.isoformat(), tache.statut, tache.employe.id if tache.employe else None, tache.id),
        )
        return jsonify({**tache.to_dict(), "campagne_id": row["campagne_id"]}), 200


@api_bp.patch("/taches/<int:tache_id>/statut")
def changer_statut_tache(tache_id: int):
    d = _json()
    with get_connection(_db()) as conn:
        row = conn.execute("SELECT * FROM taches WHERE id = ?", (tache_id,)).fetchone()
        if not row:
            return _err("Tâche introuvable.", 404)
        re = conn.execute("SELECT * FROM employes WHERE id = ?", (row["employe_id"],)).fetchone() if row["employe_id"] else None
        tache = row_to_objet("tache", row, row_to_objet("employe", re) if re else None)
        tache.changerStatut(d.get("statut", ""))
        conn.execute("UPDATE taches SET statut = ? WHERE id = ?", (tache.statut, tache.id))
        return jsonify({**tache.to_dict(), "campagne_id": row["campagne_id"]}), 200


@api_bp.patch("/taches/<int:tache_id>/assigner")
def assigner_tache(tache_id: int):
    d = _json()
    employe_id = _champ(d.get("employe_id"), "employe_id", "int")
    with get_connection(_db()) as conn:
        row = conn.execute("SELECT * FROM taches WHERE id = ?", (tache_id,)).fetchone()
        if not row:
            return _err("Tâche introuvable.", 404)
        re = conn.execute("SELECT * FROM employes WHERE id = ?", (employe_id,)).fetchone()
        if not re:
            return _err("Employé introuvable.", 404)
        tache = row_to_objet("tache", row)
        tache.assigner(row_to_objet("employe", re))
        conn.execute("UPDATE taches SET employe_id = ? WHERE id = ?", (employe_id, tache.id))
        return jsonify({**tache.to_dict(), "campagne_id": row["campagne_id"]}), 200


@api_bp.delete("/taches/<int:tache_id>")
def supprimer_tache(tache_id: int):
    with get_connection(_db()) as conn:
        if conn.execute("DELETE FROM taches WHERE id = ?", (tache_id,)).rowcount == 0:
            return _err("Tâche introuvable.", 404)
    return jsonify({"message": "Tâche supprimée avec succès."}), 200


# --- Rapports de performance ---


@api_bp.get("/rapports")
def lister_rapports():
    with get_connection(_db()) as conn:
        camps = {r["id"]: row_to_objet("campagne", r) for r in conn.execute("SELECT * FROM campagnes")}
        resultat = []
        for rr in conn.execute("SELECT * FROM rapports_performance ORDER BY date_rapport DESC, id DESC"):
            camp = camps.get(rr["campagne_id"])
            item = row_to_objet("rapport", rr, camp).to_dict()
            item["campagne_id"] = rr["campagne_id"]
            item["campagne_nom"] = camp.nom if camp else ""
            item["budget"] = str(camp.budget) if camp else "0.00"
            resultat.append(item)
        return jsonify(resultat), 200


@api_bp.post("/rapports")
@api_bp.post("/campagnes/<int:campagne_id>/rapports")
def creer_rapport(campagne_id: int | None = None):
    d = _json()
    cid = campagne_id if campagne_id is not None else _champ(d.get("campagne_id"), "campagne_id", "int")
    with get_connection(_db()) as conn:
        rc = conn.execute("SELECT * FROM campagnes WHERE id = ?", (cid,)).fetchone()
        if not rc:
            return _err("Campagne introuvable.", 404)
        campagne = row_to_objet("campagne", rc)
        rapport = campagne.genererRapport(
            _champ(d.get("dateRapport"), "dateRapport", "date"),
            _champ(d.get("impressions"), "impressions", "int"),
            _champ(d.get("clics"), "clics", "int"),
            _champ(d.get("conversions"), "conversions", "int"),
            _champ(d.get("depenses"), "depenses", "decimal"),
        )
        cur = conn.execute(
            "INSERT INTO rapports_performance (date_rapport, impressions, clics, conversions, depenses, campagne_id) VALUES (?, ?, ?, ?, ?, ?)",
            (rapport.dateRapport.isoformat(), rapport.impressions, rapport.clics, rapport.conversions, str(rapport.depenses), cid),
        )
        return jsonify({**rapport.to_dict(), "id": cur.lastrowid, "campagne_id": cid, "campagne_nom": campagne.nom, "budget": str(campagne.budget)}), 201


@api_bp.delete("/rapports/<int:rapport_id>")
def supprimer_rapport(rapport_id: int):
    with get_connection(_db()) as conn:
        if conn.execute("DELETE FROM rapports_performance WHERE id = ?", (rapport_id,)).rowcount == 0:
            return _err("Rapport introuvable.", 404)
    return jsonify({"message": "Rapport supprimé avec succès."}), 200
