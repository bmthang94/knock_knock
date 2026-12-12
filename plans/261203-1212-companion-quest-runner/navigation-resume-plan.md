---
title: "Knock Knock navigation resume plan"
status: investigation
---

# Knock Knock navigation resume plan

## Searchable session resume

- Original Adaptive Quest Plugin Design: `orca_session_id:2d40f57e-1fe5-4894-8ecc-a52046778ed7`
- New Knock Knock Navigation: `orca_session_id:ba039db2-b1b7-4a0b-aa8d-3dba8bb20d0f`
- Context: the owner prioritizes reliable movement to the correct NPC on unfamiliar routes. The [companion plan index](./plan.md) and [navigation phase](./phase-04-navigator-state-machine.md) preserve the earlier design as historical context, not proof of the code on current main.

## Outcome and boundaries

Investigate whether navigation can reach and focus the intended NPC across routes with obstacles, including routes that initially move away from the target. Distinguish a successful approach from verified NPC focus and from a completed quest. Preserve prior successful routes as regressions. This is a planning and evidence-gathering step; no route algorithm has been approved and live game control requires the owner's authorization.

Keep movement input, observed displacement, camera heading, route choice and final NPC focus as separate questions. Use fresh screen evidence before input, the appropriate world-screen boundary for companion and Trust modes, and a safe stop on ambiguity. Keep the NPC interaction click owned by the runner; camera drag remains opt-in. Do not infer that a pulse was accepted merely because it was commanded.

## Evidence and limits

The prior session recorded a Nangong Tycoon approach that reached focus after two pulses, and a Remiel pier approach that reached navigation stop after 64 pulses and about 581 seconds from first joystick intent. A separate Remiel Trust attempt stopped with `no_net_progress`; the owner subsequently used the left door into the adjacent room manually. The automated failure's exact cause remains unknown: a missing doorway route is a hypothesis, not a diagnosis. These are historical observations, not newly replayed traces or proof that arbitrary routes work. The old raw logs and report locations were unavailable during the handoff; locate and review suitably redacted evidence before relying on detailed trace comparisons. Walls, doors, stairs, floor changes, camera behavior and interruption boundaries remain unproven.

## Investigation and candidate designs

1. Establish the actual code revision and available redacted evidence. Compare the successful approaches with the stuck attempt, including accepted input, measured movement, heading, target bearing and fresh-frame timing. Determine whether motion failed or the chosen route failed to make net progress; do not assume either cause.
2. Examine the left-door geometry and whether reaching it requires temporarily increasing distance to the target. Define a bounded detour experiment with explicit pulse, time and no-progress limits, re-observation after movement, and safe termination on ambiguity or an unsupported floor transition.
3. If evidence shows local detours are insufficient, compare bounded backtracking, map memory and exploration, and A* on an observable, sufficiently reliable map. Define what can be observed and remembered, how uncertain or dynamic obstacles are treated, and why each additional mechanism is warranted before selecting an algorithm. No candidate is an accepted implementation decision.

## Verification and acceptance

Use reviewed, redacted fixtures and offline simulation or replay where evidence supports them. Cover the two historical successful approaches, the left-door detour that initially moves away from the target, blocked movement, dropped input, stale or ambiguous frames, heading drift, bounded exhaustion, an unsupported floor transition and safe stops. Assert verified focus on the correct NPC, rather than movement alone. Track elapsed time, repeated blocked movements, recovery after a detour and stop reasons. A simulation demonstrates its modeled cases only; live acceptance needs separately authorized, observed evidence and must preserve the successful routes as regressions.

## First safe next step

Read the historical [navigation phase](./phase-04-navigator-state-machine.md), inspect the actual checkout and locate reviewed evidence without controlling the game. Compare the left-door attempt with the successful traces to identify the observability gaps and propose the smallest bounded experiment. Ask the owner before any live control or implementation choice that requires approval.
