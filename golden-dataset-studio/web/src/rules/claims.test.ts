import { describe, expect, it } from "vitest";
import { statusWords } from "./claims";
import { CREDENTIAL_TYPE_LABELS, storedAs } from "./credentialTypes";
describe("Credential Type values", () => {
  it("show by their CTDL label, with the stored id in the tooltip; other values as stored", () => {
    expect(statusWords("found", "ceterms:DoctoralDegree")).toBe("Doctoral Degree");
    expect(statusWords("found", "ceterms:Certificate")).toBe("Certificate");
    expect(storedAs("ceterms:DoctoralDegree")).toBe("Stored as ceterms:DoctoralDegree");
    expect(statusWords("found", "Accountancy, M.Acc.")).toBe("Accountancy, M.Acc.");
    expect(storedAs("Accountancy, M.Acc.")).toBe("");
    expect(Object.keys(CREDENTIAL_TYPE_LABELS)).toHaveLength(48);
  });
});
