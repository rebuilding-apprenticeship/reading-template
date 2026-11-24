# Preparing for RDG-12

RDG-12 is a live session, so the way to prepare is to practise reading under time, out loud. Nothing in this repository is the codebase you'll get: it comes from a held-back pool and appears in your sandbox when the session starts.

## What to practise

**Read a codebase you've never seen in 90 minutes, three or four times before the gate.** Use one you haven't read: RDG-04's tracker in the variant you didn't choose, the RDG-05 head, a small open-source service in your language that you've never opened. Set a timer. Stop at 90 minutes, even if you're in the middle of something.

**Budget the 90 minutes before you start.** A plan that works for most people:

| Minutes | What |
|---|---|
| 0–10 | Orient. README, directory layout, entry points, tests. Write the one-sentence purpose. Start it running. |
| 10–40 | Follow one request from entry to exit, with `file:line` for each hop. Run it and watch it. |
| 40–60 | State. Every piece that remembers something: who writes it, what protects it, what happens to it on a crash. |
| 60–80 | Failure points. Crash at each step. Two requests at once. What the comments promise. |
| 80–90 | What you'd test first. The "I don't understand yet" list. Revise the purpose sentence. |

When a block's time is up, move on, and write down what you're leaving and why.

**Then explain it out loud, to someone or to a recording.** Five minutes: what is it, how is it put together, how does a request flow. Then ask yourself the questions below and answer each in under a minute, pointing at the line. Listen back. Notice where you read the code aloud instead of saying what it does, and where you sounded sure about something you hadn't checked.

## The kinds of question you'll be asked

The two seniors choose their own questions, pointing at the code on screen. They will cover:

- **structure:** where it starts and what happens first; which parts matter for the main use;
- **data and state:** the most important state and who changes it; where input is checked;
- **pointed reading:** "what does this function do?", "what if this line weren't here?", "is this comment true?";
- **failure:** the process dies right now; two of these requests arrive at once;
- **testing and judgement:** the one test you'd write; whether you'd accept a proposed change;
- **what you don't know yet**, and how you'd find out.

## During the session

- "I don't know, and here's how I'd find out" is a good answer. A confident guess that turns out wrong is the worst one.
- Point at the line. Say what it does, not what it says.
- You may run the code during the session if it helps you answer.
- If you change your mind, say so and say why. That's a strength, not a slip.

## The rules on the day

- 90 minutes of reading, alone, in a fresh sandbox. You may run the code, use a debugger, take notes and draw. No agents, no web search; the language documentation mirror is available.
- Your notes go in `RDG-12/NOTES.md` (created by `python run.py start RDG-12 --variant py`, or `ts`). They're uploaded when the reading time ends, and you bring them to the session.
- The 30-minute session is recorded if you consent, for calibrating reviewers only, and kept for 90 days.
- If you need extra reading time (up to 50% more) or a text-chat option for the live part, ask your programme lead before the session is booked.
