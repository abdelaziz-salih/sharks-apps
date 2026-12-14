/* Sharks generated-app runtime.
   Renders whatever the model wrote into assets/generated/. No app-specific code here. */
(function () {
  'use strict';

  var SCREENS = window.SHARKS_SCREENS || [];
  var SCHEMA = {};
  var SEED = {};
  var RULES = {};
  var ROLE = null;
  var TAB = 0;
  var Q = '';

  function $(id) { return document.getElementById(id); }
  function el(t, c, x) { var n = document.createElement(t); if (c) n.className = c; if (x != null) n.textContent = x; return n; }
  function esc(s) { return String(s == null ? '' : s).replace(/[&<>"]/g, function (c) { return ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' })[c]; }); }

  /* ---------- storage ---------- */
  var K = 'sharks.app.data.' + (SCHEMA.app || 'app');
  function load() {
    try { var raw = localStorage.getItem(K); if (raw) return JSON.parse(raw); } catch (e) {}
    return JSON.parse(JSON.stringify(SEED));
  }
  function save(d) { try { localStorage.setItem(K, JSON.stringify(d)); } catch (e) {} }
  var DATA = null;

  function rows(entity) { return (DATA && DATA[entity]) || []; }
  function entityDef(name) {
    var list = SCHEMA.entities || [];
    for (var i = 0; i < list.length; i++) if (list[i].name === name) return list[i];
    return { name: name, fields: [] };
  }

  /* ---------- formatting ---------- */
  function money(v) {
    var n = Number(v) || 0;
    return n.toLocaleString('en-EG', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  }
  function cell(field, value) {
    if (value == null || value === '') return '—';
    if (field.type === 'money') return money(value);
    if (field.type === 'number') return String(value);
    return String(value);
  }

  /* ---------- roles ---------- */
  function roleNames() {
    var r = RULES.roles || {};
    var out = Object.keys(r).map(function (k) { return r[k].name || k; });
    return out.length ? out : ['Admin'];
  }
  function roleKey() {
    var r = RULES.roles || {};
    var keys = Object.keys(r);
    for (var i = 0; i < keys.length; i++) if ((r[keys[i]].name || keys[i]) === ROLE) return keys[i];
    return keys[0];
  }
  function canSee(screen) {
    var r = RULES.roles || {};
    var k = roleKey();
    var entry = r[k];
    if (!entry) return true;
    if (!entry.screens || !entry.screens.length) return true;
    return entry.screens.indexOf(screen.id) > -1;
  }
  function canDo(action) {
    var r = RULES.roles || {};
    var entry = r[roleKey()] || {};
    if (entry.readOnly) return false;
    if (!entry.can || !entry.can.length) return true;
    return entry.can.indexOf(action) > -1;
  }
  function nowIso() {
    var d = new Date();
    function p(n) { return (n < 10 ? '0' : '') + n; }
    return d.getFullYear() + '-' + p(d.getMonth() + 1) + '-' + p(d.getDate()) + ' ' + p(d.getHours()) + ':' + p(d.getMinutes());
  }

  function commit(next) {
    // every write goes through here, so a role that cannot write cannot write
    if (!canDo('add') && !canDo('edit') && !canDo('delete')) return false;
    DATA = next; save(DATA); return true;
  }

  /* ---------- render ---------- */
  function render() {
    var app = $('app');
    app.innerHTML = '';
    var visible = SCREENS.filter(canSee);
    if (!visible.length) {
      app.appendChild(emptyBox('No screens for this role', 'This role cannot see any screen in this app yet.'));
      return;
    }
    if (TAB >= visible.length) TAB = 0;
    var s = visible[TAB];

    var head = el('header', 'top');
    head.innerHTML = '<div class="brand"><span class="dot"></span><b>' + esc(SCHEMA.app || 'App') + '</b></div>' +
      '<div class="role">' + esc(ROLE) + '</div>';
    app.appendChild(head);

    var tabs = el('nav', 'tabs');
    visible.forEach(function (sc, i) {
      var b = el('button', 'tab' + (i === TAB ? ' on' : ''), sc.title);
      b.addEventListener('click', function () { TAB = i; Q = ''; render(); });
      tabs.appendChild(b);
    });
    app.appendChild(tabs);

    var main = el('main', 'body');
    if (s.kind === 'dashboard') main.appendChild(dashboard(s));
    else if (s.kind === 'group') main.appendChild(groupScreen(s));
    else if (s.kind === 'standings') main.appendChild(standingsScreen(s));
    else if (s.kind === 'compare') main.appendChild(compareScreen(s));
    else main.appendChild(listScreen(s));
    app.appendChild(main);
  }

  function listScreen(s) {
    var wrap = el('div', 'listwrap');
    var def = entityDef(s.entity);
    var cols = (s.columns || []).map(function (c) {
      for (var i = 0; i < def.fields.length; i++) if (def.fields[i].name === c) return def.fields[i];
      return { name: c, type: 'text' };
    });
    if (!cols.length) cols = (def.fields || []).slice(0, 4);
    if (cols.length > 4) cols = cols.slice(0, 4);

    if (s.__filter) {
      var fb = el('div', 'filterbar');
      var lbl = el('span', '', 'Filtered: ' + s.__filter.field + ' = ' + s.__filter.value);
      var clr = el('button', 'ghost sm', 'Clear');
      clr.addEventListener('click', function () { render(); });
      fb.appendChild(lbl); fb.appendChild(clr);
      wrap.appendChild(fb);
    }
    var bar = el('div', 'listbar');
    var search = el('input', 'search');
    search.placeholder = 'Search ' + (s.entity || '') + '…';
    search.value = Q;
    search.addEventListener('input', function () { Q = search.value; paintRows(); });
    bar.appendChild(search);
    if (canDo('add')) {
      var add = el('button', 'primary sm', '+ Add');
      add.addEventListener('click', function () { form(s, def, null); });
      bar.appendChild(add);
    }
    wrap.appendChild(bar);

    var host = el('div', 'rows');
    wrap.appendChild(host);

    function paintRows() {
      host.innerHTML = '';
      var all = rows(s.entity);
      if (s.__filter) all = all.filter(function (r) { return String(r[s.__filter.field]) === String(s.__filter.value); });
      var q = Q.trim().toLowerCase();
      var shown = q ? all.filter(function (r) {
        return Object.keys(r).some(function (k) { return String(r[k]).toLowerCase().indexOf(q) > -1; });
      }) : all;
      if (!shown.length) {
        host.appendChild(emptyBox(all.length ? 'Nothing matches “' + Q + '”' : 'No ' + (s.entity || 'records') + ' yet',
          all.length ? 'Clear the search to see everything.' : 'Tap Add to put the first one in.'));
        return;
      }
      var wrapx = el('div', 'gridwrap');
      var table = el('table', 'grid');
      var thead = el('thead');
      var tr = el('tr');
      cols.forEach(function (c) { tr.appendChild(el('th', '', c.name)); });
      thead.appendChild(tr); table.appendChild(thead);
      var tb = el('tbody');
      shown.forEach(function (r) {
        var row = el('tr');
        cols.forEach(function (c) {
          var td = el('td', c.type === 'money' || c.type === 'number' ? 'num' : '');
          td.textContent = cell(c, r[c.name]);
          row.appendChild(td);
        });
        row.addEventListener('click', function () {
          if (canDo('edit')) form(s, def, r);
          else view(s, def, r);
        });
        tb.appendChild(row);
      });
      table.appendChild(tb);
      wrapx.appendChild(table);
      host.appendChild(wrapx);
      host.appendChild(el('div', 'count', shown.length + ' of ' + all.length));
    }
    paintRows();
    return wrap;
  }

  function dashboard(s) {
    var wrap = el('div', 'dash');
    var blocks = s.blocks || [];
    if (!blocks.length) return emptyBox('Nothing to show', 'This dashboard has no blocks defined.');
    blocks.forEach(function (b) {
      var card = el('div', 'card');
      var value = 0;
      var list = rows(b.entity);
      if (b.filter) list = list.filter(function (r) { return String(r[b.filter.field]) === String(b.filter.value); });
      if (b.op === 'count') value = list.length;
      else list.forEach(function (r) { value += Number(r[b.field]) || 0; });
      if (b.op === 'avg') value = list.length ? value / list.length : 0;
      var btype = 'money';
      var defs = entityDef(b.entity).fields || [];
      for (var di = 0; di < defs.length; di++) if (defs[di].name === b.field) btype = defs[di].type;
      var shown = b.op === 'count' ? String(value)
        : (btype === 'money' ? money(value)
          : Number(value).toLocaleString('en-EG', { maximumFractionDigits: b.op === 'avg' ? 1 : 0 }));
      card.innerHTML = '<div class="lbl">' + esc(b.label) + '</div>' +
        '<div class="val">' + shown + '</div>' +
        '<div class="sub">' + list.length + ' ' + esc((b.entity || '') + (list.length === 1 ? '' : 's')).toLowerCase() + (b.filter ? ' · ' + esc(b.filter.value) : '') + '</div>';
      card.addEventListener('click', function () {
        if (b.open) {
          for (var i = 0; i < SCREENS.length; i++) if (SCREENS[i].id === b.open) { TAB = i; render(); return; }
        }
        if (b.entity) {
          SCREENS.push({ id: '__drill', title: b.label, kind: 'list', entity: b.entity,
            columns: (entityDef(b.entity).fields || []).slice(0, 4).map(function (f) { return f.name; }),
            __filter: b.filter || null, can: [] });
          TAB = SCREENS.length - 1; render();
        }
      });
      wrap.appendChild(card);
    });
    var note = el('div', 'hint', 'Every number here is added up from the records in this app, not from sample data.');
    wrap.appendChild(note);
    return wrap;
  }

  function groupScreen(s) {
    var wrap = el('div', 'listwrap');
    var list = rows(s.entity);
    var groups = {};
    list.forEach(function (r) {
      var k = String(r[s.groupBy] == null ? '—' : r[s.groupBy]);
      groups[k] = groups[k] || { n: 0, sum: 0 };
      groups[k].n++;
      groups[k].sum += Number(r[s.field]) || 0;
    });
    var keys = Object.keys(groups).sort();
    if (!keys.length) return emptyBox('Nothing to group yet', 'Add ' + (s.entity || 'records') + ' first.');
    var byCount = !!s.count || !s.field;
    var val = function (k) { return byCount ? groups[k].n : groups[k].sum; };
    var max = keys.reduce(function (m, k) { return Math.max(m, val(k)); }, 0) || 1;
    var host = el('div', 'glist');
    keys.forEach(function (k) {
      var row = el('div', 'grow');
      var pct = Math.round((val(k) / max) * 100);
      row.innerHTML = '<div class="gt"><span class="gn">' + esc(k) + '</span><span class="gv">' +
        (byCount ? String(groups[k].n) : money(groups[k].sum)) + '</span></div>' +
        '<div class="gbar"><i style="width:' + pct + '%"></i></div>' +
        '<div class="gs">' + groups[k].n + ' record' + (groups[k].n === 1 ? '' : 's') + '</div>';
      row.addEventListener('click', function () {
        SCREENS.push({ id: '__g', title: k, kind: 'list', entity: s.entity,
          columns: (entityDef(s.entity).fields || []).slice(0, 4).map(function (f) { return f.name; }),
          __filter: { field: s.groupBy, value: k }, can: [] });
        TAB = SCREENS.length - 1; render();
      });
      host.appendChild(row);
    });
    wrap.appendChild(host);
    wrap.appendChild(el('div', 'hint', 'Tap a group to see the records behind it.'));
    return wrap;
  }


  function compareScreen(s) {
    var wrap = el('div', 'cmp');
    var list = rows(s.entity);
    var dateField = s.date || 'date';
    if (!list.length) return emptyBox('Nothing to compare yet', 'Add ' + (s.entity || 'records') + ' with a date and a value.');
    var buckets = {};
    list.forEach(function (r) {
      var d = String(r[dateField] || '');
      var k = d.slice(0, 7);
      if (k.length !== 7) return;
      buckets[k] = buckets[k] || { sum: 0, count: 0 };
      buckets[k].sum += Number(r[s.field]) || 0;
      buckets[k].count++;
    });
    var keys = Object.keys(buckets).sort().reverse();
    if (!keys.length) return emptyBox('No dated records yet', 'The ' + (dateField) + ' field is empty on every record.');
    var thisK = keys[0], lastK = keys[1] || null;
    var a = buckets[thisK], b = lastK ? buckets[lastK] : { sum: 0, count: 0 };
    var delta = b.sum ? ((a.sum - b.sum) / b.sum) * 100 : (a.sum ? 100 : 0);
    var max = Math.max(a.sum, b.sum) || 1;
    var head = el('div', 'cmphead');
    head.innerHTML = '<div class="lbl">' + esc(s.label || (s.field + ' by month')) + '</div>' +
      '<div class="big">' + money(a.sum) + '</div>' +
      '<div class="sub">' + esc(thisK) + ' · ' + a.count + ' record' + (a.count === 1 ? '' : 's') + '</div>';
    wrap.appendChild(head);
    var rowsBox = el('div', 'cmplist');
    [{ k: thisK, v: a, t: 'Latest month' }, { k: lastK, v: b, t: 'Month before' }].forEach(function (x) {
      if (!x.k) return;
      var row = el('div', 'cmprow');
      var pct = Math.round((x.v.sum / max) * 100);
      row.innerHTML = '<div class="cmpt"><span>' + x.t + '</span><span class="cmpv">' + money(x.v.sum) + '</span></div>' +
        '<div class="gbar"><i style="width:' + pct + '%"></i></div>' +
        '<div class="gs">' + esc(x.k) + ' · ' + x.v.count + ' record' + (x.v.count === 1 ? '' : 's') + '</div>';
      rowsBox.appendChild(row);
    });
    wrap.appendChild(rowsBox);
    var line = lastK
      ? (delta === 0 ? 'Level with the month before' : (delta > 0 ? 'Up ' : 'Down ') + (delta > 0 ? '+' : '') + delta.toFixed(1) + '% against the month before')
      : 'Only one month of records so far, so there is nothing to compare against yet';
    wrap.appendChild(el('div', 'hint', line + '. Both numbers are added up from the records in this app.'));
    return wrap;
  }

  function standingsScreen(s) {
    var res = rows(s.entity);
    var table = {};
    function slot(n) {
      n = String(n == null ? '' : n).trim();
      if (!n) return null;
      if (!table[n]) table[n] = { team: n, p: 0, w: 0, d: 0, l: 0, gf: 0, ga: 0 };
      return table[n];
    }
    // every team known to the app starts on zero, so a team with no results still shows
    if (s.teams) rows(s.teams).forEach(function (t) { slot(t[s.teamName || 'name']); });
    res.forEach(function (r) {
      var h = slot(r[s.home]), a = slot(r[s.away]);
      if (!h || !a) return;
      var hg = Number(r[s.gf]), ag = Number(r[s.ga]);
      if (isNaN(hg) || isNaN(ag)) return;
      h.p++; a.p++; h.gf += hg; h.ga += ag; a.gf += ag; a.ga += hg;
      if (hg > ag) { h.w++; a.l++; } else if (hg < ag) { a.w++; h.l++; } else { h.d++; a.d++; }
    });
    var list = Object.keys(table).map(function (k) { return table[k]; });
    if (!list.length) return emptyBox('No results yet', 'Add ' + (s.entity || 'results') + ' and the table builds itself.');
    list.forEach(function (t) { t.pts = t.w * 3 + t.d; t.gd = t.gf - t.ga; });
    list.sort(function (a, b) { return b.pts - a.pts || b.gd - a.gd || b.gf - a.gf || a.team.localeCompare(b.team); });
    var host = el('div', 'stand');
    var head = el('div', 'srow shead');
    head.innerHTML = '<span class="n">#</span><span class="t">' + esc(s.teamLabel || 'Team') + '</span>' +
      '<span class="v">P</span><span class="v">W</span><span class="v">D</span><span class="v">GD</span><span class="v">Pts</span>';
    host.appendChild(head);
    list.forEach(function (t, i) {
      var row = el('div', 'srow');
      row.innerHTML = '<span class="n">' + (i + 1) + '</span><span class="t">' + esc(t.team) + '</span>' +
        '<span class="v">' + t.p + '</span><span class="v">' + t.w + '</span><span class="v">' + t.d + '</span>' +
        '<span class="v">' + (t.gd > 0 ? '+' + t.gd : t.gd) + '</span><span class="p">' + t.pts + '</span>';
      host.appendChild(row);
    });
    var wrap = el('div', 'listwrap');
    wrap.appendChild(host);
    wrap.appendChild(el('div', 'hint', 'Built from ' + res.length + ' ' + (s.entity || 'result').toLowerCase() + (res.length === 1 ? '' : 's') + ' in this app. Win 3, draw 1.'));
    return wrap;
  }


  /* records in other entities that belong to this one: Entry.employee = "Ali" belongs to Employee.name = "Ali" */
  function relatedGroups(entity, rec) {
    var out = [];
    var mine = (entityDef(entity).fields || []);
    var ent = String(entity).toLowerCase();

    // forward: this record points at another entity, e.g. Entry.account = "Cash" belongs to Account.name
    function isRef(t) { return t === 'text' || t === 'select'; }
    mine.forEach(function (f) {
      if (!isRef(f.type)) return;
      var v = rec[f.name];
      if (v == null || !String(v).length) return;
      var stem = String(f.name).toLowerCase().replace(/id$/, '');
      (SCHEMA.entities || []).forEach(function (e) {
        if (String(e.name).toLowerCase() !== stem) return;
        var nameField = (e.fields || []).filter(function (x) { return x.type === 'text'; })[0] ||
                        (e.fields || []).filter(function (x) { return x.type === 'select'; })[0];
        if (!nameField) return;
        var hits = rows(e.name).filter(function (r) { return String(r[nameField.name]) === String(v); });
        if (hits.length) out.push({ entity: e.name, field: nameField.name, value: String(v), count: hits.length });
      });
    });

    // back: other records point at this one, e.g. SalaryPayment.employee = "Ali" belongs to Employee.name = "Ali"
    var label = mine.filter(function (f) { return isRef(f.type) && rec[f.name] != null && String(rec[f.name]).length; })[0];
    if (label) {
      var value = String(rec[label.name]);
      (SCHEMA.entities || []).forEach(function (e) {
        if (e.name === entity) return;
        (e.fields || []).forEach(function (f) {
          if (!isRef(f.type)) return;
          var stem = String(f.name).toLowerCase();
          if (!(stem === ent || stem === ent + 'name' || stem === ent + 'id' || stem.replace(/id$/, '') === ent)) return;
          var hits = rows(e.name).filter(function (r) { return String(r[f.name]) === value; });
          if (hits.length) out.push({ entity: e.name, field: f.name, value: value, count: hits.length });
        });
      });
    }
    return out;
  }

  function relatedBlock(entity, rec) {
    var groups = relatedGroups(entity, rec);
    if (!groups.length) return null;
    var box = el('div', 'hist');
    box.appendChild(el('div', 'label', 'Connected records'));
    groups.forEach(function (g) {
      var line = el('div', 'hline rel');
      line.innerHTML = '<div class="hmeta">' + esc(g.entity) + ' · ' + g.count + ' record' + (g.count === 1 ? '' : 's') +
        ' with ' + esc(g.field) + ' = ' + esc(g.value) + '</div>';
      line.addEventListener('click', function () {
        SCREENS.push({ id: '__rel', title: g.entity + ' · ' + g.value, kind: 'list', entity: g.entity,
          columns: (entityDef(g.entity).fields || []).slice(0, 4).map(function (f) { return f.name; }),
          __filter: { field: g.field, value: g.value }, can: [] });
        TAB = SCREENS.length - 1;
        var ov = document.querySelector('.sheet'); if (ov) ov.remove();
        render();
      });
      box.appendChild(line);
    });
    return box;
  }

  function historyBlock(rec) {
    var h = rec && rec.__history;
    if (!h || !h.length) return null;
    var box = el('div', 'hist');
    box.appendChild(el('div', 'label', 'History'));
    h.slice().reverse().forEach(function (e) {
      var line = el('div', 'hline');
      var text = e.at + ' · ' + (e.by || 'user') + ' · ' + (e.what || 'changed');
      line.appendChild(el('div', 'hmeta', text));
      if (e.diff) {
        e.diff.forEach(function (d) {
          line.appendChild(el('div', 'hdiff', d.field + ': ' + (d.from == null || d.from === '' ? 'empty' : d.from) + ' → ' + (d.to == null || d.to === '' ? 'empty' : d.to)));
        });
      }
      box.appendChild(line);
    });
    return box;
  }

  function view(screen, def, rec) {
    var overlay = el('div', 'sheet');
    var box = el('div', 'sheetbox');
    box.appendChild(el('h2', '', def.name || 'Record'));
    (def.fields || []).forEach(function (f) {
      var row = el('div', 'field');
      row.appendChild(el('span', 'fl', f.name));
      row.appendChild(el('span', 'fv', cell(f, rec[f.name])));
      box.appendChild(row);
    });
    var rb = relatedBlock(def.name, rec);
    if (rb) box.appendChild(rb);
    var hb = historyBlock(rec);
    if (hb) box.appendChild(hb);
    box.appendChild(el('p', 'hint', 'Your role can read this screen but not change it.'));
    var actions = el('div', 'sheetactions');
    var close = el('button', 'ghost sm', 'Close');
    close.addEventListener('click', function () { overlay.remove(); });
    actions.appendChild(close);
    box.appendChild(actions);
    overlay.appendChild(box);
    overlay.addEventListener('click', function (e) { if (e.target === overlay) overlay.remove(); });
    document.body.appendChild(overlay);
  }

  function form(screen, def, existing) {
    var overlay = el('div', 'sheet');
    var box = el('div', 'sheetbox');
    var isNew = !existing;
    box.appendChild(el('h2', '', (isNew ? 'New ' : 'Edit ') + (def.name || 'record')));
    var inputs = {};
    (def.fields || []).forEach(function (f) {
      var row = el('label', 'field');
      row.appendChild(el('span', 'fl', f.name));
      var inp;
      if (f.type === 'select' && f.options && f.options.length) {
        inp = el('select', 'fi');
        f.options.forEach(function (o) { var op = el('option', '', o); op.value = o; inp.appendChild(op); });
      } else {
        inp = el('input', 'fi');
        inp.type = f.type === 'money' || f.type === 'number' ? 'number' : f.type === 'date' ? 'date' : 'text';
        if (f.type === 'money' || f.type === 'number') inp.step = '0.01';
      }
      if (existing && existing[f.name] != null) inp.value = existing[f.name];
      inputs[f.name] = inp;
      row.appendChild(inp);
      box.appendChild(row);
    });
    var actions = el('div', 'sheetactions');
    var cancel = el('button', 'ghost sm', 'Cancel');
    cancel.addEventListener('click', function () { overlay.remove(); });
    var ok = el('button', 'primary sm', isNew ? 'Add' : 'Save');
    ok.addEventListener('click', function () {
      var rec = existing ? JSON.parse(JSON.stringify(existing)) : {};
      var bad = null;
      (def.fields || []).forEach(function (f) {
        var v = inputs[f.name].value;
        if (v === '' && f.required) bad = f.name;
        rec[f.name] = (f.type === 'money' || f.type === 'number') ? (v === '' ? 0 : Number(v)) : v;
      });
      if (bad) { alert('Please fill: ' + bad); return; }
      if (screen && screen.rule && screen.rule.equal) {
        var a = Number(rec[screen.rule.equal[0]]) || 0, b = Number(rec[screen.rule.equal[1]]) || 0;
        if (Math.abs(a - b) > 0.005) { alert(screen.rule.message || (screen.rule.equal[0] + ' and ' + screen.rule.equal[1] + ' must be equal')); return; }
      }
      var next = JSON.parse(JSON.stringify(DATA));
      next[def.name] = next[def.name] || [];
      if (isNew) {
        rec.id = 'r' + Date.now().toString(36);
        rec.__history = [{ at: nowIso(), by: ROLE, what: 'created' }];
        next[def.name].push(rec);
      } else {
        var before = (existing && existing.__history) ? existing.__history.slice() : [];
        var diff = [];
        (def.fields || []).forEach(function (f) {
          var a = existing ? existing[f.name] : null, b = rec[f.name];
          if (String(a == null ? '' : a) !== String(b == null ? '' : b)) {
            diff.push({ field: f.name, from: a, to: b });
          }
        });
        if (diff.length) {
          before.push({ at: nowIso(), by: ROLE, what: 'changed', diff: diff });
          rec.__history = before;
        } else {
          rec.__history = before;
        }
        next[def.name] = next[def.name].map(function (r) { return (existing && r.id === existing.id) ? rec : r; });
      }
      if (!commit(next)) { alert('Your role cannot change records in this app.'); return; }
      overlay.remove(); render();
    });
    actions.appendChild(cancel); actions.appendChild(ok);
    if (!isNew) {
      var rb2 = relatedBlock(def.name, existing);
      if (rb2) box.appendChild(rb2);
      var hb2 = historyBlock(existing);
      if (hb2) box.appendChild(hb2);
    }
    if (!isNew && canDo('delete')) {
      var del = el('button', 'danger sm', 'Delete');
      del.addEventListener('click', function () {
        if (!canDo('delete')) { alert('Your role cannot delete records.'); return; }
        var next = JSON.parse(JSON.stringify(DATA));
        next[def.name] = rows(def.name).filter(function (r) { return r.id !== existing.id; });
        next['__deleted'] = next['__deleted'] || [];
        next['__deleted'].push({ entity: def.name, at: nowIso(), by: ROLE, record: existing });
        if (!commit(next)) { alert('Your role cannot delete records.'); return; }
        overlay.remove(); render();
      });
      actions.appendChild(del);
    }
    box.appendChild(actions);
    overlay.appendChild(box);
    overlay.addEventListener('click', function (e) { if (e.target === overlay) overlay.remove(); });
    document.body.appendChild(overlay);
  }

  function emptyBox(title, text) {
    var d = el('div', 'empty');
    d.innerHTML = '<div class="em">◍</div><p><b>' + esc(title) + '</b><br>' + esc(text) + '</p>';
    return d;
  }

  /* ---------- boot ---------- */
  function pickRole(cb) {
    var names = roleNames();
    if (names.length === 1) { ROLE = names[0]; cb(); return; }
    var overlay = el('div', 'sheet');
    var box = el('div', 'sheetbox');
    box.appendChild(el('h2', '', 'Who is using this?'));
    box.appendChild(el('p', 'hint', 'Each role sees only its own screens.'));
    names.forEach(function (n) {
      var b = el('button', 'primary sm wide', n);
      b.addEventListener('click', function () { ROLE = n; overlay.remove(); cb(); });
      box.appendChild(b);
    });
    overlay.appendChild(box);
    document.body.appendChild(overlay);
  }

  function loadJson(path, cb) {
    var xhr = new XMLHttpRequest();
    xhr.open('GET', path, true);
    xhr.onreadystatechange = function () {
      if (xhr.readyState !== 4) return;
      try { cb(JSON.parse(xhr.responseText)); } catch (e) { cb(null); }
    };
    xhr.send();
  }

  window.sharksBack = function () { return false; };

  loadJson('generated/schema.json', function (s) {
    SCHEMA = s || {};
    loadJson('generated/rules.json', function (r) {
      RULES = r || {};
      loadJson('generated/seed.json', function (sd) {
        SEED = sd || {};
        DATA = load();
        pickRole(function () { render(); });
      });
    });
  });
})();
