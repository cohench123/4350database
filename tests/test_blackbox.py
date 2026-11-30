# End-to-end test: run main.py as a subprocess, piping commands on STDIN


import os
import subprocess
import sys


ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))




def run_cli(workdir, commands):
    proc = subprocess.run(
        [sys.executable, os.path.join(ROOT, "main.py")],
        input="\n".join(commands) + "\n",
        capture_output=True,
        text=True,
        cwd=workdir,
        timeout=30,
        check=True,
    )
    return proc.stdout.split("\n")[:-1]




def test_persists_between_processes(tmp_path):
    assert run_cli(tmp_path, ["SET k v", "GET k", "EXIT"]) == ["OK", "v"]
    assert (tmp_path / "data.db").exists()
    assert run_cli(tmp_path, ["GET k", "EXIT"]) == ["v"]




def test_eof_without_exit(tmp_path):
    assert run_cli(tmp_path, ["SET k v"]) == ["OK"]
    assert run_cli(tmp_path, ["GET k"]) == ["v"]