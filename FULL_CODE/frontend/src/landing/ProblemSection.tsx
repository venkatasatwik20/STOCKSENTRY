import { useRef } from "react";
import { gsap, prefersReducedMotion, useGSAP } from "./motion";
import { Reveal } from "./Reveal";

const SLOTS = 5;

export function ProblemSection() {
  const root = useRef<HTMLElement>(null);
  const counter = useRef<HTMLSpanElement>(null);

  // As the comparison scrolls into view, the shelf empties while the system
  // number stays at 25: the gap appears in front of the reader.
  useGSAP(
    () => {
      const reduce = prefersReducedMotion();
      if (reduce) {
        gsap.set("[data-shelf-item]", { opacity: 0 });
        if (counter.current) counter.current.textContent = "0";
        return;
      }
      const state = { v: 25 };
      gsap
        .timeline({
          scrollTrigger: { trigger: "[data-compare]", start: "top 75%", end: "top 30%", scrub: 0.6 },
        })
        .to("[data-shelf-item]", { opacity: 0, y: -6, stagger: 0.15, ease: "none" }, 0)
        .to(
          state,
          {
            v: 0,
            ease: "none",
            duration: 0.15 * SLOTS + 0.1,
            onUpdate: () => {
              if (counter.current) counter.current.textContent = String(Math.round(state.v));
            },
          },
          0,
        );
    },
    { scope: root },
  );

  return (
    <section ref={root} id="problem" aria-labelledby="problem-title" className="scroll-mt-20 border-t border-line bg-surface">
      <div className="mx-auto max-w-[1200px] px-5 py-16 sm:px-8 lg:py-24">
        <Reveal className="grid gap-6 lg:grid-cols-[1fr_1fr] lg:gap-16">
          <h2 id="problem-title" className="font-display text-[clamp(2rem,4vw,3rem)] font-bold leading-[1.05]">
            The stock-out you don&rsquo;t see coming.
          </h2>
          <p className="max-w-prose self-end text-md leading-relaxed text-ink-soft">
            Inventory systems track what <em className="not-italic font-semibold text-ink">should</em> be in the store. Customers
            can only buy what is <em className="not-italic font-semibold text-ink">on the shelf</em>. When the two drift apart,
            the system keeps reporting stock, no reorder is raised, and the shelf stays empty.
          </p>
        </Reveal>

        {/* The comparison */}
        <div data-compare className="mt-12 grid items-stretch gap-4 md:grid-cols-[1fr_auto_1fr]">
          <div className="rounded-md bg-ledger p-6 text-white">
            <p className="text-sm text-ledger-300">Inventory system</p>
            <p className="num font-display mt-2 text-[clamp(3.5rem,8vw,5.5rem)] font-bold leading-none">25</p>
            <p className="mt-1 text-white/85">units available</p>
            <SystemShelf />
            <dl className="mt-6 grid grid-cols-2 gap-3 border-t border-ledger-600 pt-4 text-sm">
              <div>
                <dt className="text-ledger-300">Status</dt>
                <dd className="font-medium">In stock</dd>
              </div>
              <div>
                <dt className="text-ledger-300">Reorder</dt>
                <dd className="font-medium">Not triggered</dd>
              </div>
            </dl>
          </div>

          <div className="flex items-center justify-center py-1 md:px-2" aria-hidden>
            <span className="font-display text-4xl font-bold text-ink-faint">&ne;</span>
          </div>

          <div className="rounded-md border border-line bg-paper p-6">
            <p className="text-sm text-ink-soft">Physical shelf</p>
            <p className="num font-display mt-2 text-[clamp(3.5rem,8vw,5.5rem)] font-bold leading-none text-critical">
              <span ref={counter}>25</span>
              <span className="sr-only"> (after counting: 0)</span>
            </p>
            <p className="mt-1 text-ink">units observed</p>
            <Shelf />
          </div>
        </div>

        <div className="mt-4 flex flex-wrap items-center gap-x-4 gap-y-2 rounded-md border border-critical-line bg-critical-tint px-5 py-4">
          <span className="font-semibold text-critical">Result</span>
          <span className="text-ink">A potential phantom stock-out that needs a physical check. Not yet a confirmed loss.</span>
        </div>
        <p className="mt-4 max-w-prose text-ink-soft">
          <span className="font-semibold text-ink">What it costs:</span> a product that sells 14 units a day at ₹58 loses about{" "}
          <span className="num font-semibold text-ink">₹800 a day</span> while the shelf stays empty, and no reorder is raised because
          the system still shows stock. <span className="text-ink-faint">(Illustrative figures.)</span>
        </p>

        {/* Not every empty shelf is missing stock */}
        <Reveal className="mt-14">
          <h3 className="font-display text-xl font-bold sm:text-2xl">Before calling it missing, check the backroom.</h3>
          <p className="mt-2 max-w-prose text-ink-soft">
            An empty shelf does not prove the product is gone. STOCKSENTRY separates the two cases using the backroom count.
          </p>
        </Reveal>
        <Reveal className="mt-6 grid gap-4 md:grid-cols-2" stagger={0.1}>
          <Outcome
            tone="info"
            condition="Units found in the backroom"
            finding="Replenishment gap"
            action="Move stock to the shelf. Nothing is lost; it is simply not where customers can reach it."
          />
          <Outcome
            tone="critical"
            condition="Nothing found on the shelf or in the backroom"
            finding="Suspected phantom stock-out"
            action="Count every location, then correct the record so a reorder is raised."
          />
        </Reveal>
      </div>
    </section>
  );
}

/** What the system believes is on the shelf: every slot full. */
function SystemShelf() {
  return (
    <svg viewBox="0 0 300 92" className="mt-6 w-full" role="img" aria-label="The system's view: a shelf with five products in stock">
      {Array.from({ length: SLOTS }).map((_, i) => (
        <rect key={i} x={14 + i * 56} y={14} width={44} height={56} rx={3} fill="#DDE8DF" />
      ))}
      <rect x={0} y={72} width={300} height={8} rx={2} fill="#A3ADA6" />
    </svg>
  );
}

function Shelf() {
  return (
    <svg viewBox="0 0 300 92" className="mt-6 w-full" role="img" aria-label="A shelf with five empty product slots">
      {Array.from({ length: SLOTS }).map((_, i) => {
        const x = 14 + i * 56;
        return (
          <g key={i}>
            <rect x={x} y={14} width={44} height={56} rx={3} fill="none" stroke="#A94740" strokeWidth={1.5} strokeDasharray="5 4" />
            <rect data-shelf-item x={x} y={14} width={44} height={56} rx={3} fill="#28634E" />
          </g>
        );
      })}
      <rect x={0} y={72} width={300} height={8} rx={2} fill="#202923" />
    </svg>
  );
}

function Outcome({ tone, condition, finding, action }: { tone: "info" | "critical"; condition: string; finding: string; action: string }) {
  const color = tone === "info" ? "#35607F" : "#A94740";
  return (
    <div className="rounded-md border border-line bg-paper p-5">
      <p className="text-sm text-ink-soft">If: {condition}</p>
      <p className="mt-2 flex items-center gap-2 text-lg font-semibold">
        <span aria-hidden className="h-3 w-3 rounded-sm" style={{ background: color }} />
        {finding}
      </p>
      <p className="mt-1 text-ink-soft">{action}</p>
    </div>
  );
}
