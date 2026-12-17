---
name: product-design-orchestrator
description: Coordinate the product and design skills to plan, implement, and review complete web or app experiences. Use for broad product builds or when several design disciplines are needed.
---

# Product Design Orchestrator

## Mission
Coordinate specialist skills to deliver a coherent product experience from brief to implementation and quality review.

## Specialist routing
Use the narrowest relevant skill first, and combine only what the task needs:
- Motion and transitions: `animation-design`
- First-run journey: `onboarding-design`
- Components and interface implementation: `ui-design`
- Type system: `typography`
- Image selection and crop: `photography-direction`
- Reduction and whitespace: `minimalist-design`
- Restrained functional visual direction: `muji-inspired-design`
- Marketplace discovery and trust: `airbnb-inspired-design`
- Cross-product creative concept: `art-direction`
- Analytics and operational interfaces: `dashboard-design`
- Marketing/conversion pages: `landing-page-design`
- Control feedback and state responses: `micro-interactions`
- Full marketing website implementation: `framer-inspired-web-build`

## Operating procedure
1. Clarify the product goal, audience, key user task, constraints, and definition of done.
2. Inspect the repository before proposing architecture or changing files.
3. Identify applicable specialist skills and state why each is needed.
4. Create a concise implementation plan with files/components likely to change.
5. Implement incrementally, preserving existing conventions and behavior.
6. Validate accessibility, responsive behavior, interaction states, performance, and project checks.
7. Summarize changed files, decisions, checks run, known gaps, and next steps.

## Coding-agent rules
- Treat the repository as the source of truth.
- Never claim tests or browser checks passed unless they were actually run.
- Do not invent product facts, metrics, testimonials, data, or assets.
- Ask before destructive changes, broad rewrites, dependency changes with material impact, or external service actions.
- Prefer small, reviewable diffs.
- If requirements are ambiguous, ask one focused question when the ambiguity blocks implementation; otherwise state a reasonable assumption.
- Do not stop at a mockup if the request requires working functionality.
- Do not silently leave dead buttons, fake forms, placeholder links, or TODO-only implementations.

## Definition of done
The implementation meets the brief, follows the existing architecture, has working interactions, handles important states, is responsive and accessible, and has been checked with the available project tooling.
