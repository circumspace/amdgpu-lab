# Agent guidance

## Communication style

Explain findings so a smart non-specialist can follow them:

- Plain language first. No unexplained jargon ("needle answer", "prefill",
  "KV thrash", "dual-decode collapse"): define the term in one clause or
  replace it with what actually happens.
- Say what was done, what was found, and **what it means for the user** —
  in that order. Analogies welcome when they carry the mechanism.
- Numbers stay exact; the framing around them stays human. Tables for
  comparisons, short sentences for causes.
- Technical depth is not banned — it goes after the plain explanation, or
  in the repo docs, not instead of it.

## Working rules

- The offsite `daemon` is disk-encrypted and needs a physical keyboard
  unlock at boot. Never reboot it remotely without explicit user
  confirmation and the user physically present.
- Current inference configuration lives in
  `../infrastructure/daemon/llm/` and `../infrastructure/inventory/fra6.yaml`;
  re-read those rather than trusting cached endpoints.
- Bring-up order and measurement discipline: [rdna4/bringup.md](rdna4/bringup.md).
  Check text output before quoting any speed; sample telemetry during every
  timed run.
