"""Local-only HTTP entry point. Keep every demo usable without a cloud account."""

from __future__ import annotations

import argparse
import secrets
import threading
import webbrowser
from pathlib import Path

from flask import Flask, abort, jsonify, request
from werkzeug.exceptions import HTTPException


def make_app(name, folder, limit_mb=4):
    app = Flask(name, root_path=str(Path(folder).resolve()))
    app.config.update(
        MAX_CONTENT_LENGTH=limit_mb * 1024 * 1024,
        MAX_FORM_MEMORY_SIZE=512 * 1024,
        MAX_FORM_PARTS=25,
        SECRET_KEY=secrets.token_hex(32),
        SESSION_COOKIE_NAME=name.replace("-", "_") + "_session",
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Strict",
        TRUSTED_HOSTS=["localhost", "127.0.0.1"],
    )

    @app.before_request
    def local_requests():
        if request.method not in {"HEAD", "GET", "OPTIONS"}:
            origin = request.headers.get("Origin")
            if origin and origin != request.host_url.rstrip("/"):
                abort(403, "Use this app in its own local tab.")
            if request.headers.get("X-Local-App") != name:
                abort(403, "Please open the local app before sending data.")

    @app.after_request
    def headers(response):
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; img-src 'self' data: blob:; style-src 'self' 'unsafe-inline'; "
            "object-src 'none'; frame-ancestors 'none'; base-uri 'self'; form-action 'self'"
        )
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Cross-Origin-Resource-Policy"] = "same-origin"
        if request.endpoint != "static":
            response.headers["Cache-Control"] = "no-store"
        return response

    @app.errorhandler(HTTPException)
    def error(err):
        message = err.description
        if err.code == 413:
            message = f"Request too large. Keep it below {limit_mb} MB."
        return jsonify(error=message), err.code

    @app.get("/api/health")
    def health():
        return jsonify(app=name, status="ready")

    @app.template_global()
    def icon(name):
        from markupsafe import Markup, escape

        return Markup(
            '<svg class="icon" aria-hidden="true"><use href="/static/icons.svg#{}"></use></svg>'
        ).format(escape(name))

    return app


def serve_app(app, port, intro=None):
    from waitress import create_server

    p = argparse.ArgumentParser(description=f"Start {app.name} on localhost.")
    p.add_argument("--port", type=int, default=port)
    p.add_argument("--open", action="store_true", help="Open a new browser tab.")
    args = p.parse_args()
    host = "127.0.0.1"
    if not 0 <= args.port <= 65535:
        p.error("Choose a port from 0 to 65535.")
    try:
        server = create_server(
            app,
            host=host,
            port=args.port,
            threads=4,
            max_request_body_size=app.config["MAX_CONTENT_LENGTH"] + 1024,
        )
    except OSError:
        p.exit(1, f"Could not use port {args.port}. Try --port 0 for an available port.\n")
    url = f"http://{host}:{server.effective_port}/"
    print(f"\n  {app.name}   {url}\n", flush=True)
    if intro:
        intro(url)
    print("  Local session. Keep this window open. Ctrl+C stops the server.\n", flush=True)
    if args.open:
        threading.Timer(0.35, lambda: webbrowser.open(url)).start()
    try:
        server.run()
    finally:
        server.close()
