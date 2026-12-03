// Public landing page ("/") and the standalone demo page ("/demo").
// Separate from the dashboard: it sells the idea, the dashboard proves it.
import { useEffect } from "react";
import { useLocation } from "react-router-dom";
import { LandingNav } from "../landing/LandingNav";
import { Hero } from "../landing/Hero";
import { ProblemSection } from "../landing/ProblemSection";
import { WorkflowSection } from "../landing/WorkflowSection";
import { CapabilitiesSection } from "../landing/CapabilitiesSection";
import { DemoSection } from "../landing/DemoSection";
import { ProofSection } from "../landing/TechSection";
import { FinalCta, LandingFooter } from "../landing/LandingFooter";
import { useSmoothScroll } from "../landing/useSmoothScroll";

function useHashOnArrival() {
  // Arriving at "/#how" from another page: jump to the section once it exists.
  const { hash } = useLocation();
  useEffect(() => {
    if (!hash) return;
    const t = window.setTimeout(() => document.querySelector(hash)?.scrollIntoView(), 50);
    return () => window.clearTimeout(t);
  }, [hash]);
}

export function Landing() {
  useSmoothScroll();
  useHashOnArrival();
  useEffect(() => {
    document.title = "STOCKSENTRY | Know what's missing. Before your customers do.";
  }, []);

  return (
    <div className="min-h-[100dvh] bg-paper text-ink">
      <a href="#main" className="sr-only z-50 bg-surface px-3 py-2 focus:not-sr-only focus:fixed focus:left-2 focus:top-2">
        Skip to content
      </a>
      <LandingNav />
      <main id="main">
        <Hero />
        <ProblemSection />
        <DemoSection />
        <WorkflowSection />
        <CapabilitiesSection />
        <ProofSection />
        <FinalCta />
      </main>
      <LandingFooter />
    </div>
  );
}

export function DemoPage() {
  useEffect(() => {
    document.title = "Interactive demo | STOCKSENTRY";
    window.scrollTo(0, 0);
  }, []);
  return (
    <div className="min-h-[100dvh] bg-paper text-ink">
      <LandingNav />
      <main id="main">
        <DemoSection standalone />
        <FinalCta />
      </main>
      <LandingFooter />
    </div>
  );
}
