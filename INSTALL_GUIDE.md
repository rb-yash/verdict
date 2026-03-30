# How to Install Veridict

Veridict is an AI-powered fact-checker that works right inside your Chrome browser. Open any news article, and it tells you which claims are supported by evidence and which ones aren't.

---

## What You Need

- A Mac or Linux computer
- Google Chrome browser
- An OpenAI API key (we'll show you how to get one)

---

## Step 1: Get an OpenAI API Key

This is what powers the AI behind the fact-checking. It costs roughly $0.01–0.05 per article analyzed.

1. Go to [platform.openai.com/api-keys](https://platform.openai.com/api-keys)
2. Sign up or log in
3. Click **"Create new secret key"**
4. Copy the key (it starts with `sk-`). Save it somewhere — you'll need it in Step 4

---

## Step 2: Install Veridict

Open the **Terminal** app on your Mac (search for "Terminal" in Spotlight, or find it in Applications → Utilities).

Copy and paste this, then press Enter:

```
git clone https://github.com/rb-yash/verdict.git
cd verdict
bash install.sh
```

Wait for it to finish. You'll see a green message saying **"Installation complete!"**

> **What just happened?** The installer set up a small local server on your computer that does the fact-checking. It starts automatically every time you turn on your Mac — you never need to touch the Terminal again.

---

## Step 3: Add Veridict to Chrome

The installer opened a Chrome tab for you. If it didn't, open Chrome and go to: `chrome://extensions`

1. Turn on **Developer mode** — it's a toggle in the top-right corner of the page
2. Click the **"Load unpacked"** button (top-left)
3. A file picker opens. Navigate to the folder shown in the Terminal output. It looks something like:
   ```
   /Users/yourname/verdict/veridict-extension/dist
   ```
4. Select that `dist` folder and click **Open**

You should see **Veridict** appear in your extensions list with a blue icon.

> **Pin it to your toolbar:** Click the puzzle-piece icon in Chrome's toolbar → find Veridict → click the pin icon. This makes it always visible.

---

## Step 4: Add Your OpenAI Key

1. Right-click the Veridict icon in Chrome's toolbar
2. Click **"Options"**
3. Paste your OpenAI API key (the one from Step 1 that starts with `sk-`)
4. Click **Save**

That's it! You're done with setup.

---

## How to Use It

1. Open any news article in Chrome (BBC, Reuters, The Wire, etc.)
2. Click the Veridict icon → click **"Open Veridict Panel"**
3. A side panel opens on the right
4. Wait about 20–30 seconds — Veridict reads the article, extracts claims, and checks each one
5. You'll see:
   - A **summary** of the overall findings
   - Each claim with a **verdict badge** (Supported, Questionable, Likely False, etc.)
   - An **explanation** of why that verdict was given

---

## Troubleshooting

### "Veridict backend is not running"
The local server stopped. Open Terminal and run:
```
bash ~/verdict/install.sh
```

### "No OpenAI API key set"
You skipped Step 4. Right-click the Veridict icon → Options → paste your key.

### "Could not extract article content"
The page isn't a news article, or it loaded too slowly. Try refreshing the page and clicking "Retry" in the Veridict panel.

### Side panel shows "Extracting claims" for more than 2 minutes
Your OpenAI key may be invalid or out of credits. Check at [platform.openai.com/usage](https://platform.openai.com/usage).

### Everything was working yesterday but not today
Your Mac restarted and the server came back automatically — this is normal. If it's still not working, open Terminal and run:
```
bash ~/verdict/install.sh
```

---

## Uninstall

To completely remove Veridict:

1. **Remove from Chrome:** Go to `chrome://extensions` → find Veridict → click **Remove**
2. **Stop the background server:** Open Terminal and run:
   ```
   launchctl bootout gui/$(id -u)/com.veridict.backend
   rm ~/Library/LaunchAgents/com.veridict.backend.plist
   ```
3. **Delete the files:**
   ```
   rm -rf ~/.veridict ~/verdict
   ```

---

## Privacy

- Veridict runs **entirely on your computer**. There is no Veridict cloud server.
- Article text is sent to OpenAI's API for analysis (same as using ChatGPT). No data is stored by Veridict after analysis.
- Your OpenAI key is stored locally in Chrome and never shared with anyone.
