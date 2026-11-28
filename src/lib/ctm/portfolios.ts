// Délégations and designations of CTM elected members (table ctm_portfolios), read by hand from the Presidents' orders
// (pure, tested in portfolios.test.ts). The CTM publishes its orders online from 2023 only: a member with no délégation
// listed here may hold one from 2021 that is not online. Dates are shown as the orders state them (no clock: the pages
// are pre-rendered).

export type PortfolioKind = "delegation_fonction" | "interim" | "presidence_seance" | "designation";
export type PortfolioRow = {
  id: string; person_id: string; seat_id: string; kind: PortfolioKind; label_fr: string; competence_tags: string[];
  start_date: string; end_date: string | null; act_number: string; source_url: string; source_id: string; checked: boolean;
};

const KIND_ORDER: PortfolioKind[] = ["delegation_fonction", "designation", "interim", "presidence_seance"];

/** Orders of one President: 'PCE' (Conseil exécutif) or 'PAM' (Assemblée), from the order number. */
export function byPresident(rows: PortfolioRow[], president: "PCE" | "PAM"): PortfolioRow[] {
  return rows.filter((r) => r.act_number.includes(`-${president}-`));
}

/** Rows grouped by person, in the order of `personIds` first (e.g. the composition list), then the others by name.
 *  Within a person: délégations de fonction first, then designations, interim and chaired sittings; latest first. */
export function groupByPerson(rows: PortfolioRow[], personIds: string[], name: (personId: string) => string):
  { personId: string; rows: PortfolioRow[] }[] {
  const by = new Map<string, PortfolioRow[]>();
  for (const r of rows) by.set(r.person_id, [...(by.get(r.person_id) ?? []), r]);
  const rank = (id: string) => { const i = personIds.indexOf(id); return i < 0 ? personIds.length : i; };
  return [...by.entries()]
    .map(([personId, list]) => ({
      personId,
      rows: list.sort((a, b) => KIND_ORDER.indexOf(a.kind) - KIND_ORDER.indexOf(b.kind) || b.start_date.localeCompare(a.start_date)),
    }))
    .sort((a, b) => rank(a.personId) - rank(b.personId) || name(a.personId).localeCompare(name(b.personId), "fr"));
}

/** Members (person ids) with no open-ended délégation de fonction among the published orders. */
export function withoutStandingDelegation(personIds: string[], rows: PortfolioRow[]): string[] {
  const holders = new Set(rows.filter((r) => r.kind === "delegation_fonction" && r.end_date == null).map((r) => r.person_id));
  return personIds.filter((p) => !holders.has(p));
}
