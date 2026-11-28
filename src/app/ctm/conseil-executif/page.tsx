import type { Metadata } from "next";
import Link from "next/link";
import { CardHeader, CardShell, FactBlock, MissingInfo, RightOfReply } from "@/components/card/Card";
import { Portrait } from "@/components/card/Portrait";
import { MemberItem } from "@/components/ctm/People";
import { Departures, PortfolioBlock } from "@/components/ctm/Portfolios";
import { getSources } from "@/lib/core/data";
import { date } from "@/lib/core/format";
import { getActs, getListMembers, getLists, getMandates, getPortfolios, getSections } from "@/lib/ctm/data";
import { ActsSummary } from "@/components/ctm/Acts";
import { departures, displayName, EXECUTIF, inBothBodies, members, oddDates, roleLabel, T2021 } from "@/lib/ctm/people";
import { byPresident, groupByPerson, withoutStandingDelegation } from "@/lib/ctm/portfolios";
import { ctm } from "@/i18n";

export const metadata: Metadata = { title: ctm.executifTitle.fr };

// Conseil exécutif: RNE lists only part of it; the other members come from the HATVP declarations and are marked
// "non vérifié" until the election délibération is archived (JM, 5 Nov 2026). Replacements come from the délibérations
// (data/ctm/composition.yaml). Portfolios: délégations and designations read from the President's orders, online from
// 2023; members with no standing délégation are named in MissingInfo (JM, 28 Nov 2026).
export default async function ExecutifPage() {
  const [mandates, sections, listMembers, lists, sources, acts, portfolios] = await Promise.all([
    getMandates(), getSections(), getListMembers(), getLists(), getSources(), getActs(), getPortfolios()]);
  const list = members(mandates, sections, listMembers, lists, T2021, EXECUTIF);
  const left = departures(mandates, T2021, EXECUTIF);
  // Name and current function of anyone named in an order (Exécutif or Assemblée), from the 2021-2028 mandates.
  const current = mandates.filter((m) => m.term_id === T2021 && m.end_date == null);
  const person = new Map<string, (typeof current)[number]>();
  for (const m of current) if (!person.has(m.person_id) || person.get(m.person_id)!.seat_id.endsWith(":conseiller")) person.set(m.person_id, m);
  const name = (id: string) => { const m = person.get(id); return m ? displayName(m.persons) : id.split(":").slice(1).reverse().join(" "); };
  const role = (id: string) => { const m = person.get(id); return m ? roleLabel(m.seat_id, m.persons.sex) : null; };
  const orders = byPresident(portfolios, "PCE");
  const groups = groupByPerson(orders, list.map((m) => m.personId), name);
  const noDelegation = withoutStandingDelegation(list.filter((m) => m.role === "conseiller-executif").map((m) => m.personId), orders);
  const president = list.find((m) => m.role === "president");
  const fromRne = list.filter((m) => m.sourceId === "ctm:rne-membres-assemblees").length;
  const both = inBothBodies(mandates, T2021);
  const src = (ids: string[]) => [...new Set(ids)].map((id) => sources.get(id)).filter((s) => s != null);

  const missing = [
    ctm.missingExecutiveSource.fr.replace("{n}", String(fromRne)),
    ...(both.length ? [ctm.missingBoth.fr.replace("{names}", both.join(", "))] : []),
    ...oddDates(list).map((m) => `${m.name} : ${ctm.oddDate.fr} (${date(m.functionStart ?? m.start)}).`),
    ...(noDelegation.length ? [ctm.missingPortfolios.fr.replace("{names}", noDelegation.map(name).join(", "))] : []),
  ];

  return (
    <CardShell
      header={
        <CardHeader
          portrait={<Portrait name="Conseil exécutif" removalSubject="Conseil exécutif de Martinique" />}
          title={<>{ctm.executifTitle.fr}{ctm.headerExecutif.kr && <span className="block text-base font-normal text-slate-400">{ctm.headerExecutif.kr}</span>}</>}
          facts={[
            { label: ctm.executifPresident.fr, value: president
              ? <>{president.name}{president.functionStart && <span className="font-normal text-slate-400"> · {date(president.functionStart)}</span>}</> : "—" },
            { label: ctm.executifMembers.fr, value: String(list.length) },
          ]}
          note={<>{ctm.executifIntro.fr} <Link href="/ctm" className="underline">← {ctm.cardTitle.fr}</Link></>}
        />
      }
      rightOfReply={<RightOfReply text={ctm.rightOfReplyExecutif.fr} subject="Droit de réponse — Conseil exécutif de Martinique" />}
    >
      <MissingInfo items={missing} />
      <FactBlock title={ctm.executifCompositionTitle.fr} sources={src(list.map((m) => m.sourceId))} year="2021-2028">
        <ul className="mt-2 divide-y divide-slate-100">{list.map((m) => <MemberItem key={m.personId} m={m} />)}</ul>
      </FactBlock>
      <PortfolioBlock title={ctm.portfoliosTitle.fr} groups={groups} name={name} role={role}
                      sources={src(orders.map((r) => r.source_id))} />
      <Departures list={left} sources={src(left.map((d) => d.sourceId))} />
      <ActsSummary title={ctm.actsExecutifTitle.fr} body="conseil_executif" acts={acts}
                   sources={src(acts.filter((a) => a.body === "conseil_executif").map((a) => a.source_id))} />
    </CardShell>
  );
}
