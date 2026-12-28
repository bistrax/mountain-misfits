(function () {
  'use strict';
  var KIND = ['novice', 'easy', 'intermediate', 'advanced', 'expert', 'freeride', 'other'];
  var LABEL = { novice: 'green', easy: 'blue', intermediate: 'red', advanced: 'black', expert: 'expert', freeride: 'freeride', other: 'other' };
  var PAGE = 48;
  var state = { resorts: [], weather: {}, photos: {}, lifts: {}, prices: {}, shown: PAGE };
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
  var SKY = { clearsky: 'clear', fair: 'fair', partlycloudy: 'partly cloudy', cloudy: 'cloudy', fog: 'fog',
    lightsnow: 'light snow', snow: 'snowing', heavysnow: 'heavy snow', lightsnowshowers: 'snow showers', snowshowers: 'snow showers', heavysnowshowers: 'heavy snow showers',
    lightrain: 'light rain', rain: 'rain', heavyrain: 'heavy rain', lightrainshowers: 'rain showers', rainshowers: 'rain showers', heavyrainshowers: 'heavy rain showers',
    lightsleet: 'light sleet', sleet: 'sleet', heavysleet: 'heavy sleet', sleetshowers: 'sleet showers', lightsleetshowers: 'sleet showers' };
  // the hour that is "now" for whoever opens the page, from the hourly values saved at the last update
  function nowFrom(h) {
    if (!h || !h.t0 || !h.t || !h.t.length) return null;
    var i = Math.floor((Date.now() - new Date(h.t0).getTime()) / 3600000);
    if (isNaN(i) || i < 0) i = 0;
    if (i >= h.t.length) return { stale: true };
    return { t: h.t[i], rh: h.rh[i], wind: h.w[i], sky: h.sky[i], time: new Date(new Date(h.t0).getTime() + i * 3600000) };
  }
  function now(n, label) {
    if (!n) return '';
    if (n.stale) return '<div class="now"><b>' + esc(label) + '</b> no recent data</div>';
    if (n.t == null) return '';
    var parts = [Math.round(n.t) + '°C'];
    var fl = feels(n.t, n.wind);
    if (fl != null && fl <= Math.round(n.t) - 2) parts[0] += ' (feels like ' + fl + '°C with the wind)';
    if (n.rh != null) parts.push('humidity ' + Math.round(n.rh) + '%');
    if (n.wind != null) parts.push('wind ' + n.wind + ' km/h');
    if (n.sky) parts.push(SKY[n.sky] || n.sky);
    var at = n.time ? ' <span class="muted">' + esc(new Date(n.time).toLocaleTimeString('en-GB', { hour: '2-digit', minute: '2-digit' })) + '</span>' : '';
    return '<div class="now"><b>' + esc(label) + '</b>' + at + ' ' + esc(parts.join(' · ')) + '</div>';
  }
  // wind chill (Environment Canada / US NWS formula), valid at 10 °C or below with wind above 4.8 km/h
  function feels(t, wind) {
    if (t == null || wind == null || t > 10 || wind <= 4.8) return null;
    var v = Math.pow(wind, 0.16);
    return Math.round(13.12 + 0.6215 * t - 11.37 * v + 0.3965 * t * v);
  }
  // halfway up the runs: MET Norway corrects temperature for altitude with a fixed rate,
  // so the value in between is the straight line between summit and bottom of the runs
  function between(a, b, ta, tb, tm) {
    if (!a || !b || a.stale || b.stale || a.t == null || b.t == null) return null;
    var k = (ta === tb) ? 0.5 : (tm - tb) / (ta - tb);
    return { t: b.t + k * (a.t - b.t), rh: a.rh, wind: a.wind, sky: a.sky, time: a.time };
  }
  function m(a) { return a == null ? '' : ' ' + a + ' m'; }
  function outlook(w) {
    var t = w.top || [], b = w.base || [];
    if (!t.length) return null;
    var snow2 = (t[0].snowCm || 0) + ((t[1] && t[1].snowCm) || 0);
    var rain2 = ((b[0] && b[0].rainMm) || 0) + ((b[1] && b[1].rainMm) || 0);
    var wind = Math.max.apply(null, t.slice(0, 2).map(function (d) { return d.windMax || 0; }));
    if (wind >= 60) return ['WINDY · LIFTS MAY STOP', 'o-wind'];
    if (snow2 >= 10 && (t[0].tmax == null || t[0].tmax <= 0)) return ['POW ON THE WAY', 'o-pow'];
    if (rain2 >= 2) return ['RAIN AT THE BASE', 'o-rain'];
    if (t[0].tmax != null && t[0].tmax > 1) return ['SOFT · WET SNOW UP TOP', 'o-soft'];
    if (snow2 < 2 && t[0].tmin != null && t[0].tmin <= -8) return ['COLD · FIRM SNOW', 'o-firm'];
    if (snow2 >= 2) return ['LIGHT FRESH SNOW', 'o-pow'];
    return ['STABLE · NO NEW SNOW', 'o-firm'];
  }
  function liftsOpen(r) {
    var l = state.lifts[String(r.id)];
    return (l && l.status === 'open' && l.liftsOpen != null) ? l.liftsOpen : -1;
  }
  function when(iso) {
    if (!iso) return '';
    var d = new Date(iso);
    return isNaN(d) ? '' : d.toLocaleString('en-GB', { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' });
  }
  function live(r) {
    var l = state.lifts[String(r.id)];
    if (!l) return '<div class="live none">LIFTS &amp; RUNS: NO LIVE REPORT<span>check the official site</span></div>';
    var cells = [];
    if (l.liftsOpen != null && l.liftsTotal) cells.push('<div><b>' + l.liftsOpen + '<small>/' + l.liftsTotal + '</small></b>lifts open</div>');
    if (l.runsOpen != null && l.runsTotal) cells.push('<div><b>' + l.runsOpen + '<small>/' + l.runsTotal + '</small></b>runs open</div>');
    if (l.kmOpen != null && l.kmTotal) cells.push('<div><b>' + Math.round(l.kmOpen) + '<small>/' + Math.round(l.kmTotal) + '</small></b>km open</div>');
    var head = l.status === 'open' ? 'OPEN TODAY' : (l.status === 'closed' ? 'CLOSED' : 'NO REPORT TODAY');
    var src = (l.src || []).map(function (x) { return '<a href="' + esc(x.url) + '" target="_blank" rel="noopener">' + esc(x.name) + '</a>'; }).join(', ');
    var note = 'report' + (l.lr && l.lr !== r.name && l.lr !== nice(r.name) ? ' for ' + esc(l.lr) : '') + (l.checked ? ', ' + esc(when(l.checked)) : '') +
      ' · via <a href="https://liftradar.eu" target="_blank" rel="noopener">LiftRadar</a>' + (src ? ' from ' + src : '');
    return '<div class="live ' + (l.status === 'open' ? 'open' : 'shut') + '"><p class="lh">' + head + '</p>' +
      (cells.length && l.status !== 'no_report' ? '<div class="lc">' + cells.join('') + '</div>' : '') +
      '<p class="ln">' + note + '</p></div>';
  }
  function nice(n) {
    var parts = String(n || '').split(/\s*,\s*/);
    var latin = parts.filter(function (x) { return /[A-Za-z]/.test(x) && !/[\u3040-\u30ff\u3400-\u9fff\uac00-\ud7af\u0400-\u04ff]/.test(x); });
    return latin.length ? latin[0] : parts[0];
  }
  function pass(r) {
    var p = state.prices[String(r.id)];
    if (!p || !p.url) return '';
    var link = '<a href="' + esc(p.url) + '" target="_blank" rel="noopener">' + (p.price != null ? 'official prices' : 'ski pass prices on the official site') + '</a>';
    if (p.price == null) return '<p class="pass none">SKI PASS · ' + link + '</p>';
    var sym = { EUR: '€', CHF: 'CHF ', SEK: 'SEK ', NOK: 'NOK ' }[p.cur] || (p.cur + ' ');
    var price = p.price % 1 ? p.price.toFixed(2) : String(p.price);
    var day = p.checked ? new Date(p.checked).toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric' }) : '';
    return '<p class="pass"><b>SKI PASS ' + esc(sym + price) + '</b><span>' + esc(p.label || '') + (p.pass ? ' · ' + esc(p.pass) : '') +
      (day ? ' · checked ' + esc(day) : '') + ' · ' + link + '</span></p>';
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
    var alt = w.alt || {};
    var topAlt = alt.top != null ? alt.top : r.maxEl, baseAlt = alt.base != null ? alt.base : r.minEl;
    function today(d, label) { return (d && d[0] && d[0].tmin != null) ? label + ' today ' + Math.round(d[0].tmin) + '° / ' + Math.round(d[0].tmax) + '°' : ''; }
    var townLabel = w.town ? (w.townName ? nice(w.townName) : 'village') + m(alt.town) : '';
    var base = [today(w.town, townLabel), today(w.base, 'bottom of the runs' + m(baseAlt))].filter(Boolean).join(' · ');
    var ol = outlook(w);
    var topNow = w.topH ? nowFrom(w.topH) : w.topNow, baseNow = w.baseH ? nowFrom(w.baseH) : w.baseNow;
    var midAlt = (topAlt != null && baseAlt != null && topAlt - baseAlt >= 300) ? Math.round((topAlt + baseAlt) / 20) * 10 : null;
    var nowHtml = '<p class="small muted" style="margin:0">on the slopes now</p>' +
      now(topNow, 'summit' + m(topAlt)) +
      (midAlt != null ? now(between(topNow, baseNow, topAlt, baseAlt, midAlt), 'mid-slope' + m(midAlt)) : '') +
      now(baseNow, 'bottom of the runs' + m(baseAlt)) +
      (w.town ? '<p class="small muted" style="margin:0">in the village</p>' + now(nowFrom(w.townH), townLabel) : '');
    var ph = state.photos[String(r.id)];
    var photo = ph ? '<figure class="photo"><img src="' + esc(ph.src) + '" alt="' + esc(r.name) + '" loading="lazy" referrerpolicy="no-referrer">' +
      '<figcaption><a href="' + esc(ph.page) + '" target="_blank" rel="noopener">photo: ' + esc(ph.author) + ' · ' + esc(ph.license) + ' · Wikimedia Commons</a></figcaption></figure>' : '';
    return '<article class="card">' + photo + '<h3>' + esc(nice(r.name)) + '</h3>' +
      '<p class="where">' + esc([r.region, r.country].filter(Boolean).join(' · ')) + '</p>' +
      '<div class="facts"><span>⛰ ' + el + '</span><span title="length of the runs drawn on OpenStreetMap: often lower than what the resort advertises">' + total + ' km mapped*</span><span>' + (r.lifts || 0) + ' lifts</span></div>' +
      (bar ? '<div class="bar" aria-hidden="true">' + bar + '</div><div class="legend">' + legend + '</div>' : '') +
      pass(r) +
      live(r) +
      (ol ? '<div class="outlook ' + ol[1] + '">' + ol[0] + '<span>snow outlook · estimate</span></div>' : '') +
      nowHtml +
      (top ? '<p class="small muted" style="margin:0">summit forecast' + esc(m(topAlt)) + '</p><div class="days">' + top + '</div>' : '<p class="small muted">forecast coming soon</p>') +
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
      lifts: function (a, b) { return liftsOpen(b) - liftsOpen(a); },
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

  Promise.all([load('data/resorts.json'), load('data/weather.json').catch(function () { return { weather: {} }; }), load('data/photos.json').catch(function () { return { photos: {} }; }), load('data/lifts.json').catch(function () { return { lifts: {} }; }), load('data/prices.json').catch(function () { return { prices: {} }; })]).then(function (res) {
    state.resorts = res[0].resorts || [];
    var names = (typeof Intl !== 'undefined' && Intl.DisplayNames) ? new Intl.DisplayNames(['en'], { type: 'region' }) : null;
    state.resorts.forEach(function (r) { if (!r.country && r.cc && names) { try { r.country = names.of(r.cc); } catch (e) {} } });
    state.weather = res[1].weather || {};
    state.photos = res[2].photos || {};
    state.lifts = res[3].lifts || {};
    state.prices = res[4].prices || {};
    if (res[1].updated) $('updated').textContent = 'forecast updated ' + new Date(res[1].updated).toLocaleString('en-GB') + ' · MET Norway model, at the altitude shown on each line';
    var countries = Array.from(new Set(state.resorts.map(function (r) { return r.country; }).filter(Boolean))).sort();
    $('country').innerHTML = '<option value="">all</option>' + countries.map(function (c) { return '<option>' + esc(c) + '</option>'; }).join('');
    var asked = new URLSearchParams(location.search).get('q');
    if (asked) $('q').value = asked;
    renderPow(); render();
    if (asked) $('all-title').scrollIntoView();
  }).catch(function () {
    $('pow').innerHTML = '<li class="muted">data not available yet: the first update runs automatically.</li>';
  });
  ['q', 'country', 'sort'].forEach(function (id) { $(id).addEventListener('input', function () { state.shown = PAGE; render(); }); });
  $('more').addEventListener('click', function () { state.shown += PAGE; render(); });
})();
