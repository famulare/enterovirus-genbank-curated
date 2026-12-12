/** Assigning categories to palette slots, and values to colors.
 *
 *  Three rules that matter more than they look:
 *
 *  **Color follows the entity, not its rank.** Slots are assigned over the whole
 *  selection (from selection-level counts before any chapter's 2,500-tip tree cap or
 *  active filter), so toggling a filter or switching from divergence to phylogeny cannot
 *  repaint the categories that survive it.
 *
 *  **A declared order beats frequency.** `poliovirus_classification` has a controlled
 *  vocabulary whose rarest member — `Sabin`, 46 records — is the reference every polio
 *  panel is measured against. Ranking by count would push it into overflow.
 *
 *  **Recessive values never consume a categorical slot.** Values declared in
 *  `trait.recessive` (such as `not_applicable` on `vdpv_lineage_group_status`) render
 *  unfilled in `MISSING_COLOR` like blank values, and never dim the panel on hover.
 */

import type { Summary, Trait } from "./types.js";
// Imported with `.ts` so Node's native type-stripping test runner (`node --test`) can execute
// `categories.ts` directly alongside `esbuild` and `tsc --noEmit` (`allowImportingTsExtensions`).
import * as palette from "./palette.ts";
import type { Records } from "./records.js";

export const OTHER = "Other";
export const MISSING = "not recorded";

export interface Category {
  value: string;
  label: string;
  slot: number;
  count: number;
  swatch: palette.Swatch;
}

export interface DiscreteScale {
  kind: "discrete";
  trait: Trait;
  categories: Category[];
  /** Raw foreground value -> top-7 legend slot (0..cap-1). Absent means overflow (hashed hue). */
  slotOf: Map<string, number>;
  /** Values declared out-of-scope/recessive; rendered unfilled like missing. */
  recessiveValues: ReadonlySet<string>;
  recessiveCount: number;
  recessiveLabel: string;
  /** Number of distinct foreground overflow categories present beyond the top-7 slots. */
  overflowCategoryCount: number;
  /** Total records in overflow categories. */
  otherCount: number;
  /** Total records with blank/empty value. */
  missingCount: number;
  /** Selection-wide counts per raw value (before tree caps or filters). */
  selectionCounts: ReadonlyMap<string, number>;
}

export interface ContinuousScale {
  kind: "continuous";
  trait: Trait;
  min: number;
  max: number;
  missingCount: number;
}

export type Scale = DiscreteScale | ContinuousScale;

export function buildScale(
  summary: Summary,
  records: Records,
  trait: Trait,
  rows: number[],
  valueFor?: (row: number) => string,
  /** For a trait that is not a record column — a per-panel measurement, say. */
  numberFor?: (row: number) => number | null,
  /** Selection-level counts from `summary.json`, stabilizing slot order across chapters. */
  selectionTotals?: Record<string, number>,
): Scale {
  if (trait.kind === "continuous") {
    let min = Infinity;
    let max = -Infinity;
    let missing = 0;
    for (const row of rows) {
      const value = numberFor ? numberFor(row) : records.number(trait.id, row);
      if (value === null) missing += 1;
      else {
        if (value < min) min = value;
        if (value > max) max = value;
      }
    }
    if (min > max) {
      min = 0;
      max = 1;
    }
    return { kind: "continuous", trait, min, max, missingCount: missing };
  }

  const recessiveValues = new Set(trait.recessive ?? []);
  const counts = new Map<string, number>();
  let missingCount = 0;
  let recessiveCount = 0;
  for (const row of rows) {
    const value = valueFor ? valueFor(row) : records.text(trait.id, row);
    if (!value) {
      missingCount += 1;
    } else if (recessiveValues.has(value)) {
      recessiveCount += 1;
    } else {
      counts.set(value, (counts.get(value) ?? 0) + 1);
    }
  }

  // Build selection-wide count map (for consistent slot ranking + hover selection totals).
  const selectionCounts = new Map<string, number>();
  if (selectionTotals) {
    for (const [value, count] of Object.entries(selectionTotals)) {
      if (value && count > 0) selectionCounts.set(value, count);
    }
  } else {
    for (const [value, count] of counts) selectionCounts.set(value, count);
  }

  // Foreground ranking uses selection-wide counts when supplied so 2,500-tip trees and
  // partial-coverage regions assign identical top-7 slots to the full scatter panels.
  const rankingCounts = new Map<string, number>();
  if (selectionTotals) {
    for (const [value, count] of selectionCounts) {
      if (!recessiveValues.has(value)) rankingCounts.set(value, count);
    }
    for (const [value, count] of counts) {
      if (!rankingCounts.has(value)) rankingCounts.set(value, count);
    }
  } else {
    for (const [value, count] of counts) rankingCounts.set(value, count);
  }

  const declared = trait.order;
  const ranked = declared
    ? declared.filter((value) => !recessiveValues.has(value) && rankingCounts.has(value))
    : [...rankingCounts.entries()]
        .sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]))
        .map(([value]) => value);

  const cap = summary.thresholds.max_discrete_categories;
  const kept = ranked.slice(0, cap);
  const slotOf = new Map<string, number>();
  const categories: Category[] = [];
  for (let slot = 0; slot < kept.length; slot += 1) {
    const value = kept[slot]!;
    slotOf.set(value, slot);
    const localCount = counts.get(value) ?? 0;
    if (localCount > 0) {
      categories.push({
        value,
        label: value,
        slot,
        count: localCount,
        swatch: palette.swatch(slot),
      });
    }
  }

  let otherCount = 0;
  let overflowCategoryCount = 0;
  for (const [value, count] of counts) {
    if (!slotOf.has(value)) {
      otherCount += count;
      overflowCategoryCount += 1;
    }
  }

  return {
    kind: "discrete",
    trait,
    categories,
    slotOf,
    recessiveValues,
    recessiveCount,
    recessiveLabel: (trait.recessive ?? []).join(" / "),
    overflowCategoryCount,
    otherCount,
    missingCount,
    selectionCounts,
  };
}

/** True iff `value` represents a foreground discrete category eligible for cohort highlighting. */
export function isCohortHighlightable(scale: Scale, value: string): boolean {
  if (scale.kind !== "discrete") return false;
  return value !== "" && !scale.recessiveValues.has(value);
}

/** Centralized active-mark precedence: live hover/focus previews over a pinned mark;
 *  clearing hover restores the pinned mark. */
export function activeMark<T>(inspected: T | null, held: T | null): T | null {
  return inspected ?? held;
}

export interface CohortSummary {
  traitLabel: string;
  value: string;
  shownCount: number;
  selectionCount: number;
}

/** Format cohort metadata for the hover/pin readout (DOM-free for unit testing).
 *
 *  Fails loudly if `shownCount` exceeds a declared selection total rather than clamping away
 *  a data inconsistency between panel marks and `summary.json`. */
export function describeCohort(
  scale: Scale,
  value: string,
  shownCount: number,
): CohortSummary | null {
  if (scale.kind !== "discrete" || !isCohortHighlightable(scale, value)) return null;
  const declared = scale.selectionCounts.get(value);
  if (declared !== undefined && shownCount > declared) {
    throw new Error(
      `cohort count invariant violated for ${scale.trait.id}=${value}: ` +
        `shown ${shownCount} exceeds selection total ${declared}`,
    );
  }
  return {
    traitLabel: scale.trait.label,
    value,
    shownCount,
    selectionCount: declared ?? shownCount,
  };
}

/** Reconcile inspected/held marks after a filter or region update so a filtered-out
 *  inspected mark can never override a valid pinned mark or keep a hidden cohort lit. */
export function reconcileMarks<T extends { record: number }>(
  visibleMarks: readonly T[],
  inspected: T | null,
  heldRecord: number | null,
): { inspected: T | null; held: T | null } {
  const byRecord = new Map<number, T>();
  for (const mark of visibleMarks) byRecord.set(mark.record, mark);
  return {
    inspected: inspected ? (byRecord.get(inspected.record) ?? null) : null,
    held: heldRecord === null ? null : (byRecord.get(heldRecord) ?? null),
  };
}

/** Compute legend entries scoped to a specific visible mark list while preserving the
 *  selection-wide slot assignments in `scale.slotOf`. Guarantees legend counts sum to
 *  `rows.length` on every panel and filter state. */
export function panelLegendEntries(
  scale: Scale,
  records: Records,
  rows: readonly number[],
  valueFor?: (row: number) => string,
): { entries: Category[]; overflowCategoryCount: number } {
  if (scale.kind === "continuous") return { entries: [], overflowCategoryCount: 0 };
  const counts = new Map<string, number>();
  let missingCount = 0;
  let recessiveCount = 0;
  for (const row of rows) {
    const value = valueFor ? valueFor(row) : records.text(scale.trait.id, row);
    if (!value) {
      missingCount += 1;
    } else if (scale.recessiveValues.has(value)) {
      recessiveCount += 1;
    } else {
      counts.set(value, (counts.get(value) ?? 0) + 1);
    }
  }

  const slotted: Category[] = [];
  for (const [value, slot] of scale.slotOf) {
    const count = counts.get(value) ?? 0;
    if (count > 0) {
      slotted.push({
        value,
        label: value,
        slot,
        count,
        swatch: palette.swatch(slot),
      });
    }
  }
  slotted.sort((a, b) => a.slot - b.slot);

  let otherCount = 0;
  let overflowCategoryCount = 0;
  for (const [value, count] of counts) {
    if (!scale.slotOf.has(value)) {
      otherCount += count;
      overflowCategoryCount += 1;
    }
  }

  const entries = [...slotted];
  if (otherCount > 0) {
    const nMore = overflowCategoryCount.toLocaleString("en-US");
    entries.push({
      value: OTHER,
      label:
        overflowCategoryCount === 1
          ? "1 more category (hashed hue)"
          : `${nMore} more categories (hashed hues)`,
      slot: scale.slotOf.size,
      count: otherCount,
      swatch: { color: palette.OTHER_COLOR, glyph: palette.OTHER_GLYPH, filled: true },
    });
  }
  if (recessiveCount > 0) {
    entries.push({
      value: scale.recessiveLabel,
      label: scale.recessiveLabel || "out of scope",
      slot: -2,
      count: recessiveCount,
      swatch: { color: palette.MISSING_COLOR, glyph: palette.MISSING_GLYPH, filled: false },
    });
  }
  if (missingCount > 0) {
    entries.push({
      value: "",
      label: MISSING,
      slot: -1,
      count: missingCount,
      swatch: { color: palette.MISSING_COLOR, glyph: palette.MISSING_GLYPH, filled: false },
    });
  }
  return { entries, overflowCategoryCount };
}

/** Fill color for one record under a scale. */
export function colorOf(
  scale: Scale,
  records: Records,
  row: number,
  raw?: string,
  numeric?: number | null,
): string {
  if (scale.kind === "continuous") {
    const value = numeric !== undefined ? numeric : records.number(scale.trait.id, row);
    if (value === null) return palette.NO_VALUE_COLOR;
    const span = scale.max - scale.min;
    return palette.viridis(span === 0 ? 0.5 : (value - scale.min) / span);
  }
  const value = raw ?? records.text(scale.trait.id, row);
  if (!value || scale.recessiveValues.has(value)) return palette.MISSING_COLOR;
  const slot = scale.slotOf.get(value);
  return slot === undefined ? palette.overflowSwatch(value).color : palette.CATEGORICAL[slot]!;
}

/** Glyph for one record. Continuous scales use one glyph throughout; the ramp is
 *  already doing the encoding, and varying shape would imply a second variable. */
export function glyphOf(
  scale: Scale,
  records: Records,
  row: number,
  raw?: string,
  numeric?: number | null,
): palette.Glyph {
  if (scale.kind === "continuous") {
    const value = numeric !== undefined ? numeric : records.number(scale.trait.id, row);
    return value === null ? palette.MISSING_GLYPH : "circle";
  }
  const value = raw ?? records.text(scale.trait.id, row);
  if (!value || scale.recessiveValues.has(value)) return palette.MISSING_GLYPH;
  const slot = scale.slotOf.get(value);
  return slot === undefined ? palette.overflowSwatch(value).glyph : palette.GLYPHS[slot]!;
}

/** Legend entries, including overflow summary, recessive, and not-recorded buckets when
 *  populated. Identity is never color-alone: each entry carries its glyph and label. */
export function legendEntries(scale: Scale): Category[] {
  if (scale.kind === "continuous") return [];
  const entries = [...scale.categories];
  if (scale.otherCount > 0) {
    const nMore = scale.overflowCategoryCount.toLocaleString("en-US");
    entries.push({
      value: OTHER,
      label:
        scale.overflowCategoryCount === 1
          ? "1 more category (hashed hue)"
          : `${nMore} more categories (hashed hues)`,
      slot: scale.categories.length,
      count: scale.otherCount,
      swatch: { color: palette.OTHER_COLOR, glyph: palette.OTHER_GLYPH, filled: true },
    });
  }
  if (scale.recessiveCount > 0) {
    entries.push({
      value: scale.recessiveLabel,
      label: scale.recessiveLabel || "out of scope",
      slot: -2,
      count: scale.recessiveCount,
      swatch: { color: palette.MISSING_COLOR, glyph: palette.MISSING_GLYPH, filled: false },
    });
  }
  if (scale.missingCount > 0) {
    entries.push({
      value: "",
      label: MISSING,
      slot: -1,
      count: scale.missingCount,
      swatch: { color: palette.MISSING_COLOR, glyph: palette.MISSING_GLYPH, filled: false },
    });
  }
  return entries;
}

export type PinRestorePlan<TMark> =
  | { kind: "clear" }
  | { kind: "chapter"; chapterId: string; mark: TMark }
  | { kind: "alignment"; rasterRow: number; record: number }
  | { kind: "defer_to_alignment"; record: number }
  | { kind: "drop" };

/** Decide how to restore a URL-pinned accession across the five scatter/tree chapters
 *  and the lazily loaded alignment raster (Chapter 06).
 *
 *  Searching only the five scatter/tree panels would drop valid alignment-only pins
 *  before Chapter 06 mounts or on hash navigation. When the accession exists in the
 *  release (`knownRecord >= 0`) and the alignment state for the active view is not yet
 *  fresh, restoration defers until Chapter 06 finishes building and then either pins
 *  the alignment row or drops the stale hash pin if absent there too. */
export function resolvePinRestore<TMark>(params: {
  pinned: string | null;
  chapterHit: { chapterId: string; mark: TMark } | null;
  alignmentFresh: boolean;
  alignmentHit: { rasterRow: number; record: number } | null;
  knownRecord: number;
}): PinRestorePlan<TMark> {
  if (!params.pinned) return { kind: "clear" };
  if (params.chapterHit) {
    return {
      kind: "chapter",
      chapterId: params.chapterHit.chapterId,
      mark: params.chapterHit.mark,
    };
  }
  if (params.alignmentFresh) {
    if (params.alignmentHit) {
      return {
        kind: "alignment",
        rasterRow: params.alignmentHit.rasterRow,
        record: params.alignmentHit.record,
      };
    }
    return { kind: "drop" };
  }
  if (params.knownRecord >= 0) {
    return { kind: "defer_to_alignment", record: params.knownRecord };
  }
  return { kind: "drop" };
}
