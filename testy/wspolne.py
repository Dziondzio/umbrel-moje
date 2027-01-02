import importlib, os, sys, tempfile
from pathlib import Path

def app(folder):
    """Ładuje serwer aplikacji na pustej bazie, z podstawionymi powiadomieniami."""
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(Path(__file__).parent.parent / folder))
    os.environ["DATA_DIR"] = tempfile.mkdtemp()
    server, rdzen = importlib.import_module("server"), importlib.import_module("rdzen")
    rdzen.app = server
    rdzen.init()
    sent = []
    rdzen.can_notify = lambda: True
    rdzen.notify = lambda text, link="": sent.append(text)
    return server, rdzen, sent

def add(rdzen, table, **row):
    r = rdzen.clean(table, row)
    return rdzen.run(f"INSERT INTO {table} ({','.join(r)}) VALUES ({','.join('?' * len(r))})", list(r.values()))
