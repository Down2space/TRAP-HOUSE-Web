/* TRAP HOUSE - things in the house you can switch on to make a racket somewhere else.
   A radio on every floor (the cabinet set downstairs, a set on the sewing table upstairs, an old workshop set in the basement),
   every tap (bathroom sinks and the kitchen sink) and every bath/shower. Switched on, each one keeps making noise until it's
   switched off; Tim hears it, walks over, shuts it off with a grunt, then searches the room around it.
   (The den TV, the wind-up radio and the toilets already worked this way; they're left as they are.) */
(function () {
  const N = (TH.Noisy = {
    list: [],
    TUNES: [
      [330, 392, 440, 392, 330, 294, 262, 294, 330, 330, 330, 0, 294, 294, 294, 0],
      [262, 330, 392, 523, 494, 392, 440, 392, 349, 330, 294, 330, 262, 0, 0, 0],
    ],
    build() {
      const Hs = TH.House, H = Hs.H, scene = Hs.h.scene;
      this.list = [];
      const water = new THREE.MeshBasicMaterial({ color: 0xb8d4e0, transparent: true, opacity: 0.45, depthWrite: false });
      const chrome = new THREE.MeshStandardMaterial({ color: 0xc8c8c8, metalness: 0.9, roughness: 0.25 });
      const stream = (x, y0, y1, z, r) => { const m = new THREE.Mesh(new THREE.CylinderGeometry(r, r * 0.7, y0 - y1, 6, 1, true), water); m.position.set(x, (y0 + y1) / 2, z); m.visible = false; m.userData.dynamic = true; scene.add(m); return m; };
      const add = (o) => { o.on = false; o.t = 0; o.beat = 0; o.pulse = 0; this.list.push(o); return o; };

      // taps: pedestal sinks (spout behind the basin) and the kitchen sink
      (Hs.sinks || []).forEach((s) => {
        const y = s.level * H;
        if (s.kitchen) {
          const fx = s.x, fz = s.z - 0.2; // a gooseneck faucet at the back of the sink
          const neck = new THREE.Mesh(new THREE.TorusGeometry(0.09, 0.012, 8, 14, Math.PI), chrome); neck.position.set(fx, y + 0.98, fz + 0.09); neck.rotation.y = Math.PI / 2; scene.add(neck);
          const post = new THREE.Mesh(new THREE.CylinderGeometry(0.014, 0.018, 0.04, 10), chrome); post.position.set(fx, y + 0.97, fz); scene.add(post);
          add({ kind: 'tap', name: 'kitchen tap', x: s.x, z: s.z, level: s.level, ix: s.x, iz: s.z + 1.0, iy: y + 0.95, mesh: stream(fx, y + 1.06, y + 0.96, fz + 0.18, 0.008), r: 20 });
        } else {
          const sn = Math.sin(s.ry), cs = Math.cos(s.ry), lz = -0.12;
          add({ kind: 'tap', name: 'tap', x: s.x, z: s.z, level: s.level, ix: s.x + sn * 0.75, iz: s.z + cs * 0.75, iy: y + 0.85, mesh: stream(s.x + sn * lz, y + 0.86, y + 0.74, s.z + cs * lz, 0.006), r: 20 });
        }
      });
      // baths and showers: the ones with a curtain get a shower head over the tap end
      (Hs.tubs || []).forEach((t) => {
        const y = t.level * H, off = -t.L * 0.47, tx = t.alongX ? t.x + off : t.x, tz = t.alongX ? t.z : t.z + off;
        const shower = /shower/.test(t.name);
        let m;
        if (shower) {
          const pipe = new THREE.Mesh(new THREE.CylinderGeometry(0.012, 0.012, 1.25, 8), chrome); pipe.position.set(tx, y + 1.35, tz); scene.add(pipe);
          const head = new THREE.Mesh(new THREE.CylinderGeometry(0.07, 0.03, 0.05, 14), chrome); const hx = t.alongX ? tx + 0.18 : tx, hz = t.alongX ? tz : tz + 0.18;
          head.position.set(hx, y + 1.95, hz); scene.add(head);
          const arm = new THREE.Mesh(new THREE.CylinderGeometry(0.01, 0.01, 0.2, 6), chrome); arm.position.set((tx + hx) / 2, y + 1.98, (tz + hz) / 2); arm.rotation.set(t.alongX ? 0 : Math.PI / 2, 0, t.alongX ? Math.PI / 2 : 0); scene.add(arm);
          m = new THREE.Mesh(new THREE.CylinderGeometry(0.07, 0.2, 1.65, 10, 1, true), water); m.position.set(hx, y + 1.1, hz);
        } else {
          m = new THREE.Mesh(new THREE.CylinderGeometry(0.012, 0.01, 0.34, 6, 1, true), water); m.position.set(t.alongX ? tx + 0.07 : tx, y + 0.5, t.alongX ? tz : tz + 0.07);
        }
        m.visible = false; m.userData.dynamic = true; scene.add(m);
        add({ kind: shower ? 'shower' : 'bath', name: shower ? 'shower' : 'bath tap', x: tx, z: tz, level: t.level, ix: tx + t.fx * 0.9, iz: tz + t.fz * 0.9, iy: y + 0.8, mesh: m, r: shower ? 30 : 26 });
      });
      // radios: the floor-standing cabinet downstairs is already in the house; a tabletop set upstairs and in the basement
      const tabletop = (label) => {
        const i = Hs.spawnPoints.findIndex((sp) => sp.where === label); if (i < 0) return null;
        const sp = Hs.spawnPoints.splice(i, 1)[0], g = new THREE.Group(); g.position.set(sp.x, sp.y, sp.z); scene.add(g);
        const wood = new THREE.MeshStandardMaterial({ color: 0x4a2a14, roughness: 0.55 }), cloth = new THREE.MeshStandardMaterial({ color: 0x8a7a50, roughness: 0.9 });
        const box = new THREE.Mesh(new THREE.BoxGeometry(0.34, 0.22, 0.16), wood); box.position.y = 0.11; g.add(box);
        const top = new THREE.Mesh(new THREE.CylinderGeometry(0.17, 0.17, 0.16, 16, 1, false, 0, Math.PI), wood); top.rotation.set(Math.PI / 2, 0, Math.PI / 2); top.position.y = 0.22; top.scale.set(1, 1, 0.45); g.add(top);
        const gr = new THREE.Mesh(new THREE.PlaneGeometry(0.2, 0.14), cloth); gr.position.set(-0.04, 0.13, 0.081); g.add(gr);
        const dial = new THREE.Mesh(new THREE.CircleGeometry(0.035, 16), new THREE.MeshBasicMaterial({ color: 0x3a2a10 })); dial.position.set(0.11, 0.13, 0.081); g.add(dial);
        const rm = Hs.roomAt(sp.x, sp.z, sp.level); if (rm) g.rotation.y = Math.atan2((rm.x0 + rm.x1) / 2 - sp.x, (rm.z0 + rm.z1) / 2 - sp.z); // face into the room
        dial.userData.dynamic = true;
        return { sp, dial };
      };
      const cab = TH.Details && TH.Details.radioSet;
      if (cab) add({ kind: 'radio', name: 'radio', x: cab.x, z: cab.z, level: cab.level, ix: cab.x + cab.fx * 0.75, iz: cab.z + cab.fz * 0.75, iy: cab.level * H + 0.8, dial: cab.dial, tune: 0, r: 45 });
      [['on the sewing table', 1], ['on the jar shelves in the basement', 0]].forEach(([label, tune]) => {
        const r = tabletop(label); if (!r) return;
        add({ kind: 'radio', name: 'radio', x: r.sp.x, z: r.sp.z, level: r.sp.level, ix: r.sp.x, iz: r.sp.z, iy: r.sp.y + 0.15, dial: r.dial, tune, r: 42 });
      });
    },
    register() {
      this.list.forEach((s) => {
        this.off(s, true);
        const verb = { tap: ['TURN ON THE TAP', 'TURN OFF THE TAP'], bath: ['RUN THE BATH', 'TURN OFF THE BATH'], shower: ['TURN ON THE SHOWER', 'TURN OFF THE SHOWER'], radio: ['TURN THE RADIO ON (LOUD)', 'TURN THE RADIO OFF'] }[s.kind];
        TH.Interact.add({ x: s.ix, z: s.iz, level: s.level, y: s.iy, r: 1.4, bias: () => 0.4,
          prompt: () => (s.on ? verb[1] : verb[0]), short: () => (s.on ? 'OFF' : 'ON'),
          use: () => { if (s.on) this.off(s); else this.on(s); } });
      });
    },
    on(s) {
      s.on = true; s.t = 0; s.at = 0; s.pulse = 0.6; s.n = 0;
      if (s.mesh) s.mesh.visible = true;
      TH.Audio.play('handle', { x: s.x, y: s.level * TH.House.H + 0.9, z: s.z }, 6);
      TH.UI.toast(s.kind === 'radio' ? 'The radio crackles on, loud. Get clear of it.' : s.kind === 'tap' ? 'Water rattles through the old pipes.' : 'The pipes bang and the water comes on hard.');
    },
    off(s, quiet) {
      s.on = false; if (s.mesh) s.mesh.visible = false;
      if (!quiet) TH.Audio.play('handle', { x: s.x, y: s.level * TH.House.H + 0.9, z: s.z }, 6);
    },
    update(dt) {
      if (TH.state.mode !== 'play') return;
      const H = TH.House.H, E = TH.Enemy;
      this.list.forEach((s) => {
        if (!s.on) return;
        s.t += dt; const pos = { x: s.x, y: s.level * H + (s.kind === 'shower' ? 1.4 : 0.9), z: s.z, level: s.level };
        // sound is scheduled on the audio clock, a little ahead, so a slow frame never leaves a gap in the music or the water
        const A = TH.Audio, now = A.ctx ? A.ctx.currentTime : 0;
        if (!A.ctx) return;
        if (!(s.at > now - 1)) s.at = now;
        if (s.kind === 'radio') {
          while (s.at < now + 0.5) { const T = this.TUNES[s.tune || 0], f = T[s.n++ % T.length], d = Math.max(0, s.at - now); if (f) A.play('tune', Object.assign({ note: f * (Math.random() < 0.08 ? 0.97 : 1), d }, pos), s.r); else A.play('crackle', Object.assign({ d }, pos), s.r * 0.6); s.at += 0.26; }
          if (s.dial && s.dial.material) s.dial.material.color.setHex(Math.random() < 0.9 ? 0xffb040 : 0xaa7020);
        } else {
          if (s.at < now + 0.3) { A.play(s.kind === 'tap' ? 'tap' : 'shower', pos, s.r); s.at = now + 1.1; } // each chunk is 1.7 s long: plenty of overlap
          if (s.mesh) { s.mesh.scale.x = s.mesh.scale.z = 0.9 + Math.random() * 0.2; }
          if (s.t < 1.2 && s.kind !== 'tap' && Math.random() < dt * 4) TH.Audio.play('dropMetal', pos, 14); // pipes knocking as it comes on
        }
        s.pulse -= dt; if (s.pulse <= 0) { s.pulse = 1.5; TH.Noise.emit(s.x, s.z, s.level, s.r, s.kind === 'radio' ? 'a radio blaring' : s.kind === 'tap' ? 'a tap running' : s.kind === 'shower' ? 'the shower running' : 'the bath running', true); }
        // he walks up and shuts it off, then searches around it
        if (E && E.active && !(E.stunT > 0) && E.state !== 'chase' && E.level() === s.level && Math.hypot(E.pos.x - s.x, E.pos.z - s.z) < 1.6) {
          this.off(s); TH.Audio.play('grunt', E.mouth(), 22);
          if (E.state !== 'investigate') { E.setState('investigate'); E.wait = 0; }
          const room = TH.House.roomAt(s.x, s.z, s.level); if (room) { E.noiseRoom = room; E.roomLooks = TH.Grid.pointsIn(room, 2); }
        }
      });
    },
  });
})();
