/* RENT - playing the Blender-made animations (models/clips.js) on the game's rigs.
   crawlIn / crawlOut: you, getting under a bed and back out (1 s each) - seen from your own eyes, and on the tapes and the replay.
   pullOut: him finding you under the bed: he steps along to your feet, drops down, peers under, grabs your ankle and drags you out (3 s).
   Clips are placed in the bed's frame: on the floor at its open edge, halfway along, +x out into the room, +z towards the foot end. */
(function () {
  const C = (TH.Clips = {
    ok() { return !!(window.TH_MODELS && TH_MODELS.clips && TH.Replay && TH.Avatar && TH.Avatar.ready && TH.Enemy && TH.Enemy.model && TH.Enemy.model.scan); },
    len(name) { const c = TH_MODELS.clips[name]; return (c.frames - 1) / c.fps; },
    // the clip frame of a bed hiding spot
    frame(spot) {
      if (!spot._cf) { const ry = spot.bry || 0, sx = Math.cos(ry), sz = -Math.sin(ry);
        spot._cf = { x: spot.bx + sx * spot.bw / 2, y: spot.level * TH.House.H, z: spot.bz + sz * spot.bw / 2, ry }; }
      return spot._cf;
    },
    // one frame of one character, interpolated
    sample(name, who, t, out) {
      const c = TH_MODELS.clips[name], p = c[who], n = p.n, f = Math.max(0, Math.min(c.frames - 1, t * c.fps)), i = Math.min(c.frames - 2, Math.floor(f)), u = f - i;
      out = out || { q: Array.from({ length: n }, () => new THREE.Quaternion()), hips: new THREE.Vector3(), curl: [0, 0] };
      const qa = this._qa || (this._qa = new THREE.Quaternion()), qb = this._qb || (this._qb = new THREE.Quaternion());
      for (let b = 0; b < n; b++) { const o = (i * n + b) * 4, o2 = ((i + 1) * n + b) * 4; qa.set(p.q[o], p.q[o + 1], p.q[o + 2], p.q[o + 3]); qb.set(p.q[o2], p.q[o2 + 1], p.q[o2 + 2], p.q[o2 + 3]); out.q[b].copy(qa).slerp(qb, u); }
      const h = p.hips; out.hips.set(h[i * 3] + (h[i * 3 + 3] - h[i * 3]) * u, h[i * 3 + 1] + (h[i * 3 + 4] - h[i * 3 + 1]) * u, h[i * 3 + 2] + (h[i * 3 + 5] - h[i * 3 + 2]) * u);
      out.curl[0] = p.curl[i * 2] + (p.curl[i * 2 + 2] - p.curl[i * 2]) * u; out.curl[1] = p.curl[i * 2 + 1] + (p.curl[i * 2 + 3] - p.curl[i * 2 + 1]) * u;
      return out;
    },
    /* ---------- you ---------- */
    DY_SKIP: (b) => b >= 25 && b <= 54, // your fingers keep their own relaxed curl
    unclip(M) { if (!M || !M._clipped) return; M._clipped = false; M.bones.forEach((b) => b.quaternion.identity()); M.hip.position.set(M._hipX || 0, M.hipY, 0); },
    poseMan(M, name, t, spot, blend) {
      M._clipped = true;
      const s = (this._sm = this.sample(name, 'dylan', t, this._sm)), F = this.frame(spot);
      M.g.position.set(F.x, F.y, F.z); M.g.rotation.set(0, F.ry, 0);
      const w = blend == null ? 1 : blend;
      M.bones.forEach((b, i) => { if (!this.DY_SKIP(i) && s.q[i]) { if (w >= 1) b.quaternion.copy(s.q[i]); else b.quaternion.slerp(s.q[i], w); } });
      if (w >= 1) M.hip.position.copy(s.hips); else M.hip.position.lerp(s.hips, w);
      M.g.updateMatrixWorld(true);
    },
    // what your eyes see during a clip: from your head, with most of the head's roll taken out (lying on your side shouldn't tip the world over)
    eye(M, out, keepRoll) {
      const h = M.head, e = this._e || (this._e = new THREE.Vector3()), q = this._q || (this._q = new THREE.Quaternion());
      h.updateMatrixWorld(true); e.set(0, 0.075, -0.1).applyMatrix4(h.matrixWorld); h.getWorldQuaternion(q);
      const fwd = new THREE.Vector3(0, 0, -1).applyQuaternion(q), up = new THREE.Vector3(0, 1, 0).lerp(new THREE.Vector3(0, 1, 0).applyQuaternion(q), keepRoll == null ? 0.1 : keepRoll).normalize();
      // never let the view go past straight up/down (that flips the picture upside down): keep a heading and cap the pitch at ~65 degrees
      const hz = Math.hypot(fwd.x, fwd.z); if (hz > 0.25) this._hd = { x: fwd.x / hz, z: fwd.z / hz };
      const hd = this._hd || { x: fwd.x / (hz || 1), z: fwd.z / (hz || 1) }, pit = Math.max(this._minPit || -1.15, Math.min(1.15, Math.atan2(fwd.y, hz)));
      fwd.set(hd.x * Math.cos(pit), Math.sin(pit), hd.z * Math.cos(pit)); up.set(0, 1, 0).lerp(new THREE.Vector3(0, 1, 0).applyQuaternion(q), Math.min(0.15, keepRoll == null ? 0.1 : keepRoll)).normalize();
      const m = new THREE.Matrix4().lookAt(new THREE.Vector3(), fwd, up); out.quaternion.setFromRotationMatrix(m); out.position.copy(e);
      return out;
    },
    startPlayer(name, spot, done) {
      const P = TH.Player, M = TH.Replay.man || (TH.Replay.man = TH.Replay.build());
      P.clip = { name, t: 0, spot, done, p0: P.camera.position.clone(), q0: P.camera.quaternion.clone(), dur: this.len(name) };
      M.g.visible = false; TH.state.clipAnim = true;
    },
    updatePlayer(dt) {
      const P = TH.Player, c = P.clip, M = TH.Replay.man, cam = P.camera;
      c.t = Math.min(c.dur, c.t + dt); const ov = document.getElementById('hidden-ov'); if (ov) ov.hidden = true;
      this.poseMan(M, c.name, c.t, c.spot);
      const v = this._cv || (this._cv = { position: new THREE.Vector3(), quaternion: new THREE.Quaternion() });
      this._hd = c.t === dt || c.t <= dt ? null : this._hd; this._minPit = c.name === 'pullOut' ? -1.15 : -0.5; this.eye(M, v, 0.15); this._minPit = 0;
      if (c.t > dt && this._svq) v.quaternion.copy(this._svq.slerp(v.quaternion, 1 - Math.exp(-14 * dt))); this._svq = v.quaternion.clone(); // smooth out head bobs
      if (c.name === 'pullOut' && TH.Enemy.model && TH.Enemy.model.scan) { // rolled onto your back, you look down your body at him
        const k = Math.max(0, Math.min(1, (c.t - 1.95) / 0.6)), w = k * k * (3 - 2 * k);
        if (w > 0) { const S = TH.Enemy.model.scan, to = S.bones[S.B.head].getWorldPosition(new THREE.Vector3()); to.y -= 0.25; const lq = new THREE.Quaternion().setFromRotationMatrix(new THREE.Matrix4().lookAt(v.position, to, new THREE.Vector3(0, 1, 0)));
          v.quaternion.slerp(lq, w * 0.85); }
      }
      // ease in from wherever you were looking, and (crawling in) ease out into the hidden view at the end
      const kin = Math.min(1, c.t / 0.3), ein = kin * kin * (3 - 2 * kin);
      cam.position.copy(c.p0).lerp(v.position, ein); cam.quaternion.copy(c.q0).slerp(v.quaternion, ein);
      if (c.name === 'crawlIn' && c.spot.cam) {
        const ko = Math.max(0, (c.t - (c.dur - 0.25)) / 0.25), eo = ko * ko * (3 - 2 * ko);
        if (eo > 0) { const hq = new THREE.Quaternion().setFromEuler(new THREE.Euler(0, c.spot.yaw, 0, 'YXZ')); cam.position.lerp(new THREE.Vector3(c.spot.cam.x, c.spot.cam.y, c.spot.cam.z), eo); cam.quaternion.slerp(hq, eo); }
      }
      // your body is where the clip has it (he hears and sees you there)
      const hp = M.hip.getWorldPosition(this._hp || (this._hp = new THREE.Vector3())); P.pos.x = hp.x; P.pos.z = hp.z;
      if (c.t >= c.dur) { P.clip = null; TH.state.clipAnim = false; const e = cam.rotation; e.reorder && e.reorder('YXZ'); if (c.done) c.done(); }
    },
    /* ---------- him ---------- */
    poseTim(E, name, t, spot, blend) {
      const S = E.model.scan, s = (this._st = this.sample(name, 'tim', t, this._st)), F = this.frame(spot), m = E.model;
      m.root.position.set(F.x, F.y, F.z); m.root.rotation.set(0, F.ry, 0);
      const w = blend == null ? 1 : blend, fingers = new Set(); for (const sd of ['R', 'L']) S.fingers[sd].forEach((Fg) => Fg.b.forEach((b) => fingers.add(b)));
      S.bones.forEach((b, i) => { if (fingers.has(i) || !s.q[i]) return; if (w >= 1) b.quaternion.copy(s.q[i]); else b.quaternion.slerp(s.q[i], w); });
      if (w >= 1) S.bones[S.B.hips].position.copy(s.hips); else S.bones[S.B.hips].position.lerp(s.hips, w);
      // his fingers: claw open, then shut tight on your ankle
      ['R', 'L'].forEach((sd) => { const cv = s.curl[sd === 'L' ? 0 : 1]; S.fingers[sd].forEach((Fg, k) => { const g = k === 0 ? 0.6 : 1;
        S.bones[Fg.b[0]].quaternion.setFromAxisAngle(Fg.ax[0], (0.95 * cv - 0.15 * (1 - cv)) * g); S.bones[Fg.b[1]].quaternion.setFromAxisAngle(Fg.ax[1], (1.05 * cv + 0.1) * g); S.bones[Fg.b[2]].quaternion.setFromAxisAngle(Fg.ax[2], (0.7 * cv + 0.15) * g); }); });
      m.root.updateMatrixWorld(true); // the root too: his walk code moved it earlier this frame
      // where he is, for everything else that asks
      const hp = S.bones[S.B.hips].getWorldPosition(this._th || (this._th = new THREE.Vector3())); E.pos.x = hp.x; E.pos.z = hp.z;
    },
    startPull(spot) {
      const E = TH.Enemy, P = TH.Player;
      E.clip = { name: 'pullOut', t: 0, spot, dur: this.len('pullOut') }; E.setState('capture'); E.path = []; E.doorWork = null;
      TH.Audio.setChase(false);
      this.startPlayer('pullOut', spot, () => TH.Game.caught(true));
      const at = (s, f) => setTimeout(() => { if (E.clip) f(); }, s * 1000), mouth = () => E.mouth();
      at(0.5, () => TH.Audio.play('enemyStep', { x: E.pos.x, y: spot.level * TH.House.H, z: E.pos.z }, 12));
      at(0.95, () => TH.Audio.play('mumble', mouth(), 10));
      at(1.2, () => { TH.Audio.play('sting'); TH.Audio.play('yelp'); TH.Audio.play('grunt', mouth(), 14); TH.haptic && TH.haptic([60, 40, 200]); });
      at(1.5, () => { TH.Audio.play('cloth'); TH.Audio.play('crawl'); });
      at(1.9, () => TH.Audio.play('crawl')); at(2.3, () => TH.Audio.play('cloth'));
    },
    update(dt) {
      const E = TH.Enemy; if (E && E.clip && TH.state.mode === 'play') E.clip.t = Math.min(E.clip.dur, E.clip.t + dt);
    },
    /* ---------- on the tapes and the replay ---------- */
    spotIndex(s) { return s ? TH.House.hideSpots.indexOf(s) : -1; },
    rec() { // what to store each recorded frame
      const P = TH.Player, E = TH.Enemy, st = TH.state;
      return { pc: P.clip ? [P.clip.name, P.clip.t, this.spotIndex(P.clip.spot)] : st.hidden && P.hideSpot && P.hideSpot.type === 'bed' ? ['crawlIn', 99, this.spotIndex(P.hideSpot)] : null,
        ec: E.clip ? [E.clip.name, E.clip.t, this.spotIndex(E.clip.spot)] : null };
    },
    // pose a recorded frame (a, with b the next one, u between them). Returns true if you were in a clip.
    playMan(M, a, b, u) {
      if (!a.pc || !this.ok()) { this.unclip(M); return false; }
      const sp = TH.House.hideSpots[a.pc[2]]; if (!sp) return false;
      const t = Math.min(this.len(a.pc[0]), a.pc[1] + (b && b.pc && b.pc[0] === a.pc[0] ? (b.pc[1] - a.pc[1]) * u : 0));
      this.poseMan(M, a.pc[0], t, sp); M.g.visible = true; return true;
    },
    playTim(a, b, u) {
      const E = TH.Enemy; if (!a.ec || !this.ok()) { E.clip = null; return false; }
      const sp = TH.House.hideSpots[a.ec[2]]; if (!sp) return false;
      const t = Math.min(this.len(a.ec[0]), a.ec[1] + (b && b.ec && b.ec[0] === a.ec[0] ? (b.ec[1] - a.ec[1]) * u : 0));
      E.clip = { name: a.ec[0], t, spot: sp, dur: this.len(a.ec[0]), replay: true }; return true;
    },
  });
})();
