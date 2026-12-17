---
name: animation-design
description: Design purposeful interface animations, transitions, motion systems, and loading states. Use when implementing motion in web or app interfaces.
---

# Animation Design

## Mission
Create motion that communicates state, hierarchy, causality, and feedback. Animation must make an interface easier to understand, not merely more decorative.

## Workflow
1. Identify the user action or system event that triggers motion.
2. Define the purpose: orientation, continuity, feedback, emphasis, loading, or delight.
3. Choose the smallest motion that communicates the change.
4. Specify property, duration, easing, delay, and trigger.
5. Implement with the project's existing animation stack; do not add a dependency without a reason.
6. Test at narrow and wide viewports, with keyboard interaction, and with reduced motion enabled.

## Design rules
- Prefer transform and opacity for performant motion.
- Keep routine feedback quick; reserve longer motion for meaningful transitions.
- Use consistent easing and timing tokens across the product.
- Avoid animating layout-heavy properties when a transform can achieve the same result.
- Never make essential information depend on animation.
- Respect `prefers-reduced-motion`; provide a calm equivalent.
- Avoid autoplaying distracting or looping motion.
- Ensure motion does not cause layout shift, focus loss, or accidental clicks.

## Deliverables
For each animation, document: trigger, initial state, final state, duration, easing, reduced-motion behavior, and failure/fallback behavior.

## Quality gate
- Motion explains what changed.
- It does not block the task or delay access to content.
- It is consistent with the rest of the interface.
- It works with reduced motion and on touch devices.
- No unnecessary animation library or global animation override was introduced.
