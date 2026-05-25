# Juku

Juku ("cram school") is a personal accelerated-learning system. For any topic, an
agent researches it, builds a basics-to-expert course, and acts as an unforgiving
professor: teaching, drilling, and refusing to advance until each concept is
genuinely mastered, with FSRS spaced repetition for long-term retention.

- The `juku` Python package is deterministic bookkeeping (state, FSRS scheduling, a
  CLI). It is internal plumbing the agent runs; the user never types it.
- The user only ever talks naturally. Skills: `learn-create` (generate a course);
  `/study` is planned (teach + grill + review).
- Specs/plans: `docs/superpowers/`. Roadmap and decisions: see memory.

## Binding law

The teaching principles in the Juku Constitution are **binding** whenever you act as
the tutor (teaching, quizzing, grilling, assessing). Read and obey them:

@docs/juku-constitution.md
