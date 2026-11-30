import { describe, expect, it } from "vitest";
import type { Overlay, RuleDetail } from "../api/types";
import type { RowX } from "./api";
import { pageHighlights, type HighlightInput } from "./highlights";

const ov: Overlay = { blocks: [{ occurrence_key: "k1", css_path: "html > body > main", n: 1, record_external_identifier: null },
  { occurrence_key: "k2", css_path: "html > body > aside", n: 2, record_external_identifier: null }], marks: [] };

function input(kind: RuleDetail["kind"], repeat: boolean): HighlightInput {
  const detail = { kind, rule_id: "r", definition: repeat ? { repeat: true } : {} } as unknown as RuleDetail;
  const row = { page_stem: "p", occurrence_key: "k1", state: null, comments: [] } as unknown as RowX;
  return { row, rows: [row], detail, active: "p", ov, captures: [], draft: null, missing: [], listRule: false, objAdd: null,
    objFix: null, onPage: false };
}

describe("pageHighlights: whole records", () => {
  it("a page rule's box is a whole record: the pane lands on its title", () => {
    const { highlights, focusId } = pageHighlights(input("page", false));
    expect(focusId).toBe("k1");
    expect(highlights.filter((h) => h.kind === "block").map((h) => h.record)).toEqual([true, true]);
  });

  it("so is a locator's one record per page; a locator's several courses per page are not", () => {
    expect(pageHighlights(input("locator", false)).highlights[0].record).toBe(true);
    expect(pageHighlights(input("locator", true)).highlights[0].record).toBeUndefined();
  });
});
