# hash table used for in-memory index.
# implements the index: an array of buckets, with each bucket being a singly linked-
# list of nodes

_INITIAL_CAPACITY = 16
_MAX_LOAD = 0.75

class _Node:
    __slots__ = ("key", "value", "next")

    def __init__(self, key, value, nxt=None):
        self.key = key
        self.value = value
        self.next = nxt



def _hash(key):
    h = 0xCBF29CE484222325
    for byte in key.encode("utf-8"):
        h ^= byte
        h = (h * 0x100000001B3) & 0xFFFFFFFFFFFFFFFF
    return h




class HashTable:

    def __init__(self):
        self._buckets = [None] * _INITIAL_CAPACITY
        self._size = 0


    def __len__(self):
        return self._size


    def _find(self, key):
        node = self._buckets[_hash(key) % len(self._buckets)]
        while node is not None:
            if node.key == key:
                return node
            node = node.next
        return None

    # returns true if a key is present
    def contains(self, key):
        return self._find(key) is not None

    # returns the value for key or default if absent
    def get(self, key, default=None):
        node = self._find(key)
        return default if node is None else node.value

    # inserts or overwrite key, the latest write replaces the old one
    def put(self, key, value):
        node = self._find(key)
        if node is not None:
            node.value = value
            return
        if (self._size + 1) / len(self._buckets) > _MAX_LOAD:
            self._resize(len(self._buckets) * 2)
        idx = _hash(key) % len(self._buckets)
        self._buckets[idx] = _Node(key, value, self._buckets[idx])
        self._size += 1

    # delete a key, returns true if it exists
    def remove(self, key):
        idx = _hash(key) % len(self._buckets)
        prev, node = None, self._buckets[idx]
        while node is not None:
            if node.key == key:
                if prev is None:
                    self._buckets[idx] = node.next
                else:
                    prev.next = node.next
                self._size -= 1
                return True
            prev, node = node, node.next
        return False


    def _resize(self, capacity):
        old = self._buckets
        self._buckets = [None] * capacity
        for node in old:
            while node is not None:
                nxt = node.next
                idx = _hash(node.key) % capacity
                node.next = self._buckets[idx]
                self._buckets[idx] = node
                node = nxt

    # returns a list of key value pairs in arbitrary order
    def items(self):
        out = []
        for node in self._buckets:
            while node is not None:
                out.append((node.key, node.value))
                node = node.next
        return out

    # returns a list of all keys in arbitrary order
    def all_keys(self):
        return [k for k, _ in self.items()]

    # Removes every entry
    def clear(self):
        self._buckets = [None] * _INITIAL_CAPACITY
        self._size = 0

    # Returns a shallow copy
    def copy(self):
        dup = HashTable()
        for k, v in self.items():
            dup.put(k, v)
        return dup