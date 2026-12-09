/* TRAP HOUSE — LightingSystem. A small pool of real lights follows you to the nearest bulbs,
   so phones only ever pay for 3–5 lights. Bulbs flicker; some die for a moment. */
(function () {
  'use strict';
  const TH = window.TH;

  TH.Lights = {
    pool: [],
    init(scene) {
      const n = TH.settings.quality === 'low' ? 4 : 6;
      for (let i = 0; i < n; i++) { const l = new THREE.PointLight(0xffd8a0, 0, 13, 1.4); scene.add(l); this.pool.push(l); }
      // night: a cold moonlit sky fill, very little ambient; the bulbs, candles and moon shafts do the work
      this.hemi = new THREE.HemisphereLight(0x8a98c8, 0x2a2420, 0.6); scene.add(this.hemi);
      this.amb = new THREE.AmbientLight(0xc8d0ff, 0.15); scene.add(this.amb);
      // a faint fill that travels with you (your eyes adjusting), so you can still find your way in the dark
      this.fill = new THREE.PointLight(0xd8deff, 0.3, 7.5, 1.4); TH.camera.add(this.fill); this.fill.position.set(0, 0.3, 0.4);
      scene.fog = new THREE.FogExp2(0x0e1018, 0.03);
      scene.background = new THREE.Color(0x0a0d16);
      TH.House.fixtures.forEach((f) => { f.cur = f.power; f.dead = 0; });
    },
    applyDifficulty() {
      const dark = TH.DIFF[TH.state.diff].dark;
      const pbr = TH.tier && TH.tier.hi() ? 0.4 : 1; // reflections already add bounce light
      this.hemi.intensity = (0.2 + 0.26 * dark) * pbr; this.amb.intensity = (0.06 + 0.08 * dark) * pbr; this.fill.intensity = 0.3 + 0.22 * dark; this.k = TH.tier && TH.tier.hi() ? 1.5 : 1;
      TH.scene.fog.density = 0.016 + (1 - dark) * 0.045;
      this.base = { hemi: this.hemi.intensity, fog: TH.scene.fog.density };
      this.dark = dark;
    },
    update(dt, t) {
      const P = TH.Player, cp = P.camPos(), lv = P.level(), dark = this.dark || 1;
      // out on the deck or in the yard your eyes adjust to the moonlight: more sky light, less murk, you can see the neighbourhood
      if (this.base) { const r = TH.House.roomAt(P.pos.x, P.pos.z, lv), out = r && /deck|roof|yard|shed/.test(r.id) ? 1 : 0;
        this.out = (this.out || 0) + (out - (this.out || 0)) * Math.min(1, dt * 1.5);
        this.hemi.intensity = this.base.hemi * (1 + 1.6 * this.out); TH.scene.fog.density = this.base.fog * (1 - 0.55 * this.out); }
      // on (or near either end of) a staircase you can see both floors, so lamps on both count as "this floor". Without this the upstairs
      // lamps stayed off until you were halfway up, and the top of the stairs looked like a black wall you walked through.
      let lvA = lv, lvB = lv, onStair = false;
      (TH.Col.stairs || []).forEach((st) => { const z0 = Math.min(st.zb, st.zt) - 2.2, z1 = Math.max(st.zb, st.zt) + 2.2;
        if (cp.x > st.x0 - 1.2 && cp.x < st.x1 + 1.2 && cp.z > z0 && cp.z < z1 && cp.y > st.yb - 0.5 && cp.y < st.yt + 2.4) { onStair = true; lvA = Math.min(lvA, st.lb); lvB = Math.max(lvB, st.lt); } });
      const F = TH.House.fixtures;
      F.forEach((f) => {
        let k = f.power;
        if (f.candle) k *= 0.8 + Math.sin(t * 13 + f.x * 3) * 0.08 + Math.sin(t * 31 + f.z * 5) * 0.06 + Math.random() * 0.06; // candles gutter, they don't blink out
        else if (f.flicker) {
          if (f.dead > 0) { f.dead -= dt; k = 0.02; }
          else { k *= 0.9 + Math.sin(t * 7 + f.x) * 0.05 + Math.sin(t * 17 + f.z) * 0.03; if (Math.random() < dt * 0.07) f.dead = 0.08 + Math.random() * (Math.random() < 0.25 ? 1.8 : 0.3); }
        }
        f.cur = k * (f.moon ? 1 : 0.55 + 0.45 * dark);
        if (f.mat) { const q = Math.min(1, f.cur * (f.candle ? 1.6 : 1) + 0.12); if (f.candle) f.mat.color.setRGB(q, 0.62 * q, 0.28 * q); else f.mat.color.setRGB(q, 0.86 * q, 0.55 * q); }
        // which bulbs deserve a real light depends only on where you are, not on whether a bulb is blinking right now:
        // before, a bulb dying for a moment reshuffled the whole pool and every lamp in the room jumped
        f.score = f.power <= 0 ? 999 : Math.hypot(f.x - cp.x, f.z - cp.z) + (f.level >= lvA && f.level <= lvB ? 0 : 9) + (!onStair && (f.y - cp.y > 3.2 || cp.y - f.y > 3.2) ? 6 : onStair ? Math.abs(f.y - cp.y) * 0.5 : 0);
      });
      const n = this.pool.length, order = F.filter((f) => f.score < 999).sort((a, b) => a.score - b.score);
      const keep = new Set(order.slice(0, n + 2)), want = order.slice(0, n);
      // lights fade out before they move to another bulb, and fade in once they get there
      this.pool.forEach((l) => { if (l._f && !keep.has(l._f)) l._go = true; if (l._f && want.includes(l._f)) l._go = false; });
      const taken = new Set(this.pool.filter((l) => l._f && !l._go).map((l) => l._f));
      // a nearer bulb is waiting with no light: let go of the furthest ones we were only holding on to
      let missing = want.filter((q) => !taken.has(q)).length - this.pool.filter((l) => !l._f || l._go).length;
      this.pool.filter((l) => l._f && !l._go && !want.includes(l._f)).sort((a, b) => b._f.score - a._f.score).forEach((l) => { if (missing-- > 0) { l._go = true; taken.delete(l._f); } });
      this.pool.forEach((l) => {
        if (!l._f || (l._go && (l._a || 0) <= 0.01)) {
          const f = want.find((q) => !taken.has(q));
          if (f) { l._f = f; l._go = false; l._a = l._a || 0; taken.add(f); l.position.set(f.x, f.y, f.z); l.distance = f.range || 13; if (l._c !== f.color) { l.color.setHex(f.color || 0xffd8a0); l._c = f.color; } }
          else { l._f = null; l._a = 0; }
        }
        l._a = Math.max(0, Math.min(1, (l._a || 0) + (l._f && !l._go ? dt * 3 : -dt * 4)));
        l.intensity = l._f ? 1.4 * l._f.cur * (this.k || 1) * l._a : 0;
      });
    },
  };
})();
