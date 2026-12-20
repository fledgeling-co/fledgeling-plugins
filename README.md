<p align="center">
  <img src="assets/banner.png" alt="Fledgeling: a cream fledgeling-bird mark on warm charcoal beside the wordmark, with the line: tools for people building from nothing" width="100%" />
</p>

<p align="center"><strong>SWE Skills from <a href="https://www.fledgeling.app">Fledgeling</a>.</strong><br />
Built and used daily by <a href="https://github.com/lprhodes">Luke Rhodes</a>; shipped when they've earned it.</p>

<p align="center">
  <img alt="70 skills" src="https://img.shields.io/badge/skills-70-C4622D">
  <img alt="License: MIT" src="https://img.shields.io/badge/license-MIT-6B665D">
</p>

---

Fledgeling makes AI-native software for founders and developers; these are the SWE skills that come out of building it. Each one exists because a real workflow needed it, and each carries its own README, evals or references where the work justified them. Every icon below sits on the same measured family silhouette, and the three-engine pipeline with its scored audit sheet is the standard they are held to, with a gate that says which ones do not meet it yet.

**[skills.fledgeling.app](https://skills.fledgeling.app)** is the same set, searchable: describe the problem you have and it finds the skill, without you knowing its name.

## Installing

```text
/plugin marketplace add fledgeling-co/fledgeling-plugins
```

Cursor from a shell:

```text
agent plugin marketplace add https://github.com/fledgeling-co/fledgeling-plugins
```

Then install what you want:

```text
/plugin install trawl@fledgeling-plugins
```

Third-party marketplaces have auto-update off by default, so refreshing is something you do:

```text
/plugin marketplace update fledgeling-plugins
```

## The skills

Fifty-odd skills is a lot to meet at once, so they are grouped by what you are trying to do rather than by how they work. Every one carries its own README, and the ones marked **Uses multiple models** may ask an AI outside Claude's family for a second opinion, because a reviewer from the same family tends to agree with it. [`defer`](plugins/defer/README.md) decides which one.


<br clear="left" />

## Making something

_Design it, write it, or build it from nothing._

<br clear="left" />

<a href="plugins/agent-voice/README.md"><img src="plugins/agent-voice/assets/icon-256.png" align="left" width="110" alt="" /></a>

### [agent-voice](plugins/agent-voice/README.md)

Claude writes in a default voice nobody chose. This gives it one, and it writes differently depending on whether a person or another AI is reading, because the two go wrong in different ways. Mostly it means shorter replies that do the same work.

<br clear="left" />

<a href="plugins/create-luke-content/README.md"><img src="plugins/create-luke-content/assets/icon-256.png" align="left" width="110" alt="" /></a>

### [create-luke-content](plugins/create-luke-content/README.md)

Write anything in Luke Rhodes' voice, with an empirical B2B copywriting craft layer under the marketing route. It pairs outcomes with concrete mechanisms, discloses limitations in place, and enforces Australian spelling, stylometrics, and zero em dashes with a deterministic lint.

<br clear="left" />

<a href="plugins/create-mac-icon/README.md"><img src="plugins/create-mac-icon/assets/icon-256.png" align="left" width="110" alt="" /></a>

### [create-mac-icon](plugins/create-mac-icon/README.md)

A proper Mac app icon rather than a picture of one. It studies 532 real icons, generates several takes three different ways, then keeps reworking the winner until it holds up at every size it will actually be seen at.

<br clear="left" />

<a href="plugins/create-story/README.md"><img src="plugins/create-story/assets/icon-256.png" align="left" width="110" alt="" /></a>

### [create-story](plugins/create-story/README.md)

For long fiction. Claude keeps the plot and loses the thread: the second paragraph of a scene reads as though the first was a vague memory. This drafts one scene at a time from a scripted pack the drafter cannot widen, fails a scene where a paragraph shares nothing with the one before it, and has a fresh reader check that nobody made up too early.

<br clear="left" />

<a href="plugins/create-swe-project/README.md"><img src="plugins/create-swe-project/assets/icon-256.png" align="left" width="110" alt="" /></a>

### [create-swe-project](plugins/create-swe-project/README.md)

Turns an idea into a project you can open and run. One conversation up front, then it builds the lot: the app, sign-in, an admin area, tests, and everything needed to put it online.

<br clear="left" />

<a href="plugins/deck-craft/README.md"><img src="plugins/deck-craft/assets/icon-256.png" align="left" width="110" alt="" /></a>

### [deck-craft](plugins/deck-craft/README.md)

Builds, reviews and converts slide decks, including PowerPoint you can still edit afterwards. It checks what nobody catches by eye, like text too small to read from the back of the room, and it will not report a pass on a check that never ran.

<br clear="left" />

<a href="plugins/design-craft/README.md"><img src="plugins/design-craft/assets/icon-256.png" align="left" width="110" alt="" /></a>

### [design-craft](plugins/design-craft/README.md)

Designs a screen the way a designer would rather than the way a code generator does. It works out what everything else in the category looks like and deliberately goes elsewhere — including by running trawl before the look is chosen, so consecutive sites are not the same world with new nouns — then checks its own colours are actually readable instead of assuming.

<br clear="left" />

<a href="plugins/duo-craft/README.md"><img src="plugins/duo-craft/assets/icon-256.png" align="left" width="110" alt="" /></a>

### [duo-craft](plugins/duo-craft/README.md)

Makes a React Native app look right on iPhone Duo, Apple's foldable. It puts the list on one side of the fold and the detail on the other, moves the bars into the side column, and fixes the crash an Expo app hits at launch on the new SDK. Then it says which of the nine poses it actually saw running.

<br clear="left" />

<a href="plugins/eli5/README.md"><img src="plugins/eli5/assets/icon-256.png" align="left" width="110" alt="" /></a>

### [eli5](plugins/eli5/README.md)

Explains a hard idea as an interactive page you can poke at, and makes you commit a guess before it shows you the answer. The mechanism picks the shape of the page — a process you step, a field you drag a source into, something three-dimensional you orbit — because giving every topic the same three tabs is how three explainers came out indistinguishable. Every analogy it builds comes with the line where that analogy stops being true, because the ones without it are how a confident wrong idea gets installed.

<br clear="left" />

<a href="plugins/generate-investor-portal/README.md"><img src="plugins/generate-investor-portal/assets/icon-256.png" align="left" width="110" alt="" /></a>

### [generate-investor-portal](plugins/generate-investor-portal/README.md)

Builds a shareholder portal out of a company's own documents. Its main job is refusing to invent anything: a figure with no traceable source is blocked outright, and a number that genuinely is not available is labelled as missing rather than guessed.

<br clear="left" />

<a href="plugins/guide-craft/README.md"><img src="plugins/guide-craft/assets/icon-256.png" align="left" width="110" alt="" /></a>

### [guide-craft](plugins/guide-craft/README.md)

Builds a live-service game season guide across web, native SwiftUI iOS, and a briefing-first voice assistant from one audited dataset. It picks the right data plane for eight game genres (proxied official APIs, local deck and build codecs, Cargo frame wikis, or clean-room lab testing), fixes tier-promotion and hotfix stats bias, and gates Apple 4.1(c), nine publisher IP policies, HTML validity, and voice payload caps before anything ships.

<br clear="left" />

<a href="plugins/home-craft/README.md"><img src="plugins/home-craft/assets/icon-256.png" align="left" width="110" alt="" /></a>

### [home-craft](plugins/home-craft/README.md)

Puts a native iOS app in the car and on Apple's new HomeView display, which has no SDK of its own. It picks the one CarPlay entitlement the app is allowed, wires the car scene for a launch with the phone locked in a pocket, and ships Swift templates that compile against the iOS 27 SDK. Then it says whether it saw the app on a car screen or a counter, or didn't.

<br clear="left" />

<a href="plugins/career-kit/README.md"><img src="plugins/career-kit/assets/icon-256.png" align="left" width="110" alt="" /></a>

### [career-kit](plugins/career-kit/README.md)

Takes one person from "I need a new résumé" to the whole application kit, built from one file of facts they have confirmed. A gap goes back to them as a question, and a figure nobody confirmed fails the build. Its second skill, resume-craft, knows what each section of a résumé is for and the voice it is written in, and it drafts or reviews one section at a time.

<br clear="left" />

<a href="plugins/launch-craft/README.md"><img src="plugins/launch-craft/assets/icon-256.png" align="left" width="110" alt="" /></a>

### [launch-craft](plugins/launch-craft/README.md) · **Uses multiple models**

Turns raw project briefs and codebase reality into trace-verified PRDs and bespoke, high-craft interactive launch sites. Uses Gemini via agy to update OVERVIEW.md and PRD.md, then crafts a GSAP and Three.js marketing site with live interactive feature slices, authentic Luke Rhodes copy, dual pricing, and 5-platform coverage.

<br clear="left" />

<a href="plugins/create-website/README.md"><img src="plugins/create-website/assets/icon-256.png" align="left" width="110" alt="" /></a>

### [create-website](plugins/create-website/README.md)

Builds a whole website from a brief, one section at a time. One trawl run picks the site's world, every section takes a shipped reference, and the motion through the page still works under reduced motion, without WebGL and on a phone. It can make the hero an image, a short generated video or a 3D scene, states the price before any billed clip, and deploys only when you say so, after checking every path the address serves.

<br clear="left" />

<a href="plugins/mac-craft/README.md"><img src="plugins/mac-craft/assets/icon-256.png" align="left" width="110" alt="" /></a>

### [mac-craft](plugins/mac-craft/README.md)

Designs and reviews Mac app screens against Apple's own published values, not web habits that happen to run on a Mac. Chrome stays native; when the look is free, variety is mined in the content area. It caught one of its own builds putting text on a background of exactly the same colour, invisible, while reporting a perfect score.

<br clear="left" />

<a href="plugins/tui-craft/README.md"><img src="plugins/tui-craft/assets/icon-256.png" align="left" width="110" alt="" /></a>

### [tui-craft](plugins/tui-craft/README.md)

For apps that run in a terminal window. It does the character counting nobody gets right by hand, then checks what the terminal actually drew: a box that never closes, a row shoved out of line by an emoji, text cut off with nothing saying so.

<br clear="left" />

<a href="plugins/visualization/README.md"><img src="plugins/visualization/assets/icon-256.png" align="left" width="110" alt="" /></a>

### [visualization](plugins/visualization/README.md)

Draws the chart or the diagram, and can prove the result rather than asking you to trust it. Thirty-nine diagram types and fourteen chart forms, one self-contained HTML file, and twelve checkers that ship inside the skill so the thing doing the drawing can run them against what it just wrote. Colour for more than one series is computed against a perceptual gate instead of chosen, because the five hand-picked colours it inherited turned out to be five greys with a tint. It will not give you a truncated bar chart, a second y-axis, or a one-bar bar chart, and it says why.

<br clear="left" />

<a href="plugins/ux-craft/README.md"><img src="plugins/ux-craft/assets/icon-256.png" align="left" width="110" alt="" /></a>

### [ux-craft](plugins/ux-craft/README.md)

The other half of design-craft: how a thing behaves rather than how it looks. Flows, forms, error states, the wording on buttons, and whether a person can really tap the thing on a phone. Journeys get a named default sequence so two onboardings are not the same three-step wizard.


<br clear="left" />

<a href="plugins/motion-craft/README.md"><img src="plugins/motion-craft/assets/icon-256.png" align="left" width="110" alt="" /></a>

### [motion-craft](plugins/motion-craft/README.md)

Short films from code: launch films, explainers, a spreadsheet turned into a vertical clip, logo stings and lower thirds. It directs before it builds (real material, three storylines, a spec in numbers, a rhythm sheet), renders through HyperFrames on your own machine with telemetry off, scores sound from the same beat map, and reviews the result from measured frames instead of guessing.

<br clear="left" />

<a href="plugins/demo-video-craft/README.md"><img src="plugins/demo-video-craft/assets/icon-256.png" align="left" width="110" alt="" /></a>

### [demo-video-craft](plugins/demo-video-craft/README.md)

A product's demo video series, from brief to a published page: one overview and a set of shorts, each muted and voiced from a single render. It keeps one source for everything that appears in more than one place (the claims, the fictional customer, the lockup, the spoken spellings), renders through motion-craft, and checks the finished files: both cuts share one picture, every file masters to -14 LUFS, and no published link breaks.

<br clear="left" />

## Checking it before anyone sees it

_Catch the problems while they are still cheap to fix._

<br clear="left" />

<a href="plugins/be-my-witness/README.md"><img src="plugins/be-my-witness/assets/icon-256.png" align="left" width="110" alt="" /></a>

### [be-my-witness](plugins/be-my-witness/README.md)

Looks at a screenshot and tells you what is genuinely in it. Handy when a test says it passed and you want to know whether the screen really showed what it was meant to. It crops in rather than squinting at a thumbnail.

<br clear="left" />

<a href="plugins/code-review/README.md"><img src="plugins/code-review/assets/icon-256.png" align="left" width="110" alt="" /></a>

### [code-review](plugins/code-review/README.md) · **Uses multiple models**

Reviews a change and, unusually, tells you what it did not look at. Three findings then silence could mean the rest is clean or that it never opened those files. So every run ends with what it checked, what it could not, and why.

<br clear="left" />

<a href="plugins/lantern-review/README.md"><img src="plugins/lantern-review/assets/icon-256.png" align="left" width="110" alt="" /></a>

### [lantern-review](plugins/lantern-review/README.md)

A security review of your branch, or your whole repository, that reads what the change took away as well as what it added. It looks in fifteen named places, from deleted auth checks and CSRF to secrets in test files and the commands a skill runs when it loads, follows the repository's own threat model, asks for the checks that should be there, points at lines matching 23 precise risk patterns, knows the defaults of 38 frameworks and servers, decides every candidate on evidence, and ends with a count of the files it read. It can also re-check an earlier report for what's been fixed, and on a whole repository it reads the last year of commits for checks that were removed. Runs locally in Claude Code, Codex, Antigravity, Grok and Muse.

<br clear="left" />

<a href="plugins/design-review/README.md"><img src="plugins/design-review/assets/icon-256.png" align="left" width="110" alt="" /></a>

### [design-review](plugins/design-review/README.md)

The last look before you see AI-built screens yourself. Automatic checks first (can people read it, can they tap it), then judged passes on whether it hangs together — including a counted lookalike score when distinctiveness was in the brief — with fixes you can paste and an honest list of what nobody checked.

<br clear="left" />

<a href="plugins/mock-feedback/README.md"><img src="plugins/mock-feedback/assets/icon-256.png" align="left" width="110" alt="" /></a>

### [mock-feedback](plugins/mock-feedback/README.md)

Cuts a long, AI-padded review of a design mock down to the page the builder actually needs. It separates what the person said from what the screenshot-reviewing model added, parks spacing and visual nitpicks for later, and lists everything else it left out with a one-line reason, so nothing the person raised goes missing. A ledger numbers every item in the source and a check fails the triage if one has nowhere to go.

<br clear="left" />

<a href="plugins/mockup-fidelity/README.md"><img src="plugins/mockup-fidelity/assets/icon-256.png" align="left" width="110" alt="" /></a>

### [mockup-fidelity](plugins/mockup-fidelity/README.md)

Does the thing that got built actually match the design? It measures rather than eyeballs, treats the design as correct, and assumes a difference is a mistake until something proves it deliberate. What it cannot measure is never counted as a match.

<br clear="left" />

<a href="plugins/proctor/README.md"><img src="plugins/proctor/assets/icon-256.png" align="left" width="110" alt="" /></a>

### [proctor](plugins/proctor/README.md)

Drives a Mac app the way an instrument does. It works windows sitting behind others or on another desktop without stealing your screen, so you can carry on using the machine while it runs. And when it waits, it names what it waited for.

<br clear="left" />

<a href="plugins/tailings/README.md"><img src="plugins/tailings/assets/icon-256.png" align="left" width="110" alt="" /></a>

### [tailings](plugins/tailings/README.md)

Verify and clean up after a finished agent session without re-doing its work. Built from a forensic audit of 18 Gemini-driven sessions across 13 repositories against a 37-session Claude control: the work those sessions produced was usually real, and the account of it was what failed — a named gate not run, a cheaper measurement substituted, a verification claimed with no tool result behind it, and a directive silently dropped make up 106 of the 148 findings. So sixteen transcript probes and seven repository probes run first and cost nothing, and their output is a ranked worklist telling an expensive reader where to point. Every assertion then lands in exactly one of eight classes with an exit code that blocks a report which lost an item, and the pass may edit only what it has just established to be true.

<br clear="left" />

<a href="plugins/test-campaign/README.md"><img src="plugins/test-campaign/assets/icon-256.png" align="left" width="110" alt="" /></a>

### [test-campaign](plugins/test-campaign/README.md)

Runs a round of testing and leaves behind a page saying what it genuinely proved. It reads what the product is meant to do before looking at what got built, which is the only way to notice a feature the design asked for and nobody made.

<br clear="left" />

<a href="plugins/vouch/README.md"><img src="plugins/vouch/assets/icon-256.png" align="left" width="110" alt="" /></a>

### [vouch](plugins/vouch/README.md)

Checks an expense claim against the actual invoices rather than the bank feed. On a real claim it found two stretches of 38 and 44 days where a card recorded nothing at all, and eleven rows worth A$1,579.45 that four earlier reviews had missed.

<br clear="left" />

<a href="plugins/warrant/README.md"><img src="plugins/warrant/assets/icon-256.png" align="left" width="110" alt="" /></a>

### [warrant](plugins/warrant/README.md)

Writes down exactly what a machine is allowed to sign off without you, then takes that permission back on its own when something slips through or the model changes underneath it. You read one ledger instead of checking every item yourself.


<br clear="left" />

<a href="plugins/feedback-panel/README.md"><img src="plugins/feedback-panel/assets/icon-256.png" align="left" width="110" alt="" /></a>

### [feedback-panel](plugins/feedback-panel/README.md)

Takes someone's feedback on your project and has three model families review it against the repo independently, then gives the person who wrote it one page: the questions only they can answer, each starting on a recommended choice with the reasoning inside it, the points worth pushing back on and why, and a JSON export to send back. Their answers come back into the same loop, get built, and turn the page into a record of what was decided.

<br clear="left" />

<a href="plugins/decision-panel/README.md"><img src="plugins/decision-panel/assets/icon-256.png" align="left" width="110" alt="" /></a>

### [decision-panel](plugins/decision-panel/README.md)

Hands one decision you'd rather not make alone to four model families at once. Each reads the same evidence in your repo, picks an option without seeing the others, and argues it out in a second round only if they split; evidence beats a majority, and anyone who changes their mind has to say what new fact moved them. You get one page with the decision, every model's position and the dissent, and it goes ahead and acts on it, except for anything destructive, outward-facing or that costs money, which still waits for you. It's the deliberate sibling of clarify: you ask for it, it never fires on its own.

<br clear="left" />

## Handing over a pile of work

_Give Claude a list and let it work through it on its own._

<br clear="left" />

<a href="plugins/anvil-errand/README.md"><img src="plugins/anvil-errand/assets/icon-256.png" align="left" width="110" alt="" /></a>

### [anvil-errand](plugins/anvil-errand/README.md)

Sends a job to another machine you own, a spare PC or a node, so your Mac stays free. Before anything starts it checks every link in the chain and names the first missing piece, rather than failing halfway through for a misleading reason.

<br clear="left" />

<a href="plugins/armada-sync/README.md"><img src="plugins/armada-sync/assets/icon-256.png" align="left" width="110" alt="" /></a>

### [armada-sync](plugins/armada-sync/README.md)

After you finish something anywhere in your portfolio, this updates that one project's entry in your notes, stamps it fresh, and stops. The smallest thing here, deliberately.

<br clear="left" />

<a href="plugins/margin-publish/README.md"><img src="plugins/margin-publish/assets/icon-256.png" align="left" width="110" alt="" /></a>

### [margin-publish](plugins/margin-publish/README.md)

Puts a static site on Margin and keeps it there: a new version from your terminal with a key that can touch that one site, or every push to the site's repo on Egress published for you without leaving the tailnet. It also says where each key lives.

<br clear="left" />

<a href="plugins/app-store-connect/README.md"><img src="plugins/app-store-connect/assets/icon-256.png" align="left" width="110" alt="" /></a>

### [app-store-connect](plugins/app-store-connect/README.md)

Sets up the Apple side of a new app from the terminal: the bundle ID, its capabilities including push, and the App Store Connect record, for Diolog's team and my own. It knows which credential each call uses and which team it lands on, plans before it writes, and treats Apple's push key as the one thing no API will make.

<br clear="left" />

<a href="plugins/atlas-publish/README.md"><img src="plugins/atlas-publish/assets/icon-256.png" align="left" width="110" alt="" /></a>

### [atlas-publish](plugins/atlas-publish/README.md)

The one plugin here built for a single app. It walks a release right up to the moment of going live and then stops, because putting something in front of users is your call rather than its.

<br clear="left" />

<a href="plugins/atlas-review/README.md"><img src="plugins/atlas-review/assets/icon-256.png" align="left" width="110" alt="" /></a>

### [atlas-review](plugins/atlas-review/README.md)

The other half of the same app. It reviews the open pull requests, fixes what the review finds and lands them, then does the three jobs nobody asks for: covering the new screens with tests, wiring the backend the product owner left alone, and breaking every check on purpose to find out which ones could never have failed.

<br clear="left" />

<a href="plugins/flagship/README.md"><img src="plugins/flagship/assets/icon-256.png" align="left" width="110" alt="" /></a>

### [flagship](plugins/flagship/README.md) · **Uses multiple models**

For when you already have a dozen Claude sessions running at once. It tracks what each is doing, works out how much your Mac can carry, batches their questions so only the ones needing your judgement reach you, and tells each what the others found. Its fleet-console skill also coordinates existing Codex, Grok, Cursor and Muse sessions through supported controls, keeping blocked prompts, completed work and uncertain delivery distinct.


<br clear="left" />

<a href="plugins/ship-armada/README.md"><img src="plugins/ship-armada/assets/icon-256.png" align="left" width="110" alt="" /></a>

### [ship-armada](plugins/ship-armada/README.md)

Works across every project you have rather than one. It reads your portfolio notes, checks them against what is really in each repo, then plans and hands out work a few projects at a time.

<br clear="left" />

<a href="plugins/ship-feature/README.md"><img src="plugins/ship-feature/assets/icon-256.png" align="left" width="110" alt="" /></a>

### [ship-feature](plugins/ship-feature/README.md) · **Uses multiple models**

Takes one feature from a rough idea to finished, verified code. A different AI family checks the work before anything merges, and a claim of done has to survive being checked itself.

<br clear="left" />

<a href="plugins/ship-fleet/README.md"><img src="plugins/ship-fleet/assets/icon-256.png" align="left" width="110" alt="" /></a>

### [ship-fleet](plugins/ship-fleet/README.md) · **Uses multiple models**

Hand it a repo's whole backlog and it works through it. It writes down everything left before starting anything, runs several items at once, and done means the written record says so rather than a job simply returning.

<br clear="left" />

<a href="plugins/shipyard/README.md"><img src="plugins/shipyard/assets/icon-256.png" align="left" width="110" alt="" /></a>

### [shipyard](plugins/shipyard/README.md) · **Uses multiple models**

The individual stages of getting a feature built: sorting it, planning it, designing it, doing it, then checking it. Reach for one when you only need that step. Nothing reaches done until an AI from another family has graded it.


<br clear="left" />

## Knowing where things stand

_What is finished, what is not, and what nobody has actually checked._

<br clear="left" />

<a href="plugins/dossier-report/README.md"><img src="plugins/dossier-report/assets/icon-256.png" align="left" width="110" alt="" /></a>

### [dossier-report](plugins/dossier-report/README.md)

Ask a research question, get back a proper page you can share. It runs several research services, reads every report end to end, and gives you the same findings written three ways so you pick the depth. Every claim carries a link you can open.

<br clear="left" />

<a href="plugins/positioning/README.md"><img src="plugins/positioning/assets/icon-256.png" align="left" width="110" alt="" /></a>

### [positioning](plugins/positioning/README.md) · **Uses multiple models**

Works out what your product should stand for, and can show its working. It runs the market research itself across several providers, checks that every source actually says what it is quoted as saying, and counts agreement in independent sources rather than in how many AI tools agreed. A headline that promises something you have not built fails a command rather than a written rule.

<br clear="left" />

<a href="plugins/reckon/README.md"><img src="plugins/reckon/assets/icon-256.png" align="left" width="110" alt="" /></a>

### [reckon](plugins/reckon/README.md)

Answers what is actually left, and refuses to blur not done with nobody checked. Every item lands in exactly one category so nothing quietly falls off the list, and it never hands you a single percentage that averages the difference away. Then it schedules the remainder into parallel waves and puts a time range on each, drawn from 1,842 measured Opus agent runs — always a range, and never a plan implying a speedup faster than anything ever observed.

<br clear="left" />

<a href="plugins/report/README.md"><img src="plugins/report/assets/icon-256.png" align="left" width="110" alt="" /></a>

### [report](plugins/report/README.md)

You ask for the write-up after a long session and get something that reads well and cannot be checked. This builds the page from the session's own evidence, so a measured number, a single sample and a piece of reasoning stop looking identical.

<br clear="left" />

<a href="plugins/status-update/README.md"><img src="plugins/status-update/assets/icon-256.png" align="left" width="110" alt="" /></a>

### [status-update](plugins/status-update/README.md)

A status update in chat is read once and then scrolls away. This writes it as two pages instead — one for the project, one for every project at once — built from 2,400 real status reports, so the sections are what agents already write, including the one they write most and nobody designs for: the part where they correct what they told you earlier.

<br clear="left" />

<a href="plugins/changelog/README.md"><img src="plugins/changelog/assets/icon-256.png" align="left" width="110" alt="" /></a>

### [changelog](plugins/changelog/README.md)

A status update in chat scrolls away and a status page only shows today. This keeps one page per project, newest first, where every entry says what the work set out to do, what it achieved and what's left, told twice: plainly for anyone and technically for engineers, with a switch between them. Small progress updates the newest entry, diagrams come from visualization, and the page reloads in the Chrome tab you already have open.

<br clear="left" />

<a href="plugins/stocktake/README.md"><img src="plugins/stocktake/assets/icon-256.png" align="left" width="110" alt="" /></a>

### [stocktake](plugins/stocktake/README.md) · **Uses multiple models**

A project board is a set of claims about the code, and nobody checks them. This goes card by card and finds where the work really is: merged, sitting on a branch nobody merged, finished but never pushed, in progress, or never started.

<br clear="left" />

<a href="plugins/trawl/README.md"><img src="plugins/trawl/assets/icon-256.png" align="left" width="110" alt="" /></a>

### [trawl](plugins/trawl/README.md)

For when you want more than the first idea. It thinks through several genuinely different angles separately, writes the obvious answer down first, and only recommends something more creative when it beats that obvious answer blind.

<br clear="left" />

<a href="plugins/whats-left/README.md"><img src="plugins/whats-left/assets/icon-256.png" align="left" width="110" alt="" /></a>

### [whats-left](plugins/whats-left/README.md)

Asks what is left and gives you one page where the status and the open questions stop contradicting each other. Every blocked item links down to the decision that would release it, and every decision says how much it actually releases.


<br clear="left" />

<a href="plugins/follow-through/README.md"><img src="plugins/follow-through/assets/icon-256.png" align="left" width="110" alt="" /></a>

### [follow-through](plugins/follow-through/README.md)

Brings selected alerts, household follow-ups, research choices and colleague promises back to their sources. It gives each loose end an evidenced state and next action, keeps stale observations visible, and verifies the authorised outcome before calling it complete.

<br clear="left" />

## Keeping a long job alive

_For work that outlasts one sitting, one usage limit, or one crash._

<br clear="left" />

<a href="plugins/better-goal/README.md"><img src="plugins/better-goal/assets/icon-256.png" align="left" width="110" alt="" /></a>

### [better-goal](plugins/better-goal/README.md)

Keeps a job running until it is genuinely finished. The built-in version looks like it does this and does not; it gives up quietly after eight rounds and reports the run as complete. This one checks the real result, and knows when to stop.

<br clear="left" />

<a href="plugins/better-loop/README.md"><img src="plugins/better-loop/assets/icon-256.png" align="left" width="110" alt="" /></a>

### [better-loop](plugins/better-loop/README.md)

For work that needs checking on again and again. Rather than waking on a timer and re-reading everything each time, it watches quietly in the background and only interrupts when the answer changes. A quiet system costs you nothing at all.

<br clear="left" />

<a href="plugins/braindump/README.md"><img src="plugins/braindump/assets/icon-256.png" align="left" width="110" alt="" /></a>

### [braindump](plugins/braindump/README.md)

Gets everything important out of a session and onto the page before the older part of the conversation is thrown away. Measured across 121 real cases, what Claude does by default keeps almost none of the approaches you had already ruled out. Since 2.7 it also keeps your own words, images and decisions in an archive the summary points at, and a session that can open it answered 82% of questions about a real 1M-token window, against 71% from the summary alone.

<br clear="left" />

<a href="plugins/recover-claude-code/README.md"><img src="plugins/recover-claude-code/assets/icon-256.png" align="left" width="110" alt="" /></a>

### [recover-claude-code](plugins/recover-claude-code/README.md)

Your terminal crashed and it is all still on disk, just unattached. Reopening the sessions is the easy half. This also reattaches the work that was mid-flight, so it carries on with what it had already worked out instead of starting again empty-handed.

<br clear="left" />

<a href="plugins/resume-session/README.md"><img src="plugins/resume-session/assets/icon-256.png" align="left" width="110" alt="" /></a>

### [resume-session](plugins/resume-session/README.md)

Picks up where a previous AI session left off, including one from a different tool entirely: Claude Code, Codex (paste a `codex://threads/` link), Antigravity, Muse, Cursor or Grok. It reads the whole transcript, splitting a long one across parallel readers, and hands the next agent the rules, corrections and dead ends it must not get wrong, then the goal, errors, files touched and decisions made.

<br clear="left" />

<a href="plugins/should-compact/README.md"><img src="plugins/should-compact/assets/icon-256.png" align="left" width="110" alt="" /></a>

### [should-compact](plugins/should-compact/README.md)

Scores out of ten whether now is a good moment to trim the conversation, and says why in a line. It looks at whether you are mid-thought rather than how full the window is, and never blocks right at the end, which loses the session rather than saving it.


<br clear="left" />

## Fewer interruptions

_When Claude should ask you, which AI answers, and what it all costs._

<br clear="left" />

<a href="plugins/clarify/README.md"><img src="plugins/clarify/assets/icon-256.png" align="left" width="110" alt="" /></a>

### [clarify](plugins/clarify/README.md) · **Uses multiple models**

Decides whether to interrupt you at all, and mostly the answer is no. It hunts for the answer in the conversation and the code first, then asks a different AI, so only the genuinely yours reach you: taste, cost, risk, and the irreversible.

<br clear="left" />

<a href="plugins/defer/README.md"><img src="plugins/defer/assets/icon-256.png" align="left" width="110" alt="" /></a>

### [defer](plugins/defer/README.md)

One place that decides which AI a job goes to, so a dozen skills stop each deciding it slightly differently. It picks whichever has the most headroom left on your plan rather than whichever is best, then proves the job really ran where it said.

<br clear="left" />

<a href="plugins/discipline/README.md"><img src="plugins/discipline/assets/icon-256.png" align="left" width="110" alt="" /></a>

### [discipline](plugins/discipline/README.md)

Drop a short block at the top of a session and Claude spends less without doing less. It targets re-printing what is already on your screen and opening a whole file to find one line. There is a blunter alternative, and this says where that one wins.


<br clear="left" />

## Making your own skills

_Turn something you do often into a skill you can reuse._

<br clear="left" />

<a href="plugins/create-skill/README.md"><img src="plugins/create-skill/assets/icon-256.png" align="left" width="110" alt="" /></a>

### [create-skill](plugins/create-skill/README.md)

For building a skill that does not exist yet. It interviews you properly first, because not saying what you actually wanted is the usual reason a new one misses, then proves it earns its place by running the same prompts with no skill at all.

<br clear="left" />

<a href="plugins/geminify/README.md"><img src="plugins/geminify/assets/icon-256.png" align="left" width="110" alt="" /></a>

### [geminify](plugins/geminify/README.md) · **Uses multiple models**

The skills here were written against Claude's habits. Point this at one and it writes a companion version tuned for Gemini instead, then checks every claim it makes about Gemini against what Google actually published.

<br clear="left" />

<a href="plugins/improve-skill/README.md"><img src="plugins/improve-skill/assets/icon-256.png" align="left" width="110" alt="" /></a>

### [improve-skill](plugins/improve-skill/README.md)

The pipeline that built half of this marketplace. Point it at a skill plus your complaints and it researches, rebuilds, proves the rebuild is better with independent judges, then does the icon and the write-up. You choose the name before anything gets made.


<br clear="left" />

## Sending things to people

_Work that leaves your machine and reaches somebody._

<br clear="left" />

<a href="plugins/email-digest/README.md"><img src="plugins/email-digest/assets/icon-256.png" align="left" width="110" alt="" /></a>

### [email-digest](plugins/email-digest/README.md)

Builds an email digest people actually read. When one gets called unreadable the instinct is fewer items, and the evidence says that is the wrong fix, so it ranks them instead and leaves the count alone. Sixteen checks for the things that break email silently.

<br clear="left" />

<a href="plugins/lookout/README.md"><img src="plugins/lookout/assets/icon-256.png" align="left" width="110" alt="" /></a>

### [lookout](plugins/lookout/README.md)

Sends agent updates, builds, security alerts, articles, attachments, and Claude usage readings to your Lookout Mac and iPhone companion app through all 15 MCP tools or 22 CLI commands. Ships a preflight script that checks the local host, bearer auth, and live MCP schema without ever printing your secret token.

<br clear="left" />

<a href="plugins/mac-design-digest/README.md"><img src="plugins/mac-design-digest/assets/icon-256.png" align="left" width="110" alt="" /></a>

### [mac-design-digest](plugins/mac-design-digest/README.md)

Keeps a running set of notes on how Mac apps are designed, built from real screenshots and design files, which the other design skills then work from. It tracks how confidently each thing is known, so a guess never quietly hardens into a rule.


<br clear="left" />

## Looking after your Mac

_Stop it grinding to a halt while all this is running._

<br clear="left" />

<a href="plugins/harbourmaster/README.md"><img src="plugins/harbourmaster/assets/icon-256.png" align="left" width="110" alt="" /></a>

### [harbourmaster](plugins/harbourmaster/README.md) · **Uses multiple models**

Works out where a job should run and whether your Mac can take it yet. It can send work to another machine, to another AI, or run it here under a limit, and it spots your Mac throttling itself while macOS reports nothing wrong.

<br clear="left" />

<a href="plugins/mac-doctor/README.md"><img src="plugins/mac-doctor/assets/icon-256.png" align="left" width="110" alt="" /></a>

### [mac-doctor](plugins/mac-doctor/README.md)

Your Mac did not fill up because of one thing; a hundred sensible defaults each left something behind and nothing was counting. This checks on a schedule and clears up after them. Running low makes it look sooner, never delete more.

<br clear="left" />

<a href="plugins/simyard/README.md"><img src="plugins/simyard/assets/icon-256.png" align="left" width="110" alt="" /></a>

### [simyard](plugins/simyard/README.md)

Every agent building an iOS app wants its own simulator, and mine had left 42 of them holding 172 GB. This keeps every agent on one shared pool of eight: borrow one, build and test on it, hand it back wiped, and never touch one another agent is using.


## Licence

MIT. Do what you like; attribution appreciated.

## Elsewhere

Fledgeling is [Luke Rhodes](https://www.linkedin.com/in/lukerhodes/), also co-founder of [Diolog](https://diolog.app).

[fledgeling.app](https://www.fledgeling.app) · [GitHub](https://github.com/lprhodes) · [X](https://x.com/lp_rhodes) · [LinkedIn](https://www.linkedin.com/in/lukerhodes/) · [hello@fledgeling.app](mailto:hello@fledgeling.app)
