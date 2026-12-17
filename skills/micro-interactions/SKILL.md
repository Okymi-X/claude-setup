---
name: micro-interactions
description: Implement small, immediate interaction responses for buttons, forms, toggles, navigation, feedback, and state changes.
---

# Micro-Interactions

## Mission
Make every important interaction feel understandable and responsive through clear feedback.

## Workflow
1. List user-triggered controls and their expected outcomes.
2. Define idle, hover, focus, pressed, loading, success, error, and disabled states as applicable.
3. Choose feedback appropriate to the action: visual state, inline message, toast, progress, or confirmation.
4. Ensure state changes are real and connected to application logic.
5. Test keyboard, touch, latency, and failure scenarios.

## Rules
- Every visible control must do what its label promises.
- Provide immediate feedback for actions that take time.
- Prevent duplicate submissions when appropriate.
- Keep errors close to the field or action that caused them.
- Use confirmation dialogs only for consequential or destructive actions.
- Do not use color alone to communicate status.
- Avoid excessive vibration, sound, or animation.

## Quality gate
The user always has a clear understanding of whether an action was received, is processing, succeeded, failed, or needs attention.
