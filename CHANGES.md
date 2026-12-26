# What changed, and why

The story of the project, newest first. Claude reads this at the start of a session and tells its user what is new since they last worked. `TASKS.md` has the current state, and git has every detail.

**Adding an entry:** when you finish a piece, add it at the top. Say what changed, why, and what it means for the other person. Keep it under about 10 lines.

## 26 Dec 2026: The voice button can start a task (not tried on Windows yet)

- **What:** `munshi/voice.py` joins the flower to `agent.run`. The flower turns green while Munshi works, and the bubble shows what was heard, then the result.
- **Why:** both halves worked, but separately. This lets a spoken request get done.
- **For you:** it is on the branch `feature/voice` and has only run on a Mac, with a pretend task. Please try real tasks on Windows with `python -m munshi.voice`. The list is in block 8b. `start.bat` and the README still say voice isn't connected, until that passes.

## 26 Dec 2026: Connecting the voice button is next

- **What:** `TASKS.md` has a new block, 8b, owned by agamya14: connect the floating button to the loop, so that a spoken request gets done.
- **Why:** both halves work, but separately. This is the biggest piece still missing.
- **For you:** it can be built on a Mac with a pretend task. The real test then happens on Windows. Block 8b has the steps, and a list of what runs on a Mac.

## 26 Dec 2026: Opens any app, on any Windows PC

- **What:** `munshi/apps.py` finds any app in the Start menu, from its exact name or a loose description such as "drawing karne wala app". When it isn't sure, it opens nothing and offers the closest names.
- **Why:** localdive missed some installed apps. We also found things that only suited our own PCs, such as a fixed height for the browser's tab bar, which let bookmarks slip through.
- **For you:** don't assume a language, screen size or installed app anywhere. Ask Windows instead.

## 25 Dec 2026, evening: Easy to run for reviewers

- **What:** double-clicking `start.bat` sets Munshi up and lets you type requests or pick an example. The README has the steps, and says that voice isn't connected yet. Installing no longer needs Git.
- **Why:** reviewers run what each update says is working, so it should start easily and be clear about what is missing.
- **For you:** when the voice button is connected, update the notes in `README.md` and `munshi/__main__.py`.

## 25 Dec 2026, evening: The README is now for reviewers

- **What:** `README.md` is written for reviewers. The design, technical notes and open questions moved to `DEVELOPMENT.md`. All files now describe Munshi as open-ended, with no fixed tasks, so the news and invitation blocks are gone from `TASKS.md`.
- **Why:** the README was full of notes to ourselves, and Munshi was never meant for a fixed set of tasks.
- **For you:** put developer notes in `DEVELOPMENT.md`. In the README, claim only what really works.

## 25 Dec 2026, 20:43: Gemma 4 picks the steps (`becc465`)

- **What:** Gemma 4, through Sarvam's Token Factory, now chooses each step instead of Sarvam 105B. 105B writes the closing message. Munshi also remembers the text it last saw in every window.
- **Why:** 105B thought for seconds at a time and sometimes got lost. We ran the same requests live with both, and Gemma was faster and made no wasted steps. The memory fix came from a bug: an answer from Calculator was lost on the way to Notepad.
- **Trade-off:** it costs about twice as much a step, and less of the thinking is Sarvam's own. To switch back, change `STEP_MODEL` in `munshi/sarvam.py`.

## 25 Dec 2026, 20:19: A faster loop (`8416b40`)

- **What:** Prism checks after every step whether anything is left to do. The model can click several items in one step, and it sees the screen after a failed step too.
- **Why:** 105B often finished a task, then thought for up to 9 seconds about whether it was done. Prism needs about 0.1 seconds. A sum in Calculator went from 30 to 14 seconds.

## 25 Dec 2026, 19:46: Look up (`2b5ded1`)

- **What:** three new tools in `munshi/lookup.py`: today's news, web search and reading a web page.
- **Why:** the model doesn't know today's news, and the screen gave too little text of a web page. We used feedparser, Trafilatura and ddgs because they are light and need no server. Code fills in the source names, so the model can't make one up.

## 25 Dec 2026, 19:29: The floating button is on `main` (`61d292c`)

- **What:** `feature/listen` was merged, with the floating flower button. One section of `TASKS.md` clashed, and both sides were kept.
- **Still to do:** the button has only been tested on a Mac. The microphone and Sarvam worked on Windows through the earlier window.

## 25 Dec 2026, 19:27: One general loop (`7cd89a5`)

- **What:** Munshi works out the steps itself: the model picks one tool, code checks that it is safe, the tool runs, and the model sees the result. It is in `munshi/agent.py` and `munshi/tools.py`.
- **Why:** the first plan had fixed steps for each task. That felt hardcoded, and Munshi should handle requests we didn't plan for.
- **Safety stays in code:** paying and deleting are blocked, sending asks first, and Munshi reads only windows it opened. Chat apps are off limits for now.
- **What we learned:** with `tool_choice` set to `required`, 105B does no thinking at all. In one long conversation it copied itself and got stuck, so every step is now a fresh question.

**For whoever connects the voice button:** the loop starts with `agent.run(request, language)` from `munshi/agent.py`. `on_heard` already gives both, as `heard.text` and `heard.language`. The language can be `None`, so fall back to `hi-IN`. Run it in the background, or the button freezes until the task is done. It needs Windows.

## 25 Dec 2026, 17:51 to 18:39: Listen (`d16ee11` to `f0bffca`)

- **What:** the microphone, speech to English with Saaras, the user's language, and the floating button, with automatic checks.
- **Why:** everything starts with the user speaking. Knowing the language lets Munshi answer in it.

## 25 Dec 2026, 16:06: Text is pasted, not typed (`007396f`)

- **What:** localdive reads the screen and controls the mouse and keyboard. `munshi/hands.py` pastes text instead of typing it.
- **Why:** typing garbled every line in Notepad: 0 of 15 came out right. Pasting got 26 of 26, in English, Hinglish and Hindi.
