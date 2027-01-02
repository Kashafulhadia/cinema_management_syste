// The 360 degree hall on the seat page. It looks and moves like the one in the desktop app.
// Python (the HallScene class) sends the positions. This file only draws them, with the Three.js library.
// The check boxes of the simple map stay the real form, so a click on a chair ticks its box.
// x goes right, y goes forward (to the screen) and z goes up.
import * as THREE from "./three.module.min.js";

const COLORS = { available: "#2FBF6B", booked: "#E23650", selected: "#FFC93C", closed: "#6A5E7D" };
const LIME = "#C7F464", PINK = "#FF4FA0", VIOLET = "#7B2CBF", RAISED = "#3C096C", BACKGROUND = "#10002B", FLOOR = "#180636";
// name of the button -> [turn, tilt, distance compared with the size of the hall]
const VIEWS = { back: [0, 31, 1.17], side: [58, 34, 1.25], screen: [180, 31, 1.3], top: [0, 82, 1.25] };
const CLOSEST = .3, FARTHEST = 1.9, WIDE_LENS = 42, SEAT_LENS = 46;
const TILT_LIMITS = [6, 85], SEAT_TILT_LIMITS = [-45, 35];
const DRAG_START = 5, GLIDE = .075, FOLLOW = .3;    // pixels, and the speed towards the goal
const PAN_SECONDS = 22, POP_SECONDS = .45, SCREEN_LIGHTS = 24, PREVIEW_EVERY = 4;
const HELP = "Drag to turn, scroll or pinch to zoom, click a chair to choose it.";

const moves = !window.matchMedia("(prefers-reduced-motion: reduce)").matches;
const radians = (degrees) => degrees * Math.PI / 180;
const clamp = (value, low, high) => Math.min(Math.max(value, low), high);
const wave = (seconds, period) => .5 - .5 * Math.cos(2 * Math.PI * seconds / period);
const forward = (turn, pitch) => new THREE.Vector3(-Math.sin(radians(turn)) * Math.cos(radians(pitch)),
  Math.cos(radians(turn)) * Math.cos(radians(pitch)), Math.sin(radians(pitch)));

function rgb(color, brightness = 1) {
  return [1, 3, 5].map((i) => Math.min(parseInt(color.slice(i, i + 2), 16) / 255 * brightness, 1));
}

// ---------- building shapes from triangles ----------
class Shape {
  constructor() { this.positions = []; this.normals = []; this.colors = []; this.triangles = []; }

  // A box with round edges: a ball that is cut in 8 parts, with the parts moved to the corners.
  cushion(size, place, radius, color = [1, 1, 1]) {
    const turns = [8, 45, 82, 98, 135, 172, 188, 225, 262, 278, 315, 352].map(radians);
    const tilts = [-82, -45, -8, 8, 45, 82].map(radians);
    const first = this.positions.length / 3, count = turns.length;
    const add = (point, normal) => {
      this.positions.push(...point.map((value, i) => value + place[i]));
      this.normals.push(...normal);
      this.colors.push(...color);
    };
    for (const tilt of tilts) for (const turn of turns) {
      const normal = [Math.cos(tilt) * Math.cos(turn), Math.cos(tilt) * Math.sin(turn), Math.sin(tilt)];
      add(normal.map((n, i) => Math.sign(n) * (size[i] / 2 - radius) + radius * n), normal);
    }
    for (let ring = 0; ring < tilts.length - 1; ring++) for (let i = 0; i < count; i++) {
      const a = first + ring * count + i, b = first + ring * count + (i + 1) % count;
      this.triangles.push(a, b, b + count, a, b + count, a + count);
    }
    for (const [z, start] of [[-1, 0], [1, (tilts.length - 1) * count]]) {      // close the bottom and the top
      add([0, 0, z * size[2] / 2], [0, 0, z]);
      const center = this.positions.length / 3 - 1;
      for (let i = 0; i < count; i++) {
        const a = first + start + i, b = first + start + (i + 1) % count;
        this.triangles.push(...(z < 0 ? [b, a, center] : [a, b, center]));
      }
    }
    return this;
  }

  // A flat wall with a colour change. It can be seen only from the side where its corners go anticlockwise.
  wall(corners, low, high = low) {
    const first = this.positions.length / 3;
    corners.forEach((corner, i) => {
      this.positions.push(...corner);
      this.normals.push(0, 0, 1);
      this.colors.push(...(i > 1 ? high : low));
    });
    this.triangles.push(first, first + 1, first + 2, first, first + 2, first + 3);
    return this;
  }

  geometry() {
    const geometry = new THREE.BufferGeometry();
    for (const [name, values] of [["position", this.positions], ["normal", this.normals], ["color", this.colors]]) {
      geometry.setAttribute(name, new THREE.Float32BufferAttribute(values, 3));
    }
    return geometry.setIndex(this.triangles);
  }
}

// The light of the hall: soft light, two lamps on the ceiling and the light of the movie.
const LIT = {
  vertexShader: `
    varying vec3 vColor; varying vec3 vNormal; varying vec3 vPlace;
    void main() {
      vec4 place = vec4(position, 1.0);
      vColor = color;
      #ifdef USE_INSTANCING
        place = instanceMatrix * place;
      #endif
      #ifdef USE_INSTANCING_COLOR
        vColor *= instanceColor;
      #endif
      vNormal = normal; vPlace = place.xyz;
      gl_Position = projectionMatrix * viewMatrix * place;
    }`,
  fragmentShader: `
    uniform vec3 movieColor; uniform vec3 moviePlace; uniform vec3 lampA; uniform vec3 lampB;
    varying vec3 vColor; varying vec3 vNormal; varying vec3 vPlace;
    void main() {
      vec3 n = normalize(vNormal), way = moviePlace - vPlace;
      float away = length(way);
      vec3 light = vec3(.44, .4, .52);
      light += vec3(1.0, .95, 1.0) * (.55 * max(dot(n, lampA), 0.0) + .34 * max(dot(n, lampB), 0.0));
      light += movieColor * max(dot(n, way / away), 0.0) / (.55 + .006 * away * away);
      gl_FragColor = vec4(min(vColor * light, 1.0), 1.0);
    }`,
};

class Hall3D {
  constructor(form, box, data) {
    this.form = form; this.box = box; this.data = data;
    this.canvas = box.querySelector(".hall3d-picture");
    this.hint = box.querySelector(".hall3d-hint");
    this.sitButton = form.querySelector("#sit");
    this.preview = form.querySelector("#preview");
    this.boxes = new Map([...form.querySelectorAll('input[name="seats"]')].map((input) => [input.value, input]));
    this.index = new Map(data.chairs.map((chair, i) => [chair.seat, i]));
    this.size = Math.max(data.halfWidth * 2, data.front - data.back);
    this.status = new Map(); this.pops = new Map(); this.pointers = new Map();
    this.hovered = null; this.seatView = null; this.lastSeat = null; this.frame = 0; this.needsDrawing = true;

    THREE.ColorManagement.enabled = false;          // the colours are used as they are, like in the desktop app
    this.renderer = new THREE.WebGLRenderer({ canvas: this.canvas, antialias: true });
    this.renderer.outputColorSpace = THREE.LinearSRGBColorSpace;
    this.renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    this.renderer.setClearColor(new THREE.Color(...rgb(BACKGROUND, .5)));
    this.scene = new THREE.Scene();
    this.camera = new THREE.PerspectiveCamera(WIDE_LENS, 1, .2, 200);
    this.seatCamera = new THREE.PerspectiveCamera(SEAT_LENS, 1, .2, 200);
    this.camera.up.set(0, 0, 1); this.seatCamera.up.set(0, 0, 1);

    this.buildMaterials();
    this.buildRoom();
    this.buildScreen();
    this.buildChairs();
    this.buildNumbers();
    this.goal = this.roomLook("back");
    this.now = moves ? { ...this.goal, turn: -75, tilt: 58, distance: 1.7 } : this.goal;
    this.speed = GLIDE;
    this.bindControls();
    this.refresh();
    new ResizeObserver(() => this.resize()).observe(this.canvas.parentElement);
    new IntersectionObserver(([entry]) => this.run(entry.isIntersecting)).observe(this.canvas);
  }

  // ---------- building the hall ----------
  buildMaterials() {
    const { front, screen } = this.data;
    this.light = {
      movieColor: { value: new THREE.Color(1, 1, 1) },
      moviePlace: { value: new THREE.Vector3(0, front - 1.7, (screen.low + screen.high) / 2) },
      lampA: { value: forward(25, -55).negate() }, lampB: { value: forward(205, -55).negate() },
    };
    this.lit = new THREE.ShaderMaterial({ ...LIT, uniforms: this.light, vertexColors: true });
    this.glowing = new THREE.MeshBasicMaterial({ vertexColors: true });
  }

  buildRoom() {
    const { halfWidth: half, back, front, height: top, rows, rowDepth } = this.data;
    const low = rgb(RAISED, .7), high = rgb(BACKGROUND, .8), floor = rgb(FLOOR, .8);
    const walls = new Shape(), steps = new Shape();
    walls.wall([[-half, back, 0], [-half, front, 0], [-half, front, top], [-half, back, top]], low, high);
    walls.wall([[half, front, 0], [half, back, 0], [half, back, top], [half, front, top]], low, high);
    walls.wall([[half, back, 0], [-half, back, 0], [-half, back, top], [half, back, top]], low, high);
    walls.wall([[-half, front, 0], [half, front, 0], [half, front, top], [-half, front, top]], low, high);
    walls.wall([[-half, front, top], [half, front, top], [half, back, top], [-half, back, top]], high, floor);
    walls.wall([[-half, back, 0], [half, back, 0], [half, front, 0], [-half, front, 0]], floor, low);
    for (let number = 0; number < 5; number++) {        // neon lights on the side walls
      const y = back + (front - back) * (number + .5) / 5, x = half - .03, a = top * .28, b = top * .82;
      walls.wall([[-x, y - .05, a], [-x, y + .05, a], [-x, y + .05, b], [-x, y - .05, b]], rgb(LIME));
      walls.wall([[x, y + .05, a], [x, y - .05, a], [x, y - .05, b], [x, y + .05, b]], rgb(PINK));
    }
    const width = half * 2 - .1;
    rows.forEach((row, i) => {
      const height = row.floor + .06, edge = [width, .05, .04];
      steps.cushion([width, rowDepth, height], [0, row.y, height / 2 - .05], Math.min(height, rowDepth) * .3,
        rgb(RAISED, i % 2 ? .5 : .7));
      walls.cushion(edge, [0, row.y + rowDepth / 2, height - .04], .012, rgb(row.vip ? PINK : VIOLET));
    });
    this.scene.add(new THREE.Mesh(walls.geometry(), this.glowing), new THREE.Mesh(steps.geometry(), this.lit));
  }

  // The poster is tall and the screen is wide, so the picture slowly travels up and down. Nothing is stretched.
  buildScreen() {
    const { screen, front } = this.data, y = front - .2;
    const card = (border, place) => new Shape().wall([[-screen.half - border, place, screen.low - border],
      [screen.half + border, place, screen.low - border], [screen.half + border, place, screen.high + border],
      [-screen.half - border, place, screen.high + border]], [1, 1, 1]).geometry();
    this.scene.add(new THREE.Mesh(card(.08, y + .02), this.glowing));
    const geometry = card(0, y);
    geometry.setAttribute("uv", new THREE.Float32BufferAttribute([0, 0, 1, 0, 1, 1, 0, 1], 2));
    this.showPicture(this.titleCard());
    this.picture = new THREE.MeshBasicMaterial({ map: this.texture });
    this.scene.add(new THREE.Mesh(geometry, this.picture));
    if (!this.box.dataset.poster) return;
    const image = new Image();
    image.addEventListener("load", () => {
      this.showPicture(image);
      this.picture.map = this.texture;
      this.playMovie(0);
      this.redraw();
    });
    image.src = this.box.dataset.poster;
  }

  titleCard() {
    const card = document.createElement("canvas");
    card.width = 800; card.height = 1200;
    const pen = card.getContext("2d");
    pen.fillStyle = RAISED; pen.fillRect(0, 0, 800, 1200);
    pen.fillStyle = LIME; pen.textAlign = "center"; pen.font = "700 90px 'Barlow Condensed', sans-serif";
    this.data.title.split(" ").forEach((word, i, all) => pen.fillText(word, 400, 600 + (i - all.length / 2 + .7) * 100, 740));
    return card;
  }

  showPicture(image) {
    this.texture?.dispose();
    this.texture = new THREE.Texture(image);
    this.texture.anisotropy = Math.min(8, this.renderer.capabilities.getMaxAnisotropy());
    this.texture.needsUpdate = true;
    this.visible = Math.min(image.width / image.height / this.data.screen.shape, 1);    // the part that fits
    const small = document.createElement("canvas");         // the average colour at several heights
    small.width = 8; small.height = SCREEN_LIGHTS * 8;
    const pen = small.getContext("2d", { willReadFrequently: true });
    pen.imageSmoothingQuality = "high";
    pen.drawImage(image, 0, 0, small.width, small.height);
    this.screenColors = Array.from({ length: SCREEN_LIGHTS }, (_, row) => {
      const pixels = pen.getImageData(0, row * 8, 8, 8).data, sum = [0, 0, 0];
      for (let i = 0; i < pixels.length; i += 4) sum.forEach((_value, c) => { sum[c] += pixels[i + c]; });
      return sum.map((value) => value / 64 / 255);
    });
  }

  // Move the picture on the screen and let its colours shine on the chairs.
  playMovie(seconds) {
    const place = moves ? wave(seconds + PAN_SECONDS * .1, PAN_SECONDS) : .35;
    const bottom = (1 - this.visible) * (1 - place);
    this.texture.repeat.set(1, this.visible);
    this.texture.offset.set(0, bottom);
    const row = (1 - bottom - this.visible / 2) * (SCREEN_LIGHTS - 1), first = Math.floor(row);
    const a = this.screenColors[first], b = this.screenColors[Math.min(first + 1, SCREEN_LIGHTS - 1)];
    const strength = 1.1 + .16 * wave(seconds, 2.3) + .1 * wave(seconds, .9);
    this.light.movieColor.value.setRGB(...a.map((value, i) => strength * (value + (b[i] - value) * (row - first))));
  }

  buildChairs() {
    const padding = new Shape().cushion([.72, .7, .2], [0, .05, .45], .09).cushion([.72, .18, .62], [0, -.33, .74], .08)
      .cushion([.62, .2, .24], [0, -.34, 1.08], .09);
    const dark = rgb("#2A2338"), frame = new Shape();
    for (const [size, place, radius] of [[[.13, .66, .1], [-.44, .03, .72], .045], [[.13, .66, .1], [.44, .03, .72], .045],
      [[.08, .5, .66], [-.44, 0, .36], .035], [[.08, .5, .66], [.44, 0, .36], .035], [[.5, .4, .3], [0, 0, .2], .05]]) {
      frame.cushion(size, place, radius, dark);
    }
    const { chairs } = this.data;
    this.chairs = new THREE.InstancedMesh(padding.geometry(), this.lit, chairs.length);
    const frames = new THREE.InstancedMesh(frame.geometry(), this.lit, chairs.length);
    chairs.forEach((chair, i) => {
      this.resizeChair(i, 1);
      frames.setMatrixAt(i, new THREE.Matrix4().makeTranslation(chair.x, chair.y, chair.z));
    });
    this.chairs.frustumCulled = frames.frustumCulled = false;
    this.scene.add(this.chairs, frames);
    // two boxes for the mouse: the back of the chair and its seat
    this.targets = chairs.flatMap(({ seat, x, y, z }) => [[[-.38, -.45, .4], [.38, -.22, 1.22]], [[-.38, -.3, .3], [.38, .42, .57]]]
      .map(([low, high]) => ({ seat, box: new THREE.Box3(new THREE.Vector3(x + low[0], y + low[1], z + low[2]),
        new THREE.Vector3(x + high[0], y + high[1], z + high[2])) })));
  }

  resizeChair(i, size) {
    const { x, y, z } = this.data.chairs[i];
    this.chairs.setMatrixAt(i, new THREE.Matrix4().makeScale(size, size, size).setPosition(x, y, z));
    this.chairs.instanceMatrix.needsUpdate = true;
  }

  // All seat numbers are written in one picture. Each chair shows its own small part of it, on both sides.
  buildNumbers() {
    const { chairs } = this.data, across = 16, down = Math.ceil(chairs.length / across);
    const sheet = document.createElement("canvas");
    sheet.width = across * 128; sheet.height = down * 64;
    const pen = sheet.getContext("2d");
    pen.fillStyle = "#fff"; pen.textAlign = "center"; pen.textBaseline = "middle"; pen.font = "600 50px 'Segoe UI', sans-serif";
    const shape = new Shape(), uv = [];
    chairs.forEach(({ seat, x, y, z }, i) => {
      const col = i % across, row = Math.floor(i / across);
      pen.fillText(seat, col * 128 + 64, row * 64 + 34);
      for (const [side, place] of [[1, y - .455], [-1, y - .225]]) {
        const left = x - .2 * side, right = x + .2 * side;
        shape.wall([[left, place, z + .99], [right, place, z + .99], [right, place, z + 1.19], [left, place, z + 1.19]], [1, 1, 1]);
        const [u0, u1, v0, v1] = [col / across, (col + 1) / across, 1 - (row + 1) / down, 1 - row / down];
        uv.push(u0, v0, u1, v0, u1, v1, u0, v1);
      }
    });
    const geometry = shape.geometry(), map = new THREE.CanvasTexture(sheet);
    geometry.setAttribute("uv", new THREE.Float32BufferAttribute(uv, 2));
    map.anisotropy = Math.min(8, this.renderer.capabilities.getMaxAnisotropy());
    this.scene.add(new THREE.Mesh(geometry, new THREE.MeshBasicMaterial({ map, transparent: true, depthWrite: false })));
  }

  // ---------- drawing ----------
  redraw() { this.needsDrawing = true; }

  run(isVisible) {
    cancelAnimationFrame(this.timer);
    if (!isVisible) return;
    this.last = performance.now();
    this.redraw();
    const tick = (time) => { this.timer = requestAnimationFrame(tick); this.tick(time); };
    this.timer = requestAnimationFrame(tick);
  }

  tick(time) {
    const frames = clamp((time - this.last) / 1000 * 60, 0, 4);     // after a slow moment, move further at once
    this.last = time;
    const keys = Object.keys(this.goal);
    if (keys.some((key) => this.now[key] !== this.goal[key])) {
      const part = moves ? 1 - (1 - this.speed) ** frames : 1;
      const isNear = keys.every((key) => Math.abs(this.now[key] - this.goal[key]) < .004);
      this.now = isNear ? this.goal
        : Object.fromEntries(keys.map((key) => [key, this.now[key] + (this.goal[key] - this.now[key]) * part]));
      this.redraw();
    }
    for (const [i, started] of this.pops) {             // a chair that was just clicked grows and swings back
      const part = (time - started) / 1000 / POP_SECONDS, isDone = part >= 1 || !moves;
      this.resizeChair(i, isDone ? 1 : 1 + .3 * Math.sin(Math.max(part, 0) * Math.PI * 2.5) * (1 - part));
      if (isDone) this.pops.delete(i);
      this.redraw();
    }
    if (moves) { this.playMovie(time / 1000); this.redraw(); }
    if (!this.needsDrawing || !this.width) return;
    this.needsDrawing = false;
    if (this.frame++ % PREVIEW_EVERY === 0 || !moves) this.drawPreview();
    this.place(this.camera, this.now, this.width / this.height);
    this.renderer.setViewport(0, 0, this.width, this.height);
    this.renderer.setScissorTest(false);
    this.renderer.render(this.scene, this.camera);
  }

  // The small picture "Your view from this seat": drawn in a corner first, then copied.
  drawPreview() {
    this.preview.parentElement.hidden = !this.lastSeat;
    if (!this.lastSeat) return;
    const width = Math.min(this.preview.clientWidth, this.width), height = Math.min(width * .6, this.height);
    const ratio = this.renderer.getPixelRatio();
    this.place(this.seatCamera, this.seatLook(this.lastSeat), width / height);
    this.renderer.setViewport(0, 0, width, height);
    this.renderer.setScissor(0, 0, width, height);
    this.renderer.setScissorTest(true);
    this.renderer.render(this.scene, this.seatCamera);
    const [wide, high] = [Math.floor(width * ratio), Math.floor(height * ratio)];
    if (this.preview.width !== wide || this.preview.height !== high) { this.preview.width = wide; this.preview.height = high; }
    this.preview.getContext("2d").drawImage(this.canvas, 0, this.canvas.height - high, wide, high, 0, 0, wide, high);
  }

  resize() {
    const { clientWidth, clientHeight } = this.canvas.parentElement;
    if (clientWidth < 40 || clientHeight < 40) return;
    [this.width, this.height] = [clientWidth, clientHeight];
    this.renderer.setSize(clientWidth, clientHeight);
    this.redraw();
  }

  // ---------- moving the camera ----------
  place(camera, look, aspect) {
    const narrow = Math.max(1, 1.55 / Math.max(aspect, 1));              // step back when the window is narrow
    const ahead = forward(look.turn, -look.tilt), middle = new THREE.Vector3(look.x, look.y, look.z);
    camera.position.copy(middle).addScaledVector(ahead, -look.distance * this.size * narrow);
    camera.lookAt(camera.position.clone().add(ahead));
    camera.aspect = aspect;
    camera.fov = aspect >= 1 ? look.lens : 2 * Math.atan(Math.tan(radians(look.lens / 2)) / aspect) * 180 / Math.PI;
    camera.updateProjectionMatrix();
    camera.updateMatrixWorld();
  }

  roomLook(view) {
    const [turn, tilt, distance] = VIEWS[view], { back, front, height } = this.data;
    return { turn, tilt, distance, x: 0, y: (back + front) / 2 - .6, z: height * .24, lens: WIDE_LENS };
  }

  seatLook(seat) {
    const { x, y, z } = this.data.chairs[this.index.get(seat)], { front, height, eyeHeight } = this.data;
    const ahead = front - y, degrees = 180 / Math.PI;
    return { turn: Math.atan2(x, ahead) * degrees * .9, tilt: -Math.atan2(height / 2 - z - eyeHeight, ahead) * degrees * .8,
      distance: 0, x, y: y + .15, z: z + eyeHeight, lens: SEAT_LENS };
  }

  glideTo(look) {                                           // take the shorter way round
    const turn = this.now.turn + ((look.turn - this.now.turn + 180) % 360 + 360) % 360 - 180;
    this.goal = { ...look, turn };
    this.speed = GLIDE;
  }

  look(view) { this.seatView = null; this.glideTo(this.roomLook(view)); this.updateSitButton(); }

  sit() {
    if (this.seatView) { this.look("back"); return; }
    if (!this.lastSeat) return;
    this.seatView = this.lastSeat;
    this.glideTo(this.seatLook(this.lastSeat));
    this.updateSitButton();
  }

  rotate(turn, tilt) {
    const limits = this.seatView ? SEAT_TILT_LIMITS : TILT_LIMITS;
    this.goal = { ...this.goal, turn: this.goal.turn + turn, tilt: clamp(this.goal.tilt + tilt, ...limits) };
    this.speed = FOLLOW;
  }

  zoom(factor) {                                            // from a chair, zooming changes the lens
    this.goal = this.seatView ? { ...this.goal, lens: clamp(this.goal.lens * factor, 25, 80) }
      : { ...this.goal, distance: clamp(this.goal.distance * factor, CLOSEST, FARTHEST) };
    this.speed = FOLLOW * .6;
  }

  // ---------- mouse, fingers and keyboard ----------
  bindControls() {
    const { canvas } = this;
    canvas.addEventListener("pointerdown", (event) => this.press(event));
    canvas.addEventListener("pointermove", (event) => this.move(event));
    canvas.addEventListener("pointerup", (event) => this.release(event, true));
    canvas.addEventListener("pointercancel", (event) => this.release(event, false));
    canvas.addEventListener("pointerleave", () => this.hover(null));
    canvas.addEventListener("contextmenu", (event) => event.preventDefault());
    canvas.addEventListener("wheel", (event) => { event.preventDefault(); this.zoom(event.deltaY < 0 ? .9 : 1.1); }, { passive: false });
    const keys = { ArrowLeft: () => this.rotate(6, 0), ArrowRight: () => this.rotate(-6, 0), ArrowUp: () => this.rotate(0, 4),
      ArrowDown: () => this.rotate(0, -4), "+": () => this.zoom(.9), "=": () => this.zoom(.9), "-": () => this.zoom(1.1) };
    canvas.addEventListener("keydown", (event) => {
      if (!keys[event.key] || event.ctrlKey || event.metaKey) return;
      event.preventDefault();
      keys[event.key]();
    });
    const actions = { in: () => this.zoom(.85), out: () => this.zoom(1.18), right: () => this.rotate(-30, 0), left: () => this.rotate(30, 0) };
    this.box.querySelectorAll("[data-look]").forEach((button) => button.addEventListener("click", () => this.look(button.dataset.look)));
    this.box.querySelectorAll("[data-do]").forEach((button) => button.addEventListener("click", actions[button.dataset.do]));
    this.sitButton.addEventListener("click", () => this.sit());
    this.form.addEventListener("change", (event) => {
      if (event.target.checked) this.lastSeat = event.target.value;
      this.refresh();
    });
    window.addEventListener("pageshow", () => this.refresh());
  }

  press(event) {
    this.canvas.setPointerCapture(event.pointerId);
    this.pointers.set(event.pointerId, [event.clientX, event.clientY]);
    if (this.pointers.size === 1) { this.dragging = false; this.start = [event.clientX, event.clientY]; }
    else { this.dragging = true; }                          // a second finger: zoom, not a click
    this.throw = [0, 0, 0];
  }

  fingerDistance() {
    const [a, b] = [...this.pointers.values()];
    return Math.hypot(a[0] - b[0], a[1] - b[1]);
  }

  move(event) {
    const before = this.pointers.get(event.pointerId);
    if (!before) { if (event.pointerType === "mouse") this.hover(this.seatAt(event)); return; }
    if (this.pointers.size > 1) {
      const old = this.fingerDistance();
      this.pointers.set(event.pointerId, [event.clientX, event.clientY]);
      this.zoom(old / Math.max(this.fingerDistance(), 1));
      return;
    }
    if (!this.dragging) {
      if (Math.hypot(event.clientX - this.start[0], event.clientY - this.start[1]) < DRAG_START) return;
      this.dragging = true;
      this.hover(null);
      this.canvas.classList.add("dragging");
    }
    this.pointers.set(event.pointerId, [event.clientX, event.clientY]);
    // A drag over the whole width turns the hall by 220 degrees. Turning your head in a chair goes the other way.
    const degrees = (this.seatView ? -75 : 220) / this.width;
    const turn = -(event.clientX - before[0]) * degrees, tilt = (event.clientY - before[1]) * degrees * .7;
    this.throw = [turn, tilt, performance.now()];
    this.rotate(turn, tilt);
  }

  release(event, isRealRelease) {
    if (!this.pointers.delete(event.pointerId)) return;
    this.canvas.classList.remove("dragging");
    if (this.pointers.size) return;
    if (!this.dragging) { if (isRealRelease && event.button === 0) this.choose(this.seatAt(event)); return; }
    if (moves && performance.now() - this.throw[2] < 60) {  // let go while moving: the hall turns on
      this.rotate(this.throw[0] * 7, this.throw[1] * 4);
      this.speed = GLIDE;
    }
  }

  // Send a ray from the camera through this pixel and return the first chair it hits.
  seatAt(event) {
    const area = this.canvas.getBoundingClientRect(), finder = new THREE.Raycaster();
    finder.setFromCamera(new THREE.Vector2((event.clientX - area.left) / area.width * 2 - 1,
      1 - (event.clientY - area.top) / area.height * 2), this.camera);
    let nearest = Infinity, found = null;
    const point = new THREE.Vector3();
    for (const { seat, box } of this.targets) {
      if (!finder.ray.intersectBox(box, point)) continue;
      const away = point.distanceTo(finder.ray.origin);
      if (away < nearest) { nearest = away; found = seat; }
    }
    return found;
  }

  // ---------- seats ----------
  statusOf(seat) {
    const input = this.boxes.get(seat), { classList } = input.closest(".seat");
    return ["booked", "closed"].find((name) => classList.contains(name)) ?? (input.checked ? "selected" : "available");
  }

  choose(seat) {
    if (!seat) return;
    const status = this.statusOf(seat), input = this.boxes.get(seat);
    if (status === "booked" || status === "closed") this.say(`Seat ${seat} is not available. Choose a green seat.`, true);
    else if (input.disabled) this.say(`You can book up to ${this.form.dataset.max} seats at once.`, true);
    else { input.click(); this.say(this.describe(seat)); }
  }

  describe(seat) {
    const input = this.boxes.get(seat), status = this.statusOf(seat);
    const kind = input.closest(".seat").classList.contains("vip") ? "VIP" : "Standard";
    return `Seat ${seat}, ${kind}, ${status === "booked" || status === "closed" ? status
      : `Rs. ${Number(input.dataset.price).toLocaleString("en-US")}`}`;
  }

  say(message, isProblem = false) { this.hint.textContent = message; this.hint.classList.toggle("problem", isProblem); }

  refresh() {
    const isFirst = this.status.size === 0;
    for (const [seat, i] of this.index) {
      const status = this.statusOf(seat);
      if (this.status.get(seat) === status) continue;
      this.status.set(seat, status);
      this.paint(seat);
      if (!isFirst) this.pops.set(i, performance.now());
    }
    if (this.status.get(this.lastSeat) !== "selected") {
      this.lastSeat = [...this.status].filter(([, status]) => status === "selected").at(-1)?.[0] ?? null;
    }
    this.frame = 0;                                         // draw the small picture at once
    this.updateSitButton();
    this.redraw();
  }

  paint(seat) {
    this.chairs.setColorAt(this.index.get(seat), new THREE.Color(...rgb(COLORS[this.status.get(seat)], seat === this.hovered ? 1.35 : 1)));
    this.chairs.instanceColor.needsUpdate = true;
    this.redraw();
  }

  hover(seat) {
    if (seat === this.hovered) return;
    const old = this.hovered;
    this.hovered = seat;
    [old, seat].filter(Boolean).forEach((changed) => this.paint(changed));
    this.canvas.classList.toggle("on-chair", Boolean(seat));
    this.say(seat ? this.describe(seat) : HELP);
  }

  updateSitButton() {
    this.sitButton.disabled = !this.lastSeat && !this.seatView;
    this.sitButton.textContent = this.seatView ? "Back to the hall" : this.lastSeat ? `View from ${this.lastSeat}` : "View from your seat";
  }
}

// ---------- start: 3D first, and the simple map when 3D does not work on this device ----------
function start(form) {
  const box = form.querySelector(".hall3d"), map = form.querySelector(".hall"), button = document.getElementById("switch");
  const show = (is3D) => {
    box.hidden = !is3D; map.hidden = is3D;
    form.querySelectorAll(".only-3d").forEach((part) => { part.hidden = !is3D; });
    button.textContent = is3D ? "Simple map" : "360° hall";
  };
  show(true);
  try {
    new Hall3D(form, box, JSON.parse(box.dataset.hall));
  } catch (error) {
    console.warn("The 3D hall could not be opened, so the simple map is shown.", error);
    show(false);
    return;
  }
  button.hidden = false;
  button.addEventListener("click", () => show(box.hidden));
  box.querySelector("canvas").addEventListener("webglcontextlost", () => { show(false); button.hidden = true; });
}

document.querySelectorAll(".seating").forEach(start);
