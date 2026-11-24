# RDG-12 ★ · Live explain-back on an unseen codebase (gate)

**AI policy: OFF** · 90 minutes reading + 30-minute live session · Competencies: C2 reading & explanation, C1 mental models, C6 communication

## Why no tools here

This is the test the whole track builds to: you get unfamiliar code and explain what it does, where it might fail and what you would test, while two seniors listen. It is live because reading is a live skill. In real work you have to explain code to colleagues in meetings, in incidents and in reviews, without preparing a document first.

There is no agent in the room, and you won't have one in the meetings this prepares you for.

## Brief

At the scheduled time a codebase you haven't seen appears in your sandbox, in your primary language. It comes from a held-back pool, and it contains storage, concurrency and a network interface, though not in the form you built them in Fundamentals.

You have **90 minutes** to read it, alone. You may run it, use a debugger, take notes, and draw diagrams. No agents, no web search (the documentation mirror is available).

Then you have a **30-minute live session** with two seniors (your reviewer plus one other):

- **5 minutes:** your summary. What is this, how is it structured, how does a request flow?
- **15 minutes:** their questions. They will point at code and ask you about it.
- **10 minutes:** failure and testing. Where is it most likely to fail, and what would you test first?

Bring your notes. You will not be asked to write code.

## Before the day

Read `RDG-12/PREPARATION.md`. It has a way to split the 90 minutes, the kinds of question you'll be asked, and how to practise. Practise at least three times on code you haven't read, out loud, against a timer.

Then run `python run.py start RDG-12 --variant py` (or `ts`: your primary language) to create the branch and `RDG-12/NOTES.md`. On the day, your sandbox has this repository with the codebase in `RDG-12/codebase/`.

## Deliverables

- `RDG-12/NOTES.md`: your notes from the 90 minutes, uploaded automatically when the reading time ends. The template's headings follow the reading protocol. Use the ones that help you.
- The live session itself.

## What the checks verify

`python run.py check RDG-12` only confirms your notes exist and will be useful to you in the session:

1. NOTES.md has your own words under at least four of its headings;
2. its "I don't understand yet" list is not empty;
3. once the codebase is in `RDG-12/codebase/`, every `file:line` in your notes exists in it.

The sandbox also records network access attempts and paste events, for the seniors' information.

## What they can't judge

Everything the gate is about. There is no automated scoring. The two seniors each rate you on reading (C2), mental models (C1) and communication (C6), independently, then agree a rating. To pass you need at least level 3 on all three. If they disagree by more than one level, a third senior watches the recording.

If you don't pass, you get written feedback on what they heard, two weeks of targeted practice, and a retake on a different codebase.

## Submitting

There is nothing to submit. Your notes are uploaded at the end of the reading time, and the session is booked through the website. Your rating and written feedback arrive within two working days.
