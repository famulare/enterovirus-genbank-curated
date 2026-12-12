/** Color and glyph assignment for the figure marks.
 *
 *  ## Top-7 CVD-validated slots + deterministic Option C overflow hashing
 *
 *  These panels are scatter plots and dense phylogenies, so any two marks can end up
 *  adjacent — the "all-pairs" case, which is strictly harder than adjacent-pair palettes.
 *  Measured with the OKLab / Machado-Oliveira-Fernandes validator at severity 1.0 against
 *  the parchment surface (`#F5F3ED`):
 *
 *    slots   CVD all-pairs ΔE   normal-vision ΔE   verdict
 *      7           9.1               16.3          passes every check
 *      8          <= 4.9              --           below ΔE 6 floor for this hue set
 *
 *  Strict all-pairs CVD separation (ΔE >= 9) therefore holds for the **top 7 legend slots**
 *  (`CATEGORICAL[0..6]`, paired one-to-one with `GLYPHS[0..6]`). Those seven slots are
 *  assigned in fixed order over the selection-wide ranking and never cycled.
 *
 *  For high-cardinality discrete traits (such as `vdpv_lineage_group`, `virus_type`, or
 *  `country`), categories beyond rank 7 receive a deterministic entity-hashed color and
 *  filled glyph (`overflowSwatch(value)`) via independent SplitMix32 mixing rounds over
 *  FNV-1a in OKLCH space:
 *    - Hue `h ∈ [0, 360)` from round 1;
 *    - Starting lightness band `L ∈ {0.34, 0.42, 0.49}` and chroma `C ∈ [0.11, 0.16]`
 *      (binary-search gamut-clamped into sRGB) from round 2, stepping `L` down in `0.01`
 *      increments (floor `0.22`) until every contrast and neutral-separation threshold clears;
 *    - Filled glyph from round 3 (never open rings, preserving visual separation from
 *      `MISSING_GLYPH`).
 *  Overflow colors intentionally permit occasional perceptual collisions beyond the
 *  validated seven-slot palette's measured CVD limit, so interactive **hover/pin cohort
 *  highlighting and exact text readout** serve as the unambiguous non-color-alone channel.
 *  Every generated overflow color clears WCAG contrast against parchment both solid
 *  (`>= 4.5:1`) and composited at alpha `0.5` (`>= 2.2:1`), while staying well separated
 *  in OKLab from `MISSING_COLOR` and `OTHER_COLOR`.
 */

export const SURFACE = "#F5F3ED";
export const INK = "#313A44";

/** Seven slots, in fixed assignment order. Hue ring interleaved with a lightness
 *  staircase; see the note above for the measured separations. */
export const CATEGORICAL = [
  "#902731",
  "#5055af",
  "#00896b",
  "#b36f00",
  "#be6eba",
  "#91ae41",
  "#1fc2f4",
] as const;

/** Reserved neutrals, never a categorical slot: summary legend swatch for overflow
 *  categories (`OTHER_COLOR`), and blank or recessive out-of-scope values (`MISSING_COLOR`). */
export const OTHER_COLOR = "#7C848E";
export const MISSING_COLOR = "#B4B8BD";

export type Glyph =
  | "circle"
  | "square"
  | "triangle"
  | "diamond"
  | "down"
  | "ring"
  | "openSquare";

/** Paired one-to-one with CATEGORICAL, in the same fixed order. */
export const GLYPHS: readonly Glyph[] = [
  "circle",
  "square",
  "triangle",
  "diamond",
  "down",
  "ring",
  "openSquare",
];

/** Filled glyphs only for overflow categories, so overflow marks never mimic unfilled
 *  `MISSING_GLYPH` rings. */
export const OVERFLOW_GLYPHS: readonly Glyph[] = [
  "circle",
  "square",
  "triangle",
  "diamond",
  "down",
];

export const OTHER_GLYPH: Glyph = "circle";
export const MISSING_GLYPH: Glyph = "ring";

export interface Swatch {
  color: string;
  glyph: Glyph;
  filled: boolean;
}

const OPEN: ReadonlySet<Glyph> = new Set(["ring", "openSquare"]);

export function isFilled(glyph: Glyph): boolean {
  return !OPEN.has(glyph);
}

/** Slot for the nth most frequent category. `slot` beyond the palette, or a
 *  negative slot for "no recorded value", both fall to a reserved gray. */
export function swatch(slot: number): Swatch {
  if (slot < 0) return { color: MISSING_COLOR, glyph: MISSING_GLYPH, filled: false };
  if (slot >= CATEGORICAL.length) {
    return { color: OTHER_COLOR, glyph: OTHER_GLYPH, filled: true };
  }
  const glyph = GLYPHS[slot]!;
  return { color: CATEGORICAL[slot]!, glyph, filled: isFilled(glyph) };
}

// --- Deterministic Option C overflow hashing (OKLCH + SplitMix32) -----------

export type Rgb = readonly [number, number, number];

export function hexToRgb(hex: string): [number, number, number] {
  return [
    parseInt(hex.slice(1, 3), 16),
    parseInt(hex.slice(3, 5), 16),
    parseInt(hex.slice(5, 7), 16),
  ];
}

function rgbToHex(r: number, g: number, b: number): string {
  const byte = (value: number) =>
    Math.max(0, Math.min(255, Math.round(value)))
      .toString(16)
      .padStart(2, "0");
  return `#${byte(r)}${byte(g)}${byte(b)}`;
}

function srgbToLinear(channel: number): number {
  const u = channel / 255;
  return u <= 0.04045 ? u / 12.92 : ((u + 0.055) / 1.055) ** 2.4;
}

function linearToSrgbByte(linear: number): number {
  const clamped = Math.max(0, Math.min(1, linear));
  const u = clamped <= 0.0031308 ? 12.92 * clamped : 1.055 * clamped ** (1 / 2.4) - 0.055;
  return Math.round(u * 255);
}

function oklabToLinearSrgb(L: number, a: number, b: number): [number, number, number] {
  const l_ = L + 0.3963377774 * a + 0.2158037573 * b;
  const m_ = L - 0.1055613458 * a - 0.0638541728 * b;
  const s_ = L - 0.0894841775 * a - 1.2914855480 * b;
  const l = l_ * l_ * l_;
  const m = m_ * m_ * m_;
  const s = s_ * s_ * s_;
  return [
    4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s,
    -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s,
    -0.0041960863 * l - 0.7034186147 * m + 1.7076147010 * s,
  ];
}

function inLinearGamut(rgb: readonly [number, number, number]): boolean {
  return (
    rgb[0] >= 0 && rgb[0] <= 1 && rgb[1] >= 0 && rgb[1] <= 1 && rgb[2] >= 0 && rgb[2] <= 1
  );
}

/** Convert OKLCH `(L, C, hDeg)` to in-gamut 8-bit sRGB via binary-search chroma clamping. */
function oklchToSrgbClamped(L: number, C: number, hDeg: number): [number, number, number] {
  const rad = (hDeg * Math.PI) / 180;
  const cos = Math.cos(rad);
  const sin = Math.sin(rad);
  let lin = oklabToLinearSrgb(L, C * cos, C * sin);
  if (!inLinearGamut(lin)) {
    let lo = 0;
    let hi = C;
    for (let step = 0; step < 14; step += 1) {
      const mid = (lo + hi) * 0.5;
      if (inLinearGamut(oklabToLinearSrgb(L, mid * cos, mid * sin))) lo = mid;
      else hi = mid;
    }
    lin = oklabToLinearSrgb(L, lo * cos, lo * sin);
  }
  return [linearToSrgbByte(lin[0]), linearToSrgbByte(lin[1]), linearToSrgbByte(lin[2])];
}

/** Convert 8-bit sRGB to OKLab `(L, a, b)` for perceptual distance verification. */
export function rgbToOklab(rgb: Rgb): [number, number, number] {
  const r = srgbToLinear(rgb[0]);
  const g = srgbToLinear(rgb[1]);
  const b = srgbToLinear(rgb[2]);
  const l = Math.cbrt(0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b);
  const m = Math.cbrt(0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b);
  const s = Math.cbrt(0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b);
  return [
    0.2104542553 * l + 0.7936177850 * m - 0.0040720468 * s,
    1.9779984951 * l - 2.4285922050 * m + 0.4505937099 * s,
    0.0259040371 * l + 0.7827717662 * m - 0.8086757660 * s,
  ];
}

/** OKLab ΔE scaled ×100 (matching the validator convention in the header note). */
export function oklabDeltaE(aHex: string, bHex: string): number {
  const [l1, a1, b1] = rgbToOklab(hexToRgb(aHex));
  const [l2, a2, b2] = rgbToOklab(hexToRgb(bHex));
  return 100 * Math.hypot(l1 - l2, a1 - a2, b1 - b2);
}

function relativeLuminance(rgb: Rgb): number {
  return (
    0.2126 * srgbToLinear(rgb[0]) +
    0.7152 * srgbToLinear(rgb[1]) +
    0.0722 * srgbToLinear(rgb[2])
  );
}

/** WCAG 2.1 contrast ratio between two sRGB triples (1.0 .. 21.0). */
export function wcagContrast(fg: Rgb, bg: Rgb): number {
  const l1 = relativeLuminance(fg);
  const l2 = relativeLuminance(bg);
  const light = Math.max(l1, l2);
  const dark = Math.min(l1, l2);
  return (light + 0.05) / (dark + 0.05);
}

/** sRGB alpha-0.5 compositing over `bg`, matching Canvas2D mark compositing. */
export function compositeAlpha05(fg: Rgb, bg: Rgb): [number, number, number] {
  return [
    Math.round(0.5 * fg[0] + 0.5 * bg[0]),
    Math.round(0.5 * fg[1] + 0.5 * bg[1]),
    Math.round(0.5 * fg[2] + 0.5 * bg[2]),
  ];
}

const SURFACE_RGB: Rgb = hexToRgb(SURFACE);
const MISSING_RGB: Rgb = hexToRgb(MISSING_COLOR);
const OTHER_RGB: Rgb = hexToRgb(OTHER_COLOR);
const MISSING_OKLAB = rgbToOklab(MISSING_RGB);
const OTHER_OKLAB = rgbToOklab(OTHER_RGB);

const OVERFLOW_LIGHTNESS_BANDS = [0.34, 0.42, 0.49] as const;
export const OVERFLOW_MIN_SOLID_CONTRAST = 4.5;
export const OVERFLOW_MIN_ALPHA05_CONTRAST = 2.2;
export const OVERFLOW_MIN_DELTA_E_MISSING = 15.0;
export const OVERFLOW_MIN_DELTA_E_OTHER = 12.0;

function fnv1a32(value: string): number {
  let hash = 0x811c9dc5;
  for (let i = 0; i < value.length; i += 1) {
    hash ^= value.charCodeAt(i);
    hash = Math.imul(hash, 0x01000193);
  }
  return hash >>> 0;
}

/** One independent SplitMix32 step: returns `[mixedUint32, nextState]`. */
function splitMix32(state: number): [number, number] {
  const next = (state + 0x9e3779b9) >>> 0;
  let z = next;
  z = Math.imul(z ^ (z >>> 16), 0x85ebca6b);
  z = Math.imul(z ^ (z >>> 13), 0xc2b2ae35);
  return [(z ^ (z >>> 16)) >>> 0, next];
}

const overflowCache = new Map<string, Swatch>();

/** Deterministic Option C swatch for an overflow category (rank >= 7).
 *
 *  Keyed strictly on the category string itself so the same entity receives the exact
 *  same hue and filled glyph across every panel, chapter, and filter state.
 */
export function overflowSwatch(value: string): Swatch {
  const cached = overflowCache.get(value);
  if (cached) return cached;

  const seed = fnv1a32(value);
  const [r1, s1] = splitMix32(seed);
  const [r2, s2] = splitMix32(s1);
  const [r3] = splitMix32(s2);

  const hue = (r1 / 0x100000000) * 360;
  let lightness: number = OVERFLOW_LIGHTNESS_BANDS[r2 % OVERFLOW_LIGHTNESS_BANDS.length]!;
  const chroma = 0.11 + ((r2 >>> 8) / 0x1000000) * 0.05;
  const glyph = OVERFLOW_GLYPHS[r3 % OVERFLOW_GLYPHS.length]!;

  let rgb = oklchToSrgbClamped(lightness, chroma, hue);
  while (lightness > 0.22) {
    const solid = wcagContrast(rgb, SURFACE_RGB);
    const alpha05 = wcagContrast(compositeAlpha05(rgb, SURFACE_RGB), SURFACE_RGB);
    const lab = rgbToOklab(rgb);
    const deMissing =
      100 *
      Math.hypot(
        lab[0] - MISSING_OKLAB[0],
        lab[1] - MISSING_OKLAB[1],
        lab[2] - MISSING_OKLAB[2],
      );
    const deOther =
      100 *
      Math.hypot(lab[0] - OTHER_OKLAB[0], lab[1] - OTHER_OKLAB[1], lab[2] - OTHER_OKLAB[2]);
    if (
      solid >= OVERFLOW_MIN_SOLID_CONTRAST &&
      alpha05 >= OVERFLOW_MIN_ALPHA05_CONTRAST &&
      deMissing >= OVERFLOW_MIN_DELTA_E_MISSING &&
      deOther >= OVERFLOW_MIN_DELTA_E_OTHER
    ) {
      break;
    }
    lightness -= 0.01;
    rgb = oklchToSrgbClamped(lightness, chroma, hue);
  }

  const result: Swatch = {
    color: rgbToHex(rgb[0], rgb[1], rgb[2]),
    glyph,
    filled: true,
  };
  overflowCache.set(value, result);
  return result;
}

// --- Continuous -------------------------------------------------------------

/** Viridis, sampled at its standard anchors and interpolated in sRGB.
 *
 *  Chosen over a single-hue ramp because it is perceptually uniform and is what a
 *  reader of this kind of figure expects. Its light end is a high-value yellow that
 *  has very little contrast against parchment, so a continuous panel draws its
 *  marks with a thin ink ring — the same halo the figure recipes use — rather than
 *  relying on the fill alone. */
const VIRIDIS: readonly [number, string][] = [
  [0.0, "#440154"],
  [0.1, "#482878"],
  [0.2, "#3e4989"],
  [0.3, "#31688e"],
  [0.4, "#26828e"],
  [0.5, "#1f9e89"],
  [0.6, "#35b779"],
  [0.7, "#6ece58"],
  [0.8, "#b5de2b"],
  [1.0, "#fde725"],
];

const VIRIDIS_RGB = VIRIDIS.map(([stop, hex]) => [stop, hexToRgb(hex)] as const);

/** `t` is clamped to [0, 1]. */
export function viridis(t: number): string {
  const value = Math.min(1, Math.max(0, t));
  let lower = VIRIDIS_RGB[0]!;
  let upper = VIRIDIS_RGB[VIRIDIS_RGB.length - 1]!;
  for (let i = 0; i < VIRIDIS_RGB.length - 1; i += 1) {
    if (value >= VIRIDIS_RGB[i]![0] && value <= VIRIDIS_RGB[i + 1]![0]) {
      lower = VIRIDIS_RGB[i]!;
      upper = VIRIDIS_RGB[i + 1]!;
      break;
    }
  }
  const span = upper[0] - lower[0];
  const f = span === 0 ? 0 : (value - lower[0]) / span;
  const channel = (index: number) =>
    Math.round(lower[1][index]! + f * (upper[1][index]! - lower[1][index]!));
  return `rgb(${channel(0)},${channel(1)},${channel(2)})`;
}

/** Marks for records with no value on a continuous trait are drawn unfilled rather
 *  than given a position on the ramp they do not have. */
export const NO_VALUE_COLOR = MISSING_COLOR;
