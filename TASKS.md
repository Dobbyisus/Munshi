# Munshi: build steps

One section per block in the architecture. Nobody is assigned yet.

Status is one of: `todo`, `doing`, `review`, `done`, `blocked`, `later`. Don't start a `later` block until we decide to. Tick the boxes and update the status in the same branch as the work.

```
1 Listen -> 2 Plan -> 3 Read the screen -> 4 Choose -> 5 Do it -> 6 Check -> 7 Reply
                         ^     :             ^           :          |
                         |     :..3a Vision..:           :..5a Ask  |
                         +------------ next step or retry ----------+
```

| Block | Uses | Status | Needs first |
|---|---|---|---|
| 0. Before building | | todo | |
| 1. Listen | Saaras v4 | todo | |
| 1a. Live words (later) | Saaras v4 streaming | later | 1 |
| 2. Plan | Sarvam 105B | todo | 0 |
| 3. Read the screen | localdive | todo | 0 |
| 3a. Vision model (optional) | to decide | todo | 3 |
| 3b. Watch for screen changes (later) | localdive, our code | later | 8 |
| 4. Choose the action | Prism | todo | 3 |
| 5. Do it | localdive | todo | 0 |
| 5a. Ask the user | our code | todo | 5 |
| 6. Check | our code, then Prism | todo | 3, 4 |
| 7. Reply | screen | todo | |
| 7a. Speak the reply (later) | Bulbul v4 Flash | later | 7 |
| 8. Join the blocks | our code | todo | 2 to 6 |
| 9. Recipe demo | Playwright, 105B | todo | 2, 5 |

## 0. Before building

- [ ] Confirm the hackathon allows building on open-source code, since the design depends on localdive
- [ ] Test 1: localdive opens Notepad and types a line with its default setup, then a line of Hindi
- [ ] Check the two bugs under "Known localdive problems" on our own PCs, then choose which version to pin
- [ ] Agree the step format that Plan produces and the other blocks read

**Done when:** test 1 passes, or we have picked a fallback from the README.

## 1. Listen

Voice in, English text out.

- [ ] Large "Bolo" button that records from the microphone
- [ ] Send the recording to Saaras v4 in `translate` mode, at most 30 seconds per request
- [ ] Keep the user's language too, because the notes need it
- [ ] Show the text on screen so the user can see what was heard

**Done when:** a spoken Hindi or Hinglish request appears as correct English text.

### 1a. Live words (later)

Show the words while the user is still talking, so it feels live. Start this once the basic loop works.

- [ ] Stream the microphone to Saaras's realtime endpoint, `GET /speech-to-text-realtime/ws`, as raw PCM audio
- [ ] Show the partial text as it arrives. It is plain transcription, and only the final text is translated to English
- [ ] See if the partial text can tell us the user's language for the notes
- [ ] Stream only after "Bolo" is pressed. It costs ₹0.49 a minute, so an open microphone is about ₹29 an hour
- [ ] Plan only from the final text. Hindi usually puts the verb last, so acting early means guessing

**Done when:** words appear while the user speaks, and the final English text is as good as in block 1.

## 2. Plan

English text in, 3 to 6 small steps out.

- [ ] Connect to Sarvam 105B, with `max_tokens` set
- [ ] Ask for steps in the agreed format, each with a "done when" check
- [ ] Reject a plan that is badly formed or too long, and ask again
- [ ] Replan the remaining steps when one keeps failing

**Done when:** "open Notepad, write a line and save it" gives a sensible plan every time we try it.

## 3. Read the screen

Current window in, list of buttons and text out.

- [ ] Pin the localdive version
- [ ] Get the list for the window in front
- [ ] Trim it to what the step needs, within Prism's limit of 255 options
- [ ] Notice when the list is empty or useless

**Done when:** the list for Notepad contains the controls we need.

### 3a. Vision model (optional)

Only used when the list fails. Leave this until the main path works.

- [ ] Find out whether any demo task needs it
- [ ] If so, try `qwen38-27b` through Sarvam's API

### 3b. Watch for screen changes (later)

Notice changes as they happen, without sending video anywhere. Start this once the basic loop works.

- [ ] See how much of this localdive already does. It checks for a screen change after each action
- [ ] Watch for changes on the PC itself, which costs nothing
- [ ] Call Prism only when something relevant has changed
- [ ] Move on as soon as the screen is ready, instead of waiting a fixed time

**Done when:** a step continues soon after a slow page loads, with no Prism calls while nothing changes.

## 4. Choose the action

Step and list of options in, one chosen action out.

- [ ] Write the adapter that connects Prism to localdive as its `decider`
- [ ] Use the chosen option's probability, not `confidence`
- [ ] Hand over to 105B when Prism is unsure

**Done when:** Prism picks the right control for each step of the Notepad task.

## 5. Do it

Chosen action in, a click or typed text out.

- [ ] Click, type and open apps through localdive
- [ ] Block payments, banking and deleting files in code
- [ ] Refuse to type passwords or OTPs
- [ ] Stop button that works at any time

**Done when:** the Notepad actions work, and a blocked action is refused.

### 5a. Ask the user

Used when an action is risky or the assistant is unsure.

- [ ] Show a simple yes or no question on screen
- [ ] Always ask before sending, submitting or overwriting
- [ ] Treat no answer as no

**Done when:** saving over an existing file asks first, and "no" stops it.

## 6. Check

Step and new screen in, "worked" or "didn't work" out.

- [ ] Check in code first: window in focus, text present, file exists
- [ ] Ask Prism only when code can't tell

**Done when:** it correctly reports one step that worked and one we made fail on purpose.

## 7. Reply

Result in, a message to the user out.

- [ ] Show the result on screen in the user's language

**Done when:** the user can tell from the screen that the task finished, or why it stopped.

### 7a. Speak the reply (later)

Not part of the first version. Block 7 must work fully without it.

- [ ] Speak the on-screen message with Bulbul v4 Flash, in the user's language

**Done when:** the spoken message matches the one on screen.

## 8. Join the blocks

- [ ] Run each step through blocks 3 to 6, then go to the next
- [ ] At most about 8 actions per step
- [ ] Retry a failed step once, then replan, then ask the user
- [ ] Stop if the same action repeats and nothing on screen changes
- [ ] Remember small facts for later steps, such as a filename
- [ ] Side panel showing the steps, the current action and Prism's score

**Done when:** the Notepad task runs from voice to reply without help.

## 9. Recipe demo

- [ ] Find and play the video with Playwright
- [ ] Turn its captions into ingredients and steps with 105B
- [ ] Save a backup copy of the captions
- [ ] Put the note beside the video, in the user's language

**Done when:** "Aloo paratha ki recipe dikhao aur likh lo" works several times in a row.

## Known localdive problems

Reported by one Windows 11 user on version 0.2.5, the version in our README. We haven't tried either ourselves. Source: https://github.com/EschatiaLabs/localdive/issues/350

- [ ] **Text cut short in Notepad.** 6 of 19 runs typed only part of the text. The reporter got 8 of 8 right with a longer pause (0.08 s instead of 0.01 s). We found no confirmed fix. This could break the recipe note, so check the full text is there after typing.
- [ ] **Every request fails after a cancel.** After one cancel in a voice session, later requests stop with "Task stopped". A maintainer says it was fixed on the main branch on 21 Dec 2026 (PR 279). Our stop button needs this to work, so test cancelling and then asking again.

## Tests planned

1. [ ] Can localdive open Notepad and type a line with its default setup? (block 0)
2. [ ] On 20 screens, which picks best: 105B, Prism or both? (after block 4)
3. [ ] Can a first-time user finish a task by voice? (after block 9)

## Open questions

- [ ] The architecture diagram and the README differ in two places. Which is right?
  - Vision model: the diagram includes it as a fallback, the README leaves it out of the first version
  - Check: the diagram uses only Prism, the README checks in code first
- [ ] Do other models served by Sarvam, such as Qwen, earn full points?
- [ ] Do Hinglish users get notes in Roman or Devanagari script?
- [ ] Does translation change dish names enough to hurt the video search?
- [ ] What is Prism's rate limit? The loop may call it more than once per action.
- [ ] When is the deadline?
- [ ] Add the localdive, NVIDIA NOCA and Jiwa links to the README. They were lost in the PDF.

## Decisions

Newest first: date, what was decided, and why.

| Date | Decision | Why |
|---|---|---|
| 25 Dec 2026 | The project is called Munshi | A munshi reads, writes and handles things for you |
| 25 Dec 2026 | Replies are on screen only for now. Bulbul speech comes later | Matches the README, and keeps the first version smaller |
