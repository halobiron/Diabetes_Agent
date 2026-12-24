import type { SymptomKey } from "../symptoms";

/** Những gì cảnh 3D cần biết về người dùng; null là chưa trả lời. */
export type Figure = {
  age: number | null;
  sex: "m" | "f" | null;
  h: number | null;
  w: number | null;
  bp: number | null;
  gh: number | null;
  active: boolean | null;
  stroke: boolean | null;
  heart: boolean | null;
  chol: boolean | null;
  walk: boolean | null;
  fam: boolean | null;
  smoker: boolean | null;
  alcohol: boolean | null;
  fruits: boolean | null;
  veggies: boolean | null;
  /** Các triệu chứng đang có. */
  sym: SymptomKey[];
};

/** Nhãn số đo có đường dẫn tới vùng cơ thể. `side`: -1 bên trái, 1 bên phải. */
export type FigureLabel = { id: "age" | "bp" | "bmi"; k: string; v: string; at: "head" | "heart" | "belly"; side: -1 | 1; hot?: boolean };

export type Scene =
  | { mode: "solo"; F: Figure; labels?: FigureLabel[] }
  | { mode: "load"; F: Figure }
  /** n: số người được tô màu; ghost: số người giảm được, tô xanh. */
  | { mode: "crowd"; F: Figure; n: number; ghost: number; color: string };

export type Stage = {
  set: (scene: Scene) => void;
  /** Chuyển khung vẽ tới phần tử này. */
  place: (element: HTMLElement) => void;
  /** Ẩn khung vẽ nếu nó vẫn đang ở phần tử này. */
  leave: (element: HTMLElement) => void;
};

/** null khi trình duyệt không có WebGL. */
export function create(): Stage | null;
