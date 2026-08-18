# API routes

Base URL when running locally: `http://127.0.0.1:5000`

All endpoints are defined in `routes.py` and registered on the Flask app
in `app.py`.

---

## `GET /`

Serves the frontend (`static/index.html`).

**Request:** none.

**Response:** `text/html`, the demo UI page.

---

## `POST /api/encrypt`

Takes an image, scrambles it with a ChaCha20 keystream, stores the
generated key/nonce server-side against a new `media_id`, and returns
the scrambled image. This is the Pillar 1 (provenance) entry point —
in the full system this is where the Kyber-768 key exchange, QRNG-seeded
HKDF, and watermark embed would also happen.

### Request

- Content-Type: `multipart/form-data`
- Field: `image` — the image file (any format Pillow can open: PNG,
  JPEG, WEBP, etc.)

Example (`curl`):
```bash
curl -X POST http://127.0.0.1:5000/api/encrypt \
  -F "image=@photo.png"
```

### Response — success (`200`)

```json
{
  "media_id": "63436b1e8b27",
  "status": "provenance_sealed",
  "width": 200,
  "height": 150,
  "scrambled_image_base64": "iVBORw0KGgoAAAANSUhEUgAA..."
}
```

| field | type | meaning |
|---|---|---|
| `media_id` | string | 12-char hex id, use this to decrypt later |
| `status` | string | always `"provenance_sealed"` on success |
| `width`, `height` | int | pixel dimensions of the original image |
| `scrambled_image_base64` | string | base64-encoded PNG bytes of the scrambled (noise-like) image |

### Response — error (`400`)

```json
{ "error": "no image uploaded, field name must be 'image'" }
```
Returned when the `image` field is missing from the form data.

### Side effects

- Generates a fresh random 32-byte key and 16-byte nonce (`os.urandom`,
  demo-only — production uses Kyber-768 + QRNG-seeded HKDF).
- Stores `{key, nonce, size}` in the in-memory `KEY_STORE` dict
  (`store.py`), keyed by `media_id`. This is lost on server restart.

---

## `POST /api/decrypt`

Given a `media_id` and the scrambled image previously returned by
`/api/encrypt`, looks up the stored key/nonce and restores the exact
original image.

### Request

- Content-Type: `application/json`
- Body fields:

| field | type | required | meaning |
|---|---|---|---|
| `media_id` | string | yes | the id returned by `/api/encrypt` |
| `scrambled_image_base64` | string | yes | the scrambled PNG, base64-encoded |

Example:
```bash
curl -X POST http://127.0.0.1:5000/api/decrypt \
  -H "Content-Type: application/json" \
  -d '{"media_id": "63436b1e8b27", "scrambled_image_base64": "iVBORw0KGgo..."}'
```

### Response — success (`200`)

```json
{
  "media_id": "63436b1e8b27",
  "status": "decrypted",
  "original_image_base64": "iVBORw0KGgoAAAANSUhEUgAA..."
}
```

| field | type | meaning |
|---|---|---|
| `media_id` | string | echoed back |
| `status` | string | always `"decrypted"` on success |
| `original_image_base64` | string | base64-encoded PNG bytes, pixel-identical to the original upload |

### Response — error

- `404` — `{ "error": "unknown media_id, cannot locate key" }`
  when `media_id` is missing or not found in `KEY_STORE`.
- `400` — `{ "error": "scrambled_image_base64 required" }`
  when that field is missing from the JSON body.

---

## `POST /api/detect`

Runs the Pillar 2 (reactive forensics) tamper/anomaly check on an
unverified image. Computes a 2D FFT of the grayscale image, buckets
the magnitude spectrum into low/mid/high radial frequency bands, and
scores how far the high-frequency-to-low-frequency energy ratio
deviates from a natural-image baseline (~0.5).

This is a frequency-domain heuristic, not a trained classifier — it
flags spectral anomalies (e.g. unnaturally smooth or unnaturally noisy
images), which is one signal among the three the abstract describes
(spatial, temporal, frequency). It has not been validated against a
labeled deepfake dataset.

### Request

- Content-Type: `multipart/form-data`
- Field: `image` — the image file to analyze

Example:
```bash
curl -X POST http://127.0.0.1:5000/api/detect \
  -F "image=@suspect.png"
```

### Response — success (`200`)

```json
{
  "tampered": false,
  "confidence_score": 0.009,
  "low_freq_energy": 8.531,
  "mid_freq_energy": 5.087,
  "high_freq_energy": 4.303,
  "media_id": "a1b2c3d4e5f6"
}
```

| field | type | meaning |
|---|---|---|
| `tampered` | bool | `true` if `confidence_score > 0.5` |
| `confidence_score` | float, 0-1 | `min(abs(high/low_ratio - 0.5) / 0.5, 1.0)` — how far the spectrum deviates from the natural-image baseline |
| `low_freq_energy` | float | mean log-magnitude in the innermost 15% radius of the FFT |
| `mid_freq_energy` | float | mean log-magnitude in the 15%-50% radius band |
| `high_freq_energy` | float | mean log-magnitude beyond 50% radius |
| `media_id` | string | fresh id for this analysis (not linked to `/api/encrypt` records) |

### Response — error (`400`)

```json
{ "error": "no image uploaded, field name must be 'image'" }
```

### Side effects

None — this route is stateless, nothing is written to `KEY_STORE`.

---

## Data flow summary

| Route | Reads | Writes |
|---|---|---|
| `POST /api/encrypt` | uploaded image | `KEY_STORE[media_id]` |
| `POST /api/decrypt` | `KEY_STORE[media_id]` | nothing |
| `POST /api/detect` | uploaded image | nothing |

## Known limitations of this MVP

- `KEY_STORE` is an in-memory dict — restarting the server loses every
  key, so any previously scrambled image becomes undecryptable.
- Key/nonce come from `os.urandom`, not the Kyber-768 + QRNG-seeded
  HKDF pipeline described in the project abstract.
- `/api/detect` uses one heuristic signal (frequency-band ratio), not
  the full spatial + temporal + frequency multi-domain pipeline, and
  its threshold is hand-tuned on a handful of synthetic test images,
  not a labeled dataset.
