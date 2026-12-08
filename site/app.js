(function () {
  'use strict';
  var KIND = ['novice', 'easy', 'intermediate', 'advanced', 'expert', 'freeride', 'other'];
  var LABEL = { novice: 'green', easy: 'blue', intermediate: 'red', advanced: 'black', expert: 'expert', freeride: 'freeride', other: 'other' };
  var PAGE = 48;
  var state = { resorts: [], weather: {}, shown: PAGE };
  var $ = function (id) { return document.getElementById(id); };

  function esc(s) { return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]; }); }
  function snow72(r) {
    var w = state.weather[String(r.id)];
    if (!w || !w.top) return 0;
    return w.top.reduce(function (a, d) { return a + (d.snowCm || 0); }, 0);
  }
  function day(d) {
    var dt = new Date(d.date + 'T12:00:00Z');
    var name = dt.toLocaleDateString('en-GB', { weekday: 'short', day: 'numeric' });
    var t = (d.tmin == null) ? '' : Math.round(d.tmin) + '° / ' + Math.round(d.tmax) + '°';
    return '<div class="day' + (d.snowCm >= 5 ? ' snow' : '') + '"><span>' + esc(name) + '</span><b>' + (d.snowCm || 0) + ' cm</b>' + esc(t) + '</div>';
  }
  function card(r) {
    var w = state.weather[String(r.id)] || {};
    var total = r.totalKm || 0;
    var bar = total ? KIND.filter(function (k) { return r.runsKm[k] > 0; }).map(function (k) {
      return '<span class="c-' + k + '" style="width:' + (100 * r.runsKm[k] / total).toFixed(1) + '%"></span>';
    }).join('') : '';
    var legend = KIND.filter(function (k) { return r.runsKm[k] > 0; }).map(function (k) {
      return '<span><i class="dot c-' + k + '"></i>' + LABEL[k] + ' ' + r.runsKm[k] + ' km</span>';
    }).join('');
    var el = (r.minEl != null && r.maxEl != null) ? r.minEl + '–' + r.maxEl + ' m' : 'altitude n/a';
    var top = (w.top || []).map(day).join('');
    var base = (w.base && w.base[0] && w.base[0].tmin != null) ? 'base today ' + Math.round(w.base[0].tmin) + '° / ' + Math.round(w.base[0].tmax) + '°' : '';
    return '<article class="card"><h3>' + esc(r.name) + '</h3>' +
      '<p class="where">' + esc([r.region, r.country].filter(Boolean).join(' · ')) + '</p>' +
      '<div class="facts"><span>⛰ ' + el + '</span><span>' + total + ' km of runs</span><span>' + (r.lifts || 0) + ' lifts</span></div>' +
      (bar ? '<div class="bar" aria-hidden="true">' + bar + '</div><div class="legend">' + legend + '</div>' : '') +
      (top ? '<p class="small muted" style="margin:0">summit forecast</p><div class="days">' + top + '</div>' : '<p class="small muted">forecast coming soon</p>') +
      (base ? '<p class="small muted" style="margin:0">' + esc(base) + '</p>' : '') +
      '<p class="small" style="margin:0"><a href="https://openskimap.org/?obj=' + encodeURIComponent(r.id) + '" target="_blank" rel="noopener">piste map</a>' +
      (r.website ? ' · <a href="' + esc(r.website) + '" target="_blank" rel="noopener">official site</a>' : '') + '</p></article>';
  }
  function filtered() {
    var q = $('q').value.trim().toLowerCase(), cc = $('country').value, sort = $('sort').value;
    var list = state.resorts.filter(function (r) {
      return (!cc || r.country === cc) && (!q || (r.name + ' ' + r.region + ' ' + r.country).toLowerCase().indexOf(q) >= 0);
    });
    var by = {
      km: function (a, b) { return b.totalKm - a.totalKm; },
      snow: function (a, b) { return snow72(b) - snow72(a); },
      top: function (a, b) { return (b.maxEl || 0) - (a.maxEl || 0); },
      name: function (a, b) { return a.name.localeCompare(b.name); }
    }[sort];
    return list.sort(by);
  }
  function render() {
    var list = filtered();
    $('count').textContent = list.length + ' resorts';
    $('list').innerHTML = list.slice(0, state.shown).map(card).join('');
    $('more').hidden = list.length <= state.shown;
  }
  function renderPow() {
    var best = state.resorts.filter(function (r) { return snow72(r) > 0; })
      .sort(function (a, b) { return snow72(b) - snow72(a); }).slice(0, 6);
    $('pow').innerHTML = best.length ? best.map(function (r) {
      return '<li><span><span class="nm">' + esc(r.name) + '</span><br><span class="small">' + esc(r.country) + '</span></span><span class="cm">' + snow72(r) + ' cm</span></li>';
    }).join('') : '<li class="muted">no big snowfall forecast right now.</li>';
  }
  function load(u) { return fetch(u, { cache: 'no-cache' }).then(function (r) { if (!r.ok) throw new Error(u); return r.json(); }); }

  Promise.all([load('data/resorts.json'), load('data/weather.json').catch(function () { return { weather: {} }; })]).then(function (res) {
    state.resorts = res[0].resorts || [];
    var names = (typeof Intl !== 'undefined' && Intl.DisplayNames) ? new Intl.DisplayNames(['en'], { type: 'region' }) : null;
    state.resorts.forEach(function (r) { if (!r.country && r.cc && names) { try { r.country = names.of(r.cc); } catch (e) {} } });
    state.weather = res[1].weather || {};
    if (res[1].updated) $('updated').textContent = 'forecast updated ' + new Date(res[1].updated).toLocaleString('en-GB') + ' · estimate at summit altitude';
    var countries = Array.from(new Set(state.resorts.map(function (r) { return r.country; }).filter(Boolean))).sort();
    $('country').innerHTML = '<option value="">all</option>' + countries.map(function (c) { return '<option>' + esc(c) + '</option>'; }).join('');
    renderPow(); render();
  }).catch(function () {
    $('pow').innerHTML = '<li class="muted">data not available yet: the first update runs automatically.</li>';
  });
  ['q', 'country', 'sort'].forEach(function (id) { $(id).addEventListener('input', function () { state.shown = PAGE; render(); }); });
  $('more').addEventListener('click', function () { state.shown += PAGE; render(); });
})();
