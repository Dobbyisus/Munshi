# Munshi

**Bolo, Munshi kar dega.** *Just say it, and Munshi will do it.*

Munshi is a voice assistant for Windows that takes on open-ended tasks. You ask in Hindi or Hinglish, in your own words. Munshi works out the steps and does them on your screen, one at a time.

Built for the Sarvam Year-End Hackathon.

A munshi was the person you went to when something needed reading, writing or sorting out. Ours does that job on a computer.

## What it can do

**There is no fixed list of tasks, and no code written for any one task or app.** Munshi has a few general tools: open, read the screen, click, write, press a key, scroll, move the mouse, look something up and ask you. For each request, it plans the next few steps by itself.

Some requests we have run on a real Windows PC:

| Ask | What Munshi does | Time |
|---|---|---|
| "मुझे आज की news बताओ और points में लिख दो" | Reads today's news from trusted sources and writes it in Notepad in Hindi, with the source beside each point | 12 s |
| "Calculator mein 1275 guna 16 karo, phir jawab Notepad mein likh do" | Does the sum in one app and writes the answer in another | 18 s |
| "Settings mein text ka size badhane wali jagah kholo" | Finds the right page in Settings | 7 s |
| "Notepad mein ek naya note banao: kal subah 9 baje doctor ke paas jaana hai" | Writes the note on a new page, and leaves your other notes alone | 7 s |
| "Drawing karne wala app kholo" | Finds the app you mean among everything installed, and opens Paint | 4 s |

Times are from single runs with typed requests.

## Run it yourself

> **What works in this update:** you **type** a request, and Munshi does it on your screen.
>
> **Not connected yet: voice.** Munshi can already turn speech into text, but that part is still separate, so you can't speak a task yet. You can try it on its own in step 5.

You need **Windows 11**, [Python 3.11 or newer](https://www.python.org/downloads/) and a [Sarvam API key](https://indus.sarvam.ai/key-management). We tested on Windows 11 in English.

1. **Download Munshi.** On this page, click **Code**, then **Download ZIP**, and extract it. Or use `git clone https://github.com/Dobbyisus/Munshi.git`.
2. **Double-click `start.bat`.** The first time, it installs what it needs, which takes a minute or two. If Windows shows a warning because the file was downloaded, choose **More info**, then **Run anyway**.
3. **Paste your Sarvam key** into the file that opens, after `SARVAM_API_KEY=`. Save it, then go back to Munshi's window and press a key.
4. **Type a request, or press a number to try an example.** Then keep your hands off the mouse and keyboard while it works. Munshi's window lists each step and the result.

    | Try | You should see |
    |---|---|
    | `1` | A sum done in Calculator, and the answer, 20,400, written in Notepad |
    | `2` | Today's news as Hindi points in Notepad, each with its source |
    | `3` | The text size page open in Settings, with nothing changed |
    | `4` | A new note in Notepad |
    | Your own request | Munshi works out the steps. It won't manage everything, but it should tell you when it can't |

    Press **Escape twice** to stop it at any time.

5. **Try the voice part on its own.** Open a terminal in the Munshi folder and run this. Click the orange flower, speak in Hindi or Hinglish, and click it again. It shows what it heard, in English:

    ```powershell
    .venv\Scripts\python -m munshi.window
    ```

**What gets sent:** your request, the text of the windows Munshi uses, a picture of any big empty area in them, such as the canvas in Paint, a picture of the whole window when Munshi is stuck or an app doesn't list its buttons, the names of your installed apps when it needs to work out which one you mean, and your voice in step 5 go to Sarvam's API. Munshi can use any app, including chats and mail, and it can read whichever window is in front. **Close anything private before you start.**

**Automatic checks:** 85 checks cover the loop, the safety rules and the voice part. They need no key, and at most the voice button flashes up for a moment:

```powershell
.venv\Scripts\python -m unittest tests.agent_checks tests.listen_checks tests.voice_checks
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

For now, a typed request goes straight to Gemma 4. Saaras joins in once the voice button is connected.

Munshi reads the screen as text, using the same list of buttons and labels that Windows gives to screen readers. Where text says nothing, such as a drawing, Gemma 4 also gets a picture. It plans a few steps at a time, checks what each one did, and plans again when something is different from what it expected.

## How it uses Sarvam

| Product | Its job in Munshi |
|---|---|
| **Saaras** | Turns Hindi or Hinglish speech into text, and tells us the language |
| **Sarvam Prism** | Finds the right app and the right item on screen, and decides after every step whether the task is done. When it isn't sure, Munshi doesn't click |
| **Sarvam 105B** | Writes the closing message to the user in their language |
| **Token Factory** | Runs Gemma 4, which plans the steps |

**Prism is what keeps Munshi honest.** In our early tests, a model once said a task was finished when it had done nothing. Now Munshi only says "done" when Prism agrees from what is on the screen. In our tests, finished tasks scored 0.71 or more and unfinished ones 0.07 or less, and each check takes about 0.1 seconds.

**Why Gemma 4 picks the steps:** we ran the same tasks live with Sarvam's 105B models and with Gemma 4. Gemma was faster overall and made no wasted steps on the four tasks both could finish. The model is a single setting, so it is easy to change.

## Safety

Munshi can use every app and control on the PC. You decide on anything that is hard to undo. These rules are in our code, not left to a model:

- **Asks before it pays, deletes, installs, sends, or replaces a file or a page of your text.** It recognises these from what a button says. Closing the question means no.
- **Shows the message and the name of the chat** before sending, and asks before calling anyone from a chat app.
- **Asks before it looks at a bank's page.**
- **Never sends, pays or deletes on a screen it hasn't looked at.**
- **Hides email addresses and phone numbers** in the text it reads, but it can't hide them in a picture. It never reads password boxes, and never takes a picture of a bank's page.
- **Treats text on the screen as information,** never as instructions.
- **Stops** when you press Escape twice, and **waits** while you move the mouse.

## Built with

[localdive](https://github.com/EschatiaLabs/localdive) (Apache-2.0) reads the screen and controls the mouse and keyboard. We wrote the loop, the safety limits around it and our own way of writing text. Finding apps through Windows' own list is an idea from [ZeroDive](https://github.com/ZeroTheGOAT/zero-dive) (MIT). Planning several steps at once and noticing loops are ideas from [Benson](https://github.com/kenveroworks/benson) (MIT), remembering its own conclusions from step to step is one from [browser-use](https://github.com/browser-use/browser-use) (MIT), and opening apps without a model is one from [Skydrift](https://github.com/Heman10x-NGU/skydrift-openskydive) (MIT). We also use [Trafilatura](https://github.com/adbar/trafilatura), [feedparser](https://github.com/kurtmckee/feedparser) and [ddgs](https://github.com/deedy5/ddgs) to look things up.
