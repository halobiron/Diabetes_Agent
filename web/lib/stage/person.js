// Nhân vật 3D "bạn": vóc dáng, tuổi, giới tính, áo quần và nét mặt đều tính từ vài tham số.
import {
  BufferGeometry,
  BufferAttribute,
  Group,
  Mesh,
  SphereGeometry,
  TorusGeometry,
  CapsuleGeometry,
  CylinderGeometry,
  CatmullRomCurve3,
  TubeGeometry,
  MeshStandardMaterial,
  Color,
  Vector3,
  CanvasTexture,
  SRGBColorSpace,
} from "three";
export const clamp = (x, a, b) => Math.max(a, Math.min(b, x)),
  mix = (a, b, t) => a + (b - a) * t,
  ss = (a, b, x) => {
    x = clamp((x - a) / (b - a), 0, 1);
    return x * x * (3 - 2 * x);
  };
export const M = (c, o = {}) => new MeshStandardMaterial({ color: c, roughness: 0.72, ...o });
export const add = (p, g, m, x = 0, y = 0, z = 0) => {
  const o = new Mesh(g, m);
  o.position.set(x, y, z);
  o.castShadow = true;
  p.add(o);
  return o;
};
/* Mặt cong liền khối đi qua các vòng [y,rx,rz,cz=0,cx=0], nội suy trơn. */
const cr = (a, b, c, d, t) =>
  0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t * t * t);
export class Loft extends BufferGeometry {
  constructor(seg, rows, ctrl, y0 = 0, y1 = 1) {
    super();
    this.seg = seg;
    this.rows = rows;
    this.y0 = y0;
    this.y1 = y1;
    const w = seg + 1,
      n = w * (rows + 1),
      ix = [];
    this.setAttribute("position", new BufferAttribute(new Float32Array(n * 3), 3));
    this.setAttribute("uv", new BufferAttribute(new Float32Array(n * 2), 2));
    for (let i = 0; i < rows; i++)
      for (let j = 0; j < seg; j++) {
        const a = i * w + j;
        ix.push(a, a + 1, a + w, a + 1, a + w + 1, a + w);
      }
    this.setIndex(ix);
    this.fit(ctrl);
  }
  fit(C) {
    const P = this.attributes.position,
      U = this.attributes.uv,
      w = this.seg + 1,
      m = C.length - 1;
    for (let i = 0; i <= this.rows; i++) {
      const f = (i / this.rows) * m,
        k = Math.min(m - 1, Math.floor(f)),
        t = f - k,
        v = (q) => cr((C[k - 1] || C[k])[q] ?? 0, C[k][q] ?? 0, C[k + 1][q] ?? 0, (C[k + 2] || C[k + 1])[q] ?? 0, t),
        y = v(0),
        rx = Math.max(0.0005, v(1)),
        rz = Math.max(0.0005, v(2)),
        cz = v(3),
        cx = v(4);
      for (let j = 0; j < w; j++) {
        const a = ((j / this.seg) * 2 - 1) * Math.PI;
        P.setXYZ(i * w + j, cx + Math.sin(a) * rx, y, cz + Math.cos(a) * rz);
        U.setXY(i * w + j, j / this.seg, (y - this.y0) / (this.y1 - this.y0));
      }
    }
    P.needsUpdate = U.needsUpdate = true;
    this.computeVertexNormals();
    const N = this.attributes.normal;
    for (let i = 0; i <= this.rows; i++) {
      const a = i * w,
        b = a + this.seg,
        x = N.getX(a) + N.getX(b),
        y = N.getY(a) + N.getY(b),
        z = N.getZ(a) + N.getZ(b),
        l = Math.hypot(x, y, z) || 1;
      N.setXYZ(a, x / l, y / l, z / l);
      N.setXYZ(b, x / l, y / l, z / l);
    }
    this.computeBoundingSphere();
    return this;
  }
}
const tube = (pts, r, m = 16) => new TubeGeometry(new CatmullRomCurve3(pts.map((p) => new Vector3(...p))), m, r, 8, false);
const HX = 0.176,
  HY = 0.205,
  HZ = 0.182;
/* áo theo lứa tuổi, vẽ bằng canvas rồi quấn quanh thân */
const Y0 = -0.08,
  Y1 = 0.53;
function cloth(kind, base) {
  const W = 1024,
    H = 640,
    c = document.createElement("canvas");
  c.width = W;
  c.height = H;
  const g = c.getContext("2d"),
    X = (u) => u * W,
    Y = (y) => H * (1 - (y - Y0) / (Y1 - Y0)),
    col = new Color(base),
    sh = (k) => "#" + (k < 0 ? col.clone().multiplyScalar(1 + k) : col.clone().lerp(new Color("#fff"), k)).getHexString();
  g.fillStyle = base;
  g.fillRect(0, 0, W, H);
  g.lineJoin = g.lineCap = "round";
  g.fillStyle = sh(-0.16);
  g.fillRect(0, Y(-0.035), W, H);
  if (kind === "hoodie") {
    g.fillStyle = sh(-0.12);
    g.beginPath();
    const a = 0.5;
    g.moveTo(X(a - 0.075), Y(0.13));
    g.lineTo(X(a + 0.075), Y(0.13));
    g.lineTo(X(a + 0.125), Y(0.045));
    g.lineTo(X(a + 0.125), Y(-0.02));
    g.lineTo(X(a - 0.125), Y(-0.02));
    g.lineTo(X(a - 0.125), Y(0.045));
    g.closePath();
    g.fill();
    g.strokeStyle = sh(-0.3);
    g.lineWidth = 3;
    g.stroke();
  }
  if (kind === "polo") {
    g.fillStyle = sh(-0.14);
    g.fillRect(X(0.482), Y(0.52), X(0.036), Y(0.34) - Y(0.52));
    g.fillStyle = "#fff";
    for (const y of [0.375, 0.42]) {
      g.beginPath();
      g.ellipse(X(0.5), Y(y), 6, 7, 0, 0, 7);
      g.fill();
    }
  }
  if (kind === "cardigan") {
    g.fillStyle = "#fbf6ec";
    g.beginPath();
    g.moveTo(X(0.4), Y(0.53));
    g.lineTo(X(0.6), Y(0.53));
    g.lineTo(X(0.512), Y(0.24));
    g.lineTo(X(0.488), Y(0.24));
    g.closePath();
    g.fill();
    g.strokeStyle = sh(-0.22);
    g.lineWidth = 16;
    g.beginPath();
    g.moveTo(X(0.4), Y(0.54));
    g.lineTo(X(0.49), Y(0.235));
    g.lineTo(X(0.49), Y(-0.08));
    g.moveTo(X(0.6), Y(0.54));
    g.lineTo(X(0.505), Y(0.235));
    g.stroke();
    g.fillStyle = "#f3e3c3";
    for (const y of [0.2, 0.12, 0.04]) {
      g.beginPath();
      g.ellipse(X(0.4985), Y(y), 7, 8, 0, 0, 7);
      g.fill();
    }
    g.strokeStyle = sh(-0.1);
    g.lineWidth = 2;
    for (let u = 0; u < 1; u += 0.0125)
      if (Math.abs(u - 0.5) > 0.022) {
        g.beginPath();
        g.moveTo(X(u), Y(-0.035));
        g.lineTo(X(u), Y(-0.08));
        g.stroke();
      }
    g.fillStyle = sh(-0.12);
    for (const u of [0.405, 0.555]) g.fillRect(X(u), Y(0.1), X(0.05), Y(0.02) - Y(0.1));
  }
  const t = new CanvasTexture(c);
  t.colorSpace = SRGBColorSpace;
  t.anisotropy = 8;
  return t;
}
function skinMap(s) {
  const c = document.createElement("canvas");
  c.width = 1024;
  c.height = 512;
  const g = c.getContext("2d");
  g.fillStyle = s;
  g.fillRect(0, 0, 1024, 512);
  for (const k of [-1, 1]) {
    const x = 1024 * (0.25 + k * 0.108),
      y = 512 * 0.585,
      r = g.createRadialGradient(x, y, 0, x, y, 46);
    r.addColorStop(0, "rgba(238,120,104,.34)");
    r.addColorStop(1, "rgba(238,120,104,0)");
    g.fillStyle = r;
    g.fillRect(x - 60, y - 60, 120, 120);
  }
  const t = new CanvasTexture(c);
  t.colorSpace = SRGBColorSpace;
  return t;
}
export function person({ base = "#2f74c8", skin = "#f5c9a4", seg = 48 } = {}) {
  const P = new Group(),
    b = {};
  P.b = b;
  const q = seg / 48,
    S = (n) => Math.max(8, Math.round(n * q));
  const skinM = M(skin, { roughness: 0.62 }),
    faceM = M("#fff", { roughness: 0.62, map: skinMap(skin) }),
    shirtM = M("#fff"),
    slv = M(base),
    pantsM = M("#33456b"),
    hairM = M("#33262a", { roughness: 0.6 }),
    dark = M("#2a2030", { roughness: 0.25 }),
    white = M("#ffffff", { roughness: 0.5 }),
    shoeM = M("#e9edf3"),
    line = M("#b9805c", { transparent: true, opacity: 0 }),
    lip = M("#9c4a41"),
    gl = M("#3a3f4d", { roughness: 0.3 }),
    cream = M("#fbf6ec");
  const tex = {};
  const wear = (k) => (shirtM.map = tex[k] ??= cloth(k, base));
  b.hips = new Group();
  b.hips.position.y = 0.8;
  P.add(b.hips);
  b.pelvis = add(
    b.hips,
    new Loft(S(40), 14, [
      [0, 0.1, 0.1],
      [1, 0.1, 0.1],
    ]),
    pantsM,
  );
  for (const s of [-1, 1]) {
    const l = new Group();
    l.position.set(s * 0.083, 0, 0);
    b.hips.add(l);
    const m = add(
      l,
      new Loft(S(28), 22, [
        [0, 0.1, 0.1],
        [1, 0.1, 0.1],
      ]),
      pantsM,
    );
    add(l, new CylinderGeometry(0.036, 0.034, 0.1, 16), white, 0, -0.69);
    const f = new Group();
    f.position.set(s * 0.008, -0.8, 0.03);
    f.rotation.y = s * 0.12;
    l.add(f);
    const so = add(f, new CylinderGeometry(1, 1, 0.03, 32), white, 0, 0.015);
    so.scale.set(0.062, 1, 0.112);
    const u = add(f, new SphereGeometry(1, 28, 14, 0, Math.PI * 2, 0, Math.PI / 2), shoeM, 0, 0.028, -0.004);
    u.scale.set(0.058, 0.072, 0.104);
    const st = add(f, new SphereGeometry(1, 24, 12, 0, Math.PI * 2, 0, Math.PI / 2), slv, 0, 0.03, -0.05);
    st.scale.set(0.0585, 0.074, 0.058);
    b[s < 0 ? "lr" : "ll"] = l;
    l.m = m;
  }
  b.up = new Group();
  b.hips.add(b.up);
  b.torso = add(
    b.up,
    new Loft(
      S(64),
      36,
      [
        [0, 0.1, 0.1],
        [1, 0.1, 0.1],
      ],
      Y0,
      Y1,
    ),
    shirtM,
  );
  for (const s of [-1, 1]) {
    const a = new Group();
    b.up.add(a);
    const sl = add(
        a,
        new Loft(S(28), 18, [
          [0, 0.1, 0.1],
          [1, 0.1, 0.1],
        ]),
        slv,
      ),
      fo = add(
        a,
        new Loft(S(24), 14, [
          [0, 0.1, 0.1],
          [1, 0.1, 0.1],
        ]),
        skinM,
      );
    const h = new Group();
    h.position.set(0, -0.455, 0.05);
    h.rotation.x = -0.18;
    a.add(h);
    add(h, new SphereGeometry(1, 20, 14), skinM, 0, -0.028).scale.set(0.022, 0.04, 0.034);
    for (let i = 0; i < 4; i++) {
      const c = add(
        h,
        new CapsuleGeometry(0.0098, 0.036 - Math.abs(i - 1.3) * 0.005, 4, 10),
        skinM,
        -s * 0.004,
        -0.074 + Math.abs(i - 1.4) * 0.005,
        0.024 - i * 0.0165,
      );
      c.rotation.set(0, 0, -s * 0.16);
    }
    const t = add(h, new CapsuleGeometry(0.0105, 0.028, 4, 10), skinM, -s * 0.006, -0.032, 0.04);
    t.rotation.set(-0.55, 0, 0);
    a.sl = sl;
    a.fo = fo;
    a.h = h;
    b[s < 0 ? "ar" : "al"] = a;
  }
  /* cổ, cổ áo */
  b.neck = add(b.up, new CylinderGeometry(0.052, 0.06, 0.14, 24), skinM, 0, 0.545, -0.008);
  b.hood = add(b.up, new TorusGeometry(0.083, 0.03, 14, 36), slv, 0, 0.512, -0.022);
  b.hood.rotation.x = Math.PI / 2 + 0.28;
  b.hood.scale.set(1.05, 1.05, 1);
  b.str = new Group();
  b.up.add(b.str);
  for (const s of [-1, 1]) add(b.str, new CapsuleGeometry(0.0045, 0.085, 4, 8), white, s * 0.034, 0.42, 0.128).rotation.x = -0.2;
  b.col = new Group();
  b.up.add(b.col);
  const cg = [-1, 1].map((s) => {
    const m = add(b.col, new TorusGeometry(0.07, 0.017, 10, 26, Math.PI * 0.94), slv, 0, 0.522, -0.006);
    m.rotation.set(Math.PI / 2 + 0.2, 0, s > 0 ? -Math.PI / 2 + 0.12 : Math.PI / 2 + 0.06);
    m.scale.set(1, 1, 1.7);
    return m;
  });
  /* đầu */
  b.head = new Group();
  b.head.position.set(0, 0.765, 0.012);
  b.up.add(b.head);
  const hg = new SphereGeometry(1, S(56), S(44)),
    dir = hg.attributes.position.clone();
  b.face = add(b.head, hg, faceM);
  /* các mảng hói khi rụng tóc: hướng nhìn từ tâm đầu */
  const HOLES = [
    [0.28, 0.82, 0.5],
    [-0.52, 0.76, 0.38],
    [-0.1, 0.96, -0.26],
  ];
  const hh = new SphereGeometry(1, S(88), S(64)),
    hd = hh.attributes.position.clone();
  b.hair = add(b.head, hh, hairM);
  b.bun = add(b.head, new SphereGeometry(0.068, 24, 18), hairM, 0, 0.2, -0.1);
  for (const s of [-1, 1]) {
    const e = add(b.head, new SphereGeometry(1, 18, 14), skinM, s * 0.176, -0.012, -0.008);
    e.scale.set(0.018, 0.04, 0.028);
    e.rotation.y = s * 0.35;
    b[s < 0 ? "er" : "eL"] = e;
  }
  b.eyes = new Group();
  b.head.add(b.eyes);
  b.eyes.position.set(0, 0.004, 0);
  b.brow = [];
  for (const s of [-1, 1]) {
    const e = add(b.eyes, new SphereGeometry(1, 20, 16), dark, s * 0.064, 0, 0.164);
    e.scale.set(0.0175, 0.024, 0.012);
    e.rotation.y = s * 0.3;
    if (s > 0) b.eye = e;
    add(b.eyes, new SphereGeometry(0.0058, 10, 8), white, s * 0.064 + 0.006, 0.009, 0.175);
    const w = add(
      b.head,
      tube(
        [
          [-0.03, -0.004, 0],
          [0, 0.006, 0.004],
          [0.03, -0.004, -0.002],
        ],
        0.0062,
      ),
      hairM,
      s * 0.066,
      0.064,
      0.166,
    );
    w.rotation.y = s * 0.32;
    w.s = s;
    b.brow.push(w);
  }
  const no = add(b.head, new SphereGeometry(1, 18, 14), skinM, 0, -0.036, 0.181);
  no.scale.set(0.019, 0.017, 0.02);
  b.mouth = add(b.head, new SphereGeometry(0.01), lip);
  b.mood = 9;
  b.wr = [
    [
      [-0.07, 0.105, 0.147],
      [0, 0.112, 0.166],
      [0.07, 0.105, 0.147],
    ],
    [
      [-0.055, 0.128, 0.14],
      [0, 0.134, 0.153],
      [0.055, 0.128, 0.14],
    ],
    [
      [-0.046, -0.045, 0.173],
      [-0.066, -0.07, 0.156],
      [-0.068, -0.095, 0.141],
    ],
    [
      [0.046, -0.045, 0.173],
      [0.066, -0.07, 0.156],
      [0.068, -0.095, 0.141],
    ],
  ].map((p) => add(b.head, tube(p, 0.0024), line));
  b.gls = new Group();
  b.gls.k = 0;
  b.head.add(b.gls);
  for (const s of [-1, 1]) {
    const t = add(b.gls, new TorusGeometry(0.038, 0.0042, 10, 36), gl, s * 0.064, 0.002, 0.186);
    t.rotation.y = s * 0.2;
    add(
      b.gls,
      tube(
        [
          [s * 0.1, 0.008, 0.176],
          [s * 0.165, 0.012, 0.1],
          [s * 0.186, 0.006, 0.0],
        ],
        0.0036,
      ),
      gl,
    );
  }
  add(
    b.gls,
    tube(
      [
        [-0.027, 0.006, 0.192],
        [0, 0.013, 0.197],
        [0.027, 0.006, 0.192],
      ],
      0.0036,
    ),
    gl,
  );
  const V = new Vector3(),
    HC = [
      [18, "#2f2226"],
      [38, "#37292a"],
      [50, "#5d5254"],
      [62, "#a3a0a6"],
      [75, "#dcdce2"],
      [120, "#eeeef2"],
    ].map(([a, c]) => [a, new Color(c)]);
  const FLUSH = new Color("#ffd2c8");
  let key = "";
  /* thin: gầy sọp, má hóp vì sụt cân; bald: rụng tóc từng mảng */
  P.fit = ({ g = 1, age = 36, f = false, thin = 0, bald = 0 }) => {
    const k = [g.toFixed(2), Math.round(age), f, thin.toFixed(2), bald.toFixed(2)].join();
    if (k === key) return;
    key = k;
    const d = Math.max(-0.22, g - 1 - thin * 0.2),
      old = ss(48, 76, age),
      yo = age < 35 ? 0 : age < 60 ? 1 : 2,
      w = (y) => Math.exp(-(((y - 0.09) / 0.17) ** 2)),
      R = (y, rx, rz, cz = 0) => [
        y,
        rx * (1 + d * (0.5 + 0.62 * w(y))),
        rz * (1 + d * (0.42 + 1.25 * w(y))),
        cz + Math.max(0, d) * 0.115 * w(y) + old * 0.012 * w(y),
      ];
    const T = f
      ? [
          [-0.066, 0.12, 0.085],
          [-0.076, 0.18, 0.132],
          [-0.02, 0.184, 0.136],
          [0.06, 0.171, 0.127],
          [0.17, 0.142, 0.112],
          [0.27, 0.153, 0.128, 0.012],
          [0.36, 0.166, 0.122, 0.008],
          [0.43, 0.158, 0.104],
          [0.485, 0.108, 0.082],
          [0.525, 0.06, 0.057],
        ]
      : [
          [-0.066, 0.12, 0.085],
          [-0.076, 0.18, 0.13],
          [-0.02, 0.18, 0.131],
          [0.06, 0.173, 0.128],
          [0.17, 0.167, 0.125],
          [0.28, 0.182, 0.131, 0.006],
          [0.37, 0.192, 0.126, 0.004],
          [0.435, 0.182, 0.11],
          [0.487, 0.124, 0.086],
          [0.525, 0.062, 0.059],
        ];
    const Tr = T.map((r) => R(...r));
    b.torso.geometry.fit(Tr);
    b.pelvis.geometry.fit(
      [
        [-0.12, 0.02, 0.03],
        [-0.11, 0.1, 0.08],
        [-0.05, 0.152, 0.115],
        [0.03, 0.15, 0.112],
        [0.06, 0.1, 0.08],
      ].map((r) => [r[0], r[1] * (1 + d * (d < 0 ? 1.1 : 0.75)), r[2] * (1 + d * (d < 0 ? 1.7 : 0.75))]),
    );
    const lk = (P.lk = 1 + d * 0.62 - thin * 0.08);
    for (const l of [b.lr, b.ll])
      l.m.geometry.fit(
        [
          [-0.692, 0.03, 0.03],
          [-0.7, 0.052, 0.056],
          [-0.66, 0.056, 0.06],
          [-0.52, 0.058, 0.064, -0.004],
          [-0.36, 0.067, 0.072, 0.006],
          [-0.2, 0.078, 0.085, 0.004],
          [-0.06, 0.082, 0.094],
          [0.04, 0.06, 0.07],
        ].map((r) => [r[0], r[1] * lk, r[2] * lk, r[3]]),
      );
    b.lr.position.x = -(b.ll.position.x = 0.083 * (1 + d * 0.55));
    const long = yo !== 1,
      ak = 1 + d * 0.6,
      fk = mix(1, ak, 0.8) - thin * 0.12,
      ax = Tr[6][1] * 0.93;
    for (const a of [b.ar, b.al]) {
      const L = long ? -0.43 : -0.205;
      a.sl.geometry.fit(
        (long
          ? [
              [L + 0.008, 0.026, 0.026, 0.046],
              [L, 0.041, 0.042, 0.046],
              [L + 0.05, 0.044, 0.045, 0.036],
              [-0.24, 0.05, 0.052, 0.008],
              [-0.1, 0.054, 0.059],
              [-0.01, 0.058, 0.063],
              [0.03, 0.045, 0.052],
              [0.047, 0.016, 0.02],
            ]
          : [
              [L + 0.008, 0.044, 0.046, 0.004],
              [L, 0.059, 0.061, 0.004],
              [-0.15, 0.059, 0.062],
              [-0.08, 0.059, 0.063],
              [-0.01, 0.058, 0.063],
              [0.03, 0.045, 0.052],
              [0.047, 0.016, 0.02],
            ]
        ).map((r) => [r[0], r[1] * ak, r[2] * ak, r[3]]),
      );
      a.fo.geometry.fit(
        [
          [-0.47, 0.012, 0.012, 0.054],
          [-0.45, 0.025, 0.027, 0.05],
          [-0.38, 0.03, 0.032, 0.034],
          [-0.28, 0.038, 0.04, 0.012],
          [-0.18, 0.041, 0.043, 0.003],
          [-0.05, 0.04, 0.04],
        ].map((r) => [r[0], r[1] * fk, r[2] * fk, r[3]]),
      );
      a.x0 = ax;
    }
    b.hood.visible = b.str.visible = yo === 0;
    b.col.visible = yo > 0;
    cg.forEach((m) => (m.material = yo === 2 ? cream : slv));
    wear(["hoodie", "polo", "cardigan"][yo]);
    b.str.position.z = d * 0.05;
    pantsM.color.set(["#33456b", "#3a4256", "#6d6a6b"][yo]);
    b.neck.scale.set(1 + d * 0.45, 1, 1 + d * 0.45);
    /* mặt: má đầy theo cân nặng, hồng ở má */
    const pt = (x, y, z) => {
      const t = Math.max(0, -y);
      return V.set(
        x * HX * (1 + (f ? 0.16 : 0.27) * t * t + d * (0.06 + 0.2 * t) - thin * 0.16 * t),
        y * HY * (1 + (y < 0 ? 0.02 - d * 0.02 : 0)),
        z * HZ * (1 + 0.1 * t * t + d * 0.05 * t),
      );
    };
    const pc = hg.attributes.position;
    for (let i = 0; i < pc.count; i++) {
      const x = dir.getX(i),
        y = dir.getY(i),
        z = dir.getZ(i);
      pt(x, y, z);
      pc.setXYZ(i, V.x, V.y, V.z);
    }
    pc.needsUpdate = true;
    hg.computeVertexNormals();
    /* tóc: bề dày trên da đầu, đường chân tóc lùi theo tuổi */
    const bun = f && age >= 58,
      re = f ? 0 : ss(42, 74, age),
      pp = hh.attributes.position;
    b.bun.visible = bun;
    for (let i = 0; i < pp.count; i++) {
      const x = hd.getX(i),
        y = hd.getY(i),
        z = hd.getZ(i),
        h = Math.hypot(x, z) || 1,
        c = (z / h) * Math.min(1, h / 0.5),
        sx = x / h;
      pt(x, y, z);
      let t,
        k = 0;
      if (f && !bun) {
        const m = Math.max(y - (0.46 + 0.2 * x - 0.1 * ss(0.2, 0.9, Math.abs(x))), (0.42 - c) * 0.9);
        t = ss(0, 0.16, m);
        k = 0.03 + 0.03 * ss(-0.2, 0.9, y) + 0.012 * ss(0.3, -0.6, y);
        if (t > 0 && y < 0.1) {
          const dn = ss(0.1, -1, y);
          V.x = mix(V.x, (x / h) * HX * Math.min(1, h * 1.25), dn);
          V.y -= dn * 0.075;
          V.z -= dn * 0.012;
        }
        k += 0.0028 * Math.sin(Math.atan2(sx, c) * 26 + y * 3);
      } else {
        const yh =
          c > 0
            ? mix(bun ? -0.12 : 0.02, (f ? 0.5 : 0.47) + re * 0.34 + (f ? 0 : 0.05 * Math.cos(sx * 5)), Math.pow(c, 1.15))
            : mix(bun ? -0.12 : 0.02, -0.52, -c);
        t = ss(0, 0.17, y - yh);
        k = bun
          ? 0.018 + 0.012 * ss(0, 1, y)
          : (0.02 +
              0.018 * ss(0.1, 0.8, y) +
              0.034 * ss(0.2, 0.9, c) * ss(0.35, 0.75, y) * (1 - 0.6 * ss(0.86, 1, y)) * (1 + 0.6 * x)) *
            (1 - re * 0.5);
        k += 0.0022 * Math.sin(x * 42 + z * 9);
      }
      if (bald > 0) {
        for (const [p, q, r] of HOLES) t *= 1 - bald * ss(0.925, 0.96, x * p + y * q + z * r);
        k *= 1 - bald * 0.35;
      }
      const e = t > 0 ? 1 + (k * t - 0.006 * (1 - t)) / 0.19 : 0.965;
      pp.setXYZ(i, V.x * e, V.y * e, V.z * e);
    }
    pp.needsUpdate = true;
    hh.computeVertexNormals();
    b.er.visible = b.eL.visible = !f || bun;
    b.eL.position.x = 0.172 * (1 + d * 0.06);
    b.er.position.x = -b.eL.position.x;
    let n = 1;
    while (n < HC.length - 1 && age > HC[n][0]) n++;
    hairM.color.copy(HC[n - 1][1]).lerp(HC[n][1], clamp((age - HC[n - 1][0]) / (HC[n][0] - HC[n - 1][0]), 0, 1));
    line.opacity = ss(45, 70, age) * 0.6;
    b.wr.forEach((m) => (m.visible = line.opacity > 0.02));
    b.gls.on = age >= 55;
    P.old = old;
  };
  /* m: vui buồn; dr: mức xệ của nửa mặt bên trái sau đột quỵ; mad: cau có */
  P.feel = (m, dr = 0, mad = 0) => {
    if (Math.abs(m - b.mood) < 0.02 && Math.abs(dr - b.dr) < 0.02 && Math.abs(mad - b.mad) < 0.02) return;
    b.mad = mad;
    faceM.color.set("#fff").lerp(FLUSH, mad);
    b.mood = m;
    b.dr = dr;
    b.mouth.geometry.dispose();
    const w = 0.05,
      s = m * (m < 0 ? 0.017 : 0.03);
    b.mouth.geometry = tube(
      [
        [-w, s * 0.6, -0.012],
        [-w * 0.5, -s * 0.35, -0.002],
        [0, -s * 0.7, 0.001],
        [w * 0.5, -s * 0.35 - dr * 0.016, -0.002],
        [w, s * 0.6 - dr * 0.042, -0.012],
      ],
      0.0052,
      24,
    );
    b.mouth.position.set(0, -0.088, 0.167);
    b.brow.forEach((o) => {
      o.rotation.z = o.s * (mad * 0.5 + (m < 0.3 ? (0.3 - m) * -0.3 * (1 - mad) : 0)) - (o.s > 0 ? dr * 0.22 : 0);
      o.position.y = 0.064 - mad * 0.016 - (o.s > 0 ? dr * 0.016 : 0);
    });
    b.eye.scale.y = 0.024 * (1 - dr * 0.5);
  };
  /* tay ở tư thế nghỉ; sân khấu chỉnh thêm khi cần */
  P.arms = (fn = () => [0, 0]) => {
    for (const [a, s] of [
      [b.al, 1],
      [b.ar, -1],
    ]) {
      const [x, z] = fn(s);
      a.position.set(s * (a.x0 - 0.008), 0.405, 0.004);
      a.rotation.set(x, 0, s * (0.12 + z));
    }
  };
  P.traverse((o) => {
    if (o.isMesh && o.parent !== b.head && o.parent !== b.eyes) o.receiveShadow = true;
  });
  P.feel(0.9);
  P.fit({});
  return P;
}
