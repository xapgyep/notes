import sqlite3
import json
import os
from datetime import datetime
from flask import Flask, request, jsonify, send_from_directory

app = Flask(__name__, static_folder='static')

DB_PATH = os.environ.get('DB_PATH', '/app/data/notes.db')


def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def init_db():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = get_db()
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS notes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL DEFAULT 'Untitled',
            content TEXT NOT NULL DEFAULT '',
            tags TEXT NOT NULL DEFAULT '',
            pinned INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL DEFAULT (datetime('now')),
            updated_at TEXT NOT NULL DEFAULT (datetime('now'))
        );

        CREATE INDEX IF NOT EXISTS idx_notes_updated ON notes(updated_at DESC);
        CREATE INDEX IF NOT EXISTS idx_notes_pinned ON notes(pinned DESC);
    """)
    conn.commit()
    conn.close()


@app.route('/')
def index():
    return send_from_directory(app.static_folder, 'index.html')


@app.route('/api/notes', methods=['GET'])
def list_notes():
    search = request.args.get('search', '').strip()
    tag = request.args.get('tag', '').strip()
    conn = get_db()
    query = "SELECT * FROM notes WHERE 1=1"
    params = []
    if search:
        query += " AND (title LIKE ? OR content LIKE ?)"
        params.extend([f'%{search}%', f'%{search}%'])
    if tag:
        query += " AND tags LIKE ?"
        params.append(f'%{tag}%')
    query += " ORDER BY pinned DESC, updated_at DESC"
    notes = conn.execute(query, params).fetchall()
    conn.close()
    return jsonify([dict(n) for n in notes])


@app.route('/api/notes/<int:note_id>', methods=['GET'])
def get_note(note_id):
    conn = get_db()
    note = conn.execute("SELECT * FROM notes WHERE id = ?", (note_id,)).fetchone()
    conn.close()
    if note is None:
        return jsonify({"error": "Not found"}), 404
    return jsonify(dict(note))


@app.route('/api/notes', methods=['POST'])
def create_note():
    data = request.get_json(silent=True) or {}
    title = data.get('title', 'Untitled').strip() or 'Untitled'
    content = data.get('content', '')
    tags = data.get('tags', '')
    pinned = 1 if data.get('pinned') else 0
    now = datetime.utcnow().isoformat()
    conn = get_db()
    cur = conn.execute(
        "INSERT INTO notes (title, content, tags, pinned, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?)",
        (title, content, tags, pinned, now, now)
    )
    note_id = cur.lastrowid
    note = conn.execute("SELECT * FROM notes WHERE id = ?", (note_id,)).fetchone()
    conn.commit()
    conn.close()
    return jsonify(dict(note)), 201


@app.route('/api/notes/<int:note_id>', methods=['PUT'])
def update_note(note_id):
    data = request.get_json(silent=True) or {}
    conn = get_db()
    existing = conn.execute("SELECT * FROM notes WHERE id = ?", (note_id,)).fetchone()
    if existing is None:
        conn.close()
        return jsonify({"error": "Not found"}), 404

    title = data.get('title', existing['title'])
    if isinstance(title, str):
        title = title.strip() or 'Untitled'
    content = data.get('content', existing['content'])
    tags = data.get('tags', existing['tags'])
    pinned = 1 if data.get('pinned', existing['pinned']) else 0
    now = datetime.utcnow().isoformat()

    conn.execute(
        "UPDATE notes SET title=?, content=?, tags=?, pinned=?, updated_at=? WHERE id=?",
        (title, content, tags, pinned, now, note_id)
    )
    note = conn.execute("SELECT * FROM notes WHERE id = ?", (note_id,)).fetchone()
    conn.commit()
    conn.close()
    return jsonify(dict(note))


@app.route('/api/notes/<int:note_id>', methods=['DELETE'])
def delete_note(note_id):
    conn = get_db()
    cur = conn.execute("DELETE FROM notes WHERE id = ?", (note_id,))
    conn.commit()
    conn.close()
    if cur.rowcount == 0:
        return jsonify({"error": "Not found"}), 404
    return jsonify({"ok": True})


@app.route('/api/tags', methods=['GET'])
def list_tags():
    conn = get_db()
    rows = conn.execute("SELECT tags FROM notes WHERE tags != ''").fetchall()
    conn.close()
    tag_set = set()
    for row in rows:
        for t in row['tags'].split(','):
            t = t.strip()
            if t:
                tag_set.add(t)
    return jsonify(sorted(tag_set))


if __name__ == '__main__':
    init_db()
    app.run(host='0.0.0.0', port=4797, debug=False)
