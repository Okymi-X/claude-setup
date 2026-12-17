---
name: dashboard-design
description: Design data-dense dashboards, operational consoles, analytics views, and KPI interfaces.
---

# Dashboard Design

## Mission
Help users understand current status, detect meaningful changes, investigate causes, and take action.

## Workflow
1. Identify the dashboard's audience, decisions, and refresh cadence.
2. Define each metric precisely: name, unit, aggregation, time window, source, and owner.
3. Prioritize critical status and trends over decorative charts.
4. Choose visualizations that match the data and question.
5. Add filters, drill-downs, comparison periods, and clear time context where useful.
6. Design loading, no-data, stale-data, partial-failure, and permission states.
7. Validate calculations and labels against source data.

## Rules
- Never invent metrics, values, thresholds, or trend direction.
- Show units, time range, timezone, and update timestamp.
- Use tables for exact lookup and charts for patterns.
- Avoid 3D charts, misleading axes, and unnecessary gauges.
- Use color consistently and never as the only signal.
- Make filters visible and explain their scope.
- Do not overload the first screen with every available metric.

## Quality gate
A user can answer: what is happening, how serious it is, what changed, what needs attention, and where to investigate next.
