// A catalog being opened, before the server has answered: its name from the home page's card and the tab's shape, so
// the click shows at once instead of an empty page.
import type { CatalogCard } from "../api/types";
import { Skel, SkelCards, SkelHead, SkelList } from "./Skeleton";
import "../rules/rules.css";

const cards = new Map<string, CatalogCard>();

/** The home page's cards, kept for the next click. */
export function rememberCards(list: CatalogCard[]): void {
  list.forEach((c) => { cards.set(c.catalog, c); cards.set(c.short, c); });
}

/** The catalog's name in the top bar until its own answer brings the rest (nothing on a first load by link). */
export function OpeningCrumb({ name }: { name: string | null }) {
  const card = name ? cards.get(name) : undefined;
  if (!card) return null;
  return (<><span className="sep">/</span>
    <span className="chip crumb-cat">{card.logo && <img src={card.logo} alt="" />}{card.name}</span></>);
}

export function OpeningTab() {
  return (
    <div className="rules-layout w4-rules" data-testid="opening">
      <aside className="col"><SkelList label="Opening the catalog" /></aside>
      <section className="col mid"><SkelHead /><SkelCards label="Loading rows" /></section>
      <section className="col"><div className="skel-head"><Skel w="40%" h={14} /></div></section>
    </div>
  );
}
