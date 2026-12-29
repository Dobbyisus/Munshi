# Munshi: build steps

One section per block in the architecture. Only block 8b has an owner so far.

Status is one of: `todo`, `doing`, `review`, `done`, `blocked`, `later`. Don't start a `later` block until we decide to. Tick the boxes and update the status in the same branch as the work.

```
1 Listen -> 2 Think: Gemma picks one tool -> code checks it is safe -> 5 the tool runs and checks itself
                 ^                                 :                             |
                 |                                 :.. 5a Ask the user           |
                 +------------------ what happened, and the screen now ----------+
            when Prism sees nothing is left -> 7 Reply
```

| Block | Uses | Status | Needs first |
|---|---|---|---|
| 0. Before building | | doing | |
| 1. Listen | Saaras v4 | doing | |
| 1a. Live words (later) | Saaras v4 streaming | later | 1 |
| 1b. Keep the user's own words | Saaras v4 | todo | 1 |
| 2. Think | Gemma 4 | doing | 0 |
| 3. Read the screen | localdive | doing | 0 |
| 3a. Vision model (optional) | to decide | todo | 3 |
| 3b. Watch for screen changes (later) | localdive, our code | later | 8 |
| 4. Choose the item | Prism | doing | 3 |
| 5. Do it | localdive | doing | 0 |
| 5a. Ask the user | our code | doing | 5 |
| 6. Check | our code | doing | 3, 5 |
| 7. Reply | screen | todo | |
| 7a. Speak the reply (agamya14) | Bulbul v4 Flash | doing | 7, 8 |
| 8. The loop | our code | doing | 2 to 6 |
| 8a. Look things up | feedparser, Trafilatura, ddgs | review | 8 |
| 8b. Connect the voice button (agamya14) | our code | doing | 1, 8 |
| 9. Script of the notes | Mayura / Sarvam Translate | todo | 8 |
| 10. Chat apps | the loop, localdive | todo | 1b, 8 |
| 11. Try many kinds of tasks | the loop | doing | 8 |

## Hackathon

Source: https://www.sarvam.ai/year-end-hackathon and its FAQ, read on 25 Dec 2026. Check Discord for changes.

- **Deadline:** 12 AM IST on 30 Dec 2026, so 29 Dec is the last full day
- **Track:** Stop Procrastinating, "Build an agent that gets everyday tasks done for you"
- **Final submission:** separate from the update form. Details will be posted on Discord before the deadline

| Day | Goal |
|---|---|
| 25 Dec | API key, localdive Notepad test |
| 26 Dec | General loop working on a few different tasks, then Look up and the user's own words |
| 27 Dec | Try many different requests and count how often they work. Fix what they share |
| 28 Dec | Bulbul reads the notes aloud, real user tests, fixes. Then Mayura |
| 29 Dec | Video and README, submit by evening |

**Must do**

- [ ] Check that everyone on the team registered on Luma. Registration has closed
- [ ] Use the same team name in every update
- [ ] Fill in the team form, which is shared 1 or 2 days before the end
- [ ] Send the last update by about 8 PM on 29 Dec. Reviews take about 3 hours and stop from 12 AM to 8 AM
- [ ] Make the final submission

## What Munshi is for

Open-ended tasks. The user asks for anything in their own words, and Munshi works out the steps with its general tools. No task has its own code. What Munshi needs to know about an app or a source goes in short plain-text notes, not in code.

## 0. Before building

- [ ] Confirm the hackathon allows building on open-source code, since the design depends on localdive. The page and FAQ don't say, so check #rules on Discord or ask there
- [x] Test 1: localdive opens Notepad and types a line with its default setup, then a line of Hindi
- [x] Check the Notepad bug and choose which version to pin. It is in `requirements.txt`
- [ ] Check the cancel bug under "Known localdive problems"
- [x] Agree the step format. There isn't one now: the model calls one tool at a time, listed in `munshi/tools.py`

**Done when:** test 1 passes, or we have picked a fallback from `DEVELOPMENT.md`.

## 1. Listen

Voice in, English text out.

- [x] Record from the microphone, in `munshi/listen.py`. Tested on a Mac, not on Windows yet
- [x] Floating "Bolo" button that starts and stops the recording, in `munshi/window.py`. There is no full window. The Plan block connects through `on_heard`
- [x] Send the recording to Saaras v4 in `translate` mode, at most 30 seconds per request
- [x] Keep the user's language too, because the notes need it. Saaras returns it, such as `hi-IN`
- [x] Test with a real person speaking Hindi or Hinglish. Tried once through the window on a Mac, and it worked
- [x] Show the text on screen so the user can see what was heard
- [x] Automatic checks that need no microphone or credits, in `tests/listen_checks.py`
- [x] Five everyday sentences in a real voice, on a Mac. All five came out right, including dish names and amounts
- [x] Test the microphone and Sarvam on Windows. Worked on 25 Dec, through the earlier window
- [x] Test the floating button on Windows. It has started real tasks by voice
- [ ] On Windows, check that the area around the flower is see-through, and that clicking it leaves the typing cursor in Notepad

**Done when:** a spoken Hindi or Hinglish request appears as correct English text.

### 1a. Live words (later)

Show the words while the user is still talking, so it feels live. Start this once the basic loop works.

- [ ] Stream the microphone to Saaras's realtime endpoint, `GET /speech-to-text-realtime/ws`, as raw PCM audio
- [ ] Show the partial text as it arrives. It is plain transcription, and only the final text is translated to English
- [ ] See if the partial text can tell us the user's language for the notes
- [ ] Stream only after "Bolo" is pressed. It costs ₹0.49 a minute, so an open microphone is about ₹29 an hour
- [ ] Plan only from the final text. Hindi usually puts the verb last, so acting early means guessing

**Done when:** words appear while the user speaks, and the final English text is as good as in block 1.

### 1b. Keep the user's own words

`translate` mode gives English only. That is fine for planning, but a message or note must keep the user's own words, names, places and times.

- [x] Also get the original words from Saaras, not only the English. The flower shows them in Roman letters, from `translit` mode
- [ ] Give the original words to Gemma as well, for messages and notes. For now they are only shown
- [ ] Let the user speak for longer than 29 seconds, in parts, because some requests are long
- [ ] Show names, dates, times and places clearly, so the user can spot a mistake

**Done when:** a long spoken Hindi message comes back in Hindi with every name, date and place right.

## 2. Think

The request and what happened so far in, one tool call out. In `munshi/agent.py`.

- [x] Connect to the model that picks the steps, in `munshi/sarvam.py`. It is Gemma 4, set by `STEP_MODEL`
- [x] Give it the tools, one call at a time. Leave `tool_choice` on `auto`: with `required` it did no thinking at all and ignored the steps so far
- [x] Show it what each tool really did, then ask again
- [x] Ask a fresh question at every step, with the task, the steps so far and the screen now. In one long conversation it copied its own messages and got stuck
- [x] Show it its own earlier thoughts, and what every step brought on the screen. Without them it made the same wrong click again and again

**Done when:** it finishes a few different requests in different apps, with no code written for any of them. Notepad, Calculator and Settings worked on 25 Dec.

## 3. Read the screen

Current window in, list of buttons and text out.

- [x] Pin the localdive version
- [x] Get the list for the window in front. localdive misses plain text, rows and Notepad's text area, so `munshi/eyes.py` has its own reader
- [ ] Trim it to what is useful, within Prism's limit of 255 options
- [x] Read whichever window is in front, including browser tabs, chats and mail
- [x] Read only what is visible. One look at WhatsApp went from about 16 to 0.3 seconds on 26 Dec, and it now includes the list of chats, which was missing before
- [x] Read the text in boxes, also the user's own, because many tasks need it. Never from a password box
- [x] Hide emails and long numbers. Names can still be seen, such as the account name in Settings
- [ ] Notice when the list is empty or useless

**Done when:** the lists for three different apps contain what we need.

### 3a. Vision model (optional)

Only used when the list fails. Leave this until the main path works.

- [x] Find out if it makes Munshi faster. It doesn't: reading the list is just as quick, and exact
- [x] Compare the models at finding 16 buttons in pictures of Calculator and Clock:

| Model | Found | Usual time |
|---|---|---|
| `qwen38-27b`, no thinking | 15 of 16 | 0.30 s |
| `gemma4` | 14 of 16 | 0.28 s |
| `deepseekv4.1-flash-1017-interactive`, no thinking | 13 of 16 | 0.35 s |
| `glm5.3-flash`, low thinking | 11 of 16 | 0.48 s |

- [x] Use a picture when Munshi is stuck, or when an app lists almost nothing. Gemma then clicks by position: 14 of 15 right in our test, on a scale of 0 to 1000. In pixels it was 4 of 15
- [ ] Try it in Spotify, which lists only 4 items

### 3b. Watch for screen changes (later)

Notice changes as they happen, without sending video anywhere. Start this once the basic loop works.

- [ ] See how much of this localdive already does. It checks for a screen change after each action
- [ ] Watch for changes on the PC itself, which costs nothing
- [ ] Call Prism only when something relevant has changed
- [ ] Move on as soon as the screen is ready, instead of waiting a fixed time

**Done when:** a step continues soon after a slow page loads, with no Prism calls while nothing changes.

## 4. Choose the item

The model says what it wants to click, in words. If one item has exactly that name, use it. Otherwise Prism picks from the list. In `munshi/choose.py`.

- [x] Send Prism the items on screen as options, always with "none of these". Without it, Prism picked "File" for "New" with 0.93
- [x] Use the chosen option's probability, not `confidence`. Below 0.85 we click nothing, because wrong picks scored up to 0.77
- [ ] When Prism is unsure, give the model the closest items

**Done when:** Prism picks the right item on several different screens.

## 5. Do it

The tools: open, click, write and press a key. In `munshi/tools.py`.

- [x] Write text by pasting it, in `munshi/hands.py`
- [x] Click and open apps through localdive
- [x] Find and open any app in the Start menu, in `munshi/apps.py`. The list comes from Windows itself, so it suits any PC, language and number of apps. 18 different apps opened on 26 Dec, old-style and Store apps
- [x] When it isn't sure which app is meant, open nothing and offer the closest names
- [x] Wait until a newly opened app stops changing before reading it
- [x] Ask before replacing a file. On 27 Dec, in Paint: Munshi asked, got no answer, and left the old file alone
- [x] Ask before paying, deleting, installing and shutting down, using localdive's word lists. Tested with pretend screens only
- [ ] Refuse to type passwords or OTPs. localdive asks first for password boxes, but we should refuse
- [x] Add new text after the user's own text. Replacing a page of it asks first
- [x] Move the mouse along shapes in any app, to draw, drag or click a spot. On 26 Dec a house in Paint and a cat on excalidraw.com came out complete, in about 10 seconds each
- [ ] Areas that an app doesn't tell Windows about. On jspaint.app Munshi couldn't find the canvas, and stopped
- [ ] Colours and filling in. Drawings are simple outlines for now
- [x] Ask before a risky click by the name of the item we mean. In WhatsApp, localdive took "Send" for the button next to it, so a second try was sent without asking again
- [x] Pressing Escape twice stops it. A visible Stop button is still missing

**Done when:** the Notepad actions work, and a blocked action is refused.

### 5a. Ask the user

Used when an action is risky or the assistant is unsure.

- [x] Show a simple yes or no question on screen
- [x] Always ask before sending, submitting or overwriting. Tested with pretend screens only
- [x] Closing the question means no
- [x] Recognise the "file already exists" warning in any language, using Windows' own wording

**Done when:** saving over an existing file asks first, and "no" stops it.

## 6. Check

Every tool checks its own work and tells the model the truth.

- [x] Compare written text ourselves, because localdive reported success when its typing was wrong
- [x] Never accept "finished" from the model alone. 105B once claimed success without doing anything. Something must have been done, and Prism must agree from the screen and the message, with at least 0.7
- [ ] Check that a saved file exists

**Done when:** it correctly reports one action that worked and one we made fail on purpose.

## 7. Reply

Result in, a message to the user out.

- [ ] Show the result on screen in the user's language

**Done when:** the user can tell from the screen that the task finished, or why it stopped.

### 7a. Speak the reply

Planned for 28 Dec, once the basic loop works. Block 7 must work fully without it.

**Owner:** agamya14. First, Munshi reads something aloud only when the user asks for it. Speaking every reply can come after that.

- [x] Turn text into a voice and play it, in `munshi/speak.py`. It can stop in the middle. Four voice samples played on a Mac on 27 Dec, not on Windows yet
- [x] Choose a voice: `roopa_hi_narration`. The user can pick one of five in the flower's menu
- [x] Automatic checks that need no speakers or credits, in `tests/speak_checks.py`
- [x] A tool that lets Gemma read something from the screen aloud when the user asks, `read_aloud` in `munshi/tools.py`. Tested with pretend screens only
- [x] Long lines are read to their end. Gemma sees only the first 120 letters, so code fills in the rest from the screen
- [x] Pressing Escape twice stops the voice. Tested with a pretend voice only
- [x] Check that Gemma chooses it when asked. On 27 Dec, with made-up screens on a Mac: a news page, a chat, an English notice and today's news all worked, one run each. It first took "this news" for the headlines on the internet, so the rules now say to look at the screen first
- [ ] Emails and phone numbers are left out, because Munshi hides them from the models. Decide if that is right
- [ ] Try it on Windows: a web page, a message and a note
- [x] Speak the on-screen message with Bulbul v4 Flash, in the user's language. Only after a spoken request
- [ ] Write our fixed messages in Devanagari too, so that they can be spoken

- [ ] Read the news points aloud, one at a time

**Done when:** what is spoken matches what is on screen.

## 8. The loop

Gemma 4 picks a tool, code checks that it is safe, the tool runs, and Gemma sees the result. Repeat until it is finished. In `munshi/agent.py`.

- [x] At most 60 steps. 30 was too few for a job across several apps
- [x] After a click on a link or the enter key, wait until the new page is there
- [x] When a row and the link in it have the same name, click the link
- [x] Plan several steps in one answer. Gemma ignores a request for several tool calls, but fills a list of steps
- [x] Notice circles of 1 to 4 steps, give a hint and a picture, then stop. YouTube once went play, pause, play for 89 seconds
- [x] Wait while the user moves the mouse
- [x] Never open a made-up web address. A page that the user didn't say, and that wasn't found or on the screen, must really exist
- [x] Correct misheard names and web addresses, such as "netlyfy" for "netlify". A slip that looks like a real address, such as "netify.app", still gets through
- [x] Stop as soon as the task is done. 105B often thought for many seconds about whether it was finished, then answered nothing. Prism checks after every step in about 0.1 seconds. Finished tasks scored 0.71 or more, unfinished ones 0.07 or less
- [x] Click several items in one go when the model already knows them, such as a whole sum. After the first, only exact names count
- [x] Show the screen after a failed step too. Without it, the model thought nothing was open and started again
- [x] Remember the text in windows used before. Without it, an answer from Calculator was lost on the way to Notepad
- [x] Stop after the same step leaves the same screen three times, so it can't go round in circles
- [x] Stop if the same action fails the same way three times
- [x] Safety rules run in code before every action, whatever the model says
- [x] Remember small facts for later steps. The list of steps so far does this
- [ ] Connect the voice button. See block 8b
- [ ] Side panel showing the steps, the current action and Prism's score

**Done when:** three different tasks run from voice to reply without help. Three work from typed text so far.

### 8a. Look things up

In `munshi/lookup.py`. Three tools: `news`, `search` and `read_page`.

- [x] Read news feeds with feedparser, only stories from the last 24 hours
- [x] Read the main text of a web page with Trafilatura. Only public websites, never this PC or the home network
- [x] Search the web with ddgs. It is unofficial and fails now and then: 2 of 6 searches failed while testing
- [x] A short list of trusted news sources in `munshi/news_sources.txt`, easy to change
- [x] The model can only point to a source by number, and code fills in the real name and time
- [ ] If pages turn up that Trafilatura can't read, try Crawl4AI. If ddgs fails too often, try SearXNG

**Done when:** Munshi can answer a question about today and say where the answer came from. Worked on 25 Dec for the news and for Hindi Wikipedia.

### 8b. Connect the voice button

**Owner:** agamya14. The user clicks the flower and speaks, Munshi does the task, and the bubble shows the result. Both halves already work. This joins them.

**What to use**

- `MunshiButton(on_heard=...)` in `munshi/window.py` calls `on_heard` with `heard.text` (English) and `heard.language`
- `agent.run(request, language, show)` in `munshi/agent.py` does the task. It returns `worked`, `message` and `steps`, and calls `show` with a line of text for each step

**Build it (works on a Mac)**

- [x] Put the connection in a new file, `munshi/voice.py`. Give it the function that does the task, instead of importing `agent` at the top, because `agent` only loads on Windows
- [x] Run the task in the background, or the button freezes. Only the main thread may touch the window, so hand results back through a queue, like `answers` in `window.py`
- [x] Add a "working" look to the button, a green turning flower, and ignore clicks until the task is done. The bubble keeps showing what was heard
- [x] Show `message` in the bubble at the end, in red when `worked` is false
- [x] If the language is `None`, use `hi-IN`
- [x] If the task crashes, show a simple message and let the user try again
- [x] Add automatic checks with a pretend task, in `tests/voice_checks.py`

**Try it on a Mac:** use a pretend task that waits 5 seconds and returns a message. The button should keep moving, ignore clicks, then show the message. Worked on 26 Dec with a real voice, using `python -m munshi.voice --pretend`.

**Then test on Windows, with the real task**

- [ ] Speak three different requests, from click to result
- [x] The button never covers what Munshi needs to click. While Munshi works, clicks go through it
- [x] Munshi doesn't mistake its own button for the window in front
- [ ] Escape twice stops the task, and the next request still works
- [x] A yes or no question from Munshi appears and can be answered
- [x] Update `README.md` and `munshi/__main__.py`, which said that voice isn't connected
- [x] Let `start.bat` start the button. To type, run `python -m munshi`

**Done when:** three different spoken requests work on Windows, one after another, without restarting.

**What runs on a Mac**

| Runs | Needs Windows |
|---|---|
| The button, the microphone, speech to English, and the checks in `tests/listen_checks.py` | Opening apps, reading the screen, clicking and writing, so any real task, `start.bat` and `tests/agent_checks.py` |

## 9. Script of the notes

Planned for 28 Dec. Hindi in Devanagari comes first.

- [ ] Use Mayura or Sarvam Translate to also give the notes in Roman script
- [ ] Check which of the two supports what we need
- [ ] Keep names, dates and numbers correct

**Done when:** the same note reads correctly in both scripts.

## 10. Chat apps

Let the general tools work in chat apps such as WhatsApp. They may now read and write there. On 26 Dec Munshi opened WhatsApp and found the right chat, but the message was not finished, because each look was very slow. Later that day the tools opened WhatsApp, found the user's own chat, wrote a line and checked it in 13 seconds, without sending it. Then spoken requests sent real messages, to the right person and to the user's own chat.

- [x] Check that localdive can read WhatsApp for Windows, open the user's own chat and paste into it, without sending anything. Passed on 25 Dec
- [x] Check that it can find another chat by name, without sending anything. All 8 chats on the screen were found by name alone, reading only

**What we learned about WhatsApp for Windows**

- The first read can come back empty. Allow about 5 seconds and try again.
- "New chat" lists the user's own chat, marked "(You)". The button "You" at the side is their profile.
- An empty search box gives its own hint, "Search or start a new chat", as its text.
- The message box is labelled "Type a message to" and a name, but without "(You)". The top bar button is labelled "Contact info", the name, then "(You)". Check that both show the same name before pasting.
- Check that the message box is empty first, so we never overwrite a message the user started.
- These labels are for WhatsApp in English. Other languages will have different ones.

**Then build it**

- [ ] Find a person or group by exact name. If two match, or none, ask
- [x] Before sending, show the full message and the name on the message box, and ask. Tested with a pretend screen only
- [ ] Check the chosen names again, in code, just before sending
- [ ] The user presses Send themselves

**Keep in mind**

- WhatsApp's rules are against bulk and automatic messages, and accounts can be banned: https://faq.whatsapp.com/5957850900902049/. So Munshi prepares the message and a person sends it, to a few people they know.
- Test with our own numbers and a test group only.
- The chats on screen are sent to Sarvam while Munshi works there, so say so wherever people start it.

**Done when:** a message reaches the right test chat, and a wrong name is caught before sending.

## 11. Try many kinds of tasks

Munshi must work without any code written for one task.

- [ ] Try many different requests, note which ones work, and count how often. So far: Calculator, Settings, Notepad, today's news, a Hindi Wikipedia question, moving an answer from Calculator to Notepad, opening apps by loose descriptions, the temperature in Weather, and finding the PC's memory in Settings work
- [x] Scroll, and click items further down by name
- [x] A test of 32 tasks, checked by code, in `tests/task_bench.py`. On 26 Dec: 23 worked before the changes, 31 in the last full run, 9 seconds each. After that run we fixed the one that failed
- [x] Run all 32 again with the newer code. On 27 Dec: 31 worked, 8.2 seconds each, one run. "Draw a big circle" came out as an oval, and Munshi said it was done
- [x] Run the four examples on the website, word for word, checked by code. On 27 Dec: jobs 1 of 1, Paint and save 1 of 1, news and save 1 of 2, Windows version and C: space 1 of 2
- [x] A file name with an ending, such as `news.txt`, was taken for a website, so Munshi couldn't save. Fixed in `write` in `munshi/tools.py`, and tested with pretend screens only
- [ ] Munshi wrote down the free space of the whole disk (457 GB) instead of the C: drive (66 GB), and Prism agreed with 0.90. The About page in Settings shows only the whole disk
- [x] Try WhatsApp by voice again. A message to the user themselves failed twice on 26 Dec. After the fix, it worked live
- [x] Try `download` and `attach` live. On 28 Dec it downloaded a chapter and sent it, in 57 steps, but also ticked a family group by mistake. The causes are fixed, and the same job took 15 steps on a pretend PC
- [ ] Try that again live, to the user's own chat only. Check that `covering` in `munshi/eyes.py` really finds a list on top of a button. If Windows can't tell, Munshi clicks as before
- [x] Call "Munshi" with a real voice, also while it reads aloud through the speakers. Worked on 29 Dec, one person
- [ ] Try it with music or a TV on, and with other voices
- [ ] Try Spotify and Escape with the new code
- [ ] Two things that still fail in pretend apps: opening a folder inside another one, because a click only chooses it and Munshi says that it is open. "On this website" worked on 28 Dec on a pretend PC, after a new rule
- [ ] Fix what several tasks share, not one task at a time
- [ ] When Munshi can't do something, it says so simply and stops

**Done when:** most requests nobody has tried before work.

## Speed

Measured on one PC on 25 Dec, one run each, so treat the times as rough.

| Request | Before | After |
|---|---|---|
| A sum in Calculator | 30 s | 14 s |
| A list in Notepad | 15 s | 9 s |
| Today's news in Notepad | 42 s | 26 s |

Then we compared models on the same live requests. All five worked with Gemma 4 once it could remember other windows.

| Request | Two 105B versions together | Gemma 4 |
|---|---|---|
| A sum in Calculator | 13 s | 11 s |
| Text size in Settings | 6 s | 7 s |
| A list in Notepad | 40 s | 6 s |
| Today's news in Notepad | 19 s | 11 s |
| A sum, then written in Notepad | failed | 18 s, after the memory fix |

- 105B's thinking was more than half of the time. Its `reasoning_effort` setting hardly changes how long it thinks
- Keeping the connection to Sarvam open saves about 0.3 seconds a step

On 26 Dec we timed every part of a step. Nearly all the waiting was in looking at the screen and in pauses after clicks, not in the models. One run each:

| What | Before | After |
|---|---|---|
| One look at WhatsApp | about 16 s | 0.3 s |
| One look at other apps | 0.05 to 0.25 s | 0.03 to 0.16 s |
| A sum in Calculator, 9 clicks | 15.9 s | 7.4 s |
| A line in a new Notepad page | 6.8 s | 5.4 s |

## Known localdive problems

Reported by one Windows 11 user on version 0.2.5. Source: https://github.com/EschatiaLabs/localdive/issues/350

- [x] **Text cut short in Notepad.** Worse on our PC: 0 of 15 lines came out right, in English, Hinglish and Hindi, and localdive still reported success. The reporter's longer pause didn't help us. We paste the text instead, and got 26 of 26 lines right.
- [ ] **Every request fails after a cancel.** After one cancel in a voice session, later requests stop with "Task stopped". A maintainer says it was fixed on the main branch on 21 Dec 2026 (PR 279). The version we pinned includes that fix, but we haven't tested it. Our stop button needs this to work, so test cancelling and then asking again.

## Tests planned

1. [x] Can localdive open Notepad and type a line with its default setup? (block 0)
2. [ ] On 20 screens, which picks best: 105B, Prism or both? (after block 4)
3. [ ] Can a first-time user finish different tasks by voice, without coaching? (after block 11)

## Open questions

- [ ] The first architecture diagram has a vision model as a fallback. `DEVELOPMENT.md` leaves it out of the first version. Which is right?
- [ ] Do Hinglish users get notes in Roman or Devanagari script?
- [ ] Which news sources do we trust? BBC Hindi, NDTV Khabar and The Hindu have feeds we could read on 25 Dec. DD News, All India Radio and PIB did not load from code
- [x] What is Prism's rate limit? 120 a minute on pay as you go, and 60 for 105B, from Sarvam's docs on 25 Dec
- [ ] Add the NVIDIA NOCA and Jiwa links to `DEVELOPMENT.md`. They were lost in the PDF.

## Decisions

Newest first: date, what was decided, and why.

| Date | Decision | Why |
|---|---|---|
| 29 Dec 2026 | Listening for "Munshi" is on from the first start. Munshi says so for a few seconds in the bubble, and in its menu, where the user can turn it off. This replaces "off until the user turns it on" below | Calling it by name is one of its best parts, and nobody finds it in a menu |
| 29 Dec 2026 | Saaras checks for the name "Munshi", and it is off until the user turns it on | A wake-word model on the PC heard 4 of 28 calls, Saaras 28 of 28. But it sends speech without a click, so the user decides |
| 29 Dec 2026 | While Munshi works, only speech with its name changes the task | Music, a TV, other people and its own voice must not steer it |
| 28 Dec 2026 | The question before sending gets its names from the screen at that moment: everyone who is ticked, or the message box. If there is neither, it says that it can't tell | It once named an old text box, while a group was ticked |
| 28 Dec 2026 | An installed app comes before its website, unless the user asks for the website | The user is logged in there already |
| 28 Dec 2026 | Fewer guardrails: no search needed before opening a page that exists, no question before closing a window or tab, and an unsure answer is shown with a warning. Paying, deleting, installing, sending, replacing, passwords and bank pages are as before | They cost steps and clicks without protecting anything. Apps ask about unsaved work themselves, and "Don't save" still asks |
| 26 Dec 2026 | The text in boxes goes to Sarvam, also the user's own, and so does a picture of the window when Munshi is stuck | Without it, Munshi couldn't read a value, work on a text the user wrote, or see why it was stuck |
| 26 Dec 2026 | Keep Gemma for the steps. Four other models failed most of the same tricky moments | Better instructions took Gemma from 76% to 94% on them. GLM-5.3 Flash reached 98%, but was no better in live tasks |
| 26 Dec 2026 | No extra model or extra call for one kind of task. Gemma draws with a general mouse tool, in the question it gets anyway | Another model drew better, but a chain of models for drawing alone would be slower, harder to explain and no use to other tasks |
| 26 Dec 2026 | In a list of clicks, don't wait after the middle ones when the next item is already visible and the click is harmless. The first and last clicks still wait | Each wait took about a second. This changes the 25 Dec decision to keep all of localdive's waits |
| 26 Dec 2026 | No vision model for speed. Later, perhaps, for apps that show Windows no buttons | In our test it was no quicker than reading the list, and it missed 1 or 2 buttons in 16 |
| 26 Dec 2026 | Munshi may use every app, window and key, for everyone. Instead of refusing, it asks before anything hard to undo. This replaces the earlier rules that blocked chats, payments and deleting | Refusals stopped real requests, such as a WhatsApp message. A misheard word still can't pay, delete or send by itself |
| 26 Dec 2026 | Nothing may depend on our own PCs: not the language, the screen, the browser or the installed apps | Munshi should work on any Windows 10 or 11 PC |
| 26 Dec 2026 | Keep localdive. We looked at zero-dive and Benson | Both are whole apps, not parts we can use, and neither is made for Hindi. We borrowed one idea from zero-dive |
| 25 Dec 2026 | Gemma 4 picks the steps instead of Sarvam 105B. 105B writes the closing message | Faster and steadier in live tests. It costs about twice as much a step |
| 25 Dec 2026 | Keep localdive's waits after a click | They last only until the screen stops changing. Without them, we could click before a page has loaded |
| 25 Dec 2026 | Improve what every task shares, not one task | Munshi is meant for open-ended tasks |
| 25 Dec 2026 | Use feedparser, Trafilatura and ddgs to look things up. Crawl4AI is the backup | They are light, need no server, and work on Hindi pages |
| 25 Dec 2026 | One general loop with a few tools, instead of a planned list of steps or code for each task | Munshi should handle requests we didn't plan for |
| 25 Dec 2026 | Safety stays in code, outside the model's control | A general agent can choose any route, so the limits can't depend on it |
| 25 Dec 2026 | Munshi prepares WhatsApp messages, and the user presses Send | WhatsApp is against automatic messages, and a wrong message can't be taken back easily |
| 25 Dec 2026 | News comes only from a fixed list of sources, with the source shown | Users should be able to see where each point came from |
| 25 Dec 2026 | Use localdive, pinned to commit `c29ff0a` | It opens apps and reads the screen on our PC without any AI model, and it has the cancel fix that 0.2.5 lacks |
| 25 Dec 2026 | Paste text instead of typing it | Typing garbled every line in Notepad. The user's copied text is put back afterwards, but a copied picture or file is lost |
| 25 Dec 2026 | Enter the Stop Procrastinating track | It asks for an agent that gets everyday tasks done, which is what Munshi does |
| 25 Dec 2026 | Add Bulbul speech once the basic loop works. This replaces the earlier decision to leave it for later | Spoken replies suit our users, and it is another Sarvam product |
| 25 Dec 2026 | Use Mayura or Sarvam Translate for the script of the notes | Users can read the notes in the script they know, and it is another Sarvam product |
| 25 Dec 2026 | The project is called Munshi | A munshi reads, writes and handles things for you |
| 25 Dec 2026 | Replies are on screen only for now. Bulbul speech comes later | Matches the README, and keeps the first version smaller |
