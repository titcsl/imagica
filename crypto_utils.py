import base64
import io
import os

from cryptography.hazmat.primitives.ciphers import Cipher, algorithms
from PIL import Image


def chacha20_xor(data, key, nonce):
    cipher = Cipher(algorithms.ChaCha20(key, nonce), mode=None)
    encryptor = cipher.encryptor()
    return encryptor.update(data)


def generate_key_nonce():
    return os.urandom(32), os.urandom(16)


def image_to_b64_png(img):
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return base64.b64encode(buf.getvalue()).decode("ascii")


def b64_png_to_image(b64_str):
    return Image.open(io.BytesIO(base64.b64decode(b64_str))).convert("RGB")
