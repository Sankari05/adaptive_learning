// ========== CODEMASTER — API-BACKED NAV & UTILITIES ==========
const API = 'http://localhost:5000';

const CM = {
  getToken()  { return localStorage.getItem('cm_token') || null; },
  setToken(t) { localStorage.setItem('cm_token', t); },
  clearToken(){ localStorage.removeItem('cm_token'); },
  getUser()  { try { return JSON.parse(localStorage.getItem('cm_user')); } catch { return null; } },
  setUser(u) { localStorage.setItem('cm_user', JSON.stringify(u)); },
  clearUser(){ localStorage.removeItem('cm_user'); },
  authHeaders() {
    const t = this.getToken();
    return t ? { 'Authorization': 'Bearer ' + t, 'Content-Type': 'application/json' }
             : { 'Content-Type': 'application/json' };
  },
  async apiFetch(path, options) {
    options = options || {};
    options.headers = Object.assign(this.authHeaders(), options.headers || {});
    try {
      const res = await fetch(API + path, options);
      const json = await res.json();
      return { ok: res.ok, status: res.status, data: json };
    } catch (e) {
      return { ok: false, status: 0, data: { error: 'Network error — is the server running?' } };
    }
  },
  async register(name, email, password, goal) {
    const r = await this.apiFetch('/api/auth/register', {
      method: 'POST', body: JSON.stringify({ name, email, password, goal })
    });
    if (r.ok && r.data.data) { this.setToken(r.data.data.token); this.setUser(r.data.data.user); }
    return r;
  },
  async login(email, password) {
    const r = await this.apiFetch('/api/auth/login', {
      method: 'POST', body: JSON.stringify({ email, password })
    });
    if (r.ok && r.data.data) { this.setToken(r.data.data.token); this.setUser(r.data.data.user); }
    return r;
  },
  logout() { this.clearToken(); this.clearUser(); window.location.href = 'index.html'; },
  async refreshUser() {
    const r = await this.apiFetch('/api/auth/me');
    if (r.ok && r.data.data) { this.setUser(r.data.data); return r.data.data; }
    if (r.status === 401) { this.logout(); }
    return null;
  },
  requireAuth() {
    if (!this.getToken() || !this.getUser()) {
      localStorage.setItem('cm_redirect', window.location.pathname.split('/').pop());
      window.location.href = 'login.html';
      return false;
    }
    return true;
  },
  async getStats() {
    const r = await this.apiFetch('/api/stats');
    return r.ok ? r.data.data : null;
  },
  async submitSelfTest(payload) {
    const r = await this.apiFetch('/api/selftest/submit', {
      method: 'POST', body: JSON.stringify(payload)
    });
    if (r.ok && r.data.data) {
      const u = this.getUser();
      if (u) { u.level = r.data.data.level; this.setUser(u); }
    }
    return r;
  },
  async submitPractice(payload) {
    return await this.apiFetch('/api/practice/submit', {
      method: 'POST', body: JSON.stringify(payload)
    });
  },
  async getDownloads() {
    const r = await this.apiFetch('/api/downloads');
    return r.ok ? r.data.data : [];
  },
  async saveDownload(name, course, level) {
    return await this.apiFetch('/api/downloads', {
      method: 'POST', body: JSON.stringify({ name, course, level })
    });
  },
  async deleteDownload(name) {
    return await this.apiFetch('/api/downloads/' + encodeURIComponent(name), { method: 'DELETE' });
  },
  async getLeaderboard(period) {
    period = period || 'day';
    const r = await this.apiFetch('/api/leaderboard?period=' + period);
    return r.ok ? r.data.data : [];
  },
  async joinContest(contestName) {
    return await this.apiFetch('/api/contest/join', {
      method: 'POST', body: JSON.stringify({ contest_name: contestName })
    });
  },
  async updateProfile(updates) {
    return await this.apiFetch('/api/profile', {
      method: 'PUT', body: JSON.stringify(updates)
    });
  },
};

function renderNav(activePage) {
  const user = CM.getUser();
  const pages = [
    {id:'home',label:'Home',url:'index.html'},
    {id:'selftest',label:'Self Test',url:'selftest.html'},
    {id:'learn',label:'Learn',url:'learn.html'},
    {id:'practice',label:'Practice',url:'practice.html'},
    {id:'contest',label:'Contest',url:'contest.html'},
    {id:'leaderboard',label:'Leaderboard',url:'leaderboard.html'},
    {id:'offline',label:'Offline',url:'offline.html'},
  ];
  const nav = document.getElementById('main-nav');
  if (!nav) return;
  const links = pages.map(p =>
    '<button class="nav-link' + (activePage===p.id?' active':'') + '" onclick="gatedNav(\'' + p.url + '\')">' + p.label + '</button>'
  ).join('');
  let right;
  if (user) {
    right = '<div class="nav-user-chip" onclick="window.location.href=\'profile.html\'">' +
      '<div class="nav-avatar">' + user.name[0].toUpperCase() + '</div>' +
      '<span class="nav-username">' + user.name.split(' ')[0] + '</span>' +
      '</div><button class="btn-logout" onclick="CM.logout()">Logout</button>';
  } else {
    right = '<button class="btn-nav-login" onclick="window.location.href=\'login.html\'">Login</button>' +
      '<button class="btn-nav-register" onclick="window.location.href=\'register.html\'">Register</button>';
  }
  nav.innerHTML = '<div class="nav-logo" onclick="window.location.href=\'index.html\'">' +
    '<div class="logo-icon">⚡</div>Code<span style="color:var(--gray-700)">Master</span></div>' +
    '<div class="nav-links">' + links + '</div><div class="nav-right">' + right + '</div>';
}

function gatedNav(page) {
  if (!CM.getToken() && page !== 'index.html') {
    localStorage.setItem('cm_redirect', page);
    showToast('Please login to access this feature', 'info');
    setTimeout(() => window.location.href = 'login.html', 800);
    return;
  }
  window.location.href = page;
}

function showToast(msg, type) {
  type = type || 'info';
  const t = document.getElementById('toast');
  if (!t) return;
  t.textContent = msg;
  t.className = 'toast show ' + type;
  clearTimeout(window._toastTimer);
  window._toastTimer = setTimeout(function() { t.classList.remove('show'); }, 3200);
}

var BOT_KB = {
  'array':'📦 An <strong>array</strong> is an ordered collection. Access by index in O(1). Methods: push, pop, slice, map, filter.',
  'loop':'🔄 A <strong>loop</strong> repeats code. Types:<br>• <code>for</code> — known iterations<br>• <code>while</code> — condition-based<br>• <code>do-while</code> — runs at least once',
  'function':'⚙️ A <strong>function</strong> is a reusable code block. Example:<br><code>function add(a,b){ return a+b; }</code>',
  'recursion':'♻️ <strong>Recursion</strong> = function calling itself. Needs a base case and a recursive case.',
  'oop':'🧩 <strong>OOP pillars:</strong><br>• Encapsulation • Inheritance • Polymorphism • Abstraction',
  'sorting':'🔢 Algorithms:<br>• Bubble O(n²) • Merge O(n log n) • Quick O(n log n) avg • Insertion O(n) best',
  'string':'📝 A string is a char sequence. Key ops: .length, .toUpperCase(), .includes(), .slice(), .trim().',
  'pointer':'🔗 A <strong>pointer</strong> stores a memory address. Used in C/C++ for dynamic memory.',
  'stack':'📚 <strong>Stack</strong> = LIFO. Ops: push(), pop(), peek(). Used in undo, function calls.',
  'queue':'🎫 <strong>Queue</strong> = FIFO. Ops: enqueue(), dequeue(). Used in scheduling, BFS.',
  'linked list':'🔗 Nodes pointing to next. O(1) insert, O(n) search. Dynamic size.',
  'tree':'🌳 Hierarchical structure. BST: left < root < right. Traversals: inorder, preorder, postorder.',
  'big o':'📊 O(1) constant · O(log n) binary search · O(n) linear · O(n²) nested loops',
  'hash':'🗂️ Maps keys → values in O(1) avg. Used in dictionaries, caches, sets.',
  'binary search':'🔍 Divides sorted array in half each step. O(log n). Requires sorted input.',
};

var chatOpen = false;
function initChatbot() {
  var div = document.createElement('div');
  div.innerHTML = '<button class="chatbot-fab" onclick="toggleChatbot()" title="Ask CodeBot">🤖<span class="fab-badge">!</span></button>' +
    '<div class="chatbot-window" id="chatbot-window"><div class="chatbot-head"><div class="bot-avatar">🤖</div>' +
    '<div><h4>CodeBot</h4><p>Coding doubt assistant — 24/7</p></div>' +
    '<button class="chatbot-close" onclick="toggleChatbot()">✕</button></div>' +
    '<div class="chatbot-messages" id="chatbot-msgs"><div class="chat-msg bot">👋 Hi! Ask me about arrays, loops, OOP, Big O, or any coding concept!</div></div>' +
    '<div class="quick-chips" id="quick-chips">' +
    '<span class="quick-chip" onclick="quickAsk(\'What is an array?\')">Arrays</span>' +
    '<span class="quick-chip" onclick="quickAsk(\'Explain recursion\')">Recursion</span>' +
    '<span class="quick-chip" onclick="quickAsk(\'What is Big O?\')">Big O</span>' +
    '<span class="quick-chip" onclick="quickAsk(\'What is OOP?\')">OOP</span>' +
    '<span class="quick-chip" onclick="quickAsk(\'What is a stack?\')">Stack</span></div>' +
    '<div class="chatbot-input"><input type="text" id="chat-input" placeholder="Ask a coding question..." onkeydown="if(event.key===\'Enter\')sendChat()">' +
    '<button onclick="sendChat()">➤</button></div></div>';
  document.body.appendChild(div);
}
function toggleChatbot() {
  chatOpen = !chatOpen;
  var w = document.getElementById('chatbot-window');
  if (w) { if (chatOpen) w.classList.add('open'); else w.classList.remove('open'); }
  var badge = document.querySelector('.fab-badge');
  if (badge) badge.style.display = 'none';
}
function quickAsk(q) {
  var inp = document.getElementById('chat-input');
  if (inp) inp.value = q;
  sendChat();
  var chips = document.getElementById('quick-chips');
  if (chips) chips.style.display = 'none';
}
function sendChat() {
  var input = document.getElementById('chat-input');
  var msgs = document.getElementById('chatbot-msgs');
  var q = (input ? input.value : '').trim();
  if (!q) return;
  msgs.innerHTML += '<div class="chat-msg user">' + q.replace(/</g,'&lt;') + '</div>';
  if (input) input.value = '';
  setTimeout(function() {
    var lq = q.toLowerCase(), ans = null;
    for (var key in BOT_KB) { if (lq.indexOf(key) !== -1) { ans = BOT_KB[key]; break; } }
    if (!ans) {
      if (lq.indexOf('hello') !== -1 || lq.indexOf('hi') !== -1)
        ans = '👋 Hello! Ask me about arrays, loops, recursion, OOP, Big O, stacks, or queues!';
      else if (lq.indexOf('help') !== -1)
        ans = 'I can explain: arrays, loops, functions, recursion, OOP, sorting, Big O, stacks, queues, trees.';
      else
        ans = 'No specific answer for that yet. Try: arrays, loops, recursion, OOP, sorting, Big O, stacks, or queues!';
    }
    msgs.innerHTML += '<div class="chat-msg bot">' + ans + '</div>';
    msgs.scrollTop = msgs.scrollHeight;
  }, 600);
  msgs.scrollTop = msgs.scrollHeight;
}
