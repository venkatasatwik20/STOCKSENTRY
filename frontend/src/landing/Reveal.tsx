// Scroll-triggered entrance for a block of content.
//
// Adapted from React Bits "AnimatedContent" (https://github.com/DavidHDev/react-bits,
// MIT + Commons Clause, (c) David Haz). Trimmed to the options this page uses:
// distance, duration, delay and child stagger. Behaviour kept from the original:
// GSAP context cleanup on unmount, and no motion when the visitor prefers
// reduced motion. Content is always visible without JavaScript-driven motion.
import { useRef, type ReactNode } from "react";
import { gsap, prefersReducedMotion, useGSAP } from "./motion";

interface RevealProps {
  children: ReactNode;
  className?: string;
  /** Pixels to travel upwards while fading in. */
  distance?: number;
  duration?: number;
  delay?: number;
  /** Animate direct children one after another instead of the whole block. */
  stagger?: number;
  as?: "div" | "ol" | "ul" | "dl" | "section";
}

export function Reveal({ children, className = "", distance = 24, duration = 0.7, delay = 0, stagger = 0, as: Tag = "div" }: RevealProps) {
  const ref = useRef<HTMLElement | null>(null);

  useGSAP(
    () => {
      const el = ref.current;
      if (!el || prefersReducedMotion()) return;
      const targets = stagger > 0 && el.children.length ? Array.from(el.children) : [el];
      gsap.from(targets, {
        y: distance,
        opacity: 0,
        duration,
        delay,
        ease: "power3.out",
        stagger: stagger > 0 ? stagger : undefined,
        clearProps: "transform,opacity",
        scrollTrigger: { trigger: el, start: "top 88%", once: true },
      });
    },
    { scope: ref },
  );

  return (
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    <Tag ref={ref as any} className={className}>
      {children}
    </Tag>
  );
}
