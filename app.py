"""GreenRoots – Community Tree Portal Flask application entry point."""

from __future__ import annotations

from pathlib import Path

from flask import Flask, jsonify

from auth import load_current_user
from config import Config
from db import close_db, init_db
from routes.auth_routes import auth_bp
from routes.community_routes import community_bp
from routes.pages import pages_bp
from routes.tree_routes import trees_bp


def create_app(test_config: dict | None = None, seed: bool = True) -> Flask:
    """Create and configure the GreenRoots Flask application."""
    app = Flask(__name__, static_folder="static", template_folder="templates")
    app.config.from_object(Config)
    if test_config:
        app.config.update(test_config)

    Path(app.config["UPLOAD_FOLDER"]).mkdir(parents=True, exist_ok=True)

    app.teardown_appcontext(close_db)
    app.before_request(load_current_user)

    app.register_blueprint(pages_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(trees_bp)
    app.register_blueprint(community_bp)

    @app.errorhandler(413)
    def payload_too_large(_err):
        return jsonify({"error": "Uploaded file exceeds 5 MB limit."}), 413

    with app.app_context():
        init_db(seed=seed)

    return app


if __name__ == "__main__":
    application = create_app()
    application.run(host="127.0.0.1", port=5000, debug=True)
