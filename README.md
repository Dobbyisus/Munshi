# Munshi

**Bolo, Munshi kar dega.** *Just say it, and Munshi will do it.*

Munshi is a voice assistant for Windows that takes on open-ended tasks. You ask in Hindi or Hinglish, in your own words. Munshi works out the steps and does them on your screen, one at a time.

**See it:** [trymunshi.netlify.app](https://trymunshi.netlify.app/) · **Try it:** [Run it yourself](#run-it-yourself)

Built for the Sarvam Year-End Hackathon.

A munshi was the person you went to when something needed reading, writing or sorting out. Ours does that job on a computer.

## What it can do

**There is no fixed list of tasks, and no code written for any one task or app.** Munshi has a few general tools: open, read the screen, click, write, press a key, scroll, move the mouse, look something up, download a file, attach one to a chat or mail, read aloud and ask you. For each request, it plans the next few steps by itself.

Some requests from our last full test, on a real Windows PC on 27 December 2026:

| For | We asked | Time |
|---|---|---|
| Sums | "Add 367 and 589 in Calculator and write the answer in Notepad" | 9 s |
| News | "Write today's news in Notepad in points" (in Hindi, with the source beside each point) | 7 s |
| Notes | "Make a list in Notepad: milk, bread, eggs and tea" | 3 s |
| Files | "Write 'Munshi test' in Notepad and save it in Documents with the name munshi-bench" | 13 s |
| Settings | "Open the place in Settings where I can make the text bigger, but don't change anything" | 7 s |
| Websites | "Open the Wikipedia page about the Taj Mahal" | 6 s |
| Music | "Play a song by Arijit Singh on YouTube" | 13 s |
| Questions | "What is the temperature in Delhi right now?" | 7 s |
| This PC | "How much free space is left on my C drive?" | 3 s |
| Drawing | "Open Paint and draw a small house for me" | 23 s |

We typed these in English, because that is what Munshi works with after it turns your speech into text. Times are from single runs.

## Languages supported

Speak to Munshi in your own language. It answers in the same one, with a voice made for it.

| Language | Understands you | Answers out loud |
|---|---|---|
| Hindi and Hinglish | Yes | Yes, in Hindi |
| English | Yes | Yes |
| Bengali | Yes | Yes |
| Gujarati | Yes | Yes |
| Kannada | Yes | Yes |
| Malayalam | Yes | Yes |
| Marathi | Yes | Yes |
| Odia | Yes | Yes |
| Punjabi | Yes | Yes |
| Tamil | Yes | Yes |
| Telugu | Yes | Yes |
| Assamese, Bodo, Dogri, Kashmiri, Konkani, Maithili, Manipuri, Nepali, Sanskrit, Santali, Sindhi and Urdu | Yes, by Sarvam's list. We haven't tested these | In Hindi |

We use Munshi mostly in Hindi, Hinglish and English. For the nine languages from Bengali to Telugu, we tried one question each, with computer-made voices, and every answer came in the right language.

## Where we are

As of 27 December 2026.

**Everyday tasks: 31 of 32 worked, in 8 seconds on average.** This was one typed run of each task on one PC. Code checked every result, not a model. The one that failed was "Draw a big circle in Paint": Munshi drew an oval and said it was done.

**Longer jobs work, but not every time.** These are the four examples on [our website](https://trymunshi.netlify.app/), typed word for word in Hinglish:

| Job | Runs | What happened |
|---|---|---|
| Find a job opening at Sarvam and write an application for it | 1 | Worked, in 19 s |
| Draw a house in Paint and save it with a name | 2 | Saved it in 19 s. The second time, that file already existed, so Munshi asked before replacing it. We gave no answer, and it left the old file alone |
| Write today's news in Notepad and save it in Documents | 2 | Worked once, in 28 s. Once it wrote the news but couldn't save it |
| Write down the Windows version and the free space on C: | 2 | Right once, in 12 s. Once it wrote down the wrong space |

**By voice:** we have spoken requests to Munshi on a real Windows PC. For example, it sent WhatsApp messages to another person and to the user's own chat. It says its reply out loud, and can read text on the screen to you. Speaking is new, and we have tried it only a few times on Windows.

**What doesn't work well yet:**

- **Calling it by name, and changing a task by voice,** are new. In our tests with computer-made voices and a pretend PC, it heard the name in 28 of 28 sentences and took 7 of 7 changes of plan. It also worked in one live test with a real voice, but we haven't measured that. When a TV is on, some of its words can get into your request.
- **Saying "done" when the result is wrong.** It happened with the oval and with the free space above, so check anything important.
- **Folders inside folders.** Munshi may say that one is open when it is only selected.
- **"This website".** It may ask for the address instead of looking at the page.
- **Drawings** are outlines only, without colour.
- **Sending files** is new. In our one live test, it also sent the file to a group that was ticked by mistake. We have fixed the causes, but tested the fix only on a pretend PC. Read the question before you say yes.

## Run it yourself

You need **Windows 11**, [Python 3.11 or newer](https://www.python.org/downloads/) and a [Sarvam API key](https://indus.sarvam.ai/key-management). To speak, you also need a microphone. We tested on Windows 11 in English.

1. **Download Munshi.** On this page, click **Code**, then **Download ZIP**, and extract it. Or use `git clone https://github.com/Dobbyisus/Munshi.git`.
2. **Double-click `start.bat`.** The first time, it installs what it needs, which takes about 2 minutes. If Windows shows a warning because the file was downloaded, choose **More info**, then **Run anyway**.
3. **Paste your Sarvam key** into the file that opens, after `SARVAM_API_KEY=`. Save it, then go back to Munshi's window and press a key.
4. **Click the orange flower** at the top right of the screen, ask for something in Hindi or Hinglish, and click it again. Then keep your hands off the mouse and keyboard while it works. For example:

    - "Calculator mein 1275 guna 16 karo, phir jawab Notepad mein likh do"
    - "Mujhe aaj ki news batao aur points mein likh do"

    The flower shows your own words in English letters and turns green while it works. Then it says the result, and shows only a few words about it. The black window lists each step, so keep it open.

    **Or just call it:** say "Munshi, Notepad kholo" without a click. To turn this off, right-click the flower and click **Listen for “Munshi”**.

    **Change your mind while it works:** say its name and what you want instead, such as "Munshi, Rahul ko nahi, Mummy ko bhejo". It pauses, listens and goes on with the new plan. "Munshi, ruk jao" stops it.

    Press **Escape twice** to stop it at any time. Drag the flower to move it. Right-click it to choose another voice or to exit Munshi.

5. **To type instead,** open a terminal in the Munshi folder and run this. Type a request, or press a number to try an example:

    ```powershell
    .venv\Scripts\python -m munshi
    ```

    | Try | You should see |
    |---|---|
    | `1` | A sum done in Calculator, and the answer, 20,400, written in Notepad |
    | `2` | Today's news as Hindi points in Notepad, each with its source |
    | `3` | The text size page open in Settings, with nothing changed |
    | `4` | A new note in Notepad |
    | Your own request | Munshi works out the steps. It won't manage everything, but it should tell you when it can't |

**What gets sent:** your request, the text of the windows Munshi uses, a picture of any big empty area in them, such as the canvas in Paint, a picture of the whole window when Munshi is stuck or an app doesn't list its buttons, the names of your installed apps when it needs to work out which one you mean, your voice when you speak, and the text that Munshi says out loud go to Sarvam's API. Munshi can use any app, including chats and mail, and it can read whichever window is in front. **Close anything private before you start.**

**While “Listen for Munshi” is on,** a small model on your PC notices when somebody speaks. The first 2 seconds are then sent to Sarvam to look for the name, and longer parts while Munshi is working or speaking. It is on when you first start Munshi, which tells you so, and you can turn it off by right-clicking the flower. Munshi remembers your choice. It stops after 200 checks in an hour without a request, so a TV can't use up your credits.

**Automatic checks:** 133 checks cover the loop, the safety rules and the voice part. They need no key, and at most the voice button flashes up for a moment:

```powershell
.venv\Scripts\python -m unittest tests.agent_checks tests.listen_checks tests.voice_checks tests.speak_checks
```

## How it works

```mermaid
flowchart LR
    A["You ask"] --> B["Saaras<br/>speech to text"]
    B --> C["Gemma 4<br/>plans the next steps"]
    C --> D{"Can it be undone?<br/>our code"}
    D -- "no" --> E["Asks you first"]
    D -- "yes" --> F["Does it on screen"]
    E -- "you say yes" --> F
    F --> G{"Is it done?<br/>Prism"}
    G -- "not yet" --> C
    G -- "done" --> H["105B tells you<br/>in your language"]
```

A typed request goes straight to Gemma 4.

Munshi reads the screen as text, using the same list of buttons and labels that Windows gives to screen readers. Where text says nothing, such as a drawing, Gemma 4 also gets a picture. It plans a few steps at a time, checks what each one did, and plans again when something is different from what it expected. It remembers where every step led and what it learned from it, so it tries another way instead of repeating a mistake.

## How it uses Sarvam

| Product | Its job in Munshi |
|---|---|
| **Saaras** | Turns Hindi or Hinglish speech into English for planning, and into the user's own words to show. It also tells us the language |
| **Sarvam Prism** | Finds the right app and the right item on screen, and decides after every step whether the task is done. When it isn't sure, Munshi doesn't click |
| **Sarvam 105B** | Writes the closing message to the user in their language |
| **Bulbul** | Says the replies to spoken requests, and reads text aloud, in one of five Hindi voices, or in a voice made for the language that the user spoke |
| **Token Factory** | Runs Gemma 4, which plans the steps |

**Prism is what keeps Munshi honest.** In our early tests, a model once said a task was finished when it had done nothing. Now our code asks Prism, which judges from the steps and the screen in about 0.1 seconds. When Prism isn't sure, Gemma takes a second look, and it also judges drawings, because Prism only reads text. In our live tests, right results scored 0.79 or more and wrong ones 0.57 or less. It isn't perfect: later, it accepted a folder that was only selected, not opened, and the free space of the whole disk instead of the C: drive.

**Why Gemma 4 picks the steps:** we ran the same tasks live with Sarvam's 105B models and with Gemma 4. Gemma was faster overall and made no wasted steps on the four tasks both could finish. The model is a single setting, so it is easy to change.

## Safety

Munshi can use every app and control on the PC. You decide on anything that is hard to undo. These rules are in our code, not left to a model:

- **Asks before it pays, deletes, installs, sends, or replaces a file or a page of your text.** It recognises these from what a button says. Closing the question means no.
- **Shows the message and the name of the chat** before sending, and asks before calling anyone from a chat app.
- **Asks before it downloads a program,** and before it attaches a file that it didn't just download. Before sending, it shows the file's name.
- **Shows everyone who is ticked** before it sends to several people, and says so when it can't tell who will get something.
- **Asks before it looks at a bank's page.**
- **Never sends, pays or deletes on a screen it hasn't looked at.**
- **Hides email addresses and phone numbers** in the text it reads, but it can't hide them in a picture. It never reads password boxes, and never takes a picture of a bank's page.
- **Treats text on the screen as information,** never as instructions.
- **Stops** when you press Escape twice, and **waits** while you move the mouse.

## More about the project

[How Munshi is designed, and why](.claude/DEVELOPMENT.md)
