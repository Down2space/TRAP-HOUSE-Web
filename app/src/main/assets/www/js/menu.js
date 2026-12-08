/* RENT - the title screen and the startup.
   - Startup intro (once, when the app opens; tap to skip): the dark, a fluorescent buzz, the lights stutter on at floor level by
     the front door, roaches scatter, and a rent notice slides in under the door. Then the menu.
   - Menu: the house behind the buttons cuts every ~7 s (with a burst of static) between tilted, creeping shots:
     the hall with Tim at the end, low up the grand staircase with him at the top, down the cellar steps, the kitchen floor
     crawling with roaches, and a portrait close up.
   - Roaches now and then skitter across the screen, on the side away from the buttons.
   - Wake up: the first day opens with your eyes opening (a blink, a blur) instead of the black card. */
(function () {
  const $ = (id) => document.getElementById(id);
  const V = (x, y, z) => new THREE.Vector3(x, y, z);
  const M = (TH.Menu = {
    shot: 0, t: 0, shots: null, introT: -1,
    build() {
      const H = TH.House.H;
      this.shots = [
        { name: 'hall', from: V(0.6, 1.6, 7.6), to: V(0.7, 1.55, 6.4), look: V(1.4, 1.35, -8.4), roll: 0.07, E: { x: 1.6, z: -8.4, y: 0, face: 0 }, level: 0 },
        { name: 'stairs', from: V(-1.9, 0.3, 5.9), to: V(-1.85, 0.4, 5.3), look: V(-1.9, H + 1.6, -1.4), roll: -0.13, E: { x: -1.9, z: -1.4, y: H, face: 0 }, level: 0 },
        { name: 'cellar', from: V(7.0, 1.55, -4.2), to: V(7.0, 1.4, -4.9), look: V(7.0, -H + 0.4, -11.2), roll: 0.16, level: 0, E: null },
        { name: 'kitchen', from: V(-6.9, 0.2, -4.7), to: V(-7.6, 0.2, -5.4), look: V(-14, 0.05, -10.8), roll: -0.09, level: 0, roaches: [-9.7, -7.0], E: null },
        { name: 'portrait', from: V(1.55, 1.45, 2.75), to: V(1.95, 1.55, 2.65), look: V(2.88, 1.72, 2.6), roll: 0.11, level: 0, E: null },
      ];
    },
    /* ---------- the menu camera ---------- */
    menuFrame(dt, t, camera) {
      if (!this.shots) this.build();
      if (this.introT >= 0) { this.intro(dt, camera); return; }
      this.t += dt;
      if (this.t > 7.2) { this.t = 0; this.shot = (this.shot + 1) % this.shots.length; this.cut(); }
      this.place(this.shots[this.shot], this.t / 7.2, t, camera);
    },
    place(s, k, t, camera) {
      const e = k * k * (3 - 2 * k), p = s.from.clone().lerp(s.to, e);
      camera.position.copy(p); camera.up.set(0, 1, 0); camera.lookAt(s.look); camera.rotateZ(s.roll + Math.sin(t * 0.5) * 0.012);
      // lights and roaches follow the camera's floor
      const P = TH.Player; P.pos.x = p.x; P.pos.z = p.z; P.y = s.level * TH.House.H;
      const E = TH.Enemy;
      if (s.E) { E.model.root.visible = true; E.pos.set(s.E.x, 0, s.E.z); E.y = s.E.y; E.face = s.E.face; E.state = 'patrol'; }
      else E.model.root.visible = false;
      if (s.roaches && (this._rb = (this._rb || 0) - 1 / 60) <= 0) { this._rb = 1.4; TH.Roaches.burst(s.roaches[0] + (Math.random() - 0.5), 0, s.roaches[1] + (Math.random() - 0.5), 16, 0); }
    },
    cut() { // a burst of static between shots
      const st = $('static'); if (!st) return; st.classList.remove('on'); void st.offsetWidth; st.classList.add('on');
      if (TH.Audio.ctx && TH.Audio.ctx.state === 'running') TH.Audio.play('crackle');
    },
    /* ---------- startup intro ---------- */
    startIntro() {
      if (!this.shots) this.build();
      this.introT = 0; $('intro').hidden = false; $('menu').classList.add('hush');
      const skip = () => this.endIntro(); $('intro').onclick = skip; this._skipKey = (e) => { if (e.key === 'Escape' || e.key === ' ' || e.key === 'Enter') skip(); }; addEventListener('keydown', this._skipKey);
      try { TH.Audio.init(); TH.Audio.resume(); } catch (e) {}
      // the notice under the front door
      if (!this.notice) {
        const c = document.createElement('canvas'); c.width = 256; c.height = 340; const g = c.getContext('2d');
        g.fillStyle = '#e8dcb8'; g.fillRect(0, 0, 256, 340); const gr = g.createRadialGradient(128, 170, 40, 128, 170, 230); gr.addColorStop(0, 'rgba(0,0,0,0)'); gr.addColorStop(1, 'rgba(90,60,20,.45)'); g.fillStyle = gr; g.fillRect(0, 0, 256, 340);
        g.fillStyle = '#2a2018'; g.font = 'bold 26px Georgia, serif'; g.textAlign = 'center'; g.fillText('NOTICE', 128, 54); g.font = 'bold 15px Georgia, serif'; g.fillText('TO PAY RENT OR QUIT', 128, 80);
        g.font = '12px Georgia, serif'; ['You are behind on rent.', 'Pay in full or vacate', 'the premises.', '', 'You will not get', 'another warning.'].forEach((l, i) => g.fillText(l, 128, 118 + i * 20));
        g.font = 'italic 14px Georgia, serif'; g.fillText('— T. Wright, Landlord', 128, 268);
        g.strokeStyle = 'rgba(170,20,20,.85)'; g.lineWidth = 4; g.save(); g.translate(150, 300); g.rotate(-0.2); g.strokeRect(-70, -18, 140, 36); g.fillStyle = 'rgba(170,20,20,.85)'; g.font = 'bold 20px Courier New, monospace'; g.fillText('PAST DUE', 0, 7); g.restore();
        for (let i = 0; i < 9; i++) { g.fillStyle = `rgba(90,60,25,${0.05 + Math.random() * 0.1})`; g.beginPath(); g.arc(Math.random() * 256, Math.random() * 340, 10 + Math.random() * 30, 0, 6.28); g.fill(); }
        const tex = new THREE.CanvasTexture(c); tex.encoding = THREE.sRGBEncoding;
        const m = new THREE.Mesh(new THREE.PlaneGeometry(0.3, 0.4), new THREE.MeshStandardMaterial({ map: tex, roughness: 0.9 })); m.rotation.x = -Math.PI / 2; m.userData.dynamic = true;
        TH.scene.add(m); this.notice = m;
      }
      this.notice.visible = true;
    },
    intro(dt, camera) {
      const T = (this.introT += dt), D = TH.Doors.front, ov = $('intro');
      const k = Math.min(1, T / 7), p = V(0.3 - k * 0.1, 0.32 + k * 0.04, D.z - 1.35 + k * 0.2);
      camera.position.copy(p); camera.up.set(0, 1, 0); camera.lookAt(V(0.05, 0.02, D.z - 0.45)); camera.rotateZ(0.12 - k * 0.05);
      const P = TH.Player; P.pos.x = p.x; P.pos.z = p.z; P.y = 0; TH.Enemy.model.root.visible = false;
      // the lights stutter on: the black overlay flickers away
      let o = 1; if (T > 0.9) o = T < 2.4 ? (Math.random() < 0.45 ? 0.95 : 0.15 + 0.35 * Math.random()) : 0; ov.style.background = `rgba(0,0,0,${o})`;
      if (T > 0.9 && !this._buzz) { this._buzz = true; this.buzz(); }
      if (T > 2.5 && !this._burst) { this._burst = true; TH.Roaches.burst(0.25, 0, D.z - 0.55, 18, 0); }
      const n = this.notice, s = Math.max(0, Math.min(1, (T - 3.2) / 1.6)), es = 1 - Math.pow(1 - s, 3);
      n.position.set(0.05 + es * 0.08, 0.006, D.z - 0.05 - es * 0.75); n.rotation.z = Math.PI + 0.25 - es * 0.32; // text reads the right way up from inside
      if (T > 3.2 && !this._slide) { this._slide = true; if (TH.Audio.ctx) TH.Audio.play('cloth'); }
      $('intro-cap').style.opacity = T > 5 ? Math.min(1, (T - 5) / 0.6) : 0;
      if (T > 7.2) this.endIntro();
    },
    buzz() { // a fluorescent tube struggling on
      const A = TH.Audio; if (!A.ctx) return;
      for (let i = 0; i < 6; i++) A.tone(120, 0.12 + Math.random() * 0.15, 'sawtooth', 0.04, null, 0, i * 0.22 + Math.random() * 0.1);
      A.tone(120, 2.0, 'sawtooth', 0.025, null, 0, 1.4);
    },
    endIntro() {
      if (this.introT < 0) return;
      this.introT = -1; $('intro').hidden = true; $('menu').classList.remove('hush'); if (this.notice) this.notice.visible = false;
      removeEventListener('keydown', this._skipKey); this.t = 0; this.shot = 0; this.cut();
    },
    /* ---------- roaches running across the screen (never over the buttons) ---------- */
    critters(dt) {
      const box = $('menu-roaches'); if (!box) return;
      const menuOn = !$('menu').hidden && this.introT < 0;
      this._rt = (this._rt || 4) - dt;
      if (menuOn && this._rt <= 0) { this._rt = 5 + Math.random() * 7; this.spawnRoach(box); }
      (this.bugs || []).forEach((b) => {
        if (b.wait > 0) { b.wait -= dt; b.el.classList.add('still'); return; } b.el.classList.remove('still');
        const tx = b.path[b.i][0], ty = b.path[b.i][1], dx = tx - b.x, dy = ty - b.y, d = Math.hypot(dx, dy);
        if (d < 4) { b.i++; if (b.i >= b.path.length) { b.dead = true; b.el.remove(); return; } if (Math.random() < 0.6) b.wait = 0.3 + Math.random() * 1.2; return; }
        const sp = b.sp * dt; b.x += (dx / d) * Math.min(sp, d); b.y += (dy / d) * Math.min(sp, d); b.h = Math.atan2(dy, dx);
        b.el.style.transform = `translate(${b.x}px,${b.y}px) rotate(${b.h + Math.PI / 2}rad)`;
      });
      this.bugs = (this.bugs || []).filter((b) => !b.dead);
    },
    spawnRoach(box) { // they only use the strips of screen that are clear of the title and buttons
      const W = innerWidth, H = innerHeight, col = document.querySelector('.menu-col'), r = col ? col.getBoundingClientRect() : { left: 0, right: W * 0.5, top: 0, bottom: H };
      const zones = [];
      if (r.top > 50) zones.push({ dir: 'h', a: 14, b: r.top - 14 });
      if (H - r.bottom > 50) zones.push({ dir: 'h', a: r.bottom + 14, b: H - 14 });
      if (W - r.right > 60) zones.push({ dir: 'v', a: r.right + 20, b: W - 16 });
      if (!zones.length) return;
      const z = zones[Math.floor(Math.random() * zones.length)], q = () => z.a + Math.random() * (z.b - z.a), fwd = Math.random() < 0.5;
      let start, path;
      if (z.dir === 'h') { const xs = fwd ? [-30, W * 0.3, W * 0.65, W + 40] : [W + 30, W * 0.65, W * 0.3, -40]; start = [xs[0], q()]; path = xs.slice(1).map((x) => [x + (Math.random() - 0.5) * 80, q()]); }
      else { const ys = fwd ? [-30, H * 0.35, H * 0.7, H + 40] : [H + 30, H * 0.7, H * 0.35, -40]; start = [q(), ys[0]]; path = ys.slice(1).map((y) => [q(), y + (Math.random() - 0.5) * 60]); }
      const el = document.createElement('div'); el.className = 'scr-roach'; el.innerHTML = '<svg viewBox="0 0 40 60" width="26" height="39"><g class="legs" stroke="#2a1608" stroke-width="2" fill="none" stroke-linecap="round"><path class="l1" d="M14 22 L3 14 M14 30 L2 32 M15 38 L4 50"/><path class="l2" d="M26 22 L37 14 M26 30 L38 32 M25 38 L36 50"/></g><path d="M18 12 C10 2 6 0 2 1 M22 12 C30 2 34 0 38 1" stroke="#3a2010" stroke-width="1.2" fill="none"/><ellipse cx="20" cy="17" rx="6" ry="5" fill="#3a1d0b"/><ellipse cx="20" cy="36" rx="9" ry="17" fill="#5a2c10"/><path d="M20 20 L20 52" stroke="#2a1306" stroke-width="1"/><ellipse cx="17" cy="31" rx="2.5" ry="7" fill="rgba(255,200,150,.18)"/></svg>';
      el.style.transform = `translate(${start[0]}px,${start[1]}px)`; box.appendChild(el);
      (this.bugs || (this.bugs = [])).push({ el, x: start[0], y: start[1], h: 0, sp: 170 + Math.random() * 150, path, i: 0, wait: 0 });
    },
    /* ---------- the title flicker ---------- */
    flicker(dt) {
      const L = document.querySelector('#menu .logo'); if (!L || $('menu').hidden) return;
      this._ft = (this._ft || 0) - dt;
      if (this._ft <= 0) { const dim = Math.random() < 0.5; L.classList.toggle('dim', dim); this._ft = dim ? 0.04 + Math.random() * 0.12 : 0.3 + Math.random() * (Math.random() < 0.3 ? 3 : 0.8); }
    },
    /* ---------- waking up on day one ---------- */
    wake(text) { // runs on the game clock, so a slow first frame can't skip it
      const w = $('wake'); $('wake-day').textContent = 'DAY ' + TH.state.day; $('wake-text').textContent = text || '';
      w.hidden = false; w.className = 'closed'; TH.UI.modal = 'daycard'; this.wakeT = 0; this._wc = 'closed';
      w.onclick = () => this.wakeDone();
    },
    wakeStep(dt) {
      if (!(this.wakeT >= 0)) return;
      const T = (this.wakeT += Math.min(dt, 0.05)), w = $('wake'), cv = TH.renderer && TH.renderer.domElement;
      const c = T < 2.2 ? 'closed' : T < 2.75 ? 'half' : T < 3.05 ? 'closed2' : 'open';
      if (c !== this._wc) { this._wc = c; w.className = c; }
      if (cv) { const b = c === 'open' ? Math.max(0, 6 * (1 - (T - 3.05) / 1.2)) : c === 'half' ? 5 : 9; cv.style.filter = b > 0.05 ? `blur(${b.toFixed(1)}px) brightness(${(0.6 + 0.4 * Math.min(1, Math.max(0, T - 2.2) / 2)).toFixed(2)})` : ''; }
      if (TH.UI.modal !== 'daycard' && T < 3.05) TH.UI.modal = 'daycard';
      if (T > 4.3) this.wakeDone();
    },
    wakeDone() { const cv = TH.renderer && TH.renderer.domElement; this.wakeT = -1; $('wake').hidden = true; if (cv) cv.style.filter = ''; if (TH.UI.modal === 'daycard') TH.UI.modal = null; },
    update(dt) { this.critters(dt); this.flicker(dt); this.wakeStep(dt); },
  });
})();
