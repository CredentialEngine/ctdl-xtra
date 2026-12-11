// Pure helpers of the Records tab (spec §7.3): one course, every property as a card.
import type { CourseDetail, CourseProperty } from "../api/types";
import { BY_ENGINEERS, BY_EXPERTS, BY_NOBODY, BY_WAITING } from "../rules/logic";

export interface CardValue extends CourseProperty {
  occurrence_key: string; page_stem: string; page_title: string | null; url: string; on_course_page: boolean;
}
export interface Card { n: number; property: string; ctdl_property: string | null; values: CardValue[] }

/** Group a course's values by property across its occurrences (course page first), numbered in order. */
export function groupCards(d: CourseDetail): Card[] {
  const by = new Map<string, Card>();
  for (const o of d.occurrences) {
    for (const f of o.properties) cardFor(by, f).values.push(cardValue(f, o));
  }
  const cards = [...by.values()];
  cards.forEach((c, i) => { c.n = i + 1; });
  return cards;
}

function cardFor(by: Map<string, Card>, f: CourseProperty): Card {
  const property = f.property_label ?? f.rule_id;
  if (!by.has(property)) by.set(property, { n: 0, property, ctdl_property: f.ctdl_property, values: [] });
  return by.get(property)!;
}

function cardValue(f: CourseProperty, o: CourseDetail["occurrences"][number]): CardValue {
  return { ...f, occurrence_key: o.occurrence_key, page_stem: o.page_stem, page_title: o.page_title,
           url: o.url, on_course_page: o.locator_rule_id === "locator-course-page" };
}

/** "Found on 2 pages: its course page and 1 program page that lists it". */
export function foundOn(d: CourseDetail): string {
  const pages = new Map<string, boolean>();
  for (const o of d.occurrences) pages.set(o.page_stem, (pages.get(o.page_stem) ?? false) || o.locator_rule_id === "locator-course-page");
  const n = pages.size;
  const course = [...pages.values()].filter(Boolean).length;
  const prog = n - course;
  const parts: string[] = [];
  if (course) parts.push(course === 1 ? "its course page" : `${course} course pages`);
  if (prog) parts.push(`${prog} program page${prog > 1 ? "s" : ""} that list${prog > 1 ? "" : "s"} it`);
  return `Found on ${n} page${n === 1 ? "" : "s"}: ${parts.join(" and ")}`;
}

/** The heading: "GEOG 222 · Cartography for Geographic Information Science (GIS)". */
/** A record's heading: a course's code and name; another class's record by its name (approved item 16). */
export function recordHeading(cards: Card[], recordKey: string, cls: string = "course"): string {
  if (cls === "course") return courseHeading(cards, recordKey);
  return cards.find((c) => c.ctdl_property === "ceterms:name" || c.ctdl_property === "ceasn:name")?.values.find((v) => v.value)?.value ?? recordKey;
}

export function courseHeading(cards: Card[], recordKey: string): string {
  const val = (prop: string) => cards.find((c) => c.ctdl_property === prop)?.values.find((v) => v.value)?.value ?? null;
  const code = val("ceterms:codedNotation") ?? recordKey;
  const name = val("ceterms:name");
  return name ? `${code} · ${name}` : code;
}

export const valueKey = (v: { rule_id: string; occurrence_key: string }) => `${v.rule_id}|${v.occurrence_key}`;

/** "Annotated by" on a course (Evals spec §6.8): the cards with a value the filter picks come first, the rest fold away
 * (`folded`). No filter, or "Not annotated yet": nothing folds. */
export function splitCards(cards: Card[], by: string | null): { mine: Card[]; folded: Card[] } {
  if (!by || by === BY_NOBODY) return { mine: cards, folded: [] };
  const role = by === BY_EXPERTS ? "sme" : by === BY_ENGINEERS ? "engineer" : null;
  const picked = (v: CardValue) => (by === BY_WAITING ? !!v.engineer_checked
    : role ? Object.values(v.annotators ?? {}).some((a) => a.role === role) : !!v.annotators?.[by]);
  return { mine: cards.filter((c) => c.values.some(picked)), folded: cards.filter((c) => !c.values.some(picked)) };
}

/** "4 properties Jared Diener didn't annotate". */
export function foldLine(n: number, by: string): string {
  const props = `${n} ${n === 1 ? "property" : "properties"}`;
  if (by === BY_WAITING) return `${props} not waiting for an expert`;
  if (by === BY_EXPERTS) return `${props} no subject matter expert annotated`;
  if (by === BY_ENGINEERS) return `${props} no engineer annotated`;
  return `${props} ${by} didn't annotate`;
}
