export function About() {
  return (
    <div className="max-w-3xl mx-auto">
      <h1 className="text-2xl font-bold text-white mb-6">About This Dashboard</h1>

      <div className="space-y-6 text-gray-300">
        <section className="bg-gray-800 rounded-xl border border-gray-700 p-6">
          <h2 className="text-lg font-semibold text-white mb-3">What is this?</h2>
          <p className="text-sm leading-relaxed">
            This dashboard scores every active Democratic member of Congress on alignment with
            economist-consensus policy positions. The goal is to identify market-friendly, socially
            progressive politicians — the libertarian-left (Georgist, YIMBY, pro-carbon-tax) who
            are unambiguously progressive on social issues.
          </p>
        </section>

        <section className="bg-gray-800 rounded-xl border border-gray-700 p-6">
          <h2 className="text-lg font-semibold text-white mb-3">Two-Step Scoring</h2>
          <div className="space-y-4 text-sm">
            <div>
              <h3 className="font-medium text-gray-100 mb-1">Step 1 — Auto-Disqualifier Gate</h3>
              <p className="text-gray-400 leading-relaxed">
                Binary pass/fail on 6 table-stakes progressive positions: party affiliation, trans
                rights, same-sex marriage, abortion rights, universal healthcare, and voting rights.
                Any single failure marks a member as disqualified. The dashboard still shows the
                score and grade, but adds reason-specific indicators explaining the flag.
              </p>
            </div>
            <div>
              <h3 className="font-medium text-gray-100 mb-1">Step 2 — Economic Scoring</h3>
              <p className="text-gray-400 leading-relaxed">
                Flat +/0/– points across 20 economist-consensus policies. Support earns points,
                active opposition loses points, and no evidence scores zero. Negatives are
                asymmetric — high-consensus policies carry heavier penalties.
              </p>
            </div>
          </div>
        </section>

        <section className="bg-gray-800 rounded-xl border border-gray-700 p-6">
          <h2 className="text-lg font-semibold text-white mb-3">Grade Bands</h2>
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead className="text-gray-500 text-xs uppercase">
                <tr>
                  <th className="py-1.5 text-left">Grade</th>
                  <th className="py-1.5 text-left">Range</th>
                  <th className="py-1.5 text-left">Meaning</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-gray-700/50">
                {[
                  ["A+", "50+", "True unicorn — deeply aligned with economist consensus"],
                  ["A", "40–49", "Excellent alignment"],
                  ["B", "28–39", "Strong, some gaps"],
                  ["C", "15–27", "Conventional Democrat"],
                  ["D", "1–14", "Minimal alignment"],
                  ["F", "≤0", "Actively misaligned with economist consensus"],
                ].map(([grade, range, meaning]) => (
                  <tr key={grade}>
                    <td className="py-2 pr-4 font-bold text-white">{grade}</td>
                    <td className="py-2 pr-4 text-gray-400">{range}</td>
                    <td className="py-2 text-gray-400">{meaning}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>

        <section className="bg-gray-800 rounded-xl border border-gray-700 p-6">
          <h2 className="text-lg font-semibold text-white mb-3">Data Sources</h2>
          <ul className="text-sm text-gray-400 space-y-1 list-disc list-inside">
            <li>ProPublica Congress API — voting records, bill co-sponsorships, member info</li>
            <li>GovTrack — bill tracking, voting records</li>
            <li>VoteSmart / Ballotpedia — position statements</li>
            <li>Member websites and news — Claude-assisted scraping</li>
          </ul>
        </section>

        <p className="text-xs text-gray-600 text-center">
          Rubric v1.0 · Last updated 2026-03-22
        </p>
      </div>
    </div>
  );
}
