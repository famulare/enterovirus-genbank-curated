/** Tests for the DOM-free view state. Run with `node --run test` from site/. */

import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";

import { assertSchema, type Summary } from "../src/model/types.ts";
import { axis, zoomed } from "../src/model/panel.ts";
import { type Mark, markExtent } from "../src/model/mark.ts";
import {
  decode,
  defaultView,
  encode,
  parseRect,
  population,
  regionsFor,
  roundTrip,
  sameView,
  traitAfterSelectionChange,
} from "../src/model/view.ts";

/** The real built artifact, not a fixture — so a schema drift fails here too. */
const summary: Summary = assertSchema(
  JSON.parse(readFileSync(new URL("../data/summary.json", import.meta.url), "utf8")) as Summary,
);

test("summary declares the five selections the site is built around", () => {
  assert.deepEqual(
    summary.selections.map((entry) => entry.id),
    ["PV1", "PV2", "PV3", "NPEV", "all"],
  );
});

test("the default view is the PV1 capsid colored by classification", () => {
  const view = defaultView(summary);
  assert.equal(view.selection, "PV1");
  assert.equal(view.region, "P1");
  assert.equal(view.trait, "poliovirus_classification");
  assert.equal(view.pinned, null);
});

test("the default view opens on a square-root axis at full extent", () => {
  const view = defaultView(summary);
  assert.equal(view.scale, "sqrt");
  assert.equal(view.zoom, null);
});

test("a set handed to the alignment view round-trips through the URL", () => {
  const restrict = { from: "distance", rect: { x0: 0.0012, x1: 0.4, y0: 0, y1: 0.255 } };
  const back = decode(`#${encode({ ...defaultView(summary), restrict }, summary)}`, summary).view
    .restrict;
  assert.ok(back, "the handed-off set survives the round trip");
  assert.equal(back.from, "distance", "and remembers which chapter drew it");
  for (const key of ["x0", "x1", "y0", "y1"] as const) {
    assert.ok(Math.abs(back.rect[key] - restrict.rect[key]) < 1e-6, `${key} preserved`);
  }
});

test("a rectangle from a signed axis survives, which the retired zoom parser refused", () => {
  // Scaling coordinates are signed: 41% of PV1's P1 axis-1 values are negative, and 54%
  // in the 5'NCR. `parseZoom` rejected any negative component because the only range it
  // ever saw was a divergence axis, where a count cannot be below zero. A hand-off from
  // either scaling chapter — the case this control exists for — would have been dropped.
  for (const parts of [
    [-0.19, 0.28, -0.12, 0.09],
    [-0.5, -0.1, -0.4, -0.2],
  ]) {
    assert.ok(parseRect(parts), `${parts.join(",")} accepted`);
  }
  const decoded = decode("#restrict=distance,-0.19,0.28,-0.12,0.09", summary);
  assert.deepEqual(decoded.rejected, [], "and reaches the view unreported");
  assert.equal(decoded.view.restrict?.from, "distance");
});

test("a malformed, inverted or unattributed rectangle is rejected, not clamped", () => {
  for (const bad of [
    "distance,1,2,3",
    "distance,0,1,0,1,2",
    "distance,a,b,c,d",
    "distance,0.5,0.1,0,1",
    "distance,0,1,1,1",
    "0,1,0,1",
    "nonsense,0,1,0,1",
    "alignment,0,1,0,1",
  ]) {
    const decoded = decode(`#restrict=${bad}`, summary);
    assert.equal(decoded.view.restrict, null, `${bad} rejected`);
    assert.deepEqual(decoded.rejected, [`restrict=${bad}`], `${bad} reported`);
  }
});

test("an unknown row ordering is rejected", () => {
  assert.deepEqual(decode("#order=sideways", summary).rejected, ["order=sideways"]);
  assert.equal(decode("#order=coverage", summary).view.order, "coverage");
});

test("an unknown axis scale is rejected", () => {
  assert.deepEqual(decode("#scale=log", summary).rejected, ["scale=log"]);
  assert.equal(decode("#scale=linear", summary).view.scale, "linear");
});

test("the square-root axis keeps zero on the axis, is monotone, and spreads the low end", () => {
  const a = axis(0, 0.7, "sqrt");
  assert.equal(a.t(0), 0, "zero maps to the origin");
  assert.ok(Math.abs(a.t(0.7) - 1) < 1e-9, "the maximum maps to the far edge");
  assert.ok(a.t(0.01) > 4 * axis(0, 0.7, "linear").t(0.01), "low values gain room");
  let previous = -1;
  for (const v of [0, 0.001, 0.01, 0.1, 0.3, 0.7]) {
    const at = a.t(v);
    assert.ok(at > previous, `monotone at ${v}`);
    previous = at;
  }
});

test("every axis tick lands inside its own range, on both scales", () => {
  for (const scale of ["linear", "sqrt"] as const) {
    for (const [min, max] of [
      [0, 0.7],
      [0, 0.526],
      [0.0012, 0.4],
      [0, 1],
      [0.2, 0.21],
    ]) {
      const a = axis(min!, max!, scale);
      for (const tick of a.ticks) {
        assert.ok(
          tick >= a.min - 1e-9 && tick <= a.max + 1e-9,
          `${scale} [${min},${max}] tick ${tick} outside [${a.min},${a.max}]`,
        );
      }
    }
  }
});

test("square-root ticks stay legibly separated and never crowd zero", () => {
  const full = axis(0, 0.63, "sqrt");
  assert.ok(full.ticks.length >= 4 && full.ticks.length <= 12, `${full.ticks.length} ticks`);
  for (let i = 1; i < full.ticks.length; i += 1) {
    const gap = full.t(full.ticks[i]!) - full.t(full.ticks[i - 1]!);
    assert.ok(gap > 0.07, `gap ${gap.toFixed(4)} at ${full.ticks[i - 1]}..${full.ticks[i]}`);
  }
  assert.ok(full.ticks.every((t) => t === 0 || t >= 1e-4), "the full view drops the tiny ones");
  // Brushing into the corner must recover the fine ticks the full view thins away.
  const near = axis(0, 0.01, "sqrt");
  assert.ok(
    near.ticks.some((t) => t > 0 && t <= 0.002),
    `a range near zero keeps fine ticks: ${near.ticks.join(", ")}`,
  );
});

test("invert is the inverse of the axis transform", () => {
  for (const scale of ["linear", "sqrt"] as const) {
    const a = axis(0, 0.63, scale);
    for (const v of [0, 0.005, 0.05, 0.25, 0.63]) {
      assert.ok(Math.abs(a.invert(a.t(v)) - v) < 1e-9, `${scale} round-trips ${v}`);
    }
  }
});

test("the default view encodes to an empty hash", () => {
  assert.equal(encode(defaultView(summary), summary), "");
});

test("non-polio selections default to virus_type, because classification is empty there", () => {
  for (const id of ["NPEV", "all"]) {
    const selection = summary.selections.find((entry) => entry.id === id);
    assert.equal(selection?.default_trait, "virus_type", `${id} default trait`);
  }
});

test("encode and decode round-trip every reachable view", () => {
  for (const selection of summary.selections) {
    for (const region of summary.regions) {
      for (const trait of summary.traits) {
        for (const status of ["all", "vouched", "provisional"] as const) {
          const view = {
            selection: selection.id,
            region: region.id,
            trait: trait.id,
            status,
            engineered: false,
            pinned: "AY184219",
            scale: "linear" as const,
            order: "start" as const,
            zoom: null,
            restrict: {
              from: "divergence",
              rect: { x0: 0.01, x1: 0.4, y0: 0, y1: 0.25 },
            },
          };
          assert.ok(sameView(roundTrip(view, summary), view), `${selection.id}/${region.id}/${trait.id}`);
        }
      }
    }
  }
});

test("every parameter the encoder emits is accepted by the decoder", () => {
  // A name spelled one way in encode and another in the decoder's allowlist would
  // be applied AND reported rejected at the same time. This catches that.
  const view = {
    ...defaultView(summary),
    selection: "NPEV",
    region: "P2",
    trait: "species",
    status: "vouched" as const,
    engineered: false,
    pinned: "AY184219",
    scale: "linear" as const,
    order: "coverage" as const,
    restrict: { from: "phylogeny-nt", rect: { x0: 0.002, x1: 0.5, y0: 0.001, y1: 0.3 } },
  };
  const encoded = encode(view, summary);
  const emitted = encoded.split("&").map((pair) => pair.slice(0, pair.indexOf("=")));
  assert.deepEqual(
    emitted.sort(),
    ["color", "engineered", "order", "record", "region", "restrict", "scale", "sel", "status"],
    "every field is represented",
  );
  assert.deepEqual(decode(`#${encoded}`, summary).rejected, [], "and none is rejected");
});

test("unknown parameters are rejected and reported, never accepted", () => {
  const decoded = decode("#sel=PV9&region=nonsense&color=nope&status=maybe&engineered=x&junk=1", summary);
  assert.deepEqual(decoded.view, defaultView(summary));
  assert.deepEqual(decoded.rejected.sort(), [
    "color=nope",
    "engineered=x",
    "junk",
    "region=nonsense",
    "sel=PV9",
    "status=maybe",
  ]);
});

test("a malformed accession is rejected rather than pinned", () => {
  assert.deepEqual(decode("#record=../../etc/passwd", summary).rejected, ["record=../../etc/passwd"]);
  assert.equal(decode("#record=AY184219", summary).view.pinned, "AY184219");
});

test("an explicitly chosen trait survives a selection change", () => {
  // Someone comparing countries across serotypes should not have to re-pick country.
  for (const [from, to] of [["PV1", "PV2"], ["PV1", "NPEV"], ["NPEV", "PV3"], ["all", "PV1"]]) {
    assert.equal(
      traitAfterSelectionChange(summary, from!, to!, "country"),
      "country",
      `${from} -> ${to} keeps country`,
    );
  }
});

test("a trait left at the outgoing default moves to the incoming one", () => {
  // Untouched, so it follows the selection — which is what stops a move onto non-polio
  // from landing on a column that is empty for every non-polio record.
  assert.equal(
    traitAfterSelectionChange(summary, "PV1", "NPEV", "poliovirus_classification"),
    "virus_type",
  );
  assert.equal(
    traitAfterSelectionChange(summary, "NPEV", "PV1", "virus_type"),
    "poliovirus_classification",
  );
  // Between two poliovirus selections the default is the same, so nothing moves.
  assert.equal(
    traitAfterSelectionChange(summary, "PV1", "PV2", "poliovirus_classification"),
    "poliovirus_classification",
  );
});

test("changing selection resets the trait to that selection's default", () => {
  assert.equal(decode("#sel=NPEV", summary).view.trait, "virus_type");
  assert.equal(decode("#sel=PV2", summary).view.trait, "poliovirus_classification");
});

test("an explicit color survives a selection change in the same link", () => {
  assert.equal(decode("#sel=NPEV&color=species", summary).view.trait, "species");
});

test("a signed linear axis keeps the data's own limits and places ticks inside them", () => {
  // Embedding coordinates have no meaningful zero end, so the axis must not anchor at
  // zero the way a rate axis does.
  const a = axis(-0.42, 0.31, "linear");
  assert.ok(a.min < 0, `min stays negative (${a.min})`);
  assert.ok(a.max > 0, `max stays positive (${a.max})`);
  for (const tick of a.ticks) {
    assert.ok(tick >= a.min - 1e-9 && tick <= a.max + 1e-9, `tick ${tick} inside the range`);
  }
  assert.ok(a.ticks.some((t) => t < 0), "and negative ticks are labeled");
  assert.ok(Math.abs(a.invert(a.t(-0.2)) + 0.2) < 1e-9, "invert round-trips a negative value");
});

test("a square root continues through zero rather than clamping there", () => {
  const a = axis(-0.5, 0.31, "sqrt");
  assert.equal(a.min, -0.5, "the negative end is carried, not clamped away");
  for (const value of [-0.5, -0.1, 0, 0.1, 0.31]) {
    assert.ok(Number.isFinite(a.t(value)), `t(${value}) is finite`);
  }
  // Monotone across zero, or a mark's position would not order with its value.
  const positions = [-0.5, -0.1, 0, 0.1, 0.31].map(a.t);
  for (let i = 1; i < positions.length; i += 1) {
    assert.ok(positions[i]! > positions[i - 1]!, `t rises across zero at index ${i}`);
  }
  for (const value of [-0.5, -0.02, 0, 0.25]) {
    assert.ok(Math.abs(a.invert(a.t(value)) - value) < 1e-9, `invert round-trips ${value}`);
  }
});

test("a brush inside the jitter fringe cannot label an axis with a negative count", () => {
  // Reachable: the fringe is real screen space, so a reader can drag a box wholly inside
  // it. Before the far edge was pulled back to zero, that returned a panel whose only
  // tick read -2e-4 differences per codon.
  const inFringe = zoomed({ x0: -0.0002, x1: -0.00005, y0: -0.0003, y1: -0.0001 }, "sqrt");
  for (const a of [inFringe.x, inFringe.y]) {
    assert.equal(a.max, 0, "the far edge comes back to zero");
    for (const tick of a.ticks) assert.ok(tick >= 0, `tick ${tick} is not negative`);
  }
  // A brush anywhere real keeps exactly the edges the reader chose.
  const real = zoomed({ x0: 0.02, x1: 0.31, y0: 0.001, y1: 0.05 }, "sqrt");
  assert.equal(real.x.min, 0.02);
  assert.equal(real.x.max, 0.31);
  // And a linear axis is untouched, since a signed embedding coordinate is a real value.
  const signed = zoomed({ x0: -0.4, x1: -0.1, y0: -0.3, y1: -0.05 }, "linear");
  assert.equal(signed.x.max, -0.1, "a signed linear range keeps its negative edge");
});

test("a jittered zero stays on the panel instead of falling off its left edge", () => {
  // Divergence jitter nudges a record either way, so a record at exactly zero on one axis
  // lands below zero half the time — 460 of PV1's 3,732 polyprotein records. Clamping the
  // axis at zero silently dropped every one of them, and they are the least-diverged
  // sequences on the figure.
  const at = (x: number, y: number): Mark => ({ record: 0, x, y, weight: 1, flagged: false });
  const marks = [at(-0.00011, 0.02), at(0, -0.0003), at(0.31, 0.42)];
  const frame = markExtent(marks, "sqrt", axis);
  for (const mark of marks) {
    assert.ok(
      mark.x >= frame.x.min && mark.y >= frame.y.min,
      `(${mark.x}, ${mark.y}) is inside the frame`,
    );
  }
  // Only just past the data: a symmetric pad would open a stretch of axis that no real
  // value can occupy.
  assert.ok(frame.x.min < 0 && frame.x.min > -0.001, `x.min ${frame.x.min} is barely negative`);
  assert.equal(markExtent([at(0.1, 0.2)], "sqrt", axis).x.min, 0, "an all-positive set still anchors at zero");
});

test("divergence offers coding regions only; distance adds both non-coding regions", () => {
  assert.deepEqual(
    regionsFor(summary, "divergence").map((region) => region.id),
    ["P1", "P2", "P3", "polyprotein"],
  );
  assert.deepEqual(
    regionsFor(summary, "distance").map((region) => region.id),
    ["5NCR", "P1", "P2", "P3", "3NCR"],
  );
});

// "P1 is fully populated in every selection, because typing requires a capsid" was true while
// membership was evidence-gated: 2.4.1's PV1 alignment held 3,732 rows and all 3,732 had P1.
// Release 4.0.0 types from the organism name instead (R-TYPE-2), so a deposit named
// "Poliovirus 1" joins PV1 whether or not it carries a capsid — and 714 of PV1's 4,337 rows now
// have no P1, against 717 rows the 4.0.0 population added. The premise changed; the claim worth
// keeping is what P1 coverage is *for*, which is that it dominates the other coding regions.
test("P1 remains by far the best-populated coding region in every selection", () => {
  for (const selection of summary.selections) {
    const view = { ...defaultView(summary), selection: selection.id };
    const p1 = population(summary, { ...view, region: "P1" });
    for (const region of ["P2", "P3"]) {
      const other = population(summary, { ...view, region });
      assert.ok(
        p1.n > other.n * 1.5,
        `${selection.id}: P1 holds ${p1.n} rows, ${region} holds ${other.n}`,
      );
    }
  }
});

test("P1 coverage per selection is pinned, so a population change cannot pass unnoticed", () => {
  // PV1 is the lowest and that is the name-derived-typing effect stated above, not a build defect:
  // the serotype files admit fragments 2.4.1's evidence gate excluded.
  //
  // NPEV 12968 -> 12085 and all 22198 -> 20836 on 2026-08-18, the first site build since the
  // alignment indel repairs were promoted. Those records are 5'UTR amplicons: they carry no capsid
  // sequence at all, and they were counted as covering VP1 only because the old segmentation handed
  // every one of them a spurious ORF in the CDS block. The drops are bounded by, and explained by,
  // the records that now have no CDS row at all: NPEV loses 883 against 922 such records (887
  // `noncoding` plus 35 `none`), and `all` loses 1,362 against 1,494. So this is the pin becoming
  // true rather than coverage being lost.
  //
  // PV1, PV2 and PV3 are the control and did not move, which is what says the drop is the 5'UTR
  // population leaving and not a population change: those three files are dominated by records whose
  // CDS is annotated, so almost nothing in them was relying on an inferred ORF to reach P1.
  //
  // NPEV 12085 -> 12082 and all 20836 -> 20832 on 2026-11-19, the first site build after 5.3.0
  // rebuilt `EV_unified` and `NPEV_unified`. Four records leave P1 in `all`: `AY962577`,
  // `JN393203`, `AY942641` and `DQ370161`. The committed EV placed all four inside VP1; the
  // rebuild places them in 3A-3D, which is where the unchanged `PV1_unified` file puts the two PV1
  // records and where their same-type peers sit for the other two. `AY942641` and `DQ370161` are
  // the two NPEV loses. `M30219` is the third: 60 nt that counted as P1 coverage and is now a
  // poliovirus row, so it leaves NPEV and stays in `all`. The rebuild moved 21 other rows by more
  // than 60 nt, some to better placements and some to worse (docs/reproducibility.md lists them),
  // and none of those changes this count.
  // PV1 3619 -> 3711 (+92), PV2 3435 -> 3580 (+145), PV3 1367 -> 1454 (+87), NPEV 12082 -> 12084
  // and all 20832 -> 20837 on 2026-11-20 (release 5.4.0). R-TYPE-2 1.1.0 consumes
  // R-MEMBERSHIP-AA-1's poliovirus capsid-AA serotype band (>=50 capsid codons, <8.0% AA
  // distance), restoring 324 capsid-bearing poliovirus records from blank `virus_type` into
  // `PV1_unified` (+92), `PV2_unified` (+145) and `PV3_unified` (+87); every one of the 324 spans
  // P1 by construction, so P1 coverage in the three serotype selections rises by the exact row-set
  // delta (+92/+145/+87).
  const expected: Record<string, number> = {
    PV1: 3711, PV2: 3580, PV3: 1454, NPEV: 12084, all: 20837,
  };
  for (const [selection, n] of Object.entries(expected)) {
    assert.equal(
      population(summary, { ...defaultView(summary), selection, region: "P1" }).n,
      n,
      `${selection} P1`,
    );
  }
});

test("population counts match the release figures established during investigation", () => {
  // Re-measured against release 5.0.0's alignments, and updated for 5.4.0 (2026-11-20) when 324
  // capsid-bearing poliovirus records returned from blank `virus_type` to `PV1_unified` (+92),
  // `PV2_unified` (+145) and `PV3_unified` (+87). All 324 cover P1 (+92/+145/+87), and the
  // full-genome subsets (CAVA patent genomes, cVDPV/VDPV/wild/Sabin full genomes) add +28/+31/+34
  // to P2 and +22/+30/+33 to P3.
  const expected: Record<string, Record<string, number>> = {
    PV1: { P1: 3711, P2: 879, P3: 764 },
    PV2: { P1: 3580, P2: 1423, P3: 1400 },
    PV3: { P1: 1454, P2: 524, P3: 443 },
  };
  for (const [selection, regions] of Object.entries(expected)) {
    for (const [region, n] of Object.entries(regions)) {
      assert.equal(
        population(summary, { ...defaultView(summary), selection, region }).n,
        n,
        `${selection} ${region}`,
      );
    }
  }
});

test("the 3'NCR carries a lower coverage threshold than every other region", () => {
  const three = summary.regions.find((region) => region.id === "3NCR");
  assert.equal(three?.min_nt, 30);
  for (const region of summary.regions) {
    if (region.id !== "3NCR") assert.equal(region.min_nt, 50, region.id);
  }
});

test("VDPV lineage group and status traits are declared, selection-tallied, and URL round-trip cleanly", () => {
  const groupTrait = summary.traits.find((trait) => trait.id === "vdpv_lineage_group");
  const statusTrait = summary.traits.find((trait) => trait.id === "vdpv_lineage_group_status");
  assert.ok(groupTrait, "vdpv_lineage_group trait present");
  assert.ok(statusTrait, "vdpv_lineage_group_status trait present");
  assert.equal(groupTrait.n_distinct, 357);
  assert.equal(groupTrait.n_present, 2744);
  assert.deepEqual(statusTrait.order, ["grouped", "singleton", "unresolved"]);
  assert.deepEqual(statusTrait.recessive, ["not_applicable"]);

  const allSel = summary.selections.find((entry) => entry.id === "all");
  assert.ok(allSel?.category_counts.vdpv_lineage_group, "selection-level lineage counts emitted");
  assert.equal(Object.keys(allSel.category_counts.vdpv_lineage_group).length, 357);
  assert.deepEqual(allSel.category_counts.vdpv_lineage_group_status, {
    grouped: 2524,
    not_applicable: 21553,
    singleton: 220,
    unresolved: 8,
  });

  for (const color of ["vdpv_lineage_group", "vdpv_lineage_group_status"]) {
    const decoded = decode(`#sel=PV2&color=${color}`, summary);
    assert.deepEqual(decoded.rejected, [], `${color} accepted`);
    assert.equal(decoded.view.selection, "PV2");
    assert.equal(decoded.view.trait, color);
    assert.ok(sameView(roundTrip(decoded.view, summary), decoded.view), `${color} round-trips`);
  }
});
