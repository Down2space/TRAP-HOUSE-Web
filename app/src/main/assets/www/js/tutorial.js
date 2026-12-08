/* TRAP HOUSE - the guided tutorial (Tutorial button on the main menu; it never starts on its own).
   A Practice run (no enemy) with a card at the top of the screen walking you through the basics one at a time:
   look, walk, crouch, pick something up, open a door, hide, and how noise works. Skip any time. */
(function () {
  const $ = (id) => document.getElementById(id);
  const T = (TH.Tutorial = {
    on: false, i: 0,
    steps() {
      const touch = TH.util.isTouch;
      return [
        { t: 'Look around', d: touch ? 'Swipe on the right side of the screen to look around.' : 'Click the screen, then move the mouse to look around.', done: () => this.turned > 1.4 },
        { t: 'Walk', d: touch ? 'Drag anywhere on the left side to walk across the room.' : 'Walk with W A S D. Hold Shift to run, but running is loud.', done: () => this.walked > 4 },
        { t: 'Crouch', d: touch ? 'Tap the crouch button and creep forward. Crouching is quiet: he hears you much less.' : 'Hold Ctrl (or press C) and creep forward. Crouching is quiet: he hears you much less.', done: () => this.crept > 1.5 },
        { t: 'Pick something up', d: touch ? 'There’s a bottle on the floor in front of you. Walk up to it and tap the yellow button.' : 'There’s a bottle on the floor in front of you. Walk up to it and press E.', done: () => TH.Inventory.has('bottle') },
        { t: 'Open a door', d: touch ? 'Walk up to any door and tap the yellow button. Doors make noise, so take it slow.' : 'Walk up to any door and press E. Doors make noise, so take it slow.', done: () => this.doorsOpen() > this.door0 },
        { t: 'Hide', d: () => 'Wardrobes, beds and shower curtains are hiding spots. ' + (touch ? 'Walk up to one and tap the green button.' : 'Walk up to one and press E.') + (this.near ? ' The nearest is ' + this.near + '.' : ''), done: () => this.hid },
        { t: 'He hunts by sound', d: 'Running, doors, glass, toilets, taps, radios and the TV all carry. Switch something on across the house to pull him away. Then find a way out: front door, back gate, the car, or fire.', end: true },
      ];
    },
    start() {
      TH.Audio.init(); TH.Audio.resume();
      TH.Game.start('practice');
      this.on = true; this.i = 0; this.turned = 0; this.walked = 0; this.crept = 0; this.hid = false; this.last = null;
      // a bottle on the floor just ahead
      const P = TH.Player, f = P.forward(); TH.Items.place('bottle', P.pos.x + f.x * 2.2, P.level() * TH.House.H, P.pos.z + f.z * 2.2, P.level());
      this.door0 = this.doorsOpen();
      const lv = P.level(), hs = (TH.House.hideSpots || []).filter((h) => h.level === lv).sort((a, b) => Math.hypot(a.x - P.pos.x, a.z - P.pos.z) - Math.hypot(b.x - P.pos.x, b.z - P.pos.z))[0];
      if (hs) { const r = TH.House.roomAt(hs.x, hs.z, hs.level); this.near = 'the ' + (hs.name || hs.type) + (r ? ' in the ' + r.name : ''); }
      $('tut').hidden = false; document.body.classList.add('tutorial'); this.show();
    },
    doorsOpen() { return TH.Doors.list.filter((d) => d.open).length; },
    show() {
      const s = this.steps()[this.i], n = this.steps().length;
      $('tut-n').textContent = (this.i + 1) + ' / ' + n; $('tut-t').textContent = s.t; $('tut-d').textContent = typeof s.d === 'function' ? s.d() : s.d;
      $('tut-next').hidden = !s.end; $('tut-skip').textContent = s.end ? 'Back to menu' : 'Skip tutorial';
      $('tut').classList.remove('pop'); void $('tut').offsetWidth; $('tut').classList.add('pop');
    },
    stop(toMenu) { this.on = false; $('tut').hidden = true; document.body.classList.remove('tutorial'); if (toMenu) TH.UI.toMenu(); },
    update(dt) {
      if (!this.on) return;
      if (TH.state.mode === 'menu') { this.stop(); return; }
      if (TH.state.mode !== 'play') return;
      const P = TH.Player, l = this.last;
      if (l) { this.turned += Math.abs(TH.util.angleLerp ? Math.atan2(Math.sin(P.yaw - l.yaw), Math.cos(P.yaw - l.yaw)) : P.yaw - l.yaw) + Math.abs(P.pitch - l.pitch);
        const d = Math.hypot(P.pos.x - l.x, P.pos.z - l.z); if (d < 1) { this.walked += d; if (P.crouch) this.crept += d; } }
      this.last = { x: P.pos.x, z: P.pos.z, yaw: P.yaw, pitch: P.pitch };
      const s = this.steps()[this.i];
      if (!s.end && s.done()) { TH.Audio.play('pickup'); this.i++; this.show(); }
    },
    init() {
      $('btn-tutorial').addEventListener('click', () => this.start());
      $('tut-skip').addEventListener('click', () => this.stop(true));
      $('tut-next').addEventListener('click', () => this.stop(false)); // keep exploring in Practice
      TH.Bus.on('hide', () => { if (this.on) this.hid = true; });
    },
  });
})();
