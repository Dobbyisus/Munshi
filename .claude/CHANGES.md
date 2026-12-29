# What changed, and why

The story of the project, newest first. Claude reads this at the start of a session and tells its user what is new since they last worked. `TASKS.md` has the current state, and git has every detail.

**Adding an entry:** when you finish a piece, add it at the top. Say what changed, why, and what it means for the other person. Keep it under about 10 lines.

## 29 Dec 2026: The Yes or No question no longer hides

- **What:** before sending, submitting, deleting or replacing, Munshi's question now always opens in front.
- **Why:** it could open behind the app that Munshi had just clicked in, so Munshi seemed stuck. Windows ignores "always on top" for such a window after a click in another app. A different setting, `MB_SYSTEMMODAL`, works.
- **Safety:** nothing else changed. "No" is still the default, and closing the question means no.
- **Tested:** on Windows, with the real flower and a real click in another window. Before the fix it was hidden, after it the question was in front 3 out of 3 times. The app came back to the front after the answer.
- **For you:** one number in `ask_yes_no` in `munshi/tools.py`.

## 29 Dec 2026: It answers in the language that was spoken

- **What:** Munshi answers in any of the 11 languages that Bulbul speaks, in that language's own letters and with a voice made for it. A deep voice from the menu stays a deep one. A request in another language, such as Maithili or Urdu, gets an answer in Hindi.
- **Why:** every language had a Hindi voice, and Gemma was told only a code such as "bn-IN".
- **Good to know:** we don't need Mayura for this. Saaras already understands 23 languages, and Mayura knows only the 11 that Bulbul speaks. Bhojpuri is on none of Sarvam's lists. One sentence in it was understood as Hindi.
- **Tested:** one question in 12 languages and dialects, with voices made by Bulbul, the real Saaras and Gemma, and a pretend PC. Not with people who speak them.
- **Also fixed:** reading the news on Aaj Tak failed, because Gemma added a word that the tool doesn't know, and long headlines ran out of room 3 times. A word too many is now left out, and a task that needed more room keeps it.
- **For you:** `LANGUAGES`, `voice_for` and `answer_in` in `munshi/speak.py`.

## 29 Dec 2026: Call it by name, and change a task while it runs

- **What:** with "Listen for Munshi" on in the flower's menu, "Munshi, Notepad kholo" works without a click. While Munshi works or speaks, saying its name pauses it, and the task goes on with what the user says. "Munshi, ruk jao" stops it.
- **Why:** hands-free use, and putting a mistake right without starting again.
- **How:** see the two new design decisions in `DEVELOPMENT.md`. The new files are `munshi/ears.py` and `munshi/steering.py`. The microphone is on only while the setting is on.
- **Good to know:** it is on from the first start, and Munshi tells the user so. It checks at most 200 times an hour without a request. The choice is in `listening.txt`, which Git ignores. `start.bat` now installs again when `requirements.txt` has changed.
- **Tested:** recordings made by Bulbul with the real Silero and Saaras, 7 changes of plan with the real Gemma on a pretend PC, and one run of everything together. Then live, with a real voice: it was interrupted twice while it read the news through the speakers, and changed the source and the story. Not yet with music or a TV on.
- **For you:** `munshi/voice.py` changed a lot, and `window.py` and `menu.py` a little. Install again with `requirements.txt`, also on a Mac.

## 28 Dec 2026: Munshi can download files and send them

- **What:** two new general tools. `download` saves a file from a link or an address in Downloads. `attach` pastes a file into the chat or mail in front. Munshi also waits for web pages to load, clicks the link and not the row around it, and may take 60 steps.
- **Why:** asked by voice to get a book from a website and send it on WhatsApp, it used all 30 steps. About 10 went on half-loaded pages, 4 clicks missed the link, and it had no way to download or attach anything.
- **Safety:** programs ask before downloading, and so does attaching a file that Munshi didn't just download. The question before Send now names the chat and the file. A test showed it could name an old search box instead.
- **One live test went wrong:** it sent the file to the user's own chat, but had also ticked a family group. A list lay on top of the button "Send document", so every click on that button ticked the group instead.
- **Fixed after that:** before a click, Munshi asks Windows what is really there. The question before Send lists everyone who is ticked. "Open" is no longer mixed up with the small arrow of the same name. "Attached" is only said when the file is on the screen. An installed app comes before its website.
- **Tested:** five jobs with the real Gemma on a pretend PC, one of them a copy of that failure, and automatic checks. The fixes have not run on a real screen yet.
- **For you:** the new file is `munshi/files.py`. The rest is in `munshi/tools.py`, `munshi/hands.py`, `munshi/eyes.py`, `munshi/lookup.py`, and `RULES` in `munshi/agent.py`.

## 28 Dec 2026: A tidier front page

- **What:** `CLAUDE.md`, `TASKS.md`, `CHANGES.md` and `DEVELOPMENT.md` are now in the `.claude` folder. Only `README.md` is left on the front page. Its "Built with" section is gone.
- **Why:** reviewers saw five long files, and only one is for them.
- **Also gone:** `start-typing.bat`, `.env.example` and `.gitattributes`. `start.bat` makes the `.env` file itself. It must keep its Windows line endings, or it can break. To type, run `python -m munshi`.
- **For you:** pull before you edit any of these files. Claude still reads `CLAUDE.md` from there by itself.

## 28 Dec 2026: A nicer flower

- **What:** the flower shows the user's own words in Roman letters, never the English translation. The full reply is only spoken, and the bubble shows a label of a few words, or nothing after reading aloud. The flower always pulses, and has dancing bars while it speaks. A right-click opens a new menu: five voices, and Exit Munshi.
- **Why:** the English confused users, and long replies filled the screen.
- **Good to know:** if the voice fails, the whole reply is shown, so that no answer is lost. Speech now goes to Saaras twice, once for the English and once for the own words, which doubles its cost to about 1 rupee a minute. The choice of voice is kept in `voice.txt`, which Git ignores.
- **Also fixed:** the moving flower looked like a change on the screen, so Munshi could think that a click had worked. It is now painted over before comparing.
- **Tested:** every state and the menu on a real Windows screen, one recording made by Bulbul, and four requests with the real Gemma on a pretend PC. Not yet with a person speaking.
- **For you:** these are your files: `window.py`, `voice.py`, `listen.py`, `speak.py`, and the new `menu.py`. Please check the menu on a Mac, where it has square corners.

## 28 Dec 2026: Munshi corrects misheard words, and gets in the way less

- **What:** Gemma may now correct misheard names and web addresses, such as "netlyfy" for "netlify". It opens a page it is sure of without searching first, as long as the page exists. Closing a window or tab no longer asks. When Munshi isn't sure, it shows its answer with a warning instead of hiding it.
- **Why:** Munshi trusted every address exactly as it was heard, and a misheard one led to a stranger's site.
- **Same as before:** it asks before paying, deleting, installing, sending or replacing, and "Don't save" still asks.
- **Good to know:** a slip that looks like a real address, such as "netify.app", isn't corrected. So don't say web addresses aloud in the demo.
- **Tested:** the new address rule with the real Gemma on a pretend PC, 30 of 36 right, and none of the correct addresses changed. The rest only with automatic checks, not live.
- **For you:** `RULES` in `munshi/agent.py`, and `risk_of`, `_permit` and `_check_address` in `munshi/tools.py`. The decision is in `TASKS.md`.

## 27 Dec 2026: start.bat opens the flower

- **What:** double-clicking `start.bat` now sets Munshi up and opens the flower. To type instead, double-click the new `start-typing.bat`. The README has the new steps.
- **Why:** the website shows a voice assistant, but reviewers got a typing window and needed a command to speak.
- **Also new:** the flower checks the Sarvam key before it opens. Before, a wrong key only showed after speaking.
- **Tested:** the whole first-time setup on Windows from a clean copy, without a key, and then opening and closing the flower with a real key. No spoken request was made in this test.
- **For you:** this finishes a step of your block 8b. It changes `main` in `munshi/voice.py`, so please have a look. `python -m munshi.voice` still works, also with `--pretend`.

## 27 Dec 2026: Tested again, and the README shows the results

- **What:** we ran all 32 everyday tasks again, and the four examples on the website word for word. The README has the new results, what doesn't work yet, and links to the website and these files.
- **Results:** 31 of 32 worked, 8.2 seconds each. The website's examples worked, but the news and the C: space only 1 time out of 2.
- **Fixed:** a file name such as `news.txt` was taken for a website, so saving failed. Tested with pretend screens only.
- **Not fixed yet:** Munshi once wrote down the space of the whole disk instead of the C: drive. See block 11 of `TASKS.md`.
- **Setup:** a fresh download installed in about 2 minutes, and all 116 checks passed. We didn't click through `start.bat` itself.
- **For you:** the fix is in `write` in `munshi/tools.py`, and the website is the same as before.

## 27 Dec 2026: The landing page fits on phones

- **What:** the flower no longer covers the text. On phones it sits in the middle, below the words. The page is now also on Netlify, at https://trymunshi.netlify.app/, which updates itself from `docs` on `main`.
- **Why:** on a real phone, the last lines ran across the flower.
- **For you:** only the styles in `docs/index.html` changed. We measured it in a browser at 29 screen sizes.

## 27 Dec 2026: A landing page

- **What:** `docs/index.html` is a website for Munshi. It opens with a munshi who turns into our flower, then shows four example tasks. To put it online, turn on GitHub Pages for `docs` on `main`.
- **Why:** people can see what Munshi does without installing it.
- **Still to do:** of the four examples, only the job openings one has been run from start to finish. Try the news, Paint and Windows version ones, or swap them. The page also says to double-click `start.bat`, which still starts the typed version.
- **For you:** the text can be edited straight in the file. To see it, open the file in a browser. Add `#story` to the address to play the opening again.

## 27 Dec 2026: Munshi says its reply out loud

- **What:** after a spoken request, Munshi shows its closing message and says it. The flower stays green until it has finished, so it can't record itself. Escape twice stops the voice. Typed requests stay silent.
- **Why:** asked by voice when it gets cold in Delhi, it found the answer twice and only showed it. Saaras had turned the request into "tell me", so Gemma never chose `read_aloud`. A rule for that depended on the exact words, so now code does it.
- **Good to know:** nothing is said twice when `read_aloud` was used. The names of sources are only shown. Our fixed messages in Roman letters stay silent, because Bulbul reads them badly.
- **Tested:** 8 kinds of requests, 4 times each, with the real Gemma on a pretend PC, and one reply through real speakers on Windows. A reply costs about 20 to 40 paise.
- **For you:** `say` in `munshi/agent.py`, `spoken_form` in `munshi/speak.py`, and `work` in `munshi/voice.py`. These are your files, so please have a look.

## 27 Dec 2026: An old message no longer passes for a new one

- **What:** after writing, Munshi looks for the text only in text boxes. `feature/speak` is now merged into `main`, with this fix.
- **Why:** since long lines keep their whole text for the voice, an old message with the same words counted too. Munshi could say "written" when it wasn't, and the question before Send could show the old message.
- **For you:** one line in `write` in `munshi/tools.py`, and a check for it. Read aloud still needs its test on Windows, see block 7a.

## 27 Dec 2026: Munshi can read the screen aloud (not tried on Windows yet)

- **What:** a new tool, `read_aloud`. When the user asks to hear something, Gemma picks the lines and `munshi/speak.py` speaks them with Bulbul v4 Flash, in the voice `roopa_hi_narration`. Other replies stay on the screen.
- **Why:** many of our users find reading hard.
- **What we learned:** the screen list cuts every line after 120 letters. `munshi/eyes.py` now keeps the whole line in `value` for plain text and list items, and only the voice uses it. Gemma's list is the same as before.
- **Credits:** ₹2 for 1,000 letters. Long text is paid for part by part, the same text is never read twice in a task, and one reading stops at 2,500 letters.
- **For you:** it is on the branch `feature/speak`. It changes `munshi/tools.py`, `munshi/agent.py` and `munshi/eyes.py`. Please try it on Windows with a web page, a message and a note, and press Escape twice while it speaks. The list is in block 7a.

## 26 Dec 2026: Pages that only work in a browser

- **What:** when a page has no text for `read_page`, Munshi is now told to open the same address in the browser. Before, it was told to try another page.
- **Why:** many modern pages build their text in the browser. On one of them, Munshi wandered off to other websites and needed over a minute. Now it takes about 10 seconds in the same pretend test, and it worked live.
- **For you:** one line in `munshi/lookup.py`, and a check for it.

## 26 Dec 2026: The README shows where we are

- **What:** `README.md` has the results of the last full test, a list of what works and what doesn't yet, and how to start Munshi by voice. The start window no longer says that voice isn't connected.
- **For you:** in block 8b, only `start.bat` still has to start the button. When something under "Where we are" changes, update it.

## 26 Dec 2026: Munshi remembers what it learned, so it stops going in circles

- **What:** Gemma now sees its own earlier thoughts, and code adds to every step what it brought on the screen. A name must fit one item: "(You)" is no longer the same as "You", and with two Ravis Munshi asks. It doesn't give up after the first way any more.
- **Why:** asked to message the user on WhatsApp, it clicked "You", which is the profile, again and again. Each time it understood the mistake, and our code threw that thought away before the next question.
- **Also fixed:** WhatsApp's empty search box gives its own hint as text, so Munshi thought the user had written there and left it alone. A wrong argument now gets a clear answer, because "wrong or missing arguments" made it try the same again.
- **Tested:** in a pretend WhatsApp with the real model. The old code failed all 3 times. The new code worked in every run, and now needs about 4 seconds. It then worked in the real WhatsApp too, by voice.
- **For you:** `story` in `munshi/agent.py`, and `alike`, `fitting` and `_what_changed` in `munshi/tools.py`. `munshi/voice.py` and `munshi/window.py` didn't change.

## 26 Dec 2026: More reliable, with ideas from Benson and Skydrift

- **What:** Gemma now plans several steps in one answer. Munshi notices when it goes round in circles, looks at a picture when stuck, waits while you move the mouse, asks "which one?" with choices, scrolls, and sees open menus.
- **Why:** we ran 32 everyday tasks and looked at every failure. Most came from our own code, not from the model. 23 of 32 worked before, and 31 in the last full run.
- **Biggest bugs:** newer Windows menus ignored our clicks, because the mouse didn't really move. A text that was only a number, such as "956", could never be pasted. "Don't save" in Paint didn't ask first.
- **Privacy:** the text in boxes now goes to Sarvam, also the user's own. When Munshi is stuck, so does a picture of the window.
- **For you:** read "How a task runs" in `DEVELOPMENT.md`. `munshi/window.py` and `munshi/voice.py` didn't change in this round. WhatsApp and voice haven't been tried with the new code yet.

## 26 Dec 2026: Munshi can use the mouse freely, for example to draw

- **What:** a new tool, `mouse`, follows shapes in any big empty area: to draw, drag, sign or click a spot. Gemma gets a picture of that area in its normal question, so there is no extra model or call. Munshi also sees which buttons are already on, such as a tool in Paint.
- **Why:** asked to draw a house in Paint, it kept clicking the same button. It couldn't see the canvas or drag the mouse.
- **What we learned:** Gemma said "done" about an empty page. Now code measures how much of each line appeared and tells it.
- **Safety fix:** a second click on Send in WhatsApp went through without a new question. Risky clicks are now judged by the button we mean. Not tried in WhatsApp again yet.
- **For you:** the new code is in `munshi/shapes.py`, and in `mouse` in `munshi/tools.py`.

## 26 Dec 2026: Much faster in every app

- **What:** `munshi/eyes.py` is a new screen reader that skips everything out of sight. localdive uses it too. Lists of clicks no longer pause after every click. One look at WhatsApp went from about 16 to 0.3 seconds, and a sum in Calculator from 16 to 7.
- **Why:** we timed every part of a step. The models take about half a second. The rest was localdive and our own code reading whole windows again and again.
- **Also fixed:** Munshi couldn't see the list of chats in WhatsApp. Now it can.
- **For you:** we compared vision models as well. They aren't faster, but could help with apps such as Spotify. The numbers are in block 3a of `TASKS.md`.

## 26 Dec 2026: Full access, and it asks instead of refusing

- **What:** Munshi may now use every app, window and key, including WhatsApp and mail. It asks Yes or No before paying, deleting, installing, sending or replacing, and before looking at a bank's page. Clicks go through the flower while Munshi works.
- **Why:** a spoken WhatsApp request was refused by our own rules. After that, writing the message was too slow. The entry above fixes that.
- **For you:** this changes rules we agreed on, so read the newest line under Decisions in `TASKS.md`. `munshi/window.py` changed too, in `show` and the new `let_clicks_through`. Not tried with a real spoken task yet.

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
