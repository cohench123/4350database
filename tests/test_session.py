# Functional tests driving Session the way the CLI does


import pytest


from cch0235keyvaluestore.cli import Session




class Clock:
    # Controllable clock for TTL tests


    def __init__(self):
        self.now = 1000.0


    def __call__(self):
        return self.now




@pytest.fixture
def env(tmp_path):
    clock = Clock()
    path = str(tmp_path / "data.db")
    sessions = []


    def open_session():
        s = Session(path, clock)
        sessions.append(s)
        return s


    yield open_session, clock
    for s in sessions:
        s.close()




def do(session, *lines):
    out = []
    for line in lines:
        out.extend(session.handle(line)[0])
    return out




def test_set_get_and_last_write_wins(env):
    s = env[0]()
    assert do(s, "SET a 1", "SET a 2", "GET a", "GET nope") == ["OK", "OK", "2", "(nil)"]




def test_multiword_and_quoted_values(env):
    s = env[0]()
    assert do(s, "SET greeting hello big world", "GET greeting") == ["OK", "hello big world"]




def test_del_exists_mset_mget(env):
    s = env[0]()
    out = do(s, "MSET a 1 b 2", "MGET a b c", "EXISTS a", "DEL a", "EXISTS a", "DEL a")
    assert out == ["OK", "1", "2", "(nil)", "1", "1", "0", "0"]




def test_persistence_across_restart(env):
    open_session, _ = env
    s = open_session()
    do(s, "SET a 1", "HSET h f v", "RPUSH l x", "RPUSH l y", "INCR n", "DEL a")
    s.close()
    s2 = open_session()
    assert do(s2, "GET a", "HGET h f", "LRANGE l 0 -1", "GET n") == ["(nil)", "v", "x", "y", "1"]




def test_ttl_and_expiry(env):
    open_session, clock = env
    s = open_session()
    assert do(s, "SET a 1", "TTL a", "EXPIRE a 10", "TTL a") == ["OK", "-1", "1", "10"]
    clock.now += 4
    assert do(s, "TTL a") == ["6"]
    clock.now += 7
    assert do(s, "GET a", "TTL a", "EXISTS a") == ["(nil)", "-2", "0"]
    assert do(s, "EXPIRE a 5") == ["0"]




def test_expiry_survives_restart(env):
    open_session, clock = env
    s = open_session()
    do(s, "SET a 1", "EXPIRE a 10")
    s.close()
    clock.now += 20
    assert do(open_session(), "GET a") == ["(nil)"]




def test_range(env):
    s = env[0]()
    do(s, "MSET apple 1 banana 2 cherry 3 date 4")
    assert do(s, "RANGE b date") == ["banana", "cherry", "date"]
    assert do(s, "RANGE x z") == ["(empty)"]




def test_hashes(env):
    s = env[0]()
    assert do(s, "HSET h a 1", "HSET h a 2", "HSET h b 3") == ["1", "0", "1"]
    assert do(s, "HGET h a", "HGET h z", "HGETALL h") == ["2", "(nil)", "a", "2", "b", "3"]




def test_lists(env):
    s = env[0]()
    assert do(s, "RPUSH l b", "RPUSH l c", "LPUSH l a") == ["1", "2", "3"]
    assert do(s, "LRANGE l 0 1", "LRANGE l -2 -1", "LRANGE l 5 9") == [
        "a",
        "b",
        "b",
        "c",
        "(empty)",
    ]




def test_counters(env):
    s = env[0]()
    assert do(s, "INCR c", "INCR c", "DECR c", "DECR c", "DECR c") == ["1", "2", "1", "0", "-1"]
    assert do(s, "SET s abc", "INCR s")[1].startswith("ERROR")




def test_wrong_type(env):
    s = env[0]()
    do(s, "SET a 1")
    assert do(s, "HSET a f v")[0].startswith("ERROR")




def test_flushdb(env):
    open_session, _ = env
    s = open_session()
    do(s, "SET a 1", "HSET h f v", "FLUSHDB")
    assert do(s, "GET a", "EXISTS h") == ["(nil)", "0"]
    s.close()
    assert do(open_session(), "GET a") == ["(nil)"]




def test_transaction_commit_persists(env):
    open_session, _ = env
    s = open_session()
    assert do(s, "BEGIN", "SET a 1", "GET a", "COMMIT") == ["OK", "OK", "1", "OK"]
    s.close()
    assert do(open_session(), "GET a") == ["1"]




def test_transaction_abort_rolls_back(env):
    open_session, _ = env
    s = open_session()
    do(s, "SET a 1", "HSET h f v", "RPUSH l x")
    do(s, "BEGIN", "SET a 2", "SET b 3", "DEL a", "HSET h f w", "RPUSH l y", "FLUSHDB", "ABORT")
    assert do(s, "GET a", "GET b", "HGET h f", "LRANGE l 0 -1") == ["1", "(nil)", "v", "x"]
    s.close()
    assert do(open_session(), "GET a", "GET b") == ["1", "(nil)"]




def test_uncommitted_transaction_not_persisted(env):
    open_session, _ = env
    s = open_session()
    do(s, "BEGIN", "SET a 1")
    s.close()  # like EXIT with an open transaction
    assert do(open_session(), "GET a") == ["(nil)"]




def test_transaction_errors(env):
    s = env[0]()
    assert do(s, "COMMIT")[0].startswith("ERROR")
    assert do(s, "ABORT")[0].startswith("ERROR")
    do(s, "BEGIN")
    assert do(s, "BEGIN")[0].startswith("ERROR")




def test_bad_commands(env):
    s = env[0]()
    assert do(s, "NOPE")[0].startswith("ERROR")
    assert do(s, "GET")[0].startswith("ERROR")
    assert do(s, "MSET a")[0].startswith("ERROR")
    assert do(s, "") == []




def test_exit(env):
    s = env[0]()
    assert s.handle("EXIT") == ([], True)
    assert s.handle("exit") == ([], True)




def test_torn_log_tail_is_tolerated(tmp_path):
    path = tmp_path / "data.db"
    path.write_text('["SET", "a", "1"]\n["SET", "b", "2')
    s = Session(str(path))
    assert do(s, "GET a", "GET b") == ["1", "(nil)"]
    do(s, "SET c 3")
    s.close()
    assert do(Session(str(path)), "GET c") == ["3"]