# Way of working

How changes are made in this repo. `AGENTS.md` includes this file (`CLAUDE.md` imports it for Claude Code). Hard rules are in [`AGENTS.md`](../AGENTS.md), decisions in [`decisions.md`](decisions.md).

## 1. Flow for a non-trivial change

1. **Issue:** every non-trivial change starts from an issue. It gets the label `status: active`.
2. **Branch:** `<type>/<topic>` from `origin/main` after a fetch, in a git worktree of its own (§3). The type is a PR title type from [`releasing.md`](releasing.md).
3. **Spec** in `docs/superpowers/specs/YYYY-MM-DD-<topic>.md`, approved by the owner. It names the requirement IDs it serves (`R-FUNC-1` …, in [`requirements.md`](requirements.md)), and adds any new requirement there.
4. **Plan** in `docs/superpowers/plans/YYYY-MM-DD-<topic>.md`, approved by the owner before anything is built.
5. **Draft PR** as soon as the branch has its first commit, with `Closes #<n>` and links to the spec and plan. The issue also gets `status: in PR`.
6. **Build**, test first. Push after every task and every fix round, so the owner can follow the work on GitHub. Docs change in the same PR.
7. **Review:** a separate reviewer reads the whole branch until it is ready (§5).
8. **Ready:** update the PR description, mark it ready, and tell the owner.
9. **Merge:** <the owner merges | the agent squash-merges once the PR is ready and the checks pass>.

## 2. Trivial changes

No behaviour change, no new decision, no new rule (a typo, a one-line doc fix): straight to a branch and a ready PR. No spec, no plan.

## 3. Conventions

- **PR titles** follow [`releasing.md`](releasing.md). PRs are squash-merged, so the title becomes the commit.
- **Questions to the owner:** one at a time, multiple choice where possible.
- **Worktrees:** every session works in a git worktree on its own branch and never switches the branch of the main checkout. Other sessions share that checkout.
- **Issues:** the agent opens GitHub issues without asking first. No personal data in an issue.
- **Status labels:** `status: active` on an issue being worked on, plus `status: in PR` once its draft PR is up. Both come off at the merge. Create both labels when the repo is set up.
- **Simple over complete:** a small solution the owner can read beats a complete one that guards against rare cases.
- **Long work** keeps a progress file on disk with a "Resume here" section. Sessions crash and compact; the file and `git log` survive.

## 4. Docs

- **One source per fact.** Elsewhere, link to it.
- **Docs explain why,** conventions and structure. The code is the source for specifics (fields, signatures, file lists).
- **Specs and plans are snapshots:** not edited after merge. A later change gets a new spec and, if lasting, a decision entry.
- **Same PR:** docs change with the code they describe.
- **State what is true now.** A doc never tells its own history ("this used to say", "corrected on"); git has it. A date stays when it backs a rule that still binds, such as the day a limit was measured.
- **Notes are the inbox.** Anything new that must outlive a session, a learned fact or what the owner said, goes in [`notes.md`](notes.md) at once. It settles when it is confirmed, when another doc links to it, or when its topic passes about three entries. Then move it to its home, link there, and delete it from the notes:

  | It is | Its home |
  | --- | --- |
  | How work is done here | this file |
  | Something that must never happen | the hard rules in [`AGENTS.md`](../AGENTS.md) |
  | A choice, with its why | a new entry in [`decisions.md`](decisions.md) |
  | What the product must do, and for whom | [`requirements.md`](requirements.md) |
  | A word and what it means | [`domain-language.md`](domain-language.md) |
  | How the repo is cut into parts | [`architecture.md`](architecture.md) |
  | A secret, an input from outside, an outbound call or a listener, a security never of this repo, a security check | [`security.md`](security.md); a never that must bind every session is a hard rule |
  | Any other fact about the domain or the tech | the doc that owns the topic, or a new doc with a row in [`README.md`](README.md) |
- **Decisions:** a PR that makes a lasting decision adds an entry to [`decisions.md`](decisions.md), numbered next.

## 5. Agents and reviews

- **Implementation goes to subagents** by default. A small task is done in the main session.
- **Subagent models:** each agent in `.agents/agents/` sets `model: gemini-4-neon-medium` (Antigravity) and each agent in `.claude/agents/` sets `model: opus` (Claude Code).
- **The agents:** `implementer` builds one plan task; `task-reviewer` reviews one task; `full-reviewer` reviews a spec, a plan or the whole branch before the PR is ready. Each plan task says `Review: yes` (anything with logic) or `Review: no`.
- **A reviewer only reads** the code and the diff. It runs nothing: no tests, no probes, no temporary copies. The main session runs the tests and the checks once per round.
- **When the reviewer says the code is ready, the fix rounds stop.** A live test that is still needed becomes an issue, not another round.

## 6. Names and boundaries

What this repo takes from domain-driven design: a shared language for each part, and parts with clear borders. Not the ceremony.

- **Names come from [`domain-language.md`](domain-language.md).** Read it before naming a class, a field, a Home Assistant entity, a test or a commit. Use its term, never a synonym.
- **A new domain concept gets its row in the same PR** as the code that brings it. A domain concept is a word a spec, the UI or the owner would use; an internal helper needs no row. A concept that lives only in code is how code and docs drift apart. A rename changes the row, the code and the docs in the same PR.
- **Borders have a direction** ([`architecture.md`](architecture.md)):
  - a part may use the published types of a part it calls: that is their contract;
  - the part being called never sees its caller's types;
  - transport details (raw JSON, HTTP, the service's payloads) stay inside the part that owns them, and are translated at its edge.
- **No ceremony by default.** Aggregates, repositories, domain events and a wrapper type for every primitive come only with a decision that says why. Their absence is never a review finding.
- **In a review, names and borders rank below correctness and security.**
