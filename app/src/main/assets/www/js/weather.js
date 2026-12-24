/* TRAP HOUSE - weather and the sounds of the house at night.
   Weather by night (Practice never has any):
     nights 1-2  clear
     night 3     rain, every mode
     Easy/Normal nights 4-5: steadier rain with thunder far off
     Hard/Nightmare night 4: a storm - wind, lightning through the windows, thunder; night 5: the worst of it - heavier rain,
       thunder right overhead, the power stuttering with every strike
   A loud thunder clap drowns out your own noise for a couple of seconds (Tim hears you less); things making noise on their own don't count.
   Ambience: crickets out in the yard (they go quiet in the rain), a dog or coyote howling far off, roaches scurrying in the walls,
   the house creaking and settling. */
(function () {
  const W = (TH.Weather = {
    k: 0, target: 0, storm: 0, thunderT: 0, flash: 0, drops: null,
    plan() { // what tonight's weather is
      const d = TH.state.day, diff = TH.state.diff;
      if (diff === 'practice' || d < 3) return { rain: 0, storm: 0, thunder: 0 };
      if (d === 3) return { rain: 0.45, storm: 0, thunder: 0 };
      const hard = diff === 'hard' || diff === 'nightmare';
      if (!hard) return { rain: 0.62, storm: 0, thunder: 0.35 };
      return d >= 5 ? { rain: 1, storm: 1, thunder: 1 } : { rain: 0.82, storm: 0.6, thunder: 0.7 };
    },
    build(scene) {
      // which 1 m cells of the map have a roof over them, and how high (rain stops at the roof)
      const Hs = TH.House, H = Hs.H, cells = (this.roof = new Map());
      Hs.rooms.forEach((r) => { if (/yard/.test(r.id) || r.level < 0) return; const top = /deck|roof/.test(r.id) ? r.level * H : r.level * H + H + 0.2; // a deck keeps the rain off what's under it
        for (let x = Math.floor(r.x0); x < r.x1; x++) for (let z = Math.floor(r.z0); z < r.z1; z++) { const k = x * 1000 + z; cells.set(k, Math.max(cells.get(k) || 0, top)); } });
      const N = TH.tier && TH.tier.hi() ? 2600 : 1300, pos = new Float32Array(N * 6);
      const geo = new THREE.BufferGeometry(); geo.setAttribute('position', new THREE.BufferAttribute(pos, 3));
      this.drops = new THREE.LineSegments(geo, new THREE.LineBasicMaterial({ color: 0x9aaac0, transparent: true, opacity: 0.0, depthWrite: false, fog: true }));
      this.drops.frustumCulled = false; this.drops.visible = false; scene.add(this.drops);
      this.dp = new Float32Array(N * 3); for (let i = 0; i < N; i++) { this.dp[i * 3] = (Math.random() * 2 - 1) * 10; this.dp[i * 3 + 1] = Math.random() * 9; this.dp[i * 3 + 2] = (Math.random() * 2 - 1) * 10; }
      this.N = N;
    },
    reset() { const p = this.plan(); this.k = p.rain; this.storm = p.storm; this.flash = 0; this.thunderT = 6 + Math.random() * 10; TH.state.thunderMask = 0; },
    // the rain itself: a looped wash of noise, duller indoors, drumming on the roof upstairs
    audio(dt, out, lv) {
      const A = TH.Audio; if (!A.ctx) return;
      if (!this.bus && A.bufs.rain) { // a recorded rain loop (from the storm recording), seamless
        const c = A.ctx, s = c.createBufferSource(); s.buffer = A.bufs.rain; s.loop = true; s.loopStart = 0.04; s.loopEnd = A.bufs.rain.duration - 0.04;
        const lp = c.createBiquadFilter(); lp.type = 'lowpass'; lp.frequency.value = 6000; const g = c.createGain(); g.gain.value = 0;
        s.connect(lp); lp.connect(g); g.connect(A.master); s.start(0, Math.random() * 20); this.bus = { lp, g, rec: true };
      }
      if (!this.bus && A.bufs.rainSynth) {
        const c = A.ctx, mk = (f, q, type) => { const s = c.createBufferSource(); s.buffer = A.noiseBuf; s.loop = true; const fl = c.createBiquadFilter(); fl.type = type; fl.frequency.value = f; fl.Q.value = q; s.connect(fl); s.start(0, Math.random()); return fl; };
        const lp = c.createBiquadFilter(); lp.type = 'lowpass'; lp.frequency.value = 6000; const g = c.createGain(); g.gain.value = 0; lp.connect(g); g.connect(A.master);
        mk(2600, 0.4, 'bandpass').connect(lp); mk(700, 0.6, 'bandpass').connect(lp); const hiss = mk(7000, 0.5, 'highpass'); const hg = c.createGain(); hg.gain.value = 0.4; hiss.connect(hg); hg.connect(lp);
        this.bus = { lp, g };
      }
      const playing = TH.state.mode === 'play' || TH.state.mode === 'pause';
      if (!this.bus) return;
      // outside: the full downpour; upstairs: drumming on the roof right above you; downstairs: a soft wash on the walls and windows; cellar: barely there
      const vol = playing ? this.k * (0.16 + 0.5 * out + (lv >= 1 ? 0.12 : 0)) * (lv < 0 ? 0.3 : 1) : 0;
      const t = A.ctx.currentTime; this.bus.g.gain.setTargetAtTime(vol, t, 0.4); this.bus.lp.frequency.setTargetAtTime(out > 0.5 ? 12000 : lv < 0 ? 450 : lv >= 1 ? 2600 : 1500, t, 0.4);
    },
    strike() { // lightning, then the thunder a moment later - closer storms are louder and quicker
      const p = this.plan(), near = Math.min(1, p.thunder * (0.4 + Math.random() * 0.7)), lit = p.storm > 0 || Math.random() < 0.25;
      if (lit) this.flash = 0.6 + near * 0.6;
      setTimeout(() => {
        if (TH.state.mode !== 'play') return;
        TH.Audio.k = near; TH.Audio.play('thunder');
        TH.state.thunderMask = 0.25 + 0.4 * near; TH.haptic && near > 0.7 && TH.haptic([40, 30, 120]);
        // on the worst night the power stutters with the close ones
        if (p.storm >= 1 && near > 0.6) TH.House.fixtures.forEach((f) => { if (!f.moon && !f.candle && Math.random() < 0.6) f.dead = 0.1 + Math.random() * 0.9; });
      }, (lit ? 300 + (1 - near) * 3200 : 0));
    },
    update(dt, t) {
      if (!this.drops) return;
      const P = TH.Player, lv = P.level(), out = TH.Lights.out || 0, p = this.plan();
      this.k += (p.rain - this.k) * Math.min(1, dt * 0.2);
      this.audio(dt, out, lv);
      if (TH.state.mode !== 'play') { this.drops.visible = this.k > 0.02 && TH.state.mode === 'pause'; return; }
      // thunder
      if (p.thunder > 0) { this.thunderT -= dt; if (this.thunderT <= 0) { this.thunderT = (p.storm >= 1 ? 9 : p.storm > 0 ? 16 : 30) * (0.6 + Math.random() * 0.8); this.strike(); } }
      if (p.storm > 0 && Math.random() < dt * 0.08 * p.storm) { TH.Audio.k = p.storm; TH.Audio.play('gust'); }
      TH.state.thunderMask = Math.max(0, (TH.state.thunderMask || 0) - dt * 0.18);
      // lightning: the sky light jumps, twice
      if (this.flash > 0) { this.flash -= dt * 2.2; }
      const L = TH.Lights; if (L.hemi && L.base) { const f = Math.max(0, this.flash), pulse = f > 0 ? f * (0.6 + 0.4 * Math.sin(this.flash * 40)) : 0; L.hemi.intensity += pulse * 3.2 * (0.35 + out); }
      // drops: streaks in a box around you, outdoors only (stopped at any roof)
      const show = this.k > 0.02; this.drops.visible = show; if (!show) return;
      this.drops.material.opacity = 0.25 + 0.35 * this.k;
      const cp = TH.camera.getWorldPosition(this._v || (this._v = new THREE.Vector3())), a = this.drops.geometry.attributes.position.array, d = this.dp, n = Math.floor(this.N * Math.min(1, this.k * 1.1));
      const sp = 9 + 5 * this.k, wind = 0.6 + 2.2 * p.storm, len = 0.45 + 0.3 * this.k;
      for (let i = 0; i < this.N; i++) {
        const j = i * 3, o = i * 6;
        if (i >= n) { a[o + 1] = a[o + 4] = -999; continue; }
        d[j + 1] -= sp * dt; d[j] += wind * dt * 0.5;
        if (d[j + 1] < cp.y - 3) { d[j + 1] += 9; d[j] = (Math.random() * 2 - 1) * 10; d[j + 2] = (Math.random() * 2 - 1) * 10; }
        const x = cp.x + (((d[j] - cp.x) % 20) + 30) % 20 - 10, z = cp.z + (((d[j + 2] - cp.z) % 20) + 30) % 20 - 10, y = d[j + 1];
        const roof = this.roof.get(Math.floor(x) * 1000 + Math.floor(z)) || -1;
        if ((roof > 0 && y < roof) || y < 0) { a[o + 1] = a[o + 4] = -999; continue; }
        a[o] = x; a[o + 1] = y; a[o + 2] = z; a[o + 3] = x - wind * 0.04; a[o + 4] = y + len; a[o + 5] = z;
      }
      this.drops.geometry.attributes.position.needsUpdate = true;
    },
  });

  // the house at night
  const A2 = (TH.Ambience = {
    timers: { cricket: 2, howl: 40, scurry: 18, creak: 12 },
    YARD: [[-15.6, -24.2], [8.2, -25.4], [16.6, -25.2], [-6.5, -27.5], [12.5, -21.6], [-19.5, -15.2], [6, 14], [-12, 13], [14, 10]],
    update(dt) {
      if (TH.state.mode !== 'play' || !TH.Audio.ctx) return;
      const T = this.timers, P = TH.Player, lv = P.level(), U = TH.util, rain = TH.Weather.k;
      for (const k in T) T[k] -= dt;
      if (T.cricket <= 0) { T.cricket = 0.7 + Math.random() * 1.6; if (rain < 0.3) { const out = TH.Lights.out || 0; TH.Audio.k = (lv < 0 ? 0.004 : 0.012 + 0.05 * out) * (1 - rain * 3); TH.Audio.play('cricket'); } }
      if (T.howl <= 0) { T.howl = 55 + Math.random() * 70; const y = U.pick(this.YARD); TH.Audio.play('howl', { x: y[0] * 3, y: 1, z: y[1] * 3, level: 0 }, 160); }
      if (T.scurry <= 0) { T.scurry = 16 + Math.random() * 28; const a = Math.random() * 6.28, r = 1.5 + Math.random() * 3; TH.Audio.play('scurry', { x: P.pos.x + Math.cos(a) * r, y: lv * TH.House.H + 0.15, z: P.pos.z + Math.sin(a) * r, level: lv }, 9); }
      if (T.creak <= 0) { T.creak = 14 + Math.random() * 26; const a = Math.random() * 6.28, r = 3 + Math.random() * 6, ol = lv + (Math.random() < 0.5 ? 0 : Math.random() < 0.5 ? 1 : -1);
        TH.Audio.play('settle', { x: P.pos.x + Math.cos(a) * r, y: Math.max(-1, Math.min(1, ol)) * TH.House.H + 0.1, z: P.pos.z + Math.sin(a) * r }, 20); }
    },
  });
})();
