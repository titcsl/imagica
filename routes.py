import uuid

from flask import Blueprint, jsonify, request, send_from_directory, current_app
from PIL import Image

import store
from crypto_utils import chacha20_xor, generate_key_nonce, image_to_b64_png, b64_png_to_image
from detection import analyze_tamper

api = Blueprint("api", __name__)


@api.route("/")
def index():
    return send_from_directory(current_app.static_folder, "index.html")


@api.route("/api/encrypt", methods=["POST"])
def encrypt_image():
    file = request.files.get("image")
    if not file:
        return jsonify({"error": "no image uploaded, field name must be 'image'"}), 400

    img = Image.open(file.stream).convert("RGB")
    width, height = img.size
    raw_bytes = img.tobytes()

    key, nonce = generate_key_nonce()
    scrambled_bytes = chacha20_xor(raw_bytes, key, nonce)
    scrambled_img = Image.frombytes("RGB", (width, height), scrambled_bytes)

    media_id = uuid.uuid4().hex[:12]
    store.save_key(media_id, key, nonce, (width, height))

    return jsonify({
        "media_id": media_id,
        "status": "provenance_sealed",
        "width": width,
        "height": height,
        "scrambled_image_base64": image_to_b64_png(scrambled_img),
    })


@api.route("/api/decrypt", methods=["POST"])
def decrypt_image():
    data = request.get_json(silent=True) or {}
    media_id = data.get("media_id")
    b64_img = data.get("scrambled_image_base64")

    record = store.get_key(media_id) if media_id else None
    if not record:
        return jsonify({"error": "unknown media_id, cannot locate key"}), 404
    if not b64_img:
        return jsonify({"error": "scrambled_image_base64 required"}), 400

    width, height = record["size"]
    scrambled_bytes = b64_png_to_image(b64_img).tobytes()
    original_bytes = chacha20_xor(scrambled_bytes, record["key"], record["nonce"])
    original_img = Image.frombytes("RGB", (width, height), original_bytes)

    return jsonify({
        "media_id": media_id,
        "status": "decrypted",
        "original_image_base64": image_to_b64_png(original_img),
    })


@api.route("/api/detect", methods=["POST"])
def detect_tamper():
    file = request.files.get("image")
    if not file:
        return jsonify({"error": "no image uploaded, field name must be 'image'"}), 400

    img = Image.open(file.stream).convert("RGB")
    result = analyze_tamper(img)
    result["media_id"] = uuid.uuid4().hex[:12]
    return jsonify(result)
