/** Tests for Hardened Option C palette hashing, discrete scales, and cohort helpers.
 *  Run with `npm --prefix site test`. */

import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";

import { assertSchema, type Summary, type Trait } from "../src/model/types.ts";
import { Records, type RecordTable } from "../src/model/records.ts";
import * as palette from "../src/model/palette.ts";
import * as categories from "../src/model/categories.ts";

const summary: Summary = assertSchema(
  JSON.parse(readFileSync(new URL("../data/summary.json", import.meta.url), "utf8")) as Summary,
);

const SURFACE_RGB = palette.hexToRgb(palette.SURFACE);

test("top-7 palette slots and reserved missing/other neutrals stay unchanged", () => {
  assert.equal(palette.CATEGORICAL.length, 7);
  assert.equal(palette.GLYPHS.length, 7);
  for (let slot = 0; slot < 7; slot += 1) {
    const sw = palette.swatch(slot);
    assert.equal(sw.color, palette.CATEGORICAL[slot]);
    assert.equal(sw.glyph, palette.GLYPHS[slot]);
  }
  const missing = palette.swatch(-1);
  assert.equal(missing.color, palette.MISSING_COLOR);
  assert.equal(missing.glyph, palette.MISSING_GLYPH);
  assert.equal(missing.filled, false);
});

test("Option C overflowSwatch clears solid/alpha-0.5 WCAG contrast and OKLab neutral separation across 2,000+ IDs", () => {
  const allSel = summary.selections.find((entry) => entry.id === "all");
  assert.ok(allSel, "all selection exists");

  const samples = new Set<string>([
    ...Object.keys(allSel.category_counts.vdpv_lineage_group ?? {}),
    ...Object.keys(allSel.category_counts.country ?? {}),
    ...Object.keys(allSel.category_counts.virus_type ?? {}),
    "A",
    "PV1-SYN-0",
    "PV2-NIE-ZAS-1",
    "PV3-GUF-2024-1",
  ]);
  for (let i = 0; samples.size < 2000; i += 1) {
    samples.add(`PV${(i % 3) + 1}-SYN-${String(i).padStart(4, "0")}`);
  }
  assert.ok(samples.size >= 2000);

  const glyphCounts = new Map<palette.Glyph, number>();
  const hueSectors = new Set<number>();
  let minSolid = Infinity;
  let minAlpha05 = Infinity;
  let minDeMissing = Infinity;
  let minDeOther = Infinity;

  for (const id of samples) {
    const sw = palette.overflowSwatch(id);
    const repeat = palette.overflowSwatch(id);
    assert.deepEqual(sw, repeat, `deterministic swatch for ${id}`);
    assert.match(sw.color, /^#[0-9a-f]{6}$/, `valid hex for ${id}: ${sw.color}`);
    assert.equal(sw.filled, true, `overflow glyph must be filled for ${id}`);
    assert.ok(
      palette.OVERFLOW_GLYPHS.includes(sw.glyph),
      `glyph ${sw.glyph} is an allowed filled glyph`,
    );
    glyphCounts.set(sw.glyph, (glyphCounts.get(sw.glyph) ?? 0) + 1);

    const rgb = palette.hexToRgb(sw.color);
    const solid = palette.wcagContrast(rgb, SURFACE_RGB);
    const alpha05 = palette.wcagContrast(palette.compositeAlpha05(rgb, SURFACE_RGB), SURFACE_RGB);
    const deMissing = palette.oklabDeltaE(sw.color, palette.MISSING_COLOR);
    const deOther = palette.oklabDeltaE(sw.color, palette.OTHER_COLOR);

    minSolid = Math.min(minSolid, solid);
    minAlpha05 = Math.min(minAlpha05, alpha05);
    minDeMissing = Math.min(minDeMissing, deMissing);
    minDeOther = Math.min(minDeOther, deOther);

    assert.ok(
      solid >= palette.OVERFLOW_MIN_SOLID_CONTRAST,
      `${id} (${sw.color}) solid contrast ${solid.toFixed(2)} < ${palette.OVERFLOW_MIN_SOLID_CONTRAST}`,
    );
    assert.ok(
      alpha05 >= palette.OVERFLOW_MIN_ALPHA05_CONTRAST,
      `${id} (${sw.color}) alpha-0.5 contrast ${alpha05.toFixed(2)} < ${palette.OVERFLOW_MIN_ALPHA05_CONTRAST}`,
    );
    assert.ok(
      deMissing >= palette.OVERFLOW_MIN_DELTA_E_MISSING,
      `${id} (${sw.color}) OKLab ΔE from MISSING ${deMissing.toFixed(2)} < ${palette.OVERFLOW_MIN_DELTA_E_MISSING}`,
    );
    assert.ok(
      deOther >= palette.OVERFLOW_MIN_DELTA_E_OTHER,
      `${id} (${sw.color}) OKLab ΔE from OTHER ${deOther.toFixed(2)} < ${palette.OVERFLOW_MIN_DELTA_E_OTHER}`,
    );

    const [, a, b] = palette.rgbToOklab(rgb);
    const deg = ((Math.atan2(b, a) * 180) / Math.PI + 360) % 360;
    hueSectors.add(Math.floor(deg / 30));
  }

  // Balanced glyph & hue spread across the 2,000 samples (no bit-sharing collapse).
  assert.equal(glyphCounts.size, palette.OVERFLOW_GLYPHS.length, "all 5 filled glyphs used");
  for (const [glyph, count] of glyphCounts) {
    assert.ok(count > 250, `glyph ${glyph} well-distributed (${count} of ${samples.size})`);
  }
  assert.equal(hueSectors.size, 12, "overflow hues span all 12 30-degree sectors");
  assert.ok(minSolid >= 4.5 && minAlpha05 >= 2.2 && minDeMissing >= 15 && minDeOther >= 12);
});

function syntheticRecords(values: Record<string, string[]>): Records {
  const n = Object.values(values)[0]?.length ?? 0;
  const table: RecordTable = {
    schema: 1,
    n,
    derived: [],
    accession: Array.from({ length: n }, (_, i) => `AA${String(i).padStart(6, "0")}`),
    manual_decision: [],
    columns: Object.fromEntries(
      Object.entries(values).map(([k, v]) => [k, { kind: "raw", values: v }]),
    ),
    labels: Object.fromEntries(Object.keys(values).map((k) => [k, k])),
  };
  return new Records(table);
}

test("recessive `not_applicable` on vdpv_lineage_group_status renders unfilled and does not consume a slot", () => {
  const trait = summary.traits.find((t) => t.id === "vdpv_lineage_group_status");
  assert.ok(trait, "vdpv_lineage_group_status trait declared");
  assert.deepEqual(trait.order, ["grouped", "singleton", "unresolved"]);
  assert.deepEqual(trait.recessive, ["not_applicable"]);

  const recs = syntheticRecords({
    vdpv_lineage_group_status: [
      "not_applicable",
      "not_applicable",
      "not_applicable",
      "grouped",
      "singleton",
      "unresolved",
    ],
  });
  const scale = categories.buildScale(summary, recs, trait, [0, 1, 2, 3, 4, 5]);
  assert.equal(scale.kind, "discrete");
  assert.equal(scale.slotOf.get("grouped"), 0);
  assert.equal(scale.slotOf.get("singleton"), 1);
  assert.equal(scale.slotOf.get("unresolved"), 2);
  assert.equal(scale.slotOf.has("not_applicable"), false);
  assert.equal(scale.recessiveCount, 3);
  assert.equal(scale.otherCount, 0);
  assert.equal(scale.overflowCategoryCount, 0);

  assert.equal(categories.colorOf(scale, recs, 0), palette.MISSING_COLOR);
  assert.equal(categories.glyphOf(scale, recs, 0), palette.MISSING_GLYPH);
  assert.equal(categories.colorOf(scale, recs, 3), palette.CATEGORICAL[0]);
  assert.equal(categories.isCohortHighlightable(scale, "not_applicable"), false);
  assert.equal(categories.isCohortHighlightable(scale, "grouped"), true);

  const legend = categories.legendEntries(scale);
  assert.deepEqual(
    legend.map((e) => [e.label, e.count, e.swatch.filled]),
    [
      ["grouped", 1, true],
      ["singleton", 1, true],
      ["unresolved", 1, true],
      ["not_applicable", 3, false],
    ],
  );
});

test("high-cardinality discrete scale uses Option C hashed hues past rank 7 and stabilizes slots via selection totals", () => {
  const trait: Trait = summary.traits.find((t) => t.id === "vdpv_lineage_group")!;
  assert.ok(trait);

  // Full selection totals: G1..G7 are top 7; G8 and G9 are overflow.
  const selectionTotals: Record<string, number> = {
    "PV2-TST-1": 100,
    "PV2-TST-2": 90,
    "PV2-TST-3": 80,
    "PV2-TST-4": 70,
    "PV2-TST-5": 60,
    "PV2-TST-6": 50,
    "PV2-TST-7": 40,
    "PV2-TST-8": 25,
    "PV2-TST-9": 10,
  };

  // Simulated 2,500-tip tree subset where overflow G8 happens to outnumber rank-7 G7 locally!
  const subsetValues = [
    "PV2-TST-1",
    "PV2-TST-2",
    "PV2-TST-3",
    "PV2-TST-4",
    "PV2-TST-5",
    "PV2-TST-6",
    "PV2-TST-7",
    "PV2-TST-8",
    "PV2-TST-8",
    "PV2-TST-8",
    "PV2-TST-9",
    "",
  ];
  const recs = syntheticRecords({ vdpv_lineage_group: subsetValues });
  const rows = subsetValues.map((_, i) => i);

  const scale = categories.buildScale(
    summary,
    recs,
    trait,
    rows,
    undefined,
    undefined,
    selectionTotals,
  );
  assert.equal(scale.kind, "discrete");

  // Selection-level totals lock G7 to slot 6 and keep G8 in overflow across chapters!
  assert.equal(scale.slotOf.get("PV2-TST-7"), 6);
  assert.equal(scale.slotOf.has("PV2-TST-8"), false);
  assert.equal(scale.slotOf.has("PV2-TST-9"), false);
  assert.equal(scale.overflowCategoryCount, 2);
  assert.equal(scale.otherCount, 4);
  assert.equal(scale.missingCount, 1);

  // Overflow marks receive deterministic hashed swatches, NOT flat OTHER_COLOR.
  const g8Swatch = palette.overflowSwatch("PV2-TST-8");
  assert.equal(categories.colorOf(scale, recs, 7), g8Swatch.color);
  assert.equal(categories.glyphOf(scale, recs, 7), g8Swatch.glyph);
  assert.notEqual(g8Swatch.color, palette.OTHER_COLOR);
  assert.equal(categories.colorOf(scale, recs, 11), palette.MISSING_COLOR);
  assert.equal(categories.glyphOf(scale, recs, 11), palette.MISSING_GLYPH);

  // Legend separates top 7, overflow summary (distinct count + record count), and blank.
  const legend = categories.legendEntries(scale);
  assert.equal(legend.length, 9);
  assert.equal(legend[7]!.label, "2 more categories (hashed hues)");
  assert.equal(legend[7]!.count, 4);
  assert.equal(legend[8]!.label, categories.MISSING);
  assert.equal(legend[8]!.count, 1);

  // Cohort summary reports filtered/in-frame count vs full selection total.
  const cohort = categories.describeCohort(scale, "PV2-TST-8", 3);
  assert.deepEqual(cohort, {
    traitLabel: "VDPV lineage group",
    value: "PV2-TST-8",
    shownCount: 3,
    selectionCount: 25,
  });
  assert.equal(categories.describeCohort(scale, "", 1), null);
  assert.throws(
    () => categories.describeCohort(scale, "PV2-TST-8", 26),
    /cohort count invariant violated/,
    "shownCount exceeding declared selection total fails loudly rather than clamping",
  );

  // Panel-scoped legend counts sum strictly to visible rows while keeping selection-wide slots.
  const narrowedRows = [6, 7, 8, 11]; // G7 (slot 6), G8 (overflow x2), blank
  const panelLegend = categories.panelLegendEntries(scale, recs, narrowedRows);
  assert.equal(panelLegend.overflowCategoryCount, 1);
  assert.equal(
    panelLegend.entries.reduce((sum, entry) => sum + entry.count, 0),
    narrowedRows.length,
    "panel legend counts sum exactly to visible panel rows",
  );
  assert.equal(panelLegend.entries[0]!.label, "PV2-TST-7");
  assert.equal(panelLegend.entries[0]!.slot, 6, "G7 retains selection-wide slot 6");
  assert.equal(panelLegend.entries[0]!.swatch.color, palette.CATEGORICAL[6]);
  assert.equal(panelLegend.entries[1]!.label, "1 more category (hashed hue)");
  assert.equal(panelLegend.entries[1]!.count, 2);
  assert.equal(panelLegend.entries[2]!.label, categories.MISSING);
  assert.equal(panelLegend.entries[2]!.count, 1);
});

test("centralized activeMark precedence prefers live hover over pin and restores pin on clear", () => {
  const hovered = { id: "hover" };
  const pinned = { id: "pin" };
  assert.equal(categories.activeMark(hovered, pinned), hovered);
  assert.equal(categories.activeMark(null, pinned), pinned);
  assert.equal(categories.activeMark(hovered, null), hovered);
  assert.equal(categories.activeMark(null, null), null);
});

test("reconcileMarks clears filtered-out inspected marks so the valid pinned cohort restores", () => {
  const recA = { record: 10 }; // e.g., provisional or engineered mark being keyboard-inspected
  const recB = { record: 20 }; // vouched non-engineered mark
  const recC = { record: 30 }; // vouched non-engineered pinned mark

  // Status filter removes recA; recB and recC remain visible.
  const afterStatusFilter = categories.reconcileMarks([recB, recC], recA, recC.record);
  assert.equal(afterStatusFilter.inspected, null, "filtered-out inspected mark is cleared");
  assert.equal(afterStatusFilter.held, recC, "surviving pinned mark stays held");
  assert.equal(
    categories.activeMark(afterStatusFilter.inspected, afterStatusFilter.held),
    recC,
    "active mark cleanly restores to pinned cohort",
  );

  // Engineered filter removes both recA and pinned recC; both clear cleanly.
  const afterEngFilter = categories.reconcileMarks([recB], recA, recC.record);
  assert.equal(afterEngFilter.inspected, null);
  assert.equal(afterEngFilter.held, null);

  // When inspected mark survives the filter, it remains active over the pin.
  const bothSurvive = categories.reconcileMarks([recA, recC], recA, recC.record);
  assert.equal(bothSurvive.inspected, recA);
  assert.equal(bothSurvive.held, recC);
  assert.equal(categories.activeMark(bothSurvive.inspected, bothSurvive.held), recA);
});

test("resolvePinRestore preserves alignment-only pins before and after Chapter 06 loads", () => {
  const recs = syntheticRecords({ vdpv_lineage_group: ["PV2-A", "PV2-B"] });
  assert.equal(recs.rowOf("AA000001"), 1);
  assert.equal(recs.rowOf("ZZ999999"), -1);

  // 1. No pin -> clear.
  assert.deepEqual(
    categories.resolvePinRestore({
      pinned: null,
      chapterHit: null,
      alignmentFresh: false,
      alignmentHit: null,
      knownRecord: -1,
    }),
    { kind: "clear" },
  );

  // 2. Alignment-only accession before Chapter 06 mounts -> defer (do NOT drop URL pin).
  assert.deepEqual(
    categories.resolvePinRestore({
      pinned: "AA000001",
      chapterHit: null,
      alignmentFresh: false,
      alignmentHit: null,
      knownRecord: recs.rowOf("AA000001"),
    }),
    { kind: "defer_to_alignment", record: 1 },
  );

  // 3. After Chapter 06 builds and confirms the row is visible -> restore alignment pin.
  assert.deepEqual(
    categories.resolvePinRestore({
      pinned: "AA000001",
      chapterHit: null,
      alignmentFresh: true,
      alignmentHit: { rasterRow: 42, record: 1 },
      knownRecord: recs.rowOf("AA000001"),
    }),
    { kind: "alignment", rasterRow: 42, record: 1 },
  );

  // 4. After Chapter 06 builds and confirms the row is filtered out -> drop pin cleanly.
  assert.deepEqual(
    categories.resolvePinRestore({
      pinned: "AA000001",
      chapterHit: null,
      alignmentFresh: true,
      alignmentHit: null,
      knownRecord: recs.rowOf("AA000001"),
    }),
    { kind: "drop" },
  );

  // 5. Unknown accession absent from records.json -> drop immediately without loading Chapter 06.
  assert.deepEqual(
    categories.resolvePinRestore({
      pinned: "ZZ999999",
      chapterHit: null,
      alignmentFresh: false,
      alignmentHit: null,
      knownRecord: recs.rowOf("ZZ999999"),
    }),
    { kind: "drop" },
  );

  // 6. Scatter/tree hit takes precedence even before Chapter 06 loads.
  const mark = { record: 0 };
  assert.deepEqual(
    categories.resolvePinRestore({
      pinned: "AA000000",
      chapterHit: { chapterId: "divergence", mark },
      alignmentFresh: false,
      alignmentHit: null,
      knownRecord: 0,
    }),
    { kind: "chapter", chapterId: "divergence", mark },
  );
});

test("paintPinned binds the Clear button after alignment-only pin restoration", async () => {
  // Verify the actual `paintPinned` + `applyAlignmentPin` declarations in `src/app.ts`
  // keep a live `[data-unpin]` click handler after `applyAlignmentPin` re-renders `#record-detail`.
  const ts = await import("typescript");
  const vm = await import("node:vm");
  const appSrc = readFileSync(new URL("../src/app.ts", import.meta.url), "utf8");
  const ast = ts.createSourceFile("app.ts", appSrc, ts.ScriptTarget.Latest, true);
  const extractFn = (name: string): string => {
    const node = ast.statements.find(
      (stmt) => ts.isFunctionDeclaration(stmt) && stmt.name?.text === name,
    );
    assert.ok(node, `expected function ${name} in src/app.ts`);
    return ts.transpileModule(node.getText(ast), {
      compilerOptions: { target: ts.ScriptTarget.ES2022, module: ts.ModuleKind.None },
    }).outputText;
  };

  let clearListeners: (() => void)[] = [];
  const detailNode = {
    querySelector(sel: string) {
      assert.equal(sel, "[data-unpin]");
      return {
        addEventListener(event: string, fn: () => void) {
          assert.equal(event, "click");
          clearListeners.push(fn);
        },
      };
    },
  };
  let hashWrites = 0;
  let cleared = 0;
  const chapterMap = new Map([
    [
      "divergence",
      {
        state: { region: "P1", visibleMarks: [], held: null, heldRecord: null },
        heldRecord: null,
      },
    ],
  ]);
  const ctx: Record<string, unknown> = {
    SPECS: [{ id: "divergence", title: "Divergence", measured: () => [] }],
    slot: (id: string) => chapterMap.get(id),
    summary: { regions: [], traits: [] },
    records: syntheticRecords({ vdpv_lineage_group: ["PV2-A", "PV2-B"] }),
    view: { pinned: "AA000001", trait: "vdpv_lineage_group" },
    chapters: chapterMap,
    alignmentState: { held: null, region: "P1", block: { rowForRecord: () => 42 } },
    alignmentHeld: null,
    chapter: {
      renderHighlight() {},
      currentSet: () => ({ marks: [] }),
      concordanceValue: () => null,
    },
    alignmentChapter: { renderHighlight() {}, measured: () => [] },
    byId(id: string) {
      assert.equal(id, "record-detail");
      return detailNode;
    },
    renderPinned(_recs: unknown, row: number | null) {
      // Simulate replacing `#record-detail` innerHTML on every renderPinned call.
      clearListeners = [];
      if (row === null) return;
    },
    paintInspection() {
      (ctx.paintPinned as () => void)();
    },
    refreshAlignmentReadout() {},
    writeHash() {
      hashWrites += 1;
    },
    clearAllPins() {
      cleared += 1;
      ctx.alignmentHeld = null;
    },
  };
  vm.createContext(ctx);
  vm.runInContext(extractFn("paintPinned"), ctx);
  vm.runInContext(extractFn("applyAlignmentPin"), ctx);

  (ctx.applyAlignmentPin as (rasterRow: number, record: number) => void)(42, 1);
  assert.equal(clearListeners.length, 1, "final paintPinned leaves exactly one live Clear handler");
  clearListeners[0]!();
  assert.equal((ctx.view as { pinned: string | null }).pinned, null);
  assert.equal(hashWrites, 1);
  assert.equal(cleared, 1);
});
