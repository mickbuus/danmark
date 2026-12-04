// WebGL-lag til køretøjerne. lavGLLag(lærred, tekst2d) giver et objekt, der forstår den lille del af Canvas 2D,
// som tegnefunktionerne i live.js bruger (stier, fyld, streger, gradienter, save/restore). Alle flader og streger
// samles i én bunke trekanter og tegnes i ét kald, hvilket er langt lettere for en telefon end Canvas 2D.
// Tekst sendes videre til 2D-lærredet ovenpå. Husmasken visker det ud, der står bag husene, direkte på kortet.
// Uden WebGL giver lavGLLag null, og live.js tegner som før.
window.lavGLLag = (laerred, tekst2d) => {
  const gl = laerred.getContext('webgl', { premultipliedAlpha: true, antialias: true, alpha: true });
  if (!gl) return null;

  function program(vs, fs) {
    const p = gl.createProgram();
    for (const [type, kilde] of [[gl.VERTEX_SHADER, vs], [gl.FRAGMENT_SHADER, fs]]) {
      const s = gl.createShader(type); gl.shaderSource(s, kilde); gl.compileShader(s); gl.attachShader(p, s);
    }
    gl.linkProgram(p);
    return gl.getProgramParameter(p, gl.LINK_STATUS) ? p : null;
  }
  // Farvede trekanter i skærmpixels (enhedspixels).
  const farveP = program(
    'attribute vec2 p; attribute vec4 c; uniform vec2 s; varying vec4 v; void main() { v = c; gl_Position = vec4(p.x * s.x - 1.0, 1.0 - p.y * s.y, 0.0, 1.0); }',
    'precision mediump float; varying vec4 v; void main() { gl_FragColor = v; }');
  // Masken: et billede, hvis alfakanal viser, hvor der står et hus.
  const maskeP = program(
    'attribute vec2 p; attribute vec2 t; uniform vec2 s; varying vec2 u; void main() { u = t; gl_Position = vec4(p.x * s.x - 1.0, 1.0 - p.y * s.y, 0.0, 1.0); }',
    'precision mediump float; varying vec2 u; uniform sampler2D m; void main() { gl_FragColor = vec4(0.0, 0.0, 0.0, texture2D(m, u).a); }');
  if (!farveP || !maskeP) return null;
  const buf = gl.createBuffer(), maskeBuf = gl.createBuffer();
  const teksturer = new Map();   // husmaske-billede -> tekstur (store kort har masken i fliser)

  let data = new Float32Array(6 * 65536), n = 0;                 // x, y, r, g, b, a (formultipliceret alfa)
  function punkt(x, y, c) {
    if ((n + 1) * 6 > data.length) { const ny = new Float32Array(data.length * 2); ny.set(data); data = ny; }
    const i = n * 6; data[i] = x; data[i + 1] = y; data[i + 2] = c[0] * c[3]; data[i + 3] = c[1] * c[3]; data[i + 4] = c[2] * c[3]; data[i + 5] = c[3]; n++;
  }

  // CSS-farver: '#rrggbb', 'rgb(r g b)', 'rgb(r g b / a)', 'transparent'.
  const farver = new Map();
  function farve(f) {
    if (typeof f !== 'string') return null;
    let c = farver.get(f);
    if (c) return c;
    if (f === 'transparent') c = [0, 0, 0, 0];
    else if (f[0] === '#') { const v = parseInt(f.slice(1), 16); c = [(v >> 16) / 255, (v >> 8 & 255) / 255, (v & 255) / 255, 1]; }
    else { const t = f.match(/[\d.]+/g).map(Number); c = [t[0] / 255, t[1] / 255, t[2] / 255, t.length > 3 ? t[3] : 1]; }
    farver.set(f, c); return c;
  }
  function gradient(x0, y0, x1, y1) {
    const g = { x0, y0, x1, y1, stop: [], addColorStop(o, c) { this.stop.push([o, farve(c)]); this.stop.sort((a, b) => a[0] - b[0]); } };
    g.ved = (x, y) => {   // farven i et punkt: projektion ind på gradientens linje
      const dx = g.x1 - g.x0, dy = g.y1 - g.y0, l = dx * dx + dy * dy || 1;
      const t = Math.min(Math.max(((x - g.x0) * dx + (y - g.y0) * dy) / l, 0), 1), s = g.stop;
      if (!s.length) return [0, 0, 0, 0];
      let i = 1; while (i < s.length - 1 && s[i][0] < t) i++;
      const [oa, a] = s[i - 1] || s[0], [ob, b] = s[i] || s[0], f = ob > oa ? Math.min(Math.max((t - oa) / (ob - oa), 0), 1) : 0;
      return [a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f, a[2] + (b[2] - a[2]) * f, a[3] + (b[3] - a[3]) * f];
    };
    return g;
  }

  let sti = [], k = 1, stak = [];
  const tilstand = () => ({ fillStyle: lag.fillStyle, strokeStyle: lag.strokeStyle, lineWidth: lag.lineWidth });
  const lag = {
    fillStyle: '#000', strokeStyle: '#000', lineWidth: 1, lineJoin: 'miter', lineCap: 'butt', font: '10px sans-serif',
    textAlign: 'start', textBaseline: 'alphabetic', globalAlpha: 1, globalCompositeOperation: 'source-over',
    skjulTekst: false,
    setTransform(a) { k = a; },
    save() { stak.push(tilstand()); }, restore() { Object.assign(lag, stak.pop() || {}); },
    beginPath() { sti = []; },
    moveTo(x, y) { sti.push({ p: [[x * k, y * k]], lukket: false }); },
    lineTo(x, y) { if (!sti.length) return lag.moveTo(x, y); sti[sti.length - 1].p.push([x * k, y * k]); },
    closePath() { if (sti.length) sti[sti.length - 1].lukket = true; },
    ellipse(cx, cy, rx, ry, rot, a0, a1) {
      const p = []; for (let i = 0; i < 28; i++) { const t = a0 + (Math.min(a1 - a0, 2 * Math.PI)) * i / 28; p.push([(cx + rx * Math.cos(t)) * k, (cy + ry * Math.sin(t)) * k]); }
      sti.push({ p, lukket: true });
    },
    arc(x, y, r, a0, a1) { lag.ellipse(x, y, r, r, 0, a0, a1); },
    createLinearGradient: (x0, y0, x1, y1) => gradient(x0 * k, y0 * k, x1 * k, y1 * k),
    fill() {
      const g = typeof lag.fillStyle === 'object' ? lag.fillStyle : null, c = g ? null : farve(lag.fillStyle);
      if (c && c[3] === 0) return;
      for (const d of sti) {
        const p = d.p; if (p.length < 3) continue;
        for (let i = 1; i < p.length - 1; i++) for (const q of [p[0], p[i], p[i + 1]]) punkt(q[0], q[1], g ? g.ved(q[0], q[1]) : c);
      }
    },
    stroke() {
      const c = farve(lag.strokeStyle); if (!c || c[3] === 0) return;
      const b = Math.max(lag.lineWidth * k, .6) / 2;
      for (const d of sti) {
        const p = d.p, m = d.lukket ? p.length : p.length - 1;
        for (let i = 0; i < m; i++) {
          const a = p[i], e = p[(i + 1) % p.length];
          let nx = a[1] - e[1], ny = e[0] - a[0]; const l = Math.hypot(nx, ny) || 1; nx = nx / l * b; ny = ny / l * b;
          const ex = (e[0] - a[0]) / l * b * .9, ey = (e[1] - a[1]) / l * b * .9;   // lidt forlænget, så hjørnerne lukker
          const q = [[a[0] + nx - ex, a[1] + ny - ey], [a[0] - nx - ex, a[1] - ny - ey], [e[0] - nx + ex, e[1] - ny + ey], [e[0] + nx + ex, e[1] + ny + ey]];
          for (const j of [0, 1, 2, 0, 2, 3]) punkt(q[j][0], q[j][1], c);
        }
      }
    },
    fillText(tekst, x, y) {   // tekst tegnes på 2D-lærredet ovenpå (ikke bag husene)
      if (lag.skjulTekst) return;
      tekst2d.save(); tekst2d.font = lag.font; tekst2d.textAlign = lag.textAlign; tekst2d.textBaseline = lag.textBaseline;
      tekst2d.fillStyle = lag.fillStyle; tekst2d.fillText(tekst, x, y); tekst2d.restore();
    },
    clearRect() {},

    // Ét billede: start, tegn (alle køretøjer), visk husene ud, færdig.
    start(b, h) {
      if (laerred.width !== b || laerred.height !== h) { laerred.width = b; laerred.height = h; }
      gl.viewport(0, 0, b, h); gl.disable(gl.SCISSOR_TEST); gl.clearColor(0, 0, 0, 0); gl.clear(gl.COLOR_BUFFER_BIT);
      n = 0; sti = []; stak = [];
    },
    // Tegn bunken af trekanter, skåret til kortets rektangel (enhedspixels: x, y, bredde, højde).
    tegn(klip) {
      gl.enable(gl.SCISSOR_TEST);
      if (klip) gl.scissor(Math.max(0, Math.round(klip[0])), Math.max(0, Math.round(laerred.height - klip[1] - klip[3])), Math.max(0, Math.round(klip[2])), Math.max(0, Math.round(klip[3])));
      else gl.scissor(0, 0, laerred.width, laerred.height);
      if (!n) return;
      gl.useProgram(farveP);
      gl.bindBuffer(gl.ARRAY_BUFFER, buf); gl.bufferData(gl.ARRAY_BUFFER, data.subarray(0, n * 6), gl.STREAM_DRAW);
      const ap = gl.getAttribLocation(farveP, 'p'), ac = gl.getAttribLocation(farveP, 'c');
      gl.enableVertexAttribArray(ap); gl.vertexAttribPointer(ap, 2, gl.FLOAT, false, 24, 0);
      gl.enableVertexAttribArray(ac); gl.vertexAttribPointer(ac, 4, gl.FLOAT, false, 24, 8);
      gl.uniform2f(gl.getUniformLocation(farveP, 's'), 2 / laerred.width, 2 / laerred.height);
      gl.enable(gl.BLEND); gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA);
      gl.drawArrays(gl.TRIANGLES, 0, n);
      gl.disableVertexAttribArray(ac);
    },
    // Husmasken (et billede eller lærred med alfa) lagt hen over kortet fra (x0, y0) til (x1, y1) i enhedspixels.
    glem(billede) { const t = teksturer.get(billede); if (t) { gl.deleteTexture(t); teksturer.delete(billede); } },
    maske(billede, x0, y0, x1, y1) {
      let maskeTekstur = teksturer.get(billede);
      if (!maskeTekstur) {
        maskeTekstur = gl.createTexture(); teksturer.set(billede, maskeTekstur); gl.bindTexture(gl.TEXTURE_2D, maskeTekstur);
        gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, billede);
        gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
        gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
      }
      if (!n) return;
      gl.useProgram(maskeP);
      gl.bindBuffer(gl.ARRAY_BUFFER, maskeBuf);
      gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([x0, y0, 0, 0, x1, y0, 1, 0, x1, y1, 1, 1, x0, y0, 0, 0, x1, y1, 1, 1, x0, y1, 0, 1]), gl.STREAM_DRAW);
      const ap = gl.getAttribLocation(maskeP, 'p'), at = gl.getAttribLocation(maskeP, 't');
      gl.enableVertexAttribArray(ap); gl.vertexAttribPointer(ap, 2, gl.FLOAT, false, 16, 0);
      gl.enableVertexAttribArray(at); gl.vertexAttribPointer(at, 2, gl.FLOAT, false, 16, 8);
      gl.uniform2f(gl.getUniformLocation(maskeP, 's'), 2 / laerred.width, 2 / laerred.height);
      gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, maskeTekstur); gl.uniform1i(gl.getUniformLocation(maskeP, 'm'), 0);
      gl.blendFunc(gl.ZERO, gl.ONE_MINUS_SRC_ALPHA);           // visk ud, hvor masken er uigennemsigtig
      gl.drawArrays(gl.TRIANGLES, 0, 6);
      gl.disableVertexAttribArray(at);
    },
    tom() { gl.clearColor(0, 0, 0, 0); gl.clear(gl.COLOR_BUFFER_BIT); },
  };
  return lag;
};
