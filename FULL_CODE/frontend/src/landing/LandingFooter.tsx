import { Link } from "react-router-dom";
import { BrandMark } from "./BrandMark";
import { REPO_URL } from "./TechSection";
import { Reveal } from "./Reveal";

export function FinalCta() {
  return (
    <section aria-labelledby="cta-title" className="bg-ledger text-white">
      <Reveal className="mx-auto grid max-w-[1200px] gap-8 px-5 py-16 sm:px-8 lg:grid-cols-[1.3fr_1fr] lg:items-end lg:py-24">
        <div>
          <h2 id="cta-title" className="font-display text-[clamp(2.2rem,5vw,3.75rem)] font-bold leading-[1.02] text-white">
            Make inventory discrepancies visible.
          </h2>
          <p className="mt-4 max-w-xl text-md leading-relaxed text-white/80">
            Give retail teams the information they need to investigate faster and keep products available.
          </p>
        </div>
        <div className="on-dark flex flex-wrap gap-3 lg:justify-end">
          <Link to="/overview" className="btn min-h-[52px] border-white bg-white px-6 text-md text-ledger hover:bg-forest-tint">
            Open the live dashboard
          </Link>
          <Link to="/demo" className="btn min-h-[52px] border-ledger-300 bg-transparent px-6 text-md text-white hover:bg-ledger-700">
            Try it on one product
          </Link>
        </div>
      </Reveal>
    </section>
  );
}

export function LandingFooter() {
  return (
    <footer className="on-dark border-t border-ledger-600 bg-ledger text-white">
      <div className="mx-auto grid max-w-[1200px] gap-10 px-5 py-12 sm:px-8 md:grid-cols-[1.4fr_1fr_1fr_1.2fr]">
        <div>
          <BrandMark tone="light" />
          <p className="mt-3 max-w-xs text-ledger-300">Know what&rsquo;s missing. Before your customers do.</p>
        </div>
        <FooterCol title="Product">
          <FooterLink to="/overview">Dashboard</FooterLink>
          <FooterLink to="/alerts">Alerts</FooterLink>
          <FooterLink to="/detection">Detection Centre</FooterLink>
          <FooterLink to="/reports">Reports</FooterLink>
          <FooterLink to="/demo">Interactive demo</FooterLink>
        </FooterCol>
        <FooterCol title="Technology">
          <li>
            <a href={REPO_URL} className="inline-flex min-h-[36px] items-center text-ledger-300 hover:text-white">
              Source code on GitHub
            </a>
          </li>
          <li>
            <a href={`${REPO_URL}#run-it-locally`} className="inline-flex min-h-[36px] items-center text-ledger-300 hover:text-white">
              Installation guide
            </a>
          </li>
          <FooterLink to="/detection">How detection works</FooterLink>
        </FooterCol>
        <div>
          <p className="font-semibold text-white">Project</p>
          <p className="mt-3 text-ledger-300">
            Built for ZENITH 2K26, Retail Track, problem RT-01: The Phantom Stock-Out Detector.
          </p>
          <p className="mt-3 text-sm text-ledger-300">All product data shown is synthetic and for demonstration only.</p>
        </div>
      </div>
    </footer>
  );
}

function FooterCol({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <div>
      <p className="font-semibold text-white">{title}</p>
      <ul className="mt-2">{children}</ul>
    </div>
  );
}

function FooterLink({ to, children }: { to: string; children: string }) {
  return (
    <li>
      <Link to={to} className="inline-flex min-h-[36px] items-center text-ledger-300 hover:text-white">
        {children}
      </Link>
    </li>
  );
}
