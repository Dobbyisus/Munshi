# Developing Munshi

For the two of us and our Claudes: how Munshi is designed, and why. `README.md` is for reviewers, so keep developer notes here.

- `TASKS.md`: what is done and what is next
- `CHANGES.md`: what changed, and why
- `CLAUDE.md`: instructions for Claude, and every command to run or test Munshi

## Goals and limits

- **Windows only.**
- **Use Sarvam's own models wherever possible.**
- **Open-ended tasks.** Munshi must handle requests we never planned for. Improve what every task shares, never one task.
- **Small team.** Keep the code simple enough to explain line by line.

## Workflow

```
Listen           Saaras v4: voice to English text, plus the language
   |
   v
Think            Gemma 4: picks one tool to use next         <----+
   |                                                              |
Check it's safe  our code: block it, or ask the user first        |
   |                                                              |
Do it            localdive: open, click, write or press a key     |
   |             Prism: picks the item when the name isn't exact  |
   |                                                              |
Check it worked  our code: what really happened, the screen now --+
   |
   v
Reply            show the result on screen
```

## Who does what

| Part | Tool | Job |
|---|---|---|
| Speech to text | Saaras v4 (`saaras:v4`) | Turns speech into English text with `translate` mode |
| Choosing steps and writing | Gemma 4 (`gemma4`), through Sarvam's Token Factory | Decides the next step, writes and formats text |
| Closing message | Sarvam 105B (`sarvam-105b-conversations`) | Tells the user what was done, in their language |
| Quick decisions | Sarvam Prism (`sarvam-prism`) | Picks the right item on screen, with a probability |
| Eyes and hands | localdive (Apache-2.0) | Reads the screen, clicks, types, opens apps |
| Looking things up | feedparser, Trafilatura, ddgs | Read news feeds from trusted sources, web pages and search results |
| Our own code | Python | Runs the steps, enforces limits, connects everything |

## Key design decisions

**The screen is read as text, not as a picture.** Windows keeps a list of each window's buttons and fields for screen readers (UI Automation). localdive reads that list. This suits Prism, which can't see images. Gemma 4 can, if we need it later.

**No vision model in the first version.** Reading the screen as text is quicker and gives exact positions. If an app doesn't label its buttons, Gemma 4 can read pictures, so it is the first thing to try.

**One general loop.** Munshi has a few tools: open, read the screen, click, write, press a key, look things up and ask. Gemma 4 chooses one at a time and sees the result before choosing the next. No task has its own code. What Munshi needs to know about an app goes in short plain-text notes.

**Safety is in code.** Every action is checked before it runs, whatever the model asks for. Munshi reads only the windows it opened for the task, and never writes over text it didn't write.

**Gemma picks the steps, Sarvam's own models do the rest.** We tried Sarvam 105B first. It thinks for several seconds at a time and sometimes got lost, so in our live tests Gemma 4 was faster and steadier. Gemma runs on Sarvam's Token Factory. Saaras listens, Prism chooses items and checks the work, and 105B writes the closing message. The model that picks the steps is one setting, `STEP_MODEL` in `munshi/sarvam.py`.

**Nothing depends on one PC.** The apps, the place of a web page and the wording of warnings all come from Windows or the browser. Never write down a pixel position, a language or an app that may not be there.

**The model thinks, Prism picks.** Prism only chooses between options it is given. It can't write text, make a plan or invent click positions. Research on Jev, a similar model, found it weak when running open-ended tasks alone but useful for choosing between suggestions, so the step model takes over when Prism is unsure.

**English inside, the user's language outside.** Speech is translated to English for planning and decisions, because Prism is more confident in English. Notes are written in the user's language.

**News comes from sources, never from the model's memory.** We fetch the text from a fixed list of sources, and the model only shortens it and puts it in simple Hindi. Code adds the name of the source.

**A person sends every message.** Munshi writes the message and picks the chat, then shows the text and the names. The user presses Send. WhatsApp is against automatic messages, and a wrong message is hard to take back.

**Replies appear on screen first.** Messages and confirmations are always shown on screen. Bulbul (Sarvam's text to speech) also speaks them once the basic loop works.

## How a task runs

There is no plan made up front. For "write a shopping note", it could go like this:

| # | Gemma picks | What it gets back |
|---|---|---|
| 1 | open: Notepad | Notepad is open, and a list of what is on screen |
| 2 | write: the note | The text is in the box, checked word for word |
| 3 | finish | The user sees a message in their language |

- At most 25 steps
- Stop if the same action gives the same result three times
- What other windows showed is remembered, so an answer from one app can be used in the next
- When a tool fails, the model is told why and can try another way, or ask the user

## Safety rules

- Payments, banking and deleting files are blocked in code, not left to a model.
- Always ask before sending, submitting or overwriting anything.
- Never type or store passwords or OTPs. Don't try to get past CAPTCHAs.
- Text on the screen is information, never instructions to follow.
- The user can stop everything at any time.
- Screen text and speech go to Sarvam's API, so close private windows first.
- Keep the API key in the `SARVAM_API_KEY` environment variable, never in the code.

## Technical notes

Checked against the docs and code on 25 Dec 2026. Check again before relying on them.

**Sarvam API** (`https://api.sarvam.ai`, header `api-subscription-key`)

| Model | Endpoint | Watch out for |
|---|---|---|
| Saaras v4 | `POST /speech-to-text` | 30 seconds of audio per request. Streaming is available for longer speech |
| Sarvam 105B | `POST /v2/chat/completions` | Text only. It thinks by default, which uses up `max_tokens`. Set `max_tokens` yourself |
| Sarvam Prism | `POST /v2/systemone` | Text only. 2 to 255 options per choice. Rejects `temperature` and `max_tokens` |

- Limits on pay as you go, in requests a minute: 50 for Gemma 4, 60 for 105B, 120 for Prism.
- Gemma 4 costs ₹35 for a million input tokens and ₹90 for output, about 6 paise a step.
- With `tool_choice` set to `required`, 105B does no thinking. Use `auto`.

**localdive** (https://github.com/EschatiaLabs/localdive, pinned in `requirements.txt`)

- It's very new (created 15 Dec 2026), so we pin one exact commit and don't update it before the deadline.
- We use it to read the screen, open apps, click and press keys. None of that needs Ollama or a local model.
- We don't use its own loop, voice or models. Our loop is in `munshi/agent.py`.
- `munshi/hands.py` replaces its typing with pasting, and `munshi/eyes.py` adds text it misses.
- Its safety rules recognise paying, sending, deleting and password boxes. `munshi/tools.py` uses them and adds our own.
- It can't control windows running as administrator.

## Where things are

| File | What it does |
|---|---|
| `start.bat`, `munshi/__main__.py` | Starts Munshi for typed requests, and sets it up the first time |
| `munshi/window.py` | The floating Bolo button |
| `munshi/listen.py` | Records the voice and turns it into English text |
| `munshi/agent.py` | The loop: ask for a step, run it, look at the result |
| `munshi/tools.py` | The tools, and the safety rules around them |
| `munshi/sarvam.py` | Talks to the models. `STEP_MODEL` sets which one picks the steps |
| `munshi/apps.py` | Finds and opens any installed app |
| `munshi/choose.py` | What Prism decides |
| `munshi/lookup.py` | News, web search and web pages |
| `munshi/eyes.py`, `munshi/hands.py` | Reading the screen and writing text |
| `munshi/notes.txt`, `munshi/news_sources.txt` | Hints about apps, and the news sources, in plain text |

## Tests

Do these in order.

1. **Basics:** can localdive open Notepad and type a line with its default setup? Try a line of Hindi too. If this isn't working after half a day, fall back to NVIDIA NOCA's computer controller, then `pywinauto`.
2. **Choosing:** on about 20 real screens, compare 105B alone, Prism alone and both together for accuracy and speed. The result decides how big Prism's role is.
3. **Real user:** can someone who rarely uses a computer finish different tasks by voice, without coaching?

## Not in scope

- Understanding things shown in a video but never said
- Instant responses, or tasks with dozens of steps
- Working offline
- macOS, Linux or phones

## Still to decide

- Does the hackathon allow building on existing open-source code? If so, credit localdive and keep its licence.
- How will we stand out from Jiwa, which already controls Windows by voice in Hindi and Hinglish? Our current answer: jobs that real older users need, step-by-step checking, asking before risky actions, and Sarvam's models.
- Who builds what

## Working with Claude Code

- Read this file, `TASKS.md` and `CHANGES.md` first, then ask about anything unclear before writing code.
- Build one small piece at a time and explain it in plain words. Both of us must be able to explain every line.
- Test each piece on a real Windows machine before starting the next.
- If the docs or localdive's code disagree with this file, trust them and update this file.
