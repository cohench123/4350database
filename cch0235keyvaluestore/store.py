# In-memory database state: strings, hashes, lists, TTLs and undo journal.


# All data lives in hand-built HashTables (see hashtable.py). Mutations go
# through Store.apply(), which is used both for live commands and for log
# replay, so both paths behave identically.


import math
import time


from .hashtable import HashTable


_MISSING = object()




class StoreError(Exception):
    """A command failed"""

class Store:
    # Key space with expiry support and transaction undo journal


    def __init__(self, clock=time.time):
        self._clock = clock
        self._data = HashTable()  # key -> str | HashTable | list
        self._expiry = HashTable()  # key -> absolute expiry (epoch seconds)
        self._journal = None  # key -> snapshot, while a transaction is open


    # ------------------------------------------------------------------
    # Transactions
    # ------------------------------------------------------------------
    def begin(self):
        # Start recording undo information
        self._journal = HashTable()


    def commit(self):
        # Keep all changes made since begin()
        self._journal = None


    def abort(self):
        # Roll back every change made since begin()
        journal, self._journal = self._journal, None
        for key, (value, exp) in journal.items():
            if value is _MISSING:
                self._data.remove(key)
            else:
                self._data.put(key, value)
            if exp is _MISSING:
                self._expiry.remove(key)
            else:
                self._expiry.put(key, exp)


    @staticmethod
    def _snapshot(value):
        if isinstance(value, HashTable):
            return value.copy()
        if isinstance(value, list):
            return list(value)
        return value


    def _touch(self, key):
        # Record key's prior state (first touch only) before mutating it
        if self._journal is None or self._journal.contains(key):
            return
        value = self._data.get(key, _MISSING)
        exp = self._expiry.get(key, _MISSING)
        self._journal.put(key, (self._snapshot(value), exp))


    # ------------------------------------------------------------------
    # Expiry helpers
    # ------------------------------------------------------------------
    def _purge(self, key):
        # Lazily drop key if its TTL has elapsed
        exp = self._expiry.get(key)
        if exp is not None and exp <= self._clock():
            self._touch(key)
            self._data.remove(key)
            self._expiry.remove(key)


    def _live_keys(self):
        for key in self._data.all_keys():
            self._purge(key)
        return self._data.all_keys()


    def _get_typed(self, key, kind, create=None):
        self._purge(key)
        value = self._data.get(key)
        if value is None:
            if create is None:
                return None
            self._touch(key)
            value = create()
            self._data.put(key, value)
            return value
        if not isinstance(value, kind):
            raise StoreError("WRONGTYPE operation against a key holding the wrong kind of value")
        return value


    # ------------------------------------------------------------------
    # Reads
    # ------------------------------------------------------------------
    def get(self, key):
        # Return the string at key, or None
        return self._get_typed(key, str)


    def exists(self, key):
        # Return True if key exists and has not expired
        self._purge(key)
        return self._data.contains(key)


    def ttl(self, key):
        # Seconds left: -2 if missing, -1 if no expiry, else rounded up
        if not self.exists(key):
            return -2
        exp = self._expiry.get(key)
        if exp is None:
            return -1
        return max(0, math.ceil(exp - self._clock()))


    def range(self, start, end):
        # Sorted keys k with start <= k <= end (lexicographic)
        return sorted(k for k in self._live_keys() if start <= k <= end)


    def hget(self, name, field):
        # Return a hash field value or None
        table = self._get_typed(name, HashTable)
        return None if table is None else table.get(field)


    def hgetall(self, name):
        # Return sorted (field, value) pairs of a hash
        table = self._get_typed(name, HashTable)
        return [] if table is None else sorted(table.items())


    def lrange(self, key, start, stop):
        # Return list slice with inclusive, negative-aware indices
        items = self._get_typed(key, list)
        if not items:
            return []
        n = len(items)
        start = max(start + n if start < 0 else start, 0)
        stop = stop + n if stop < 0 else stop
        return items[start : min(stop, n - 1) + 1]


    # ------------------------------------------------------------------
    # Mutations (replayable)
    # ------------------------------------------------------------------
    def apply(self, rec):
        # Execute a mutating record such as ["SET", k, v]; return its result
        op, args = rec[0], rec[1:]
        handler = getattr(self, "_do_" + op.lower(), None)
        if handler is None:
            raise StoreError("unknown record " + op)
        return handler(*args)


    def _set_one(self, key, value):
        self._touch(key)
        self._data.put(key, value)
        self._expiry.remove(key)  # a fresh SET clears any TTL


    def _do_set(self, key, value):
        self._set_one(key, value)
        return "OK"


    def _do_mset(self, *pairs):
        for i in range(0, len(pairs), 2):
            self._set_one(pairs[i], pairs[i + 1])
        return "OK"


    def _do_del(self, *keys):
        removed = 0
        for key in keys:
            if self.exists(key):
                self._touch(key)
                self._data.remove(key)
                self._expiry.remove(key)
                removed += 1
        return removed


    def _do_expireat(self, key, when):
        if not self.exists(key):
            return 0
        self._touch(key)
        self._expiry.put(key, float(when))
        return 1


    def _do_hset(self, name, field, value):
        table = self._get_typed(name, HashTable, create=HashTable)
        self._touch(name)
        is_new = not table.contains(field)
        table.put(field, value)
        return 1 if is_new else 0


    def _push(self, key, value, left):
        items = self._get_typed(key, list, create=list)
        self._touch(key)
        if left:
            items.insert(0, value)
        else:
            items.append(value)
        return len(items)


    def _do_lpush(self, key, value):
        return self._push(key, value, True)


    def _do_rpush(self, key, value):
        return self._push(key, value, False)


    def _incr_by(self, key, delta):
        current = self._get_typed(key, str)
        try:
            number = int(current) if current is not None else 0
        except ValueError:
            raise StoreError("value is not an integer") from None
        self._set_keep_ttl(key, str(number + delta))
        return number + delta


    def _set_keep_ttl(self, key, value):
        self._touch(key)
        self._data.put(key, value)


    def _do_incr(self, key):
        return self._incr_by(key, 1)


    def _do_decr(self, key):
        return self._incr_by(key, -1)


    def _do_flushdb(self):
        for key in self._data.all_keys():
            self._touch(key)
        self._data.clear()
        self._expiry.clear()
        return "OK"