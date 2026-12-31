from collections import OrderedDict
from copy import deepcopy
from hashlib import sha256
from threading import RLock
from time import monotonic
import json

# ==================================================
# CACHE POLICY
# ==================================================

TTL_POLICIES = {
    "arzdigital.get_cached_rates": 15 * 60,
    "divar.search_ads": 6 * 60 * 60,
    "financial.calculate": 6 * 60 * 60,
    "rag.query": 24 * 60 * 60,
}

# ==================================================
# CACHE MANAGER
# ==================================================

class CacheManager:
    def __init__(self, max_entries=1000):
        if max_entries <= 0:
            raise ValueError("max_entries must be greater than zero.")

        self.max_entries = max_entries
        self._cache = OrderedDict()
        self._lock = RLock()

    # ==================================================
    # TTL POLICY
    # ==================================================

    def get_ttl(self, tool):
        return TTL_POLICIES.get(tool)

    # ==================================================
    # CACHE KEY
    # ==================================================

    def make_key(self, tool, params):
        payload = {"tool": tool, "params": params}

        serialized = json.dumps(
            payload,
            sort_keys=True,
            ensure_ascii=False,
            separators=(",", ":"),
            default=str,
        )

        return sha256(serialized.encode("utf-8")).hexdigest()

    # ==================================================
    # CLEAN EXPIRED ENTRIES
    # ==================================================

    def cleanup_expired(self):
        with self._lock:
            now = monotonic()

            expired = [
                key
                for key, (_, expires_at) in self._cache.items()
                if now >= expires_at
            ]

            for key in expired:
                del self._cache[key]

            return len(expired)

    # ==================================================
    # GET CACHE
    # ==================================================

    def get(self, key):
        with self._lock:
            item = self._cache.get(key)

            if item is None:
                return False, None

            value, expires_at = item

            if monotonic() >= expires_at:
                del self._cache[key]
                return False, None

            self._cache.move_to_end(key)
            return True, deepcopy(value)

    # ==================================================
    # SET CACHE
    # ==================================================

    def set(self, key, value, ttl):
        if ttl <= 0:
            raise ValueError("TTL must be greater than zero.")

        with self._lock:
            self._cache[key] = (
                deepcopy(value),
                monotonic() + ttl,
            )

            self._cache.move_to_end(key)

            while len(self._cache) > self.max_entries:
                self._cache.popitem(last=False)

    # ==================================================
    # DELETE CACHE
    # ==================================================

    def delete(self, key):
        with self._lock:
            return self._cache.pop(key, None) is not None

    # ==================================================
    # CLEAR CACHE
    # ==================================================

    def clear(self):
        with self._lock:
            self._cache.clear()

    # ==================================================
    # CACHE STATISTICS
    # ==================================================

    def stats(self):
        with self._lock:
            self.cleanup_expired()

            return {
                "entries": len(self._cache),
                "max_entries": self.max_entries,
                "policies": {
                    tool: ttl
                    for tool, ttl in TTL_POLICIES.items()
                },
            }
