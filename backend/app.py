"""Point d'entrée et configuration de l'application Flask 3 DigitalBoost."""

from pathlib import Path
import sys

from flask import Flask, jsonify, request, send_from_directory
from flask_cors import CORS

# Assure l'import local quel que soit le répertoire de lancement
BACKEND_DIR = Path(__file__).resolve().parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from database import DEFAULT_DB_PATH, init_db
from routes import api_bp


FRONTEND_DIR = BACKEND_DIR.parent / "frontend"


def create_app(test_config: dict | None = None) -> Flask:
    """Construit et configure l'application Flask 3."""
    app = Flask(
        __name__,
        static_folder=str(FRONTEND_DIR),
        static_url_path="",
    )

    # Configuration JSON Flask 3 : accents conservés et ordre des clés préservé
    app.json.ensure_ascii = False
    app.json.sort_keys = False
    app.config["DATABASE"] = str(DEFAULT_DB_PATH)
    app.config["SEED_DB"] = True

    if test_config:
        app.config.update(test_config)

    CORS(app, resources={r"/api/*": {"origins": "*"}})
    init_db(app.config["DATABASE"], seed=app.config.get("SEED_DB", True))

    app.register_blueprint(api_bp)

    @app.get("/")
    def page_accueil():
        return send_from_directory(FRONTEND_DIR, "index.html")

    @app.get("/<path:chemin>")
    def fichiers_statiques(chemin: str):
        cible = FRONTEND_DIR / chemin
        if cible.is_file():
            return send_from_directory(FRONTEND_DIR, chemin)
        if chemin.startswith("api/"):
            return jsonify({"erreur": "Ressource API introuvable."}), 404
        return send_from_directory(FRONTEND_DIR, "index.html")

    @app.errorhandler(404)
    def erreur_404(_err):
        if request.path.startswith("/api/"):
            return jsonify({"erreur": "Point de terminaison introuvable."}), 404
        return send_from_directory(FRONTEND_DIR, "index.html"), 404

    @app.errorhandler(500)
    def erreur_500(_err):
        return jsonify({"erreur": "Erreur interne du serveur."}), 500

    return app


app = create_app()


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=True)
