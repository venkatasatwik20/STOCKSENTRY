import { Reveal } from "./Reveal";

export const REPO_URL = "https://github.com/venkatasatwik20/STOCKSENTRY";

const STACK: { name: string; layer: string; role: string }[] = [
  { name: "React", layer: "Interface", role: "Builds the dashboard, alert workflow and this page from reusable components." },
  { name: "TypeScript", layer: "Interface", role: "Types every API response, so the screens and the server agree on each field." },
  { name: "Recharts", layer: "Interface", role: "Draws the priority, trend and inventory-health charts." },
  { name: "Python", layer: "Engine", role: "Runs the reconciliation formula, the eight detection rules and the priority score." },
  { name: "FastAPI", layer: "Engine", role: "Serves the REST API and validates every request before it reaches the engine." },
  { name: "Pandas", layer: "Engine", role: "Reads uploaded CSV files and flags missing, negative or duplicate rows." },
  { name: "SQLite", layer: "Storage", role: "Keeps every snapshot, alert status and note in a single file with no setup." },
];

export function TechSection() {
  return (
    <section id="technology" aria-labelledby="tech-title" className="scroll-mt-20">
      <div className="mx-auto max-w-[1200px] px-5 py-16 sm:px-8 lg:py-24">
        <div className="grid gap-10 lg:grid-cols-[0.8fr_1.2fr] lg:gap-16">
          <Reveal>
            <h2 id="tech-title" className="font-display text-[clamp(2rem,4vw,3rem)] font-bold leading-[1.05]">
              Built on an open, inspectable stack
            </h2>
            <p className="mt-4 max-w-prose text-md leading-relaxed text-ink-soft">
              No paid services and no black boxes. The detection rules are plain Python, covered by 65 automated backend tests and 14 frontend tests, and
              the full source is public.
            </p>
            <dl className="mt-8 space-y-4 border-t border-line pt-6">
              <Fact term="Detection approach" desc="Explainable rules, not machine learning. We have no labelled store data to train or validate a model." />
              <Fact term="Data in this demo" desc="Synthetic: 44 invented products (IDs start with SYN-) across four weekly snapshots." />
              <Fact term="Input today" desc="CSV upload. There are no live POS or ERP integrations yet." />
            </dl>
            <a href={REPO_URL} className="btn-secondary mt-8 min-h-[44px]">
              View the source on GitHub
            </a>
          </Reveal>

          <Reveal as="ul" stagger={0.05} className="divide-y divide-line border-y border-line">
            {STACK.map((t) => (
              <li key={t.name} className="grid gap-1 py-4 sm:grid-cols-[150px_90px_1fr] sm:items-baseline sm:gap-4">
                <span className="font-display text-lg font-bold">{t.name}</span>
                <span className="text-sm text-ink-faint">{t.layer}</span>
                <span className="text-ink-soft">{t.role}</span>
              </li>
            ))}
            <li className="grid gap-1 py-4 sm:grid-cols-[150px_90px_1fr] sm:items-baseline sm:gap-4">
              <span className="font-display text-lg font-bold">GSAP and Lenis</span>
              <span className="text-sm text-ink-faint">This page</span>
              <span className="text-ink-soft">Scroll-linked motion and smooth scrolling, both switched off when your system asks for reduced motion.</span>
            </li>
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
