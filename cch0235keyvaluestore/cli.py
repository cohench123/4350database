# Command parsing, transactions and the STDIN/STDOUT loop.


import shlex
import sys
import time


from .storage import AppendLog
from .store import Store, StoreError


NIL = "(nil)"


# command -> (min args, max args or None for unlimited)
_ARITY = {
    "SET": (2, None), "GET": (1, 1), "DEL": (1, None), "EXISTS": (1, 1),
    "MSET": (2, None), "MGET": (1, None), "EXPIRE": (2, 2), "TTL": (1, 1),
    "RANGE": (2, 2), "HSET": (3, 3), "HGET": (2, 2), "HGETALL": (1, 1),
    "LPUSH": (2, 2), "RPUSH": (2, 2), "LRANGE": (3, 3), "INCR": (1, 1),
    "DECR": (1, 1), "FLUSHDB": (0, 0), "BEGIN": (0, 0), "COMMIT": (0, 0),
    "ABORT": (0, 0), "EXIT": (0, 0),
}  # fmt: skip


_MUTATING = {
    "SET", "MSET", "DEL", "EXPIRE", "HSET", "LPUSH", "RPUSH",
    "INCR", "DECR", "FLUSHDB",
}  # fmt: skip




def _tokenize(line):
    """Split a line into tokens, honouring "double quotes" for spaces."""
    try:
        return shlex.split(line)
    except ValueError:
        return line.split()




def _to_int(text):
    try:
        return int(text)
    except ValueError:
        raise StoreError("value is not an integer") from None




class Session:
    # One running database: a Store, its log, and any open transaction


    def __init__(self, path="data.db", clock=time.time):
        self._clock = clock
        self.store = Store(clock)
        self.log = AppendLog(path)
        self._pending = None  # records awaiting COMMIT
        self._replay()


    def _replay(self):
        # Rebuild state by re-applying every logged record in order
        for rec in self.log.read():
            try:
                self.store.apply(rec)
            except (StoreError, TypeError, ValueError, IndexError):
                continue  # ignore records that cannot be applied


    def close(self):
        # Discard any open transaction and close the log
        if self._pending is not None:
            self.store.abort()
            self._pending = None
        self.log.close()


    def handle(self, line):
        # Run one command line. Returns (output_lines, should_exit)
        tokens = _tokenize(line)
        if not tokens:
            return [], False
        cmd, args = tokens[0].upper(), tokens[1:]
        if cmd not in _ARITY:
            return ["ERROR unknown command '" + tokens[0] + "'"], False
        low, high = _ARITY[cmd]
        if len(args) < low or (high is not None and len(args) > high):
            return ["ERROR wrong number of arguments for " + cmd], False
        if cmd == "EXIT":
            return [], True
        try:
            return self._dispatch(cmd, args, line), False
        except StoreError as err:
            return ["ERROR " + str(err)], False


    def _dispatch(self, cmd, args, line):
        if cmd in _MUTATING:
            return self._mutate(cmd, args, line)
        st = self.store
        if cmd == "GET":
            val = st.get(args[0])
            return [NIL if val is None else val]
        if cmd == "EXISTS":
            return [str(int(st.exists(args[0])))]
        if cmd == "MGET":
            return [NIL if (v := st.get(k)) is None else v for k in args]
        if cmd == "TTL":
            return [str(st.ttl(args[0]))]
        if cmd == "RANGE":
            return st.range(args[0], args[1]) or ["(empty)"]
        if cmd == "HGET":
            val = st.hget(args[0], args[1])
            return [NIL if val is None else val]
        if cmd == "HGETALL":
            pairs = st.hgetall(args[0])
            return [x for pair in pairs for x in pair] or ["(empty)"]
        if cmd == "LRANGE":
            items = st.lrange(args[0], _to_int(args[1]), _to_int(args[2]))
            return items or ["(empty)"]
        return self._transaction(cmd)


    def _transaction(self, cmd):
        if cmd == "BEGIN":
            if self._pending is not None:
                raise StoreError("transaction already open")
            self._pending = []
            self.store.begin()
        elif self._pending is None:
            raise StoreError("no transaction open")
        elif cmd == "COMMIT":
            if self._pending:
                self.log.append(self._pending)
            self.store.commit()
            self._pending = None
        else:  # ABORT
            self.store.abort()
            self._pending = None
        return ["OK"]


    def _mutate(self, cmd, args, line):
        if cmd == "SET" and len(args) > 2:
            # Unquoted multi-word value: everything after the key is the value.
            rest = line.strip().split(None, 2)
            args = [args[0], rest[2]]
        if cmd == "MSET" and len(args) % 2:
            raise StoreError("MSET needs key/value pairs")
        if cmd == "EXPIRE":
            seconds = _to_int(args[1])
            rec = ["EXPIREAT", args[0], self._clock() + seconds]
        else:
            rec = [cmd, *args]
        result = self.store.apply(rec)
        if self._pending is not None:
            self._pending.append(rec)
        else:
            self.log.append([rec])
        return [str(result)]




def run(stream_in=None, stream_out=None, path="data.db"):
    # Read commands from stream_in until EXIT/EOF, writing replies to stream_out.
    stream_in = stream_in or sys.stdin
    stream_out = stream_out or sys.stdout
    session = Session(path)
    try:
        for line in stream_in:
            out, done = session.handle(line)
            for text in out:
                stream_out.write(text + "\n")
            stream_out.flush()
            if done:
                break
    finally:
        session.close()





