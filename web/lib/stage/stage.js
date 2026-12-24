// Một cảnh three.js dùng chung cho cả trang. Khung vẽ bay giữa các ô giữ chỗ (`place`) nên nhân vật
// ở phần nhập liệu, đám đông 100 người khi phân tích và ở trang kết quả là cùng một cảnh liên tục.
import {
  WebGLRenderer,
  Scene,
  PerspectiveCamera,
  Group,
  InstancedMesh,
  SphereGeometry,
  CylinderGeometry,
  CapsuleGeometry,
  CircleGeometry,
  RingGeometry,
  TorusGeometry,
  ExtrudeGeometry,
  Shape,
  MeshBasicMaterial,
  HemisphereLight,
  DirectionalLight,
  Color,
  Object3D,
  Vector3,
  DoubleSide,
  BufferAttribute,
  PCFShadowMap,
} from "three";
import { mergeGeometries } from "three/examples/jsm/utils/BufferGeometryUtils.js";
import { person, Loft, M, add, clamp } from "./person";
const damp = (a, b, l, dt) => b + (a - b) * Math.exp(-l * dt),
  ease = (t) => 1 - Math.pow(1 - clamp(t, 0, 1), 3);
const mq = matchMedia("(prefers-reduced-motion:reduce)");
export function create() {
  let gl;
  try {
    gl = new WebGLRenderer({ antialias: true, alpha: true, powerPreference: "low-power" });
  } catch {
    return null;
  }
  let pr = Math.min(devicePixelRatio, 2),
    slow = 0.016;
  gl.setPixelRatio(pr);
  gl.shadowMap.enabled = true;
  gl.shadowMap.type = PCFShadowMap;
  const cv = document.createElement("div"),
    lay = document.createElement("div");
  cv.className = "st3";
  lay.className = "lbs";
  cv.append(gl.domElement, lay);
  cv.setAttribute("aria-hidden", "true");
  Object.assign(cv.style, {
    position: "absolute",
    left: 0,
    top: 0,
    zIndex: 6,
    touchAction: "pan-y",
    cursor: "grab",
    opacity: 0,
    transition: "opacity .25s",
  });
  document.body.append(cv);
  const sc = new Scene(),
    cam = new PerspectiveCamera(22, 1, 0.1, 80);
  sc.add(new HemisphereLight(0xffffff, 0xdccbc9, 2.35));
  const sun = new DirectionalLight(0xfff1e2, 2.3);
  sun.position.set(1.7, 5.4, 3.6);
  sun.castShadow = true;
  sun.shadow.mapSize.set(1024, 1024);
  sun.shadow.radius = 6;
  sun.shadow.bias = -0.0005;
  sun.shadow.normalBias = 0.014;
  Object.assign(sun.shadow.camera, { left: -1.5, right: 1.5, top: 2.2, bottom: -1.4, near: 1, far: 12 });
  sc.add(sun, sun.target);
  const rim = new DirectionalLight(0xc9dcff, 2);
  rim.position.set(-3, 3.5, -4);
  sc.add(rim);
  const spin = new Group(),
    you = person(),
    b = you.b;
  spin.add(you);
  sc.add(spin);
  const pod = add(sc, new CylinderGeometry(0.66, 0.69, 0.05, 80), M("#a9bfdc", { roughness: 1 }), 0, -0.027);
  pod.castShadow = false;
  pod.receiveShadow = true;

  /* tim đập theo huyết áp */
  const hs = new Shape();
  hs.moveTo(0, -0.09);
  hs.bezierCurveTo(-0.17, 0.02, -0.09, 0.13, 0, 0.05);
  hs.bezierCurveTo(0.09, 0.13, 0.17, 0.02, 0, -0.09);
  const heartM = M("#e2574c", { emissive: "#b5382a", emissiveIntensity: 0.25, roughness: 0.35 });
  const heart = add(
    b.up,
    new ExtrudeGeometry(hs, {
      depth: 0.02,
      bevelEnabled: true,
      bevelSize: 0.016,
      bevelThickness: 0.018,
      bevelSegments: 6,
      curveSegments: 20,
    }),
    heartM,
    0.075,
    0.35,
    0.14,
  );
  heart.castShadow = false;
  /* bệnh tim: vết nứt; cholesterol cao: mảng mỡ vàng bám trên tim */
  const zig = new Shape();
  [
    [-0.012, 0.075], [-0.03, 0.03], [0.008, 0.008], [-0.016, -0.03], [0.012, -0.072],
    [0.004, -0.024], [0.034, 0.014], [-0.002, 0.034], [0.012, 0.07],
  ].forEach(([x, y], i) => (i ? zig.lineTo(x, y) : zig.moveTo(x, y)));
  const crack = add(heart, new ExtrudeGeometry(zig, { depth: 0.004, bevelEnabled: false }), M("#4a0f12"), 0, 0, 0.037);
  const fat = new Group();
  heart.add(fat);
  for (const [x, y, r] of [
    [-0.074, 0.056, 0.034],
    [-0.09, 0.016, 0.026],
    [0.06, -0.03, 0.034],
    [0.082, 0.006, 0.024],
    [0.036, -0.066, 0.023],
  ])
    add(fat, new SphereGeometry(r, 18, 14), M("#f4c534", { roughness: 0.4 }), x, y, 0.03).scale.z = 0.7;
  crack.k = fat.k = 0;
  /* người nhà: một phụ huynh và một anh chị em, tuổi tính theo tuổi của "bạn" */
  const fam = [-1, 1].map((s) => {
    const p = person({ base: s < 0 ? "#8d6bb3" : "#3d9184", seg: 32 });
    p.rotation.y = -s * 0.14;
    p.s = s;
    p.k = 0;
    spin.add(p);
    return p;
  });
  /* giọt máu trên ngực phụ huynh: trong nhà có người mắc tiểu đường. Cùng kiểu với trái tim huyết áp. */
  const dr = new Shape();
  dr.moveTo(0, 0.12);
  dr.bezierCurveTo(0.02, 0.06, 0.075, 0.015, 0.075, -0.035);
  dr.bezierCurveTo(0.075, -0.135, -0.075, -0.135, -0.075, -0.035);
  dr.bezierCurveTo(-0.075, 0.015, -0.02, 0.06, 0, 0.12);
  const drop = add(
    fam[0].b.up,
    new ExtrudeGeometry(dr, {
      depth: 0.02,
      bevelEnabled: true,
      bevelSize: 0.012,
      bevelThickness: 0.018,
      bevelSegments: 6,
      curveSegments: 20,
    }),
    M("#c9201c", { emissive: "#c9201c", emissiveIntensity: 0.3, roughness: 0.25 }),
    0.05,
    0.33,
    0.14,
  );
  drop.castShadow = false;
  const kin = (age, d) =>
    fam.forEach((p) => {
      p.fit({ age: clamp(age + (p.s < 0 ? 27 : 4), 18, 90), f: p.s < 0, g: 1.05 });
      p.arms();
      p.b.gls.visible = p.b.gls.on;
      p.position.set(p.s * (0.54 + d * 0.3), 0, -0.24);
    });
  /* đồ vật: mỗi món đều gắn vào người hoặc đặt trên bàn */
  const it = {};
  const item = (k, parent, f) => {
    const g = new Group();
    f(g);
    g.k = 0;
    parent.add(g);
    it[k] = g;
  };
  const wood = M("#c79a6b"),
    desk = () => {
      const g = new Group();
      add(g, new CylinderGeometry(0.235, 0.225, 0.03, 48), wood, 0, 0.6);
      add(g, new CylinderGeometry(0.024, 0.03, 0.58, 20), wood, 0, 0.3);
      add(g, new CylinderGeometry(0.12, 0.14, 0.024, 36), wood, 0, 0.012);
      g.k = g.gap = 0;
      spin.add(g);
      return g;
    },
    half = (g, r, m, x, y, z) => {
      add(g, new SphereGeometry(r, 36, 14, 0, Math.PI * 2, Math.PI / 2, Math.PI / 2), m, x, y, z).scale.y = 0.62;
      add(g, new TorusGeometry(r, 0.008, 10, 48), m, x, y, z).rotation.x = Math.PI / 2;
    };
  /* bàn nhỏ có tô đựng cả trái cây lẫn rau */
  const table = desk();
  half(table, 0.19, M("#fbf6ec", { side: DoubleSide, roughness: 0.45 }), 0, 0.735, 0);
  item("fruits", table, (g) => {
    const red = M("#d8483c", { roughness: 0.5 }),
      stem = M("#6b4a2f"),
      leaf = M("#4b9a57");
    for (const [x, y, z, m] of [
      [-0.055, 0, 0.055, red],
      [0.05, 0, 0.03, M("#f0973a", { roughness: 0.6 })],
      [-0.02, 0.01, -0.06, M("#e9c043", { roughness: 0.55 })],
      [0, 0.085, 0.01, red],
    ]) {
      add(g, new SphereGeometry(0.066, 24, 18), m, x, y, z).scale.y = 0.93;
      add(g, new CylinderGeometry(0.005, 0.005, 0.035, 8), stem, x, y + 0.07, z);
    }
    add(g, new SphereGeometry(0.026, 12, 8), leaf, 0.026, 0.165, 0.01).scale.set(1, 0.35, 0.55);
  });
  item("veggies", table, (g) => {
    const stalk = M("#a5cf8a"),
      green = M("#3f8f4d");
    for (const [x, y, z, k] of [
      [-0.02, 0.05, 0.05, 1],
      [0.03, 0.09, -0.04, 1.1],
    ]) {
      add(g, new CylinderGeometry(0.022 * k, 0.028 * k, 0.09, 12), stalk, x, y - 0.03, z);
      for (const [u, v, w] of [
        [0, 0.05, 0],
        [-0.04, 0.025, 0],
        [0.04, 0.025, 0],
        [0, 0.025, 0.036],
        [0, 0.025, -0.036],
      ])
        add(g, new SphereGeometry(0.04 * k, 14, 10), green, x + u * k, y + v * k, z + w * k);
    }
    const c = add(g, new CylinderGeometry(0.026, 0.008, 0.19, 16), M("#ee8433"), 0.085, 0.055, 0.045);
    c.rotation.set(0.25, 0, -0.55);
    add(g, new SphereGeometry(0.024, 12, 8), green, 0.138, 0.14, 0.068).scale.y = 1.3;
  });
  const puffs = (g, n, color, move) => {
    g.move = move;
    g.puffs = [...Array(n)].map(() => {
      const p = add(g, new SphereGeometry(0.05, 14, 12), new MeshBasicMaterial({ color, transparent: true, opacity: 0, depthWrite: false }));
      p.castShadow = false;
      return p;
    });
  };
  item("smoker", b.head, (g) => {
    const c = add(g, new CylinderGeometry(0.0085, 0.0085, 0.075, 14), M("#ffffff"), 0, 0, 0.05);
    c.rotation.x = Math.PI / 2;
    const f = add(g, new CylinderGeometry(0.009, 0.009, 0.032, 14), M("#d9924a"), 0, 0, 0.0);
    f.rotation.x = Math.PI / 2;
    add(g, new SphereGeometry(0.0095, 12, 10), M("#ff5a3c", { emissive: "#ff5a3c" }), 0, 0, 0.088);
    puffs(g, 3, "#8f9db3", (p, q, i) => p.position.set(Math.sin(q * 5 + i) * 0.03, 0.02 + q * 0.3, 0.1 + q * 0.1));
  });
  it.smoker.position.set(-0.026, -0.094, 0.18);
  it.smoker.rotation.y = -0.75;
  item("alcohol", spin, (g) => {
    add(g, new CylinderGeometry(0.085, 0.07, 0.19, 20), M("#eeb53a"));
    add(g, new CylinderGeometry(0.09, 0.086, 0.05, 20), M("#fffaf0"), 0, 0.115);
    add(g, new TorusGeometry(0.055, 0.014, 8, 18), M("#dfe7f1"), 0.1);
  });
  const cane = new Group();
  add(cane, new CylinderGeometry(0.012, 0.014, 0.68, 14), M("#7a4f30", { roughness: 0.45 }), 0, -0.34);
  const ch = add(cane, new TorusGeometry(0.036, 0.0125, 12, 24, Math.PI), M("#7a4f30", { roughness: 0.45 }), 0, 0, 0.036);
  ch.rotation.y = Math.PI / 2;
  cane.k = 0;
  spin.add(cane);
  /* ---- triệu chứng ---- */
  item("polydipsia", spin, (g) => {
    add(g, new CylinderGeometry(0.06, 0.05, 0.13, 24), M("#58b4ee", { roughness: 0.25 }), 0, -0.02);
    const glass = add(g, new CylinderGeometry(0.068, 0.056, 0.19, 24, 1, true), M("#e6f5ff", { transparent: true, opacity: 0.55, side: DoubleSide, roughness: 0.1, depthWrite: false }));
    glass.castShadow = false;
  });
  /* bàn ăn: bát cơm đầy cạnh chồng bát đã ăn hết */
  const meal = desk();
  item("polyphagia", meal, (g) => {
    const clay = M("#d8634f", { side: DoubleSide, roughness: 0.45 }),
      stick = M("#6b4a2f");
    half(g, 0.115, clay, -0.075, 0.69, 0.05);
    add(g, new SphereGeometry(0.106, 24, 16), M("#fffdf6"), -0.075, 0.69, 0.05).scale.y = 0.72;
    const meat = add(g, new SphereGeometry(0.045, 18, 14), M("#b5662e", { roughness: 0.5 }), -0.085, 0.775, 0.07);
    meat.scale.set(1.35, 0.8, 0.9);
    add(g, new CylinderGeometry(0.009, 0.009, 0.08, 10), M("#fff6e3"), -0.02, 0.775, 0.07).rotation.z = Math.PI / 2;
    for (let i = 0; i < 5; i++) half(g, 0.082, clay, 0.12, 0.668 + i * 0.034, -0.06);
    for (const z of [0.15, 0.17]) add(g, new CylinderGeometry(0.005, 0.004, 0.24, 8), stick, 0.02, 0.62, z).rotation.z = Math.PI / 2;
  });
  /* mắt phủ sương */
  item("visual_blurring", b.head, (g) => {
    for (const s of [-1, 1]) {
      const m = add(g, new SphereGeometry(0.041, 24, 18), new MeshBasicMaterial({ color: "#eef3f8", transparent: true, opacity: 0.74, depthWrite: false }), s * 0.065, 0.004, 0.176);
      m.scale.z = 0.5;
      m.rotation.y = s * 0.3;
      m.castShadow = false;
    }
  });
  /* khói bốc hai bên đầu khi cáu */
  item("irritability", b.head, (g) =>
    puffs(g, 4, "#d9695c", (p, q, i) => p.position.set((i % 2 ? 1 : -1) * (0.2 + q * 0.12), 0.07 + q * 0.2, 0)),
  );
  /* băng gạc còn thấm máu ở ống chân */
  item("delayed_healing", b.ll, (g) => {
    const gauze = M("#fffaf0");
    for (const [y, z] of [[-0.05, 0.1], [0, -0.1], [0.05, 0.08]])
      add(g, new CylinderGeometry(0.081, 0.079, 0.06, 32), gauze, 0, y).rotation.set(z * 0.6, 0, z);
    add(g, new SphereGeometry(0.03, 18, 12), M("#cf2f2a"), 0.004, 0.002, 0.076).scale.set(1, 1.15, 0.35);
    g.position.set(0, -0.38, 0.005);
  });
  /* nốt ngứa trên mặt, hai cẳng tay và mu bàn tay */
  const rashM = M("#d8453a"),
    rash = (parent, list, r) =>
      item("itching" + parent.uuid, parent, (g) => {
        for (const [x, y, z] of list) add(g, new SphereGeometry(r, 12, 10), rashM, x, y, z).castShadow = false;
      });
  rash(b.head, [[0.128, -0.075, 0.118], [0.148, -0.045, 0.1], [0.108, -0.105, 0.124], [-0.136, -0.07, 0.11], [-0.112, -0.1, 0.122]], 0.012);
  for (const a of [b.al, b.ar]) {
    rash(a, [[0.012, -0.25, 0.048], [-0.02, -0.29, 0.046], [0.018, -0.33, 0.056], [-0.012, -0.37, 0.06], [0.03, -0.285, 0.036], [-0.032, -0.34, 0.034]], 0.0105);
    rash(a.h, [[0.016, -0.02, 0.022], [-0.016, -0.03, 0.022], [0.02, -0.036, -0.004], [-0.02, -0.02, -0.008]], 0.0085);
  }
  /* nạng ở bên trái khi yếu hoặc liệt một phần cơ thể */
  item("partial_paresis", spin, (g) => {
    const ash = M("#d3a878", { roughness: 0.5 }),
      pad = M("#5d6b80");
    for (const s of [-1, 1]) {
      add(g, new CylinderGeometry(0.011, 0.011, 0.7, 12), ash, s * 0.042, 0.77);
      const leg = add(g, new CylinderGeometry(0.011, 0.011, 0.405, 12), ash, s * 0.021, 0.224);
      leg.rotation.z = -s * 0.104;
    }
    add(g, new CapsuleGeometry(0.026, 0.09, 6, 14), pad, 0, 1.13).rotation.z = Math.PI / 2;
    add(g, new CylinderGeometry(0.014, 0.014, 0.09, 12), pad, 0, 0.74).rotation.z = Math.PI / 2;
    add(g, new CylinderGeometry(0.02, 0.024, 0.04, 14), pad, 0, 0.02);
  });
  /* sụt cân: đứng trên cân, mũi tên trên bụng trượt xuống */
  const weigh = new Group();
  add(weigh, new CylinderGeometry(0.29, 0.3, 0.045, 48), M("#f7f9fc", { roughness: 0.4 }), 0, 0.0225).receiveShadow = true;
  add(weigh, new CylinderGeometry(0.265, 0.265, 0.006, 48), M("#8fa3bd"), 0, 0.045).receiveShadow = true;
  weigh.k = 0;
  spin.add(weigh);
  const ar = new Shape();
  [[-0.022, 0.075], [0.022, 0.075], [0.022, 0], [0.062, 0], [0, -0.075], [-0.062, 0], [-0.022, 0]].forEach(([x, y], i) => (i ? ar.lineTo(x, y) : ar.moveTo(x, y)));
  item("sudden_weight_loss", b.up, (g) => {
    g.arrow = add(g, new ExtrudeGeometry(ar, { depth: 0.012, bevelEnabled: true, bevelSize: 0.008, bevelThickness: 0.008, bevelSegments: 4 }), M("#f5a524", { roughness: 0.4 }));
    g.arrow.castShadow = false;
  });
  /* chỉ những triệu chứng khó vẽ hoặc vẽ ra kém tế nhị mới dùng điểm phát sáng */
  const SPOT = {
    polyuria: [-0.06, 0.83, 0.2, "#f5bd2e"],
    genital_thrush: [0.05, 0.75, 0.2, "#e2574c"],
    muscle_stiffness: [0.2, 1.24, 0.11, "#e2574c"],
  };
  const spots = {};
  for (const k in SPOT) {
    const g = new Group();
    const [x, y, z, color] = SPOT[k];
    g.position.set(x, y, z);
    const m = () =>
      new MeshBasicMaterial({ color, transparent: true, opacity: 0, depthTest: false, side: DoubleSide });
    g.d = add(g, new CircleGeometry(0.035, 20), m());
    g.r = add(g, new RingGeometry(0.045, 0.056, 32), m());
    g.d.renderOrder = g.r.renderOrder = 5;
    g.k = 0;
    spin.add(g);
    spots[k] = g;
  }
  const ring = add(
    sc,
    new RingGeometry(0.44, 0.52, 48),
    new MeshBasicMaterial({ color: "#1d5aa8", transparent: true, opacity: 0, depthWrite: false }),
    0,
    0.006,
  );
  ring.rotation.x = -Math.PI / 2;
  ring.castShadow = false;
  /* ---- 100 người: hình người nhỏ, gộp một khối ---- */
  const N = 100,
    GX = 0.86,
    GZ = 0.86,
    tint = (g, v) => {
      const n = g.attributes.position.count;
      g.setAttribute("color", new BufferAttribute(new Float32Array(n * 3).fill(v), 3));
      return g;
    },
    limb = (x, y0, y1, r0, r1) => {
      const g = new Loft(8, 4, [
        [y0, r0 * 0.4, r0 * 0.4],
        [y0 + 0.02, r0, r0],
        [y1 - 0.03, r1, r1],
        [y1, r1 * 0.3, r1 * 0.3],
      ]);
      g.translate(x, 0, 0);
      return g;
    },
    hd = new SphereGeometry(0.15, 14, 10);
  hd.scale(0.95, 1.1, 0.95);
  hd.translate(0, 1.36, 0);
  const mini = mergeGeometries([
    tint(
      new Loft(14, 9, [
        [0.6, 0.12, 0.09],
        [0.62, 0.16, 0.12],
        [0.85, 0.165, 0.125],
        [1.05, 0.19, 0.125],
        [1.13, 0.15, 0.1],
        [1.2, 0.055, 0.05],
        [1.24, 0.05, 0.05],
      ]),
      0.92,
    ),
    tint(limb(-0.085, 0, 0.68, 0.062, 0.09), 0.8),
    tint(limb(0.085, 0, 0.68, 0.062, 0.09), 0.8),
    tint(limb(-0.225, 0.62, 1.12, 0.04, 0.06), 0.88),
    tint(limb(0.225, 0.62, 1.12, 0.04, 0.06), 0.88),
    tint(hd, 1),
  ]);
  const mk = (g, m) => {
    const i = new InstancedMesh(g, m, N);
    i.frustumCulled = false;
    sc.add(i);
    return i;
  };
  const bodyI = mk(mini, M("#fff", { vertexColors: true, roughness: 0.8 })),
    blobI = mk(
      new CircleGeometry(0.27, 20),
      new MeshBasicMaterial({ color: "#7f93b3", transparent: true, opacity: 0.24, depthWrite: false }),
    );
  const O = new Object3D(),
    GREY = new Color("#c3d0e2"),
    SAVED = new Color("#2f78d6"),
    tmp = new Color();
  const pp = [...Array(N)].map((_, i) => {
    const a = Math.random() * 6.28;
    return {
      x: ((i % 10) - 4.5) * GX,
      z: (Math.floor(i / 10) - 4.5) * GZ,
      sx: Math.cos(a) * 15,
      sz: Math.sin(a) * 13 - 2,
      d: Math.random() * 1.3,
      c: GREY.clone(),
      to: 0,
      at: 0,
      hop: -9,
      ph: Math.random() * 6,
    };
  });
  const S = { mode: "none", F: {}, t0: 0, n: 0, g: 0, col: new Color("#b5382a"), crowd: 0 };
  let el = null,
    rect = null,
    from = null,
    fly = 0,
    rot = 0,
    vel = 0,
    drag = null,
    T = 0,
    last = performance.now(),
    vis = true;
  const camP = new Vector3(0, 1.3, 6),
    camL = new Vector3(0, 0.9, 0),
    tp = new Vector3(),
    tl = new Vector3(),
    v3 = new Vector3();
  const act = { jog: 0, slump: 0, girth: 1, tall: 1, joy: -9, age: 36, mood: 0.9, limp: 0, thin: 0, bald: 0, mad: 0, weak: 0, left: 0, right: 0, scratch: 0 };
  cv.addEventListener("pointerdown", (e) => {
    drag = e.clientX;
    cv.setPointerCapture(e.pointerId);
    cv.style.cursor = "grabbing";
  });
  cv.addEventListener("pointermove", (e) => {
    if (drag != null) {
      const d = (e.clientX - drag) * 0.01;
      rot += d;
      vel = d * 60;
      drag = e.clientX;
    }
  });
  const up = () => {
    drag = null;
    cv.style.cursor = "grab";
  };
  cv.addEventListener("pointerup", up);
  cv.addEventListener("pointercancel", up);
  const pop = (o, on, dt, base = 1) => {
    o.k = mq.matches ? +!!on : damp(o.k, +!!on, 9, dt);
    const s = o.k + (on ? Math.sin(Math.min(o.k, 1) * Math.PI) * 0.25 : 0);
    o.scale.setScalar(Math.max(0.001, s * base));
    o.visible = o.k > 0.01;
  };
  /* ghi chú số đo cạnh người: nhãn HTML, đường dẫn tới đúng vùng cơ thể */
  const LB = {};
  function labels(a = []) {
    const seen = {};
    for (const l of a) {
      const e = (LB[l.id] ??= (() => {
        const d = document.createElement("div");
        d.className = "lb";
        d.innerHTML = "<i></i><u></u><span></span><b></b>";
        lay.append(d);
        return d;
      })());
      seen[l.id] = 1;
      e.o = l;
      e.classList.toggle("r", l.side > 0);
      e.classList.toggle("hot", !!l.hot);
      const [, , s, v] = e.children;
      if (s.textContent !== l.k) s.textContent = l.k;
      if (v.textContent !== l.v) v.textContent = l.v;
    }
    for (const k in LB) LB[k].classList.toggle("on", !!seen[k]);
  }
  function lines() {
    const g = act.girth - 1,
      A = {
        head: [0, 1.62 * act.tall, 0.1, 0.19],
        heart: [0.075, 1.15 * act.tall, 0.2, 0.09],
        belly: [0, 0.93 * act.tall, 0.24 + g * 0.2, 0.0],
        feet: [0.0, 0.42 * act.tall, 0.05, 0.12],
      };
    const low = {};
    for (const k of ["age", "bp", "bmi"]) {
      const e = LB[k];
      if (!e?.classList.contains("on")) continue;
      const o = e.o,
        a = A[o.at];
      v3.set(a[0] + o.side * a[3], a[1], a[2]);
      spin.localToWorld(v3);
      v3.project(cam);
      const x = ((v3.x + 1) / 2) * rect.w,
        y = Math.max(((1 - v3.y) / 2) * rect.h, 26, (low[o.side] ?? -99) + 50);
      low[o.side] = y;
      e.style.transform = `translateY(${y.toFixed(1)}px)`;
      const w = o.side < 0 ? x - e.offsetWidth - 14 : rect.w - x - e.offsetWidth - 14;
      e.style.setProperty("--w", Math.max(6, w).toFixed(1) + "px");
    }
  }
  function set(s) {
    const now = T;
    if (s.mode !== S.mode) {
      if (s.mode === "load") S.t0 = now;
      else if (s.mode === "crowd" && S.mode !== "load") S.t0 = now - 9;
      if (s.mode === "crowd") {
        pp.forEach((p) => (p.to = 0));
        S.n = S.g = 0;
        S.hold = mq.matches ? now : now + (S.mode === "load" ? 0.55 : 0.35);
      }
      S.mode = s.mode;
    }
    labels(s.labels);
    if (s.F) {
      if (s.F.gh <= 2 && s.F.gh && S.F.gh !== s.F.gh) act.joy = now;
      S.F = s.F;
    }
    if (s.mode === "crowd") {
      S.col.set(s.color);
      const t0 = Math.max(now, S.hold || 0);
      let j = 0;
      pp.forEach((p, i) => {
        const to = i < s.n ? 1 : i < s.n + s.ghost ? 2 : 0;
        if (to !== p.to || !S.ok) {
          p.at = mq.matches ? now : t0 + j * 0.016;
          if (to !== p.to) {
            j++;
            p.pend = 1;
          }
          p.next = to;
        }
      });
      S.ok = 1;
      S.n = s.n;
      S.g = s.ghost;
    }
  }
  function place(e) {
    if (e === el) return;
    if (el && e && rect && !mq.matches) {
      from = { ...rect };
      fly = performance.now();
    } else from = null;
    el = e;
    cv.style.opacity = e ? 1 : 0;
    cv.style.pointerEvents = e ? "auto" : "none";
  }
  function layout() {
    if (!el || !el.isConnected) return false;
    const r = el.getBoundingClientRect(),
      t = { x: r.left + scrollX, y: r.top + scrollY, w: r.width, h: r.height };
    if (!t.w) return false;
    if (from) {
      const k = (performance.now() - fly) / 750;
      if (k >= 1) from = null;
      else {
        const e = k < 0.5 ? 4 * k * k * k : 1 - Math.pow(-2 * k + 2, 3) / 2;
        for (const a in t) t[a] = from[a] + (t[a] - from[a]) * e;
      }
    }
    if (!rect || Math.abs(rect.w - t.w) > 0.5 || Math.abs(rect.h - t.h) > 0.5) {
      gl.setSize(t.w, t.h);
      cam.aspect = t.w / t.h;
      cam.updateProjectionMatrix();
    }
    if (from) {
      if (cv.parentNode !== document.body) document.body.append(cv);
      cv.style.transform = `translate(${t.x}px,${t.y}px)`;
    } else if (cv.parentNode !== el) {
      el.append(cv);
      cv.style.transform = "none";
    }
    rect = t;
    vis = r.bottom > 0 && r.top < innerHeight;
    return true;
  }
  function frame(now) {
    requestAnimationFrame(frame);
    const dt = Math.min(0.05, (now - last) / 1000);
    last = now;
    T += dt;
    if (!document.hidden && vis && el && dt < 0.05) {
      slow = slow * 0.96 + dt * 0.04;
      if (slow > 0.026 && T > 2 && pr > 0.8) {
        pr = Math.max(0.75, pr * 0.7);
        slow = 0.016;
        gl.setPixelRatio(pr);
      }
    }
    if (document.hidden || !layout() || !vis) return;
    const F = S.F,
      calm = mq.matches,
      crowd = S.mode === "crowd" || S.mode === "load",
      L = calm ? 99 : 1;
    const has = (k) => F[k] === true || !!F.sym?.includes(k);
    /* dáng người: cân nặng, chiều cao, tuổi */
    let bmi = F.h >= 100 && F.w >= 20 ? F.w / (F.h / 100) ** 2 : 22;
    if (has("obesity")) bmi = Math.max(bmi, 31);
    act.girth = damp(act.girth, clamp(1 + (bmi - 22) * 0.034, 0.8, 1.62), 6 * L, dt);
    act.tall = damp(act.tall, F.h ? clamp(1 + (F.h - 165) * 0.0045, 0.84, 1.14) : 1, 6 * L, dt);
    act.age = damp(act.age, F.age >= 18 ? Math.min(F.age, 95) : 36, 5 * L, dt);
    act.jog = damp(act.jog, F.active && !F.walk && !has("partial_paresis") && !crowd ? 1 : 0, 5 * L, dt);
    const tired = F.gh >= 4 ? (F.gh - 3) / 2 : 0;
    act.weak = damp(act.weak, +has("weakness"), 4 * L, dt);
    act.mad = damp(act.mad, +has("irritability"), 6 * L, dt);
    act.thin = damp(act.thin, +has("sudden_weight_loss"), 5 * L, dt);
    act.bald = damp(act.bald, +has("alopecia"), 5 * L, dt);
    act.slump = damp(act.slump, Math.max(tired, you.old * 0.32, has("weakness") ? 1.1 : 0), 4 * L, dt);
    act.mood = damp(act.mood, F.gh ? [1, 1, 0.9, 0.55, -0.25, -0.75][F.gh] : 0.9, 6 * L, dt);
    you.fit({ g: act.girth, age: act.age, f: F.sex === "f", thin: act.thin, bald: act.bald });
    act.limp = damp(act.limp, +!!F.stroke, 5 * L, dt);
    const mood = Math.min(act.mood, 0.9 - 0.8 * Math.max(act.limp, act.weak), 0.9 - 1.5 * act.mad);
    you.feel(mood, act.limp, act.mad);
    pop(b.gls, b.gls.on, dt);
    const d = act.girth - 1,
      br = calm ? 0 : Math.sin(T * 1.9) * 0.006;
    b.torso.scale.set(1 + br, 1, 1 + br * 1.6);
    you.scale.y = act.tall;
    b.head.scale.y = 1 / Math.sqrt(act.tall);
    const j = calm ? 0 : Math.sin(T * 8.5) * act.jog,
      joy = calm ? 9 : T - act.joy,
      up2 = joy < 1.3 ? Math.sin(clamp(joy / 1.3, 0, 1) * Math.PI) : 0,
      id = calm ? 0 : Math.sin(T * 1.1) * 0.02;
    b.ll.rotation.x = j * 0.62;
    b.lr.rotation.x = -j * 0.62;
    /* chân trái yếu: co lên, dồn sức vào nạng */
    const lame = it.partial_paresis.k;
    b.ll.rotation.x += lame * 0.16;
    b.ll.rotation.y = -lame * 0.35;
    b.ll.rotation.z = 0.035;
    b.lr.rotation.z = -0.035;
    /* ly nước ở tay trái; tay trái bận thì sang tay phải; cả hai bận thì để trên bàn ăn */
    const thirsty = has("polydipsia"),
      leftFree = !F.alcohol && !F.stroke && !has("partial_paresis"),
      parked = thirsty && !leftFree && F.walk === true;
    if (thirsty) {
      act.left = damp(act.left, +leftFree, 7 * L, dt);
      act.right = damp(act.right, +(!leftFree && !parked), 7 * L, dt);
    }
    act.scratch = damp(act.scratch, +(has("itching") && leftFree && !thirsty && !F.active), 5 * L, dt);
    const rub = calm ? 0 : Math.sin(T * 13) * 0.06 * Math.max(0, Math.sin(T * 1.6));
    you.arms((s) => {
      const hold = s < 0 ? cane.k : 0,
        cup = s > 0 ? Math.max(it.alcohol.k, act.left * it.polydipsia.k) : act.right * it.polydipsia.k,
        /* tay trái buông thõng sau đột quỵ, trừ khi đang cầm ly */
        free = 1 - (s > 0 ? act.limp * (1 - cup) : 0);
      return [
        (-s * j * 0.75 * (1 - cup) - act.jog * 0.3) * free + act.slump * 0.1 - hold * 0.42 - cup * 0.6 - act.scratch * (s > 0 ? 0.72 + rub : 0.5 * (1 - hold)),
        d * 0.4 + (up2 * 2.3 + id * s) * free - (1 - free) * 0.1 + hold * 0.1 + cup * 0.14 - act.scratch * (s > 0 ? 0.95 + d * 0.3 : 0.12 * (1 - hold)),
      ];
    });
    b.al.position.y -= act.limp * 0.035;
    pop(weigh, has("sudden_weight_loss") && !F.active && !crowd, dt);
    you.position.y = Math.abs(j) * 0.045 + up2 * 0.1 + weigh.k * 0.048;
    b.up.rotation.x = act.slump * 0.2;
    b.up.rotation.z = (calm ? 0 : Math.sin(T * 0.9) * 0.012) - act.limp * 0.09;
    b.head.rotation.set(
      act.slump * 0.12 + (calm ? 0 : Math.sin(T * 0.8) * 0.02),
      calm ? 0 : Math.sin(T * 0.45) * 0.08,
      calm ? 0 : Math.sin(T * 0.6) * 0.025,
    );
    b.eyes.scale.y = !calm && T % 4.1 > 3.98 ? 0.1 : 1 - Math.max(tired * 0.35, act.weak * 0.55);
    /* tim */
    pop(crack, F.heart, dt);
    pop(fat, F.chol, dt);
    const hOn = (F.bp >= 40 || F.heart || F.chol) && !crowd,
      sp = clamp(0.8 + (F.bp - 90) / 70, 0.7, 2.3),
      ph = T * sp * 4.2,
      /* bệnh tim: nhịp mạnh, nhịp yếu, có nhịp bị bỏ */
      even = F.heart ? [1, 0.3, 1.4, 0][Math.floor(ph / (Math.PI * 2)) % 4] : 1,
      beat = calm ? 0 : even * Math.pow(Math.max(0, Math.sin(ph)), 6);
    heart.k = damp(heart.k ?? 0, +hOn, 8 * L, dt);
    heart.visible = heart.k > 0.02;
    heart.scale.setScalar(heart.k * (0.68 + 0.16 * Math.max(crack.k, fat.k)) * (1 + beat * (0.16 + 0.12 * sp)));
    heart.position.z = 0.135 + Math.max(0, d) * 0.13;
    heartM.emissiveIntensity = F.bp >= 130 ? 0.5 + beat * 0.7 : 0.12;
    /* đồ vật, gia đình, điểm sáng */
    const near = F.fam === true && !crowd,
      food = !!(F.fruits || F.veggies) && !crowd,
      eat = (has("polyphagia") || parked) && !crowd,
      wide = food || eat;
    for (const k in it) {
      const o = it[k];
      pop(o, has(k.startsWith("itching") ? "itching" : k) && !crowd, dt);
      if (o.puffs)
        o.puffs.forEach((p, i) => {
          const q = (T * 0.45 + i / o.puffs.length) % 1;
          o.move(p, q, i);
          p.scale.setScalar(0.25 + q * 1.1);
          p.material.opacity = calm ? 0 : (1 - q) * 0.4 * o.k;
        });
    }
    /* chỉ một loại thì nằm giữa tô, đủ hai loại thì mỗi loại một bên */
    pop(table, food, dt);
    table.gap = damp(table.gap, +near, 6 * L, dt);
    table.position.set(-0.55 - d * 0.35 - table.gap * 0.06, 0, 0.12 + table.gap * 0.26);
    it.fruits.position.set(-0.07 * it.veggies.k, 0.735, 0.02 * it.veggies.k);
    it.veggies.position.set(0.07 * it.fruits.k, 0.735, -0.02 * it.fruits.k);
    pop(meal, eat, dt);
    meal.gap = damp(meal.gap, +near, 6 * L, dt);
    meal.position.set(0.55 + d * 0.35 + meal.gap * 0.06 + it.partial_paresis.k * 0.08, 0, 0.12 + meal.gap * 0.26);
    it.partial_paresis.position.set(0.29 + d * 0.2, 0, 0.02);
    it.partial_paresis.rotation.z = 0.09;
    const fall = calm ? 0.5 : (T * 0.6) % 1;
    it.sudden_weight_loss.position.set(0, 0.13 - fall * 0.06, 0.128 + Math.max(0, d - act.thin * 0.2) * 0.34);
    it.delayed_healing.scale.x *= you.lk;
    it.delayed_healing.scale.z *= you.lk;
    v3.set(0.0, -0.075, 0.055);
    b.al.h.updateWorldMatrix(true, false);
    b.al.h.localToWorld(v3);
    spin.worldToLocal(v3);
    it.alcohol.position.copy(v3);
    it.alcohol.rotation.y = 0.4;
    /* vị trí ly nước là trung bình có trọng số giữa hai tay và mặt bàn */
    it.polydipsia.position.copy(v3).multiplyScalar(act.left);
    v3.set(0.0, -0.075, 0.055);
    b.ar.h.updateWorldMatrix(true, false);
    b.ar.h.localToWorld(v3);
    spin.worldToLocal(v3);
    it.polydipsia.position.addScaledVector(v3, act.right);
    v3.set(meal.position.x + 0.1, 0.71, meal.position.z + 0.11);
    it.polydipsia.position.addScaledVector(v3, 1 - act.left - act.right);
    pop(cane, F.walk && !crowd, dt);
    b.ar.h.updateWorldMatrix(true, false);
    v3.set(0, -0.05, 0.02);
    b.ar.h.localToWorld(v3);
    spin.worldToLocal(v3);
    cane.position.copy(v3);
    cane.scale.y = Math.max(0.001, cane.k * (v3.y / 0.68));
    if (near) kin(F.age >= 18 ? F.age : 36, Math.max(0, d));
    drop.scale.setScalar(0.85 * (1 + (calm ? 0 : Math.sin(T * 2.6) * 0.07)));
    fam.forEach((p, i) => {
      pop(p, near, dt, p.s < 0 ? 0.92 : 0.97);
      if (!calm) p.b.up.rotation.z = Math.sin(T * 1.3 + i) * 0.02;
    });
    pod.scale.x = pod.scale.z = damp(pod.scale.x, near || wide ? 1.4 + Math.max(0, d) * 0.45 : 1, 6 * L, dt);
    pod.visible = S.crowd < 0.5;
    for (const k in spots) {
      const s = spots[k],
        on = !crowd && has(k);
      s.k = damp(s.k, +!!on, 8 * L, dt);
      s.visible = s.k > 0.02;
      const q = calm ? 0.4 : (T * 0.8) % 1;
      s.d.material.opacity = 0.9 * s.k;
      s.r.material.opacity = (1 - q) * 0.9 * s.k;
      s.r.scale.setScalar(1 + q * 2.2);
    }
    /* kéo để xoay, thả ra thì từ từ quay lại */
    if (drag == null) {
      rot += vel * dt;
      vel = damp(vel, 0, 4, dt);
      rot = damp(rot, 0, crowd ? 2.5 : 0.9, dt);
    }
    spin.rotation.y = crowd ? 0 : rot - 0.16 + (calm ? 0 : Math.sin(T * 0.5) * 0.1);
    /* đám đông */
    S.crowd = damp(S.crowd, +crowd, crowd ? 3.2 * L : 7 * L, dt);
    const e = T - S.t0,
      show = S.crowd > 0.01;
    bodyI.visible = blobI.visible = show;
    if (show) {
      for (let i = 0; i < N; i++) {
        const p = pp[i],
          q = calm ? 1 : ease((e - p.d) / 1.5),
          x = p.sx + (p.x - p.sx) * q,
          z = p.sz + (p.z - p.sz) * q;
        if (p.pend && T >= p.at) {
          p.to = p.next;
          p.pend = 0;
          p.hop = T;
        }
        const h = calm ? 9 : T - p.hop,
          hop = h < 0.45 ? Math.sin((h / 0.45) * Math.PI) * 0.38 : 0,
          walk = q < 0.995 ? Math.abs(Math.sin(e * 11 + p.ph)) * 0.09 : 0,
          s = crowd ? 1 : S.crowd;
        tmp.copy(p.to === 1 ? S.col : p.to === 2 ? SAVED : GREY);
        p.c.lerp(tmp, 1 - Math.exp(-12 * L * dt));
        const sway = calm ? 0 : Math.sin(T * 1.4 + p.ph) * 0.018;
        O.rotation.set(0, 0, sway + (q < 0.995 ? Math.sin(e * 11 + p.ph) * 0.07 : 0));
        O.scale.setScalar(s);
        O.position.set(x, (hop + walk) * s, z);
        O.updateMatrix();
        bodyI.setMatrixAt(i, O.matrix);
        bodyI.setColorAt(i, p.c);
        O.rotation.set(-Math.PI / 2, 0, 0);
        O.position.y = 0.003;
        O.scale.setScalar(s * (1 - hop * 0.6));
        O.updateMatrix();
        blobI.setMatrixAt(i, O.matrix);
      }
      for (const m of [bodyI, blobI]) m.instanceMatrix.needsUpdate = true;
      bodyI.instanceColor.needsUpdate = true;
    }
    spin.position.z = S.crowd * 5.2;
    spin.scale.setScalar(1 + -0.16 * S.crowd);
    ring.position.z = spin.position.z;
    ring.material.opacity = S.crowd * 0.9;
    ring.scale.setScalar(1 + (calm ? 0 : Math.sin(T * 2.5) * 0.05));
    /* máy quay */
    const a = cam.aspect,
      half = Math.tan((11 * Math.PI) / 180),
      wS = near || wide ? (near && wide ? 2.08 : 1.85) + Math.max(0, d) * 0.7 : 1.5;
    const ds = Math.max((near ? 2.36 : 2.24) / 2 / half, wS / 2 / half / a);
    tp.set(0, 1.32, ds + 0.2);
    tl.set(0, near ? 0.82 : 0.89, 0);
    if (crowd) {
      const q = Math.max(9.2 / 2 / half, 9.9 / 2 / half / a);
      tp.set(0, q * 0.7 + 0.3, q * 0.715 + 0.55);
      tl.set(0, 0.3, 0.9);
    }
    const k = calm ? 1 : 1 - Math.exp(-(crowd ? 2.6 : 4) * dt);
    camP.lerp(tp, k);
    camL.lerp(tl, k);
    cam.position.copy(camP);
    cam.lookAt(camL);
    gl.render(sc, cam);
    lines();
  }
  requestAnimationFrame(frame);
  return { set, place, leave: (e) => e === el && place(null) };
}
