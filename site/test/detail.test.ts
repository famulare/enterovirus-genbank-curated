import { fileURLToPath } from "node:url";
import assert from "node:assert/strict";
import { test } from "node:test";
import { build } from "esbuild";
import { Records } from "../src/model/records.ts";

// Bundle the renderer in memory so its browser .js imports resolve to TypeScript.
test("the inspector selects the published version, with an accession fallback", async () => {
  const result = await build({
    entryPoints: [fileURLToPath(new URL("../src/ui/detail.ts", import.meta.url))],
    bundle: true, format: "esm", write: false,
  });
  const source = Buffer.from(result.outputFiles[0]!.contents).toString("base64");
  const { renderPinned } = await import("data:text/javascript;base64," + source);
  const target = { dataset: {}, innerHTML: "" };
  const previous = Object.getOwnPropertyDescriptor(globalThis, "document");
  Object.defineProperty(globalThis, "document", {
    configurable: true,
    value: { getElementById: (id: string) => id === "record-detail" ? target : null },
  });
  try {
    for (const version of ["EXAMPLE.2", "", undefined]) {
      const records = new Records({
        schema: 1, n: 1, accession: ["EXAMPLE"], labels: {}, derived: [], manual_decision: [],
        columns: version === undefined ? {} : { version: { kind: "raw", values: [version] } },
      });
      renderPinned(records, 0, [], []);
      assert.ok(target.innerHTML.includes(
        `href="https://www.ncbi.nlm.nih.gov/nuccore/${version || "EXAMPLE"}"`,
      ));
    }
  } finally {
    if (previous) Object.defineProperty(globalThis, "document", previous);
    else Reflect.deleteProperty(globalThis, "document");
  }
});
