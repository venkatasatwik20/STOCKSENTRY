// Lenis smooth scrolling for the landing page only.
//
// - Driven by GSAP's ticker so ScrollTrigger and Lenis share one clock
//   (no competing animation loops).
// - Skipped entirely when the visitor prefers reduced motion.
// - `anchors` makes in-page links (#how, #capabilities...) scroll smoothly. Each
//   section's CSS scroll-margin keeps it clear of the sticky navigation, so the
//   same offset applies with or without Lenis.
// - Destroyed on unmount, so the dashboard keeps native scrolling.
import { useEffect } from "react";
import Lenis from "lenis";
import { gsap, ScrollTrigger, prefersReducedMotion } from "./motion";

export function useSmoothScroll() {
  useEffect(() => {
    if (prefersReducedMotion()) return;
    const lenis = new Lenis({ anchors: true, autoRaf: false, lerp: 0.12 });
    lenis.on("scroll", ScrollTrigger.update);
    const tick = (time: number) => lenis.raf(time * 1000);
    gsap.ticker.add(tick);
    gsap.ticker.lagSmoothing(0);
    return () => {
      gsap.ticker.remove(tick);
      gsap.ticker.lagSmoothing(500, 33);
      lenis.destroy();
    };
  }, []);
}
