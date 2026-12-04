// Afgangstavle til en skærm eller en gammel tablet: /tv/?by=aalborg&stop=<id>[,<id>...]
// Uden stop vises en liste, hvor man vælger stoppested. Stoppesteder med samme navn (fx begge sider af vejen)
// slås sammen til én tavle. Tiderne er efter køreplanen (Rejseplanen), ikke bussernes faktiske position.
// Skrevet uden nyere sprogtræk, så det også kører på ældre iPads.
(function () {
  'use strict';
  var q = new URLSearchParams(location.search);
  var by = (q.get('by') || 'aalborg').replace(/[^a-z0-9-]/g, '');
  var stop = (q.get('stop') || '').replace(/[^0-9A-Za-z,_-]/g, '');
  var klokken = new Intl.DateTimeFormat('da-DK', { hour: '2-digit', minute: '2-digit', timeZone: 'Europe/Copenhagen' });

  function el(navn, tekst, klasse) {
    var e = document.createElement(navn);
    if (tekst) e.textContent = tekst;
    if (klasse) e.className = klasse;
    return e;
  }
  function hent(sti) {
    return fetch(sti, { cache: 'no-store' }).then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); });
  }

  if (!stop) return vaelg();

  // ---------- Tavlen ----------
  var titel = el('h1', 'Henter afgange …'), sted = el('span', '', 'sted'), ur = el('div', '', ''); ur.id = 'ur';
  var hoved = el('header'); var navne = el('div'); navne.style.minWidth = '0'; navne.style.flex = '1';
  navne.appendChild(titel); navne.appendChild(sted); hoved.appendChild(navne); hoved.appendChild(ur);
  var main = el('main'); main.setAttribute('aria-live', 'polite');
  var fod = el('footer');
  var note = el('p');
  note.innerHTML = '<strong>Afgange efter køreplanen</strong>, ikke bussernes faktiske position. Køreplan: Rejseplanen (CC BY 4.0).<br>levendekort.dk';
  var kortUrl = location.origin + '/' + by + '/#stop=' + encodeURIComponent(stop);
  var qr = el('a'); qr.id = 'qr'; qr.href = kortUrl;
  try {
    var kode = qrcode(0, 'M'); kode.addData(kortUrl); kode.make();
    var img = new Image(); img.src = kode.createDataURL(4, 0); img.alt = 'QR-kode til stoppestedet på kortet';
    qr.appendChild(img);
  } catch (e) {}
  qr.appendChild(el('span', 'Dette stoppested på din telefon'));
  fod.appendChild(note); fod.appendChild(qr);
  document.body.appendChild(hoved); document.body.appendChild(main); document.body.appendChild(fod);

  var data = null, fejl = 0;
  function tik() {
    ur.textContent = klokken.format(new Date());
    tegn();
  }
  function tegn() {
    if (!data) return;
    var nu = Date.now() / 1000;
    var tabel = el('table'), th = el('tr');
    [['Afgang', ''], ['Linje', ''], ['Mod', ''], ['Om', 'om']].forEach(function (k) { th.appendChild(el('th', k[0], k[1])); });
    var thead = el('thead'); thead.appendChild(th); tabel.appendChild(thead);
    var tb = el('tbody'); tabel.appendChild(tb);
    var vist = 0;
    data.afgange.forEach(function (a) {
      if (a.tid < nu - 30) return;
      var min = Math.round((a.tid - nu) / 60);
      var tr = el('tr');
      tr.appendChild(el('td', klokken.format(new Date(a.tid * 1000)), 'tid'));
      var td = el('td'); td.appendChild(el('span', a.linje, 'linje' + (a.type === 'tog' ? ' tog' : ''))); tr.appendChild(td);
      tr.appendChild(el('td', a.mod, 'mod'));
      tr.appendChild(el('td', min <= 0 ? 'nu' : min < 60 ? min + ' min' : '', 'om' + (min <= 0 ? ' nu' : '')));
      tb.appendChild(tr); vist++;
    });
    main.innerHTML = '';
    if (!vist) { main.appendChild(el('p', 'Ingen flere afgange i dag.', 'tom')); return; }
    main.appendChild(tabel);
    // Kun hele rækker: fjern dem, der ikke kan være på skærmen.
    while (tb.lastChild && tabel.offsetHeight > main.clientHeight && tb.children.length > 1) tb.removeChild(tb.lastChild);
  }
  function opdater() {
    hent('/live/' + by + '/stop/' + stop + '?antal=30').then(function (d) {
      data = d; fejl = 0;
      titel.textContent = d.navn; sted.textContent = d.sted || '';
      document.title = d.navn + ' · Afgangstavle';
      tegn();
    }).catch(function () {
      fejl++;
      if (!data) { titel.textContent = fejl > 2 ? 'Stoppestedet findes ikke' : 'Henter afgange …'; }
    });
  }
  opdater(); tik();
  setInterval(opdater, 30000);
  setInterval(tik, 5000);
  addEventListener('resize', tegn);
  // Hold skærmen tændt, hvor browseren tillader det.
  function vaagen() { try { if (navigator.wakeLock) navigator.wakeLock.request('screen').catch(function () {}); } catch (e) {} }
  vaagen(); document.addEventListener('visibilitychange', function () { if (!document.hidden) vaagen(); });
  // Genindlæs siden en gang i døgnet (ny køreplan, nye udgaver af siden).
  setTimeout(function () { location.reload(); }, 6 * 3600 * 1000);

  // ---------- Vælg stoppested ----------
  function vaelg() {
    var boks = el('div', '', 'vaelg');
    var tilbage = el('a', '← Til kortet', 'tilbage'); tilbage.href = '/' + by + '/';
    boks.appendChild(tilbage);
    boks.appendChild(el('h1', 'Afgangstavle'));
    boks.appendChild(el('p', 'Vælg et stoppested. Tavlen viser de næste afgange efter køreplanen og passer til en skærm eller en gammel tablet. Gem adressen som bogmærke, så åbner den samme tavle næste gang.'));
    var felt = el('input'); felt.type = 'search'; felt.placeholder = 'Søg stoppested'; felt.setAttribute('aria-label', 'Søg stoppested');
    boks.appendChild(felt);
    var liste = el('ul'); boks.appendChild(liste);
    document.body.appendChild(boks);
    var grupper = [];
    function vis() {
      var s = felt.value.trim().toLowerCase();
      liste.innerHTML = '';
      grupper.filter(function (g) { return !s || (g.navn + ' ' + g.sted).toLowerCase().indexOf(s) >= 0; }).forEach(function (g) {
        var a = el('a'); a.href = '?by=' + by + '&stop=' + g.ider.join(',');
        a.appendChild(el('strong', g.navn)); a.appendChild(el('span', g.sted));
        var li = el('li'); li.appendChild(a); liste.appendChild(li);
      });
    }
    felt.addEventListener('input', vis);
    hent('/live/' + by + '/stop').then(function (stop) {
      var efter = {};
      stop.forEach(function (s) {
        var n = s.navn + '|' + s.sted;
        if (!efter[n]) { efter[n] = { navn: s.navn, sted: s.sted, ider: [] }; grupper.push(efter[n]); }
        efter[n].ider.push(s.id);
      });
      grupper.sort(function (a, b) { return a.navn.localeCompare(b.navn, 'da'); });
      vis();
    }).catch(function () { liste.appendChild(el('li', 'Kunne ikke hente stoppestederne. Prøv igen om lidt.')); });
  }
})();
