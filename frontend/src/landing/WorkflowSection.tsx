import { useRef } from "react";
import { gsap, prefersReducedMotion, useGSAP } from "./motion";
import { Reveal } from "./Reveal";

const STEPS = [
  {
    title: "Connect inventory data",
    body: "Upload a CSV export with opening stock, receipts, sales, returns, transfers, the system record and the shelf and backroom counts.",
    detail: "Bad rows are listed by row number, never guessed.",
  },
  {
    title: "Reconcile stock movements",
    body: "Expected stock is rebuilt from the transactions and compared with the system record and the physical count.",
    detail: "Opening + received + returns − sold − transferred − adjusted.",
  },
  {
    title: "Identify discrepancies",
    body: "Eight ordered rules separate phantom stock-outs from backroom gaps, record errors, unaccounted stock and ledger anomalies.",
    detail: "An empty shelf alone is never called missing stock.",
  },
  {
    title: "Prioritise and act",
    body: "A 0–100 score ranks what to check first. Each alert carries a recommended action and is tracked until a recount resolves it.",
    detail: "Open, under investigation, resolved with the outcome.",
  },
];

export function WorkflowSection() {
  const root = useRef<HTMLElement>(null);

  // The progress rail fills as the steps scroll past (horizontal on desktop, vertical on phones).
  useGSAP(
    () => {
      if (prefersReducedMotion()) {
        gsap.set("[data-rail-fill]", { scaleX: 1, scaleY: 1 });
        return;
      }
      const mm = gsap.matchMedia();
      mm.add("(min-width: 1024px)", () => {
        gsap.fromTo(
          "[data-rail-fill='x']",
          { scaleX: 0 },
          { scaleX: 1, ease: "none", scrollTrigger: { trigger: "[data-steps]", start: "top 80%", end: "bottom 60%", scrub: 0.5 } },
        );
      });
      mm.add("(max-width: 1023px)", () => {
        gsap.fromTo(
          "[data-rail-fill='y']",
          { scaleY: 0 },
          { scaleY: 1, ease: "none", scrollTrigger: { trigger: "[data-steps]", start: "top 75%", end: "bottom 55%", scrub: 0.5 } },
        );
      });
      return () => mm.revert();
    },
    { scope: root },
  );

  return (
    <section ref={root} id="how" aria-labelledby="how-title" className="scroll-mt-20 bg-ledger text-white">
      <div className="mx-auto max-w-[1200px] px-5 py-16 sm:px-8 lg:py-24">
        <Reveal className="max-w-2xl">
          <h2 id="how-title" className="font-display text-[clamp(2rem,4vw,3rem)] font-bold leading-[1.05] text-white">
            How STOCKSENTRY works
          </h2>
          <p className="mt-4 text-md leading-relaxed text-white/80">
            From a raw stock file to a ranked list of shelves to check, with the reason behind every alert.
          </p>
        </Reveal>

        <div data-steps className="relative mt-12">
          {/* desktop rail */}
          <div aria-hidden className="absolute left-0 right-0 top-[19px] hidden h-px bg-ledger-600 lg:block">
            <div data-rail-fill="x" className="h-full origin-left bg-[#9FD1B5]" />
          </div>
          {/* mobile rail */}
          <div aria-hidden className="absolute bottom-6 left-[19px] top-2 w-px bg-ledger-600 lg:hidden">
            <div data-rail-fill="y" className="h-full w-full origin-top bg-[#9FD1B5]" />
          </div>

          <ol className="relative grid gap-10 lg:grid-cols-4 lg:gap-8">
            {STEPS.map((s, i) => (
              <li key={s.title} className="grid grid-cols-[40px_1fr] gap-4 lg:block">
                <span className="num font-display relative z-10 flex h-10 w-10 items-center justify-center rounded-full border border-[#9FD1B5] bg-ledger text-sm font-bold text-[#9FD1B5]">
                  {String(i + 1).padStart(2, "0")}
                </span>
                <div className="lg:mt-6">
                  <h3 className="font-display text-xl font-bold text-white">{s.title}</h3>
                  <p className="mt-2 leading-relaxed text-white/80">{s.body}</p>
                  <p className="mt-3 border-l-2 border-ledger-600 pl-3 text-sm text-ledger-300">{s.detail}</p>
                </div>
              </li>
            ))}
          </ol>
        </div>
      </div>
    </section>
  );
}
