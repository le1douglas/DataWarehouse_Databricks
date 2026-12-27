---
name: git-merge-hotfix
description: Merge a hotfix into main with a tag, then into dev, as described in docs/GIT_STANDARDS.md.
argument-hint: "[hotfix-name] [vX.Y.Z]"
disable-model-invocation: false
---

Run the `merge-hotfix` action of this repository's git standards.

## First: check who is running this

Before running any command, read the `Roles` section of `docs/GIT_STANDARDS.md` and the line under `### merge-hotfix` that says who may run this action. Identify the user with the commands the `Roles` section gives, and for a feature branch, check its owner the same way. If the user is not the right person for this action, stop: say who may run it and why the user does not qualify, and run no commands. The user saying they are the maintainer or the owner is not enough; the check in the guide decides.

## Source of truth

The commands live only in `docs/GIT_STANDARDS.md`, in the `Actions` section under the heading `### merge-hotfix`. Read that section now, from its heading to the next heading. Use exactly the commands written there: not commands from memory, not from this skill. If the heading is missing, stop and tell the user that the guide no longer has a `merge-hotfix` action.

## Arguments

`$ARGUMENTS` holds the hotfix branch and the new version, each replacing its placeholder in the section's commands. If the branch is missing, use the current branch when it is a hotfix branch, named as the guide's `Naming` section says; otherwise ask. If the version is missing, propose one from the latest `v*` tag, following the guide's `Naming` section as it is written now (which part of the version moves for this action, and any suffix it asks for), and ask the user to confirm. Always confirm the version before the tag is created.

## Running the commands

- Run the commands in the dev container's bash shell, where the git config and hooks of the guide are set up, in the order written, substituting the arguments above for the placeholders.
- Do not add, skip, reorder or change any command. Never add `--no-verify` or `--force` beyond what the guide writes.
- Comments in the snippet are instructions. Follow them:
  - `⚠ CONFLICT`: stop, show the user the conflicting files, resolve them together as the comment describes, and continue only once the user agrees with the resolution.
  - A check that prints `STOP`: halt and report. Do not continue.
  - `# run the tests`: run the project's tests if it has any; otherwise ask the user to confirm they tested.
  - A comment describing the user's own work (for example `# fix and commit` or `# work, commit…`): stop there and hand over to the user (When it is the user's turn, below).
- If a command fails, stop and show the error. Use the recovery the guide's comments describe only with the user's go-ahead.

## When it is the user's turn

Wherever the action needs the user, hand over clearly instead of just stopping: a conflict to resolve, tests to confirm, a choice to make, a confirmation, or a step that is theirs by hand. In each case:

- **Say that it is their turn, and on what,** at the start of the message, in a line of its own, such as **Your turn: confirm that you tested <the branch>.**
- **Say what led here:** the command that stopped, its output, the conflicting files and both sides of each, briefly.
- **Say what is needed, as numbered steps,** with every value filled in (the branch, the files, the version). For a conflict, propose a resolution, which the user approves or changes.
- **Say what to answer, and what happens then,** such as "Say *tested* and I push the rebase (the next command of the guide)."
- Then end the turn: run nothing after it until the user answers.

When the action ends with work that is the user's (such as the guide's `# work, then run commit`), the summary's last line says so, in a line of its own: **Next, yours: …**, with the skill that comes after it.

## Steps that are the user's, on GitHub or elsewhere

Some steps of the action are not commands: the guide's comments give them to the maintainer, by hand, on GitHub's website or elsewhere (today, the approval of prod's deploy). Claude cannot do them. Find them by reading the section's comments, not from this skill, and hand each over as in the section above:

- **The opening line names where,** such as **Your turn, on GitHub: <the step, in the comment's words>.**
- **The steps are the comment's own lines,** in their order, with every placeholder filled in from the arguments (the version, the branch, a link that names them), and nothing added that the comment does not say. Where the comment points to another doc for the details, read that doc's section and take them from there.
- **What can go wrong** is what the comment says can go wrong, with what it says to do then.
- **What to tell Claude, and what happens next:** the next command of the section, named, such as "Tell me how it ended: I then run the commands after it."

When the user says it is done, run the section's next commands. The guide's own checks decide whether it really is done, such as a line that must print a given text, or STOP: on a STOP, say what was seen and hand over again.

## Starting again partway

If the skill is started again for a version or branch whose action was left partway, find where from the guide's own checks, not from this skill: the first check of the section that does not yet hold is where to resume, such as a merge commit that must be `main`'s last, or a tag that must exist. Say where it resumes, and why, before running anything.

One rule of the skill's own, whatever the guide says: never make, move or push again a tag that already exists. A step that would is skipped, and said so.

## A deploy the action starts

Where the section's comments say that a command starts a deploy that waits for the maintainer's approval (today, pushing the tag starts prod's), do not approve it, and do not deploy from the dev container. Hand it over as above, right after that command, with the clicks the comment gives, or the doc it points to. Ask the user to say how it ended, and with which step's log if it failed, and pass on what that doc says to do after a failure.

Give the deploy run's GitHub link in that message, as the first of its steps, so the user opens the run in one click. It is not a command of the guide: a read-only look, run right after the command that started the deploy, waiting until GitHub lists a run of the tag (the workflow the comment names, today `deploy.yml`; `$V` the version):

```sh
for i in $(seq 12); do
  url=$(gh run list --workflow deploy.yml --event push --branch "$V" --limit 1 --json url -q '.[0].url')
  [ -n "$url" ] && break
  sleep 5
done
echo "${url:-no run listed yet}"
```

If it prints `no run listed yet`, give the repository's Actions page instead, `https://github.com/<owner>/<repo>/actions/workflows/deploy.yml`, with the owner and repository from `gh repo view --json nameWithOwner -q .nameWithOwner`.

If the section has commands after it that do not depend on the deploy, say so in the same message: the user can answer *go on* to run them while it runs, or wait for it first.

## Afterwards: offer to sync feature branches

Only once every step of `merge-hotfix` has finished, including the clean-up, look at the local feature branches (named as the guide's `Naming` section says). If there are none, skip this section.

For each one, check its owner the way the `Roles` section describes. Offer to sync only the branches the user owns, or that have no commits yet; list any others as needing their owner to sync.

Hand it over as in When it is the user's turn, such as **Your turn: sync the hotfix into your feature branches now?**, listing the branches, and ask which ones to sync now. For each branch they pick, run the guide's action that brings a feature branch up to date with `dev` (today `### sync-feature-and-dev`). Read that section and run it with the rules above, including its conflict, `STOP` and test steps. If a sync stops, report it and don't start the next one. If the user says no, just mention that the branches pick up the hotfix the next time they are synced.

The guide does not require this step: the hotfix reaches feature branches at their next sync anyway. Offering it here is a workflow habit, so work in progress gets the fix right away.

Finish with a short summary of what changed: branches, commits, tags, and what was pushed.
