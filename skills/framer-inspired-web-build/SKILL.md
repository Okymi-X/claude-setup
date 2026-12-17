---
name: framer-inspired-web-build
description: Build polished, responsive marketing websites with the speed, composition, motion, and interaction quality associated with modern visual website builders such as Framer.
---

# Framer-Inspired Web Build

## Purpose
Recreate the strengths of modern visual website builders—rapid composition, polished responsive sections, expressive but controlled motion, and reusable page systems—using the existing codebase. Do not copy Framer's proprietary interface or assets.

## Workflow
1. Inspect the framework, routing, styling, components, build scripts, and deployment constraints.
2. Identify page types and reusable sections.
3. Define design tokens and responsive breakpoints.
4. Build semantic, reusable sections: navigation, hero, feature blocks, social proof, pricing, FAQ, CTA, footer.
5. Add purposeful interactions and motion with reduced-motion support.
6. Optimize fonts, images, metadata, and loading.
7. Run lint, type checks, tests, and production build.
8. Verify real pages at mobile, tablet, and desktop widths.

## Rules
- Prefer the project's existing stack and conventions.
- Do not add a page builder dependency unless explicitly requested.
- Avoid one giant component; separate reusable sections and data.
- Use semantic HTML and accessible controls.
- Ensure links, forms, menus, accordions, and buttons work.
- Avoid layout shifts and oversized assets.
- Keep SEO metadata and page titles specific.

## Quality gate
The site is responsive, fast, accessible, visually coherent, and production-buildable.
