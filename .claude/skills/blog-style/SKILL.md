---
name: blog-style
description: House writing style for this blog. Use when drafting, rewriting, editing or reviewing a post or page under content/, or when writing LinkedIn, Reddit or Hackaday text to share a post.
---

# Blog style

Posts here are **plain and proven**: plain enough for a reader from another field, with every claim backed by a number, a test or a source.

This skill decides what goes in, in what order, and how it is explained. The `avoid-ai-writing` skill cleans the sentences afterwards. `CLAUDE.md` holds the SEO rules. A request to apply this style authorizes restructuring, cutting and retitling the post, but not new facts.

## Readers

One post serves three readers, in layers.

| Layer | Reader | They leave with |
|---|---|---|
| First screen: title, opening, one image | Recruiters, sponsors, anyone arriving from a shared link | The problem, what was built, and one result |
| Headings, figures, captions | Skimmers | The whole story in outline |
| Body | Electronics hobbyists and software developers | The mechanism, and enough detail to judge or reuse it |

Hobbyists may not know Go. Developers may not know what a transistor gate does. Assume neither knows ham radio.

## Steps

### 1. Collect the facts

Read the post, the related posts in its series, and the project's repo if it is on disk (design docs, decision records, test results). List:

- **The finding:** the most useful result, for the opening and the body. It never goes in the title. It is often buried halfway down, or only in the repo.
- **The key design decision:** the choice that best shows engineering judgment, such as an architecture, a safety rule or a trade-off, and what it made possible. Look in decision records, the README's architecture section, package layout and tests. Signs that you found it: Jesus calls it the part they're proud of, "how I build things", or it explains why several other things work. Choose it before you choose the order, never by what already sits near the top.
- **The evidence:** measurements with units, test names, versions, error output.
- **The ownership ledger:** for each main decision, whether Jesus made it, worked it out with an AI assistant, or left it to the assistant.

Done when the key design decision is written down in one sentence, every claim you plan to make points to a source, and every main decision has an owner. Ask Jesus about unknown owners. Until there is an answer, describe the decision without naming who made it. Ask too before publishing a mishap that exists only in the repo.

### 2. Order the post

1. **Opening:** two or three short paragraphs. The problem in everyday words, what was built, the finding. A reader who stops here can say what the project is.
2. **Image:** the finished thing if there is one, otherwise the diagram.
3. **How the AI was used**, when it had a part (see Ownership).
4. **Sections**, each answering one question the previous one raises. Lead with the answer, then the reason, then the evidence.
5. **Ending:** the last useful fact, a known limitation, or one sentence linking the next post.

**The key design decision goes near the top. This is a gate, and `check.py` enforces it.**

- Give it its own section, first or second after the opening (the section on working with AI doesn't count). Features, usage and history come after it.
- Show it there with a diagram, short code, a table or numbered steps.
- Say what it made possible in the opening, so a reader who stops there still sees it.
- Declare it in the front matter with the exact heading: `keyDesign = "Every instrument sits behind an interface"`.
- A post with no design of its own, such as a tour or a debugging story, declares why: `keyDesign = "none: <reason>"`. Tell Jesus whenever you use this.

When the section needs a term that the post explained later, define the term there and move the section up.

Headings are plain statements that make sense to someone who hasn't read the section. Use sentence case.

| Rejected | Plain |
|---|---|
| Watching the wire | Hamlib was changing my VOX delay |
| Who did what | How I worked with Claude Code |
| The capacitor that remembered | A capacitor kept its charge after a reset |
| Thirty seconds of nothing | The radio sent an empty carrier for 30 seconds |
| The gateway delivers, the agent thinks | The gateway handles messages, the agent runs the model |

Done when the headings, read alone, tell the story, and `check.py` reports no problem with `keyDesign`.

### 3. Title and summary

**A title names the thing and the topic, like a section in a manual.** The story, the result and the bugs go in the post.

| Rejected by Jesus | Approved |
|---|---|
| Keying an IC-910H from software, and three bugs I hit | Hardware PTT support in RadioCTL for the Icom IC-910H |
| My IC-910H transmitted silence, so I built a PTT circuit | Audio and PTT interface for the Icom IC-910H |
| A 1 ms glitch keyed my PTT circuit until I changed one part | Bench tests of the IC-910H PTT circuit |
| ESP32 deep sleep drain: one GPIO reset kept a rail powered | Fixing deep sleep power usage on the ESP32 LoRa board |
| ESP32 LoRa node: from 703 µA to 27 µA in deep sleep | Pull-ups, GPIO and deep sleep current on the LoRa node |

- Use the product, part or project name first, then what the post covers. 60 characters or less.
- Leave out "I" and "my", counts of bugs or lessons, cause-and-effect clauses, before/after numbers, questions, jokes and AI as a selling point.
- Test it: would this line look normal in the table of contents of a manual? Would someone who knows the subject search for these words?
- If the current title already passes, keep it. Jesus's plain titles beat a clever rewrite.
- `seoTitle` follows the same rules. Use it for an exact error message or part number that people search for.
- The summary says what the post covers, in plain sentences, with no teaser at the end.

**Jesus approves every new or changed title before it goes in a post.** Show the current title, the proposed one and nothing else to decide, then stop and wait. After the OK, add it to `approved-titles.txt`. Never add a title that Jesus hasn't approved: `check.py` fails until it's listed.

### 4. Write

**Explain**
- Define each term where it first appears, in the same sentence or the next: "PTT (push-to-talk), the command that switches the radio to transmit".
- Explain what a thing does before naming its package, flag or protocol.
- When a term is used once and the story survives without it, cut the term.
- Name the thing: "the serial layer", with the package name in backticks if a reader would look for it.

**Prove**
- Give each decision its reason and the alternative it beat, then the test or number that supports it.
- State numbers with units and conditions. Say whether a number was measured, estimated or a target.
- Say what is unknown, untested or still broken, in the section where it matters.

**Keep it plain**
- One idea per sentence. Split sentences over 25 words.
- One topic per paragraph, four sentences at most.
- Active voice and present tense for how things work, past tense for what happened. "I" for Jesus, "you" for the reader.
- Contractions are fine. Use commas, periods and parentheses in place of em dashes and semicolons.
- Say it straight, the way you'd explain it to a colleague at the bench. Name the thing, say what it does, then why. This covers titles, headings, captions and text. Rewrite as a plain statement any riddle, paradox, metaphor, catchphrase, mirrored pair ("I brought X, it brought Y") or punchline that closes a paragraph. If a sentence needs a second read, rewrite it.
  - Convoluted: "The program that tests my hardware can itself be tested without any."
  - Plain: "I can test benchctl without any instruments plugged in. Each instrument sits behind a Go interface, so the tests use fake instruments."
- Prefer the literal statement. "If the queue is full, the block is dropped" needs no line about philosophy after it.
- Keep Jesus's asides when they state a plain opinion: "buying them is not as fun as building". An old line that is wordplay gets rewritten too, even if it was in the original.

**Show**
- Introduce each figure or code block with what to look for, and follow it with what it means.
- Keep a code block only if the text refers to something in it. Trim it to those lines.
- Use a table for byte layouts, pinouts and comparisons, a numbered list for sequences, and bullets for parallel items.
- Draw wiring and signal paths as a diagram, never as a paragraph of pin names.
- **Show every part you name.** `check.py` enforces this for part numbers and figures.
  - The first section that discusses a part (C2, Q4, a regulator, an enable pin) shows a crop of the schematic right there, with the parts marked and their jobs in the caption. A crop beats the full sheet: the reader should find the part in a second.
  - Later sections that name it link to that crop: `[C2](gate-schematic.png)`. From another post, use the full path: `/blog/<slug>/gate-schematic.png`.
  - Name the file `<what>-schematic.png`. Export it from the KiCad project (`kicad-cli sch export pdf`, then `pdftoppm`), using the revision the post is about, and check that the values match the text.
  - "The plot", "the screenshot", "the diagram" and "the datasheet" are links whenever the image isn't directly above or below.
  - Code, tests, decision records and raw data in a public repo get a link where they're mentioned. RadioCTL is at https://github.com/jescarri/radio-ctl. Open every link before finishing.

### 5. Ownership

The post should show that Jesus knows the subject and directs the AI. Show it with decisions and evidence; let the reader draw the conclusion.

- Put one short section near the top, with a heading that names the assistant, such as "How I worked with Claude Code": Jesus's rules and decisions, the assistant's work, and how the results were checked. In a series, the first post carries it and later posts link to it.
- "I decided", "I chose" and "I measured" follow the ledger. Joint work reads as joint: "I asked why not WebSocket, and we compared the two."
- Name the assistant where it did something specific, including when it was wrong and how that was caught.

### 6. Clean and check

1. Run `avoid-ai-writing` in edit mode with `--context technical-blog`. If it isn't installed, say so and continue.
2. Run `python3 .claude/skills/blog-style/check.py content/blog/<slug>/index.md` until it exits 0. A post that fails is not finished: fix the post, never the declaration or the checker. Then confirm what the script can't: `keyDesign` names the real key decision, and the opening mentions what it made possible.
3. Run `check.py --review <post>`. It prints the title, headings, opening and short sentences, where wordplay hides. Read every line and rewrite the ones that aren't plain statements. When Jesus rejects a phrase, add it to `BANNED` in `check.py`.
4. Run the build check in `CLAUDE.md`.
5. Compare with the previous version: every fact dropped was dropped on purpose, and every fact added has a source.

Report the key design decision and the section it's in, what was cut, what was added and from where, and any question left for Jesus.

### 7. Link the post and the repo to each other

- **Post to repo:** link the project's public repo in the first screen, and the exact file, test or decision record where the text mentions it. `check.py` fails a post with no `https://github.com/jescarri/` link, unless the front matter has `repo = "none: <reason>"`.
- **Repo to post:** the README of every repo the post covers has a "Blog posts" section near the top, linking to `https://jesus.identitylabs.mx/blog/<slug>/` (lowercase slug) with the post's current title. Check it with `gh api repos/jescarri/<repo>/readme -H 'Accept: application/vnd.github.raw' | rg 'identitylabs.mx/blog'`.
- If the link is missing or the title is old, fix it in a fresh clone, touching only the README, once Jesus has approved the title. Push to the default branch. Open a pull request only where a rule requires one (`gh api repos/jescarri/<repo>/rules/branches/<branch>`), as in go-joplin.
- In open-nipper and go-joplin a push to `main` publishes a release. Put `[skip ci]` in the commit message, and in the pull request title.
- Projects also on gitlab.identitylabs.mx have a separate history. The change goes to GitHub. Tell Jesus that the GitLab copy needs the same change.

Done when both directions are linked with the current title, and the report lists each commit or pull request.

## Sharing a post

For LinkedIn, Reddit or Hackaday text, read [sharing.md](sharing.md).
