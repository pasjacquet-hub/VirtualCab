import os

from flask import Flask, jsonify


def create_app(test_config=None):
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_mapping(
        SECRET_KEY=os.environ.get("SECRET_KEY", "virtualcab-dev-only"),
        DATABASE=os.path.join(app.instance_path, "virtualcab.sqlite"),
    )

    if test_config:
        app.config.update(test_config)

    os.makedirs(app.instance_path, exist_ok=True)

    @app.get("/health")
    def health():
        return jsonify(status="ok")

    return app
