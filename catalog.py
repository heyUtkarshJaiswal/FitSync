import sqlite3, json
from pathlib import Path
from urllib.parse import urlparse
ROOT=Path(__file__).parent

def connect():
    db=sqlite3.connect(ROOT/'catalog.sqlite3'); db.row_factory=sqlite3.Row
    db.executescript('CREATE TABLE IF NOT EXISTS brands(name TEXT PRIMARY KEY, domains TEXT); CREATE TABLE IF NOT EXISTS charts(url TEXT PRIMARY KEY, brand TEXT, csv TEXT, units TEXT, kind TEXT, source TEXT);')
    db.executemany('INSERT OR IGNORE INTO brands VALUES (?,?)',[(x.split('|')[0],x.partition('|')[2]) for x in (ROOT/'brands.txt').read_text().splitlines() if x]); db.commit(); return db

def lookup(url):
    with connect() as db:
        host=urlparse(url).hostname or ''; host=host.lower()
        brand=next((r['name'] for r in db.execute('SELECT * FROM brands') if any(host==d or host.endswith('.'+d) for d in r['domains'].split(',') if d)), '')
        chart=db.execute('SELECT * FROM charts WHERE url=?',(url,)).fetchone()
        return {'brand':brand,'chart':dict(chart) if chart else None}
