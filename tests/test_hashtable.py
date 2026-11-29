# Tests for hash table

from cch0235keyvaluestore.hashtable import HashTable




def test_put_get_overwrite():
    t = HashTable()
    t.put("a", 1)
    t.put("a", 2)  # last write wins
    assert t.get("a") == 2
    assert len(t) == 1




def test_remove_and_missing():
    t = HashTable()
    t.put("a", 1)
    assert t.remove("a") is True
    assert t.remove("a") is False
    assert t.get("a") is None
    assert not t.contains("a")




def test_resize_keeps_everything():
    t = HashTable()
    for i in range(1000):
        t.put(f"k{i}", i)
    assert len(t) == 1000
    assert all(t.get(f"k{i}") == i for i in range(1000))
    assert sorted(t.all_keys()) == sorted(f"k{i}" for i in range(1000))




def test_copy_is_independent():
    t = HashTable()
    t.put("a", 1)
    c = t.copy()
    c.put("a", 9)
    assert t.get("a") == 1



