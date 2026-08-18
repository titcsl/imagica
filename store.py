KEY_STORE = {}


def save_key(media_id, key, nonce, size):
    KEY_STORE[media_id] = {"key": key, "nonce": nonce, "size": size}


def get_key(media_id):
    return KEY_STORE.get(media_id)
