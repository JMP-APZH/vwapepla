import { FactBlock } from "@/components/card/Card";
import type { Source } from "@/lib/core/data";
import { date } from "@/lib/core/format";
import type { Departure } from "@/lib/ctm/people";
import type { PortfolioRow } from "@/lib/ctm/portfolios";
import { ctm } from "@/i18n";

const KIND = {
  delegation_fonction: ctm.portfolioKind_delegation_fonction.fr,
  designation: ctm.portfolioKind_designation.fr,
  interim: ctm.portfolioKind_interim.fr,
  presidence_seance: ctm.portfolioKind_presidence_seance.fr,
} as const;

function when(r: PortfolioRow): string {
  if (r.end_date == null) return ctm.portfolioSince.fr.replace("{date}", date(r.start_date));
  if (r.end_date === r.start_date) return ctm.portfolioOn.fr.replace("{date}", date(r.start_date));
  return ctm.portfolioFromTo.fr.replace("{from}", date(r.start_date)).replace("{to}", date(r.end_date));
}

/** Délégations and designations per person, in the order's own words, each linked to its order on the CTM's site. */
export function PortfolioBlock({ title, groups, name, role, sources }: {
  title: string; groups: { personId: string; rows: PortfolioRow[] }[];
  name: (personId: string) => string; role: (personId: string) => string | null; sources: Source[];
}) {
  const years = groups.flatMap((g) => g.rows.map((r) => r.start_date.slice(0, 4))).sort();
  return (
    <FactBlock title={title} sources={sources} year={years.length ? `${years[0]}-${years.at(-1)}` : ""}>
      <p className="mt-1 text-sm text-slate-600">{ctm.portfoliosIntro.fr}</p>
      <ul className="mt-2 divide-y divide-slate-100">
        {groups.map((g) => (
          <li key={g.personId} className="py-2 text-sm">
            <span className="font-medium">{name(g.personId)}</span>
            {role(g.personId) && <span className="text-slate-600"> · {role(g.personId)}</span>}
            <ul className="mt-1 space-y-1">
              {g.rows.map((r) => (
                <li key={r.id}>
                  <span className="text-slate-500">{KIND[r.kind]} : </span>{r.label_fr}
                  <span className="block text-xs text-slate-500">
                    {when(r)} ·{" "}
                    <a href={r.source_url} className="underline" target="_blank" rel="noopener noreferrer">
                      {ctm.portfolioOrder.fr.replace("{n}", r.act_number)}
                    </a>
                    {!r.checked && <span className="text-amber-800"> · {ctm.portfolioToCheck.fr}</span>}
                  </span>
                </li>
              ))}
            </ul>
          </li>
        ))}
      </ul>
    </FactBlock>
  );
}

/** Members who left a body during the term (resignation, death), with the délibération that records it. */
export function Departures({ list, sources }: { list: Departure[]; sources: Source[] }) {
  if (!list.length) return null;
  return (
    <FactBlock title={ctm.departuresTitle.fr} sources={sources} year={list.map((d) => d.end.slice(0, 4)).sort()[0]}>
      <ul className="mt-2 divide-y divide-slate-100">
        {list.map((d) => (
          <li key={`${d.personId}:${d.end}`} className="py-1.5 text-sm">
            <span className="font-medium">{d.name}</span>
            <span className="block text-xs text-slate-500">
              {ctm.departureLine.fr.replace("{role}", d.roleLabel).replace("{from}", date(d.start)).replace("{to}", date(d.end))}
            </span>
          </li>
        ))}
      </ul>
    </FactBlock>
  );
}
