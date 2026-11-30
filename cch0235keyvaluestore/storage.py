# Append-only persistence layer (data.db)


# Each record is one JSON array per line ["SET", "name", "ada"]
# Records are only ever appended, state is rebuilt by replaying the file




import json
import os




class AppendLog:
    # Durable append-only log of mutating commands


    def __init__(self, path):
        self.path = path
        self._repair_torn_tail()
        self._fh = open(path, "a", encoding="utf-8")  # noqa: SIM115


    def _repair_torn_tail(self):
        # If a crash left a partial last line, terminate it so appends stay clean
        if not os.path.exists(self.path) or os.path.getsize(self.path) == 0:
            return
        with open(self.path, "rb+") as fh:
            fh.seek(-1, os.SEEK_END)
            if fh.read(1) != b"\n":
                fh.write(b"\n")


    def read(self):
        # Return all valid records in order; corrupt/partial lines are skipped
        records = []
        with open(self.path, encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                try:
                    rec = json.loads(line)
                except ValueError:
                    continue
                if isinstance(rec, list) and rec:
                    records.append(rec)
        return records


    def append(self, records):
        # Append records in a single write, then flush and fsync to disk
        data = "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in records)
        self._fh.write(data)
        self._fh.flush()
        os.fsync(self._fh.fileno())


    def close(self):
        # closes the file
        if not self._fh.closed:
            self._fh.close()