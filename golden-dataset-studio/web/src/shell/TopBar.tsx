// Top bar on every screen (spec §7): Studio name, catalog, the class menu (LearningProgram spec, item 11), the five tabs,
// the reviewer's first name (picked once on the "Who are you?" screen; role on hover) and "Show the tour".
import type { CatalogDetail } from "../api/types";
import { ROLE_LABEL, useReviewer, useRole } from "./reviewer";
import { ClassMenu } from "./ClassMenu";
import { OpeningCrumb } from "./Opening";
import { href, TAB_LABEL, TABS, type ClassSel, type Tab } from "./router";
import { fmtDate } from "./ui";

export function TopBar({ catalog, opening = null, tab, cls = "course", onTour }: {
  /** the catalog in the address, shown by name until `catalog` lands */
  opening?: string | null;
  catalog: CatalogDetail | null; tab: Tab | null; cls?: ClassSel; onTour?: () => void;
}) {
  return (
    <header className="topbar">
      <Brand />
      <nav className="crumbs" data-tour="crumbs">
        {catalog ? <Crumbs catalog={catalog} cls={cls} tab={tab} /> : <OpeningCrumb name={opening} />}
      </nav>
      <nav className="tabs" data-tour="tabs">{catalog && <TabLinks catalog={catalog} cls={cls} tab={tab} />}</nav>
      <Who onTour={catalog ? onTour : undefined} />
    </header>
  );
}

function TabLinks({ catalog, cls, tab }: { catalog: CatalogDetail; cls: ClassSel; tab: Tab | null }) {
  return (<>
    {TABS.map((t) => (
      <a key={t} href={href(catalog.short, t, null, {}, cls)} className={t === tab ? "on" : ""} data-tab={t}>
        {TAB_LABEL[t]}
      </a>
    ))}
  </>);
}

function Brand() {
  return (
    <a className="brand" href="#/">
      <svg width="22" height="22" viewBox="0 0 24 24" fill="none" aria-hidden="true">
        <path d="M12 2.5 21 7l-9 4.5L3 7l9-4.5Z" fill="#c9a227" />
        <path d="m3 12 9 4.5 9-4.5" stroke="#8a6d12" strokeWidth="1.8" strokeLinejoin="round" />
        <path d="m3 16.5 9 4.5 9-4.5" stroke="#8a6d12" strokeWidth="1.8" strokeLinejoin="round" opacity=".55" />
      </svg>
      <span className="brand-name">Golden Dataset Studio</span>
    </a>
  );
}

function Crumbs({ catalog, cls, tab }: { catalog: CatalogDetail; cls: ClassSel; tab: Tab | null }) {
  return (
    <>
      <span className="sep">/</span>
      <a href="#/" className="chip crumb-cat" style={{ textDecoration: "none" }}
        title={`pages from ${fmtDate(catalog.crawl)} · latest ruleset v${catalog.ruleset_version}`}>
        {catalog.logo && <img src={catalog.logo} alt="" />}{catalog.name}
      </a>
      <span className="sep">/</span>
      <ClassMenu catalog={catalog} cls={cls} tab={tab ?? "rules"} />
    </>
  );
}

function Who({ onTour }: { onTour?: () => void }) {
  const me = useReviewer();
  const role = useRole();
  return (
    <div className="who">
      {me && <span className="who-l" title={role ? `${me} · ${ROLE_LABEL[role]}` : me}>
        <span className="who-name">{me.split(" ")[0]}</span></span>}
      {onTour && <button className="btn tour-btn" onClick={onTour} data-tour="tour-button">Show the tour</button>}
    </div>
  );
}
