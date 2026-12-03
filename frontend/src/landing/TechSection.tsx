import { Reveal } from "./Reveal";

export const REPO_URL = "https://github.com/venkatasatwik20/STOCKSENTRY";

// Keep these in step with `pytest` and `npm test` (the README lists the same counts).
const BACKEND_TESTS = 157;
const FRONTEND_TESTS = 25;

const PROOF: { value: string; label: string; detail: string }[] = [
  { value: "10 / 10", label: "labelled scenarios detected", detail: "Each test product has a designed finding; the Detection Centre shows the engine getting every one right." },
  {
    value: `${BACKEND_TESTS + FRONTEND_TESTS}`,
    label: "automated tests",
    detail: `${BACKEND_TESTS} on the engine, API and security, ${FRONTEND_TESTS} on the interface.`,
  },
  { value: "8", label: "plain rules, checked in order", detail: "Every alert shows the rule that fired, the numbers behind it and each part of its score." },
];

const AUDIENCE: { role: string; need: string }[] = [
  { role: "Store managers", need: "A short list of shelves to check this week, with what to do at each one." },
  { role: "Regional operations", need: "Which products keep drifting, and how much stock is on record but not located." },
  { role: "Loss prevention", need: "Confirmed losses separated from record errors and stock sitting in the backroom." },
];

export function ProofSection() {
  return (
    <section id="proof" aria-labelledby="proof-title" className="scroll-mt-20">
      <div className="mx-auto max-w-[1200px] px-5 py-16 sm:px-8 lg:py-24">
        <Reveal>
          <h2 id="proof-title" className="font-display text-[clamp(2rem,4vw,3rem)] font-bold leading-[1.05]">
            Built to be checked
          </h2>
          <p className="mt-4 max-w-prose text-md leading-relaxed text-ink-soft">
            Plain rules instead of a black box, so every alert can be traced to the numbers that caused it.
          </p>
        </Reveal>

        <Reveal as="dl" stagger={0.06} className="mt-10 grid gap-px overflow-hidden rounded-md border border-line bg-line md:grid-cols-3">
          {PROOF.map((p) => (
            <div key={p.label} className="bg-surface p-6">
              <dt className="text-ink-soft">
                <span className="num font-display block text-[2.5rem] font-bold leading-none text-ink">{p.value}</span>
                <span className="mt-2 block font-semibold text-ink">{p.label}</span>
              </dt>
              <dd className="mt-2 text-sm leading-relaxed text-ink-soft">{p.detail}</dd>
            </div>
          ))}
        </Reveal>

        <div className="mt-14 grid gap-10 lg:grid-cols-[1.2fr_0.8fr] lg:gap-16">
          <Reveal>
            <h3 className="font-display text-xl font-bold sm:text-2xl">Who it is for</h3>
            <ul className="mt-4 divide-y divide-line border-y border-line">
              {AUDIENCE.map((a) => (
                <li key={a.role} className="grid gap-1 py-4 sm:grid-cols-[200px_1fr] sm:gap-4">
                  <span className="font-semibold">{a.role}</span>
                  <span className="text-ink-soft">{a.need}</span>
                </li>
              ))}
            </ul>
          </Reveal>
          <Reveal>
            <h3 className="font-display text-xl font-bold sm:text-2xl">What this prototype is</h3>
            <dl className="mt-4 space-y-3">
              <Fact term="Data" desc="Synthetic: 44 invented products across four weekly snapshots." />
              <Fact term="Input" desc="CSV upload. No live POS or ERP connection yet." />
              <Fact term="Stack" desc="React and TypeScript, Python with FastAPI, SQLite. No paid services." />
            </dl>
            <a href={REPO_URL} className="btn-secondary mt-6 min-h-[44px]">
              View the source on GitHub
            </a>
          </Reveal>
        </div>
      </div>
    </section>
  );
}

function Fact({ term, desc }: { term: string; desc: string }) {
  return (
    <div>
      <dt className="font-semibold">{term}</dt>
      <dd className="text-ink-soft">{desc}</dd>
    </div>
  );
}
