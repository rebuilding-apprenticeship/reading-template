# Reading: walkv in a language I don't use

<!-- RDG-09. Replace every … with your words. Give file:line for this code, as the path inside
     RDG-09/<variant>/ (e.g. walkv/store.go:120, or src/walkv/Store.java:120). For your own FND-04
     code, give file:line or a function name. -->

Language I read: …
My FND-04 is in: …

## Mapping to my FND-04
<!-- One row per job the code does. At least six: for example the record format, the checksum,
     appending a write, the fsync before the ack, replay, the torn tail, mid-log corruption,
     compaction's steps, deleting old files, startup. "Their part" is file:line in this code. -->
| Job | Their part (file:line) | My part (FND-04) | Same, or how it differs |
|---|---|---|---|
| … | … | … | … |

## Design differences
<!-- Two places where their design differs from yours. Not syntax: decisions. -->

### Difference 1
What they do (file:line): …
What I do: …
Which is better, and why: …

### Difference 2
What they do (file:line): …
What I do: …
Which is better, and why: …

## The durability bug
### Where
<!-- file:line, and what the code assumes there that isn't true. -->
…

### Scenario
<!-- Numbered steps from a normal state to a write that was acknowledged and is gone after a
     power cut. Say what is on disk at the moment the power goes. -->
1. …

### Fix
<!-- The change, and why it is enough. Would the same bug be possible in your language? -->
…

## Looked up
<!-- Every language feature you had to look up. Write "What I assumed" before you look.
     At least three rows. "Wrong?" is yes, no, or partly. -->
| Feature | What I assumed | What's true | Wrong? |
|---|---|---|---|
| … | … | … | … |

## I don't understand yet
- …
