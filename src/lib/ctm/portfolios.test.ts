import { describe, expect, it } from "vitest";
import { byPresident, groupByPerson, withoutStandingDelegation, type PortfolioRow } from "./portfolios";

const row = (act: string, person: string, kind: PortfolioRow["kind"], start: string, end: string | null = null): PortfolioRow => ({
  id: `${act}:${person}`, person_id: person, seat_id: "ctm-conseil-executif:conseiller-executif", kind, label_fr: act,
  competence_tags: [], start_date: start, end_date: end, act_number: act, source_url: `https://x/${act}`,
  source_id: `ctm:ctm-arrete-${act.toLowerCase()}`, checked: false,
});

describe("portfolios", () => {
  const rows = [
    row("25-PCE-325", "ctm:ODONNAT:Fernand", "delegation_fonction", "2025-03-20"),
    row("26-PCE-847", "ctm:ODONNAT:Fernand", "presidence_seance", "2026-07-22", "2026-07-22"),
    row("26-PCE-1008", "ctm:ODONNAT:Fernand", "designation", "2026-08-21"),
    row("25-PCE-1374", "ctm:RENE-CORAIL:Arnaud", "delegation_fonction", "2025-11-12", "2025-12-31"),
    row("26-PCE-827", "ctm:VENTADOUR:Alexandre", "designation", "2026-07-17"),
    row("2025-PAM-05", "ctm:TELLE:Patricia", "interim", "2025-06-05"),
  ];
  const name = (id: string) => id.split(":")[1];

  it("splits the orders by President", () => {
    expect(byPresident(rows, "PAM").map((r) => r.act_number)).toEqual(["2025-PAM-05"]);
    expect(byPresident(rows, "PCE")).toHaveLength(5);
  });

  it("groups by person: composition order first, délégations de fonction first", () => {
    const g = groupByPerson(byPresident(rows, "PCE"), ["ctm:RENE-CORAIL:Arnaud", "ctm:ODONNAT:Fernand"], name);
    expect(g.map((x) => x.personId)).toEqual(["ctm:RENE-CORAIL:Arnaud", "ctm:ODONNAT:Fernand", "ctm:VENTADOUR:Alexandre"]);
    expect(g[1].rows.map((r) => r.act_number)).toEqual(["25-PCE-325", "26-PCE-1008", "26-PCE-847"]);
  });

  it("lists the members without a standing délégation de fonction (a temporary one does not count)", () => {
    expect(withoutStandingDelegation(["ctm:ODONNAT:Fernand", "ctm:RENE-CORAIL:Arnaud", "ctm:TERMON:Séverine"], rows))
      .toEqual(["ctm:RENE-CORAIL:Arnaud", "ctm:TERMON:Séverine"]);
  });
});
