---
name: architecture-diagram
description: Draw or change the repo's architecture diagrams, strictly in C4, as one Squinch model in docs/diagrams/ rendered to one interactive HTML and served on a port. Use for any architecture, system, container or component diagram of this repo.
disable-model-invocation: false
---

The repo's architecture is one C4 model, drawn with Squinch. This skill says what the diagrams hold and how they are handed over; the Squinch skill says how to write them.

## First

Load the `squinch:squinch` skill before writing or changing a `.squinch` file, and follow its loop: `squinch check` after every edit, until it exits 0 with no diagnostics. Where this skill and the Squinch skill disagree (the files to hand over, the hand-over's text), this skill wins.

One step per request, as the repo works: one level, or one change, then report and wait.

## The files

- One model: `docs/diagrams/architecture.squinch`. Every element is defined once, and every diagram is a `view` of it. Never a second `.squinch` file that defines an element again.
- One output: `docs/diagrams/architecture.html`, rendered with `squinch render docs/diagrams/architecture.squinch -o docs/diagrams/architecture.html`. Every view is in it.
- No SVG and no PNG to keep: no `--sync`. To look at a view, render it to `<view>.check.png` in `docs/diagrams/`, open it, and delete it before handing over.
- Commit nothing unless asked.

## C4, strictly

The levels, top down, each a `view`:

1. **System landscape** (`view landscape`, first in the file, so the HTML opens on it): every person and software system, `include *`.
2. **System context**, one per software system of ours (`view context_<system>`): the system and its direct neighbours only, with `only <ids>` and `context off`. A person one step out stays when the system exists for them (the Manager, behind Excel and Power BI).
3. **Container** (`view <system>`, `scope <system>`): what runs or stores on its own: a server, a database, a job, a volume. Not a Docker container, not a module.
4. **Component** (`view <container>`, `scope <system>.<container>`): the parts of one container's code, each with one job. Components that belong together (one web app, what every web app shares) go in a nested `system` whose description starts with `[Group]`, opened in the component view with `expand`.

Every element says its C4 type and its technology:

- A leaf: `subtitle: "[Container: Lakebase]"`, `"[Component: NiceGUI]"`, `"[Software System]"`. A subtitle is cut at about 24 characters: one short technology; the rest goes in `description:`.
- A person or a system with children has no subtitle: its description starts with the type, `"[Person] …"`, `"[Software System] …"`, `"[Container: Python, NiceGUI] …"`.
- Every view has `show descriptions`, a title naming its level and scope ("System context diagram: Web apps", "Component diagram: Web apps server"), and a `legend`.

Relationships:

- Each arrow is labelled with a verb phrase ("Reads dimensions from") and its technology as `subtitle:` ("SQL", "Jobs API").
- An arrow goes from whoever starts the interaction, `->` for a request, `~>` for a stream, with no exception: a reader that pulls points at what it reads (Excel and Power BI: "Reads gold from" the warehouse).
- An arrow is drawn between the most detailed elements it joins: a component, else a container. A higher view gets one summary arrow per direction, written between the parents (`webapps -> dw`) right under the detailed ones it sums up, with a comment saying so: Squinch draws it in place of the detailed ones there. When a detailed arrow changes, check its summaries.

Names and descriptions:

- Landscape, context and container levels stay generic: "Reads dimensions from", not rooms; "Sensors", not the OnePen, with what is behind it today in the description ("today, a Bluelab OnePen"). Specifics (rooms, walks, GroSens) belong to the component level.
- `external` marks what is not ours (hatched). Something not connected yet is tagged `#planned`, with `color #planned amber` and the legend entry `#planned "Planned: not connected yet"` in each view that shows it.
- Every fact comes from the repo: `CLAUDE.md`, `docs/`, the code. A guess is said in the hand-over, never drawn as fact.

Layout: `direction right` on the landscape and the context views, so they read sources → warehouse → reports. Add a `rows` hint only to fix what a render shows.

## Hand-over

1. `squinch check` clean; every view changed looked at as a `.check.png`, then the PNGs deleted; the HTML rendered.
2. The HTML is served by the compose service `diagrams` (`docker/compose.yaml`), on Windows at `http://localhost:<DIAGRAMS_PORT>/architecture.html`, 8765 by default: a new render needs only a reload of the page. Start no server of your own. If the page does not open, the service is the user's to start on Windows: `docker compose -f docker/compose.yaml up -d diagrams` (the setup script's `up` starts it too).
3. The reply: the link, what changed, what was guessed, and what was seen in the renders.
