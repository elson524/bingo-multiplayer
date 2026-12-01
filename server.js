const http = require('http');
const fs = require('fs');
const path = require('path');
const { WebSocketServer } = require('ws');

const PORT = process.env.PORT || 8080;
const MAX = 10;
const CALL_MS = parseInt(process.env.CALL_MS, 10) || 8000; // gap between calls
const rooms = {};

const server = http.createServer((req, res) => {
  fs.readFile(path.join(__dirname, 'public', 'index.html'), (e, d) => {
    if (e) { res.writeHead(500); return res.end('error'); }
    res.writeHead(200, { 'Content-Type': 'text/html; charset=utf-8' });
    res.end(d);
  });
});
const wss = new WebSocketServer({ server });

const code = () => {
  let c;
  do { c = Array.from({ length: 4 }, () => 'ABCDEFGHJKLMNPQRSTUVWXYZ'[Math.floor(Math.random() * 24)]).join(''); } while (rooms[c]);
  return c;
};
const shuffle = a => { for (let i = a.length - 1; i > 0; i--) { const j = Math.floor(Math.random() * (i + 1)); [a[i], a[j]] = [a[j], a[i]]; } return a; };
const letter = n => 'BINGO'[Math.floor((n - 1) / 15)];

// 5x5 card, row-major. Column c uses numbers c*15+1 .. c*15+15. Centre (index 12) is free (0).
function makeCard() {
  const cols = [0, 1, 2, 3, 4].map(c => shuffle(Array.from({ length: 15 }, (_, i) => c * 15 + i + 1)).slice(0, 5));
  const card = [];
  for (let r = 0; r < 5; r++) for (let c = 0; c < 5; c++) card.push(cols[c][r]);
  card[12] = 0;
  return card;
}

const LINES = (() => {
  const L = [];
  for (let i = 0; i < 5; i++) {
    L.push([0, 1, 2, 3, 4].map(c => i * 5 + c));
    L.push([0, 1, 2, 3, 4].map(r => r * 5 + i));
  }
  L.push([0, 6, 12, 18, 24], [4, 8, 12, 16, 20]);
  return L;
})();

// A player's claim is valid only if a full line is made of the free space or numbers
// that were BOTH actually called AND marked by that player.
const hasBingo = (p, called) =>
  LINES.some(l => l.every(i => p.card[i] === 0 || (called.includes(p.card[i]) && p.marks.has(p.card[i]))));

function view(r) {
  return {
    type: 'state', code: r.code, started: r.started, over: r.over, winner: r.winner,
    host: r.players[0]?.id, called: r.called,
    players: r.players.map(p => ({ id: p.id, name: p.name, wins: p.wins, online: p.ws.readyState === 1 }))
  };
}
function send(ws, o) { ws.readyState === 1 && ws.send(JSON.stringify(o)); }
function broadcast(r) {
  const s = JSON.stringify(view(r));
  r.players.forEach(p => p.ws.readyState === 1 && p.ws.send(s));
}
function sendCard(r, p) { send(p.ws, { type: 'card', card: p.card, marks: [...p.marks] }); }

function stop(r) { clearInterval(r.timer); r.timer = null; }
function callNext(r) {
  if (!r.started || r.over) return stop(r);
  if (!r.pool.length) { r.started = false; r.over = true; r.winner = null; stop(r); return broadcast(r); }
  r.called.push(r.pool.pop());
  broadcast(r);
}

wss.on('connection', ws => {
  ws.pid = Math.random().toString(36).slice(2, 10);
  ws.on('message', raw => {
    let m; try { m = JSON.parse(raw); } catch { return; }
    let r = ws.room && rooms[ws.room];
    const name = String(m.name || 'Player').slice(0, 12);

    if (m.type === 'create') {
      const c = code();
      r = rooms[c] = { code: c, players: [], started: false, over: false, called: [], pool: [], winner: null, timer: null };
      r.players.push({ id: ws.pid, name, wins: 0, ws, card: makeCard(), marks: new Set() }); ws.room = c;
      send(ws, { type: 'joined', id: ws.pid }); sendCard(r, r.players[0]); broadcast(r);
    } else if (m.type === 'join') {
      const c = String(m.code || '').toUpperCase();
      r = rooms[c];
      if (!r) return send(ws, { type: 'error', msg: 'Room not found' });
      if (r.started) return send(ws, { type: 'error', msg: 'Game already started' });
      if (r.players.length >= MAX) return send(ws, { type: 'error', msg: 'Room full (max 10)' });
      const p = { id: ws.pid, name, wins: 0, ws, card: makeCard(), marks: new Set() };
      r.players.push(p); ws.room = c;
      send(ws, { type: 'joined', id: ws.pid }); sendCard(r, p); broadcast(r);
    } else if (r && m.type === 'start') {
      if (r.players[0].id !== ws.pid || r.started) return;
      r.started = true; r.over = false; r.winner = null; r.called = [];
      r.pool = shuffle(Array.from({ length: 75 }, (_, i) => i + 1));
      r.players.forEach(p => { p.card = makeCard(); p.marks = new Set(); sendCard(r, p); });
      stop(r); r.timer = setInterval(() => callNext(r), CALL_MS);
      broadcast(r); callNext(r);
    } else if (r && m.type === 'mark') {
      const p = r.players.find(x => x.id === ws.pid);
      const n = m.number;
      if (!p || !r.started || r.over || !Number.isInteger(n)) return;
      if (!p.card.includes(n) || !r.called.includes(n)) return; // only called numbers on own card
      p.marks.has(n) ? p.marks.delete(n) : p.marks.add(n);
      sendCard(r, p);
    } else if (r && m.type === 'bingo') {
      const p = r.players.find(x => x.id === ws.pid);
      if (!p || !r.started || r.over) return;
      if (hasBingo(p, r.called)) {
        p.wins++; r.over = true; r.started = false; r.winner = p.name; stop(r); broadcast(r);
      } else send(ws, { type: 'error', msg: 'Not a valid BINGO yet' });
    }
  });

  ws.on('close', () => {
    const r = ws.room && rooms[ws.room];
    if (!r) return;
    if (!r.started) r.players = r.players.filter(p => p.id !== ws.pid);
    if (!r.players.some(p => p.ws.readyState === 1)) { stop(r); delete rooms[r.code]; }
    else broadcast(r);
  });
});

server.listen(PORT, () => console.log('Listening on ' + PORT));
