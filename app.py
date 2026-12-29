"""Spantrace | local plan review, quantity takeoff and spreadsheet export."""

import secrets
from collections import OrderedDict
from io import BytesIO
from pathlib import Path
from threading import Lock
from time import monotonic

from boq import export_boq
from drawing import FACTORS, MAX_BYTES, read_drawing
from flask import abort, jsonify, render_template, request, send_file
from local_app import make_app, serve_app
from takeoff import CURRENCIES, calculate

ROOT = Path(__file__).resolve().parent
SAMPLES = sorted((ROOT / "samples").glob("*.dxf"))
SAMPLE_NAMES = ["Alder House", "Curved courtyard", "Wrapped plan · unitless"]


class Drawings:
    """Keep only bounded, parsed geometry in process memory. Evict on access."""

    def __init__(self, capacity=4):
        self.data = OrderedDict()
        self.lock = Lock()
        self.capacity = capacity

    def put(self, model):
        key = secrets.token_urlsafe(24)
        with self.lock:
            self.data[key] = (monotonic(), model)
            while len(self.data) > self.capacity:
                self.data.popitem(last=False)
        return key

    def get(self, key):
        with self.lock:
            now = monotonic()
            for k in list(self.data):
                if now - self.data[k][0] > 3600:
                    del self.data[k]
            if not isinstance(key, str) or key not in self.data:
                abort(410, "This drawing session expired. Reopen the DXF.")
            _, model = self.data.pop(key)
            self.data[key] = (now, model)
            return model

    def remove(self, key):
        with self.lock:
            if isinstance(key, str):
                self.data.pop(key, None)


def create_app():
    app = make_app("spantrace", ROOT, 13)
    store = Drawings()

    @app.get("/")
    def home():
        return render_template(
            "index.html", samples=SAMPLE_NAMES, currencies=CURRENCIES, units=FACTORS
        )

    @app.get("/samples/<int:idx>")
    def sample(idx):
        if not 0 <= idx < len(SAMPLES):
            abort(404)
        return send_file(SAMPLES[idx], as_attachment=True)

    @app.post("/api/read")
    def read():
        mode = request.form.get("mode", "symbols")
        if "file" in request.files:
            upload = request.files["file"]
            raw = upload.stream.read(MAX_BYTES + 1)
            name = upload.filename or "drawing.dxf"
        else:
            index = request.form.get("sample", type=int)
            if index is None or not 0 <= index < len(SAMPLES):
                abort(400, "Select a sample or attach a DXF.")
            raw, name = SAMPLES[index].read_bytes(), SAMPLES[index].name
        try:
            model = read_drawing(raw, name, mode)
            report = calculate(model, {}) if model["unit"] else None
        except ValueError as err:
            abort(422, str(err))
        return jsonify(model=model, token=store.put(model), report=report)

    def params():
        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            abort(400, "Supply the drawing key and settings.")
        return store.get(data.get("token")), data.get("settings", {})

    @app.post("/api/calculate")
    def price():
        doc, settings = params()
        try:
            return jsonify(calculate(doc, settings))
        except ValueError as err:
            abort(422, str(err))

    @app.post("/api/export")
    def export():
        doc, settings = params()
        try:
            data = export_boq(doc, settings)
        except ValueError as err:
            abort(422, str(err))
        return send_file(
            BytesIO(data), download_name="spantrace-quantities.xlsx", as_attachment=True
        )

    @app.post("/api/release")
    def release():
        data = request.get_json(silent=True)
        if isinstance(data, dict):
            store.remove(data.get("token"))
        return jsonify(ok=True)

    return app


if __name__ == "__main__":
    serve_app(create_app(), 5843)
