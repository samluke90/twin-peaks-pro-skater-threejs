#!/usr/bin/env python3
import json, os, re, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

DATA = os.environ.get('LEADERBOARD_FILE', '/data/leaderboard.json')
MAX = 20

os.makedirs(os.path.dirname(DATA), exist_ok=True)

def load():
    try:
        with open(DATA, 'r') as f:
            data = json.load(f)
        if isinstance(data, list):
            return data
    except Exception:
        pass
    return []

def save(rows):
    tmp = DATA + '.tmp'
    with open(tmp, 'w') as f:
        json.dump(rows[:MAX], f, indent=2)
    os.replace(tmp, DATA)

def clean_name(s):
    s = re.sub(r'[^A-Za-z0-9 _\-\.🔥⚡😂💀]', '', str(s or '')).strip()
    return (s[:22] or 'Unknown Skater')

def row_public(r):
    return {
        'name': clean_name(r.get('name')),
        'score': int(r.get('score') or 0),
        'char': clean_name(r.get('char'))[:18],
        'date': str(r.get('date') or '')[:24],
        'runId': str(r.get('runId') or '')[:80],
    }

class Handler(BaseHTTPRequestHandler):
    def _send(self, code, obj):
        body = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'GET, POST, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type')
        self.send_header('Cache-Control', 'no-store')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)
    def do_OPTIONS(self):
        self._send(204, {})
    def do_GET(self):
        if urlparse(self.path).path.rstrip('/') != '/leaderboard':
            return self._send(404, {'error':'not found'})
        rows = sorted([row_public(r) for r in load()], key=lambda r: r['score'], reverse=True)[:10]
        self._send(200, {'scores': rows})
    def do_POST(self):
        if urlparse(self.path).path.rstrip('/') != '/leaderboard':
            return self._send(404, {'error':'not found'})
        try:
            n = int(self.headers.get('Content-Length','0'))
            data = json.loads(self.rfile.read(min(n, 4096)) or b'{}')
            score = max(0, min(99999999, int(data.get('score') or 0)))
            if score <= 0:
                return self._send(400, {'error':'score required'})
            run_id = str(data.get('runId') or '').strip()[:80]
            rows = load()
            if run_id and any(str(r.get('runId') or '') == run_id for r in rows):
                pub = sorted([row_public(r) for r in rows], key=lambda r: r['score'], reverse=True)[:10]
                return self._send(409, {'error': 'score already posted for this run', 'scores': pub})
            rows.append({'name': clean_name(data.get('name')), 'score': score, 'char': clean_name(data.get('char')), 'date': time.strftime('%Y-%m-%d'), 'runId': run_id})
            rows = sorted([row_public(r) for r in rows], key=lambda r: r['score'], reverse=True)[:MAX]
            save(rows)
            self._send(200, {'ok': True, 'scores': rows[:10]})
        except Exception as e:
            self._send(500, {'error': str(e)})
    def log_message(self, fmt, *args):
        print('%s - %s' % (self.address_string(), fmt % args), flush=True)

if __name__ == '__main__':
    port = int(os.environ.get('PORT', '8893'))
    print(f'Twin Peaks leaderboard on :{port}, file={DATA}', flush=True)
    ThreadingHTTPServer(('0.0.0.0', port), Handler).serve_forever()
