---
name: ui-design
description: Design and implement coherent, accessible user interfaces and reusable component systems.
---

# UI Design

## Mission
Build interfaces that are clear, consistent, responsive, accessible, and faithful to the product's purpose.

## Before coding
- Inspect the existing app, routes, components, styles, dependencies, and conventions.
- Identify the user, primary task, content hierarchy, and important states.
- Reuse the established design system unless there is a concrete reason to extend it.
- Do not replace the whole UI or introduce a new framework for a local improvement.

## Workflow
1. Define page structure and information hierarchy.
2. Establish spacing, typography, color, radius, elevation, and interaction tokens.
3. Design reusable components around repeated patterns.
4. Implement semantic HTML and accessible names, labels, focus states, and keyboard behavior.
5. Handle responsive layouts and real content lengths.
6. Verify empty, loading, success, error, disabled, and hover/focus states.
7. Run project checks and inspect the actual rendered result when browser tools are available.

## Rules
- Use semantic elements before custom ARIA.
- Maintain visible focus and sufficient contrast.
- Avoid arbitrary one-off values when tokens exist.
- Avoid excessive cards, gradients, shadows, borders, and decorative icons.
- Do not use placeholder controls that look functional but do nothing.
- Preserve existing behavior unless the task explicitly changes it.

## Quality gate
The result must be understandable, accessible, responsive, consistent with the codebase, and free of dead controls or obvious visual regressions.
