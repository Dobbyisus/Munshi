# Munshi

**Bolo, Munshi kar dega.** *Just say it, and Munshi will do it.*

Munshi is a voice assistant for Windows that takes on open-ended tasks. You ask in Hindi or Hinglish, in your own words. Munshi works out the steps and does them on your screen, one at a time.

Built for the Sarvam Year-End Hackathon.

A munshi was the person you went to when something needed reading, writing or sorting out. Ours does that job on a computer.

## What it can do

**There is no fixed list of tasks, and no code written for any one task or app.** Munshi has a few general tools: open, read the screen, click, write, press a key, look something up and ask you. For each request, it decides which to use and in what order.

Some requests we have run on a real Windows PC:

| Ask | What Munshi does | Time |
|---|---|---|
| "मुझे आज की news बताओ और points में लिख दो" | Reads today's news from trusted sources and writes it in Notepad in Hindi, with the source beside each point | 12 s |
| "Calculator mein 1275 guna 16 karo, phir jawab Notepad mein likh do" | Does the sum in one app and writes the answer in another | 18 s |
| "Settings mein text ka size badhane wali jagah kholo" | Finds the right page in Settings | 7 s |
| "Notepad mein ek naya note banao: kal subah 9 baje doctor ke paas jaana hai" | Writes the note on a new page, and leaves your other notes alone | 7 s |

Times are from single runs with typed requests.

## How it works

```mermaid
flowchart LR
    A["You ask"] --> B["Saaras<br/>speech to text"]
    B --> C["Gemma 4<br/>picks one step"]
    C --> D{"Is it safe?<br/>our code"}
    D -- "risky" --> E["Asks you first"]
    D -- "yes" --> F["Does it on screen"]
    E -- "you say yes" --> F
    F --> G{"Is it done?<br/>Prism"}
    G -- "not yet" --> C
    G -- "done" --> H["105B tells you<br/>in your language"]
```

Munshi reads the screen as text, using the same list of buttons and labels that Windows gives to screen readers. After every step it looks again before choosing the next one.

## How it uses Sarvam

| Product | Its job in Munshi |
|---|---|
| **Saaras** | Turns Hindi or Hinglish speech into text, and tells us the language |
| **Sarvam Prism** | Finds the right item on screen, and decides after every step whether the task is done. When it isn't sure, Munshi doesn't click |
| **Sarvam 105B** | Writes the closing message to the user in their language |
| **Token Factory** | Runs Gemma 4, which picks each step |

**Prism is what keeps Munshi honest.** In our early tests, a model once said a task was finished when it had done nothing. Now Munshi only says "done" when Prism agrees from what is on the screen. In our tests, finished tasks scored 0.71 or more and unfinished ones 0.07 or less, and each check takes about 0.1 seconds.

**Why Gemma 4 picks the steps:** we ran the same tasks live with Sarvam's 105B models and with Gemma 4. Gemma was faster overall and made no wasted steps on the four tasks both could finish. The model is a single setting, so it is easy to change.

## Safety

An assistant that can click anything needs firm limits. These are in our code, so no model can talk its way past them:

- **Never pays, deletes or installs anything.**
- **Asks before sending a message or replacing a file.** Closing the question means no.
- **Only looks at windows it opened** for the task, not your other apps or browser tabs. It hides email addresses and phone numbers.
- **Never writes over your text.**
- **Treats text on the screen as information,** never as instructions.
- **Stops** when you press Escape twice.

## Try it

You need Windows 10 or 11, [Python 3.11 or newer](https://www.python.org/downloads/), [Git](https://git-scm.com/downloads) and a [Sarvam API key](https://indus.sarvam.ai/key-management). Run these in PowerShell.

1. Get the code and install what it needs:

    ```powershell
    git clone https://github.com/Dobbyisus/Munshi.git
    cd Munshi
    python -m venv .venv
    .venv\Scripts\python -m pip install -r requirements.txt
    ```

2. Add your key. This opens a new file called `.env`. Paste your key after `SARVAM_API_KEY=` and save it:

    ```powershell
    Copy-Item .env.example .env
    notepad .env
    ```

3. Give Munshi a task. It asks before it takes over the mouse and keyboard:

    ```powershell
    .venv\Scripts\python -m tests.agent_test "Calculator mein 45 guna 12 karke batao"
    ```

4. Try the voice button. Click the orange flower, speak, and click it again to see what Munshi heard:

    ```powershell
    .venv\Scripts\python -m munshi.window
    ```

The text of the windows Munshi opens, and what you say, is sent to Sarvam's API.

To run our automatic checks, which need no key:

```powershell
.venv\Scripts\python -m unittest tests.agent_checks tests.listen_checks
```

## Built with

[localdive](https://github.com/EschatiaLabs/localdive) (Apache-2.0) reads the screen and controls the mouse and keyboard. We wrote the loop, the safety limits around it and our own way of writing text. We also use [Trafilatura](https://github.com/adbar/trafilatura), [feedparser](https://github.com/kurtmckee/feedparser) and [ddgs](https://github.com/deedy5/ddgs) to look things up.
