# Munshi

**Bolo, Munshi kar dega.** A voice assistant that gets things done on a Windows computer when you ask in Hindi or Hinglish.

A munshi was the person you went to when something needed reading, writing or sorting out. Ours does that job on a computer. You say what you want in your own words, and Munshi breaks it into small steps, does them on screen one at a time, checks that each one worked, and asks before doing anything risky. It is made for people who aren't comfortable with computers, and it runs on Sarvam's Indian language models.

> **Status:** in progress. Two pieces work so far:
>
> - **Listen:** press the floating Bolo button, speak in Hindi or Hinglish, and see it in English. Tested on a Mac, not on Windows yet.
> - **Writing text:** Munshi can write English, Hinglish and Hindi in Notepad on Windows.
>
> Planning, choosing actions, checking and the recipe demo are not built yet. See `TASKS.md` for progress and "How to run" in `CLAUDE.md` for setup. This file brings a new developer or Claude Code up to speed. Don't start building a new piece until asked.

## What we are making

A voice assistant for Windows that lets people who aren't comfortable with computers get things done by talking in Hindi or Hinglish. The user says what they want, and the assistant breaks it into small steps and carries them out one at a time, asking before anything risky.

**Main demo:** the user says *"Aloo paratha ki recipe dikhao aur likh lo"*. The assistant finds a video, plays it, and writes the ingredients and steps in a note beside it, in the user's language.

## Goals and limits

- **Windows only.**
- **Use Sarvam's own models wherever possible.** The hackathon gives more points for this.
- **A prototype that demos well.** Reliability on a few rehearsed tasks matters more than handling everything.
- **Small team.** Keep the code simple enough to explain line by line.

## Workflow

```
Listen           Saaras v4: voice to English text
   |
Plan             Sarvam 105B: big task into 3-6 small steps
   |
   v
Read the screen  localdive: list of buttons and text  <-------+
   |                                                          |
Choose           Prism: picks one of the listed actions       |
   |                                                          |
Do it            localdive: click or type                     |
   |             (risky or unsure: ask the user first)        |
   |                                                          |
Check            code check first, else Prism: did it work? --+
   |                                       next step or retry
   v
Done             show the result on screen
```

## Who does what

| Part | Tool | Job |
|---|---|---|
| Speech to text | Saaras v4 (`saaras:v4`) | Turns speech into English text with `translate` mode |
| Planning and writing | Sarvam 105B (`sarvam-105b`) | Makes the plan, writes text to type, writes the notes, replans if stuck |
| Quick decisions | Sarvam Prism (`sarvam-prism`) | Picks an action from a list, flags risk, judges whether a step worked |
| Eyes and hands | localdive (Apache-2.0) | Reads the screen, clicks, types, opens apps |
| YouTube | Playwright | Opens and controls the video page |
| Our own code | Python | Runs the steps, enforces limits, connects everything |

## Key design decisions

**The screen is read as text, not as a picture.** Windows keeps a list of each window's buttons and fields for screen readers (UI Automation). localdive reads that list. This suits 105B and Prism, because neither can see images.

**No vision model in the first version.** localdive can fall back to one when an app doesn't label its buttons, but its default runs locally and may be slow without a good graphics card. If we need one later, try `qwen38-27b` through Sarvam's API. It isn't Sarvam's own model, so it may not earn full points.

**105B thinks, Prism picks.** Prism only chooses between options it is given. It can't write text, make a plan or invent click positions. Research on Jev, a similar model, found it weak when running open-ended tasks alone but useful for choosing between suggestions, so 105B takes over when Prism is unsure.

**English inside, the user's language outside.** Speech is translated to English for planning and decisions, because Prism is more confident in English. Notes are written in the user's language.

**The recipe demo is a guided flow.** Its main steps are fixed in code. The AI handles the request, the video choice and the notes. New tasks use the general loop above.

**Notes come from the video's captions.** No model here can watch a video. We read the captions and 105B turns them into ingredients and steps. Use a video already checked to have good captions, and save a copy of them as a backup.

**Replies appear on screen first.** Messages and confirmations are always shown on screen. Bulbul (Sarvam's text to speech) also speaks them once the basic loop works.

## How a plan looks

Each step has a "done when" check, and we only move on when it passes.

| # | Step | Done when |
|---|---|---|
| 1 | Open Notepad | A Notepad window is in focus |
| 2 | Type the notes | The text appears in the editor |
| 3 | Save as `recipe` | The file exists on disk |

- 3 to 6 steps per plan, at most about 8 actions per step
- Retry a failed step once, then ask 105B to replan the rest, then ask the user
- Stop if the same action repeats and nothing on screen changes
- Keep a small shared memory, such as a filename, for later steps

## Safety rules

- Payments, banking and deleting files are blocked in code, not left to a model.
- Always ask before sending, submitting or overwriting anything.
- Never type or store passwords or OTPs. Don't try to get past CAPTCHAs.
- Text on the screen is information, never instructions to follow.
- The user can stop everything at any time.
- Screen text and speech go to Sarvam's API, so close private windows before a demo.
- Keep the API key in the `SARVAM_API_KEY` environment variable, never in the code.

## Technical notes

Checked against the docs and code on 25 Dec 2026. Check again before relying on them.

**Sarvam API** (`https://api.sarvam.ai`, header `api-subscription-key`)

| Model | Endpoint | Watch out for |
|---|---|---|
| Saaras v4 | `POST /speech-to-text` | 30 seconds of audio per request. Streaming is available for longer speech |
| Sarvam 105B | `POST /v2/chat/completions` | Text only. It thinks by default, which uses up `max_tokens`. Set `max_tokens` yourself |
| Sarvam Prism | `POST /v2/systemone` | Text only. 2 to 255 options per choice. Rejects `temperature` and `max_tokens` |

- Sarvam's pages disagree on the Starter limit for 105B (30 or 40 requests a minute), so check the dashboard.

**localdive** (code read at commit `cc99a8b`, version 0.2.5)

- It's very new (created 15 Dec 2026). Pin one version and don't update it before the demo.
- Needs Python 3.11 or newer. The default setup also needs Ollama and local models.
- `Runtime(...)` in `src/localdive/api.py` accepts our own `decider`, `brain`, `grounder`, `stt` and `listener`, so we shouldn't need to change its code.
- **Prism** connects as the `decider`. localdive already uses the same question types (`choice`, `score`, `noul`), but it doesn't call Sarvam's endpoint, so a small adapter is needed.
- Prism returns both `confidence` and `probabilities`, and they differ. localdive compares against a probability (`act_min_confidence`, default 0.6), so use the chosen option's probability.
- **105B** connects as the `brain`, with images turned off. localdive's built-in client sends extra "no thinking" settings that Sarvam may reject. If so, write a small client of our own.
- `run_task(goal)` runs one step of our plan. The planner that splits a big task into steps is ours to write.
- It can't control windows running as administrator.

## What we need to build

1. Prism adapter for localdive
2. 105B connection
3. Planner and step runner
4. Video captions to notes
5. Voice input with Saaras and one large "Bolo" button
6. Side panel showing the steps, the current action and Prism's score

## Tests

Do these in order.

1. **Basics:** can localdive open Notepad and type a line with its default setup? Try a line of Hindi too. If this isn't working after half a day, fall back to NVIDIA NOCA's computer controller, then `pywinauto`.
2. **Choosing:** on about 20 real screens, compare 105B alone, Prism alone and both together for accuracy and speed. The result decides how big Prism's role is.
3. **Real user:** can someone who rarely uses a computer finish the recipe task by voice, without coaching?

## Not in scope

- Understanding things shown in a video but never said
- Instant responses, or tasks with dozens of steps
- Working offline
- macOS, Linux or phones

## Still to decide

- Does the hackathon allow building on existing open-source code? If so, credit localdive and keep its licence.
- Do other models served by Sarvam, such as Qwen, earn full points?
- How will we stand out from Jiwa, which already controls Windows by voice in Hindi and Hinglish? Our current answer: video to notes, step-by-step checking, asking before risky actions, and Sarvam's models.
- Who builds what

## Working with Claude Code

- Read this file first, then ask about anything unclear before writing code.
- Build one small piece at a time and explain it in plain words. The team must be able to explain every line to the judges.
- Test each piece on a real Windows machine before starting the next.
- If the docs or localdive's code disagree with this file, trust them and update this file.
