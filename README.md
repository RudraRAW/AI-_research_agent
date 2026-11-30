# AI-_research_agent
# AI Research Agent — Paper Desk

Paper Desk is a Streamlit app that helps you understand research papers. Upload a text-based PDF to get an AI-generated summary and analysis, then ask questions about the paper.

## Features

- Upload research papers in PDF format.
- Extract paper text and show page count, word count, and estimated reading time.
- Generate a report covering objectives, methodology, findings, limitations, and summary.
- Ask follow-up questions based on the uploaded paper.
- Download the report as Markdown, or as PDF when the optional PDF library is installed.
- Try alternate Gemini models if the first model is unavailable.

> AI-generated answers can be inaccurate. Check important information against the original paper.

## Technology and libraries

- **Python** — application language. The included virtual environment is configured for Python 3.15.
- **Streamlit** — web interface, uploads, chat, and downloads.
- **Google Gen AI SDK (`google-genai`)** — sends prompts to Gemini models.
- **pypdf** — extracts text from uploaded PDFs.
- **python-dotenv** — loads the Gemini API key from a local `.env` file.
- **fpdf2** *(optional)* — creates PDF report downloads. The app still runs without it.
- **HTML and CSS** — custom styling for the Streamlit interface.
- **Inter (Google Fonts)** — interface font, loaded from Google Fonts.
- **Python standard library** — `io`, `os`, `json`, `time`, and `html`.

## Project files

- `app.py` — main Paper Desk application.
- `list_models.py` — utility script that lists Gemini models available to the configured API key.
- `test_ai.py` — utility script that sends a sample prompt to Gemini.
- `.streamlit/config.toml` — Streamlit theme settings.

## Setup

Run these commands from the `paper-agent` directory.

1. Create and activate a virtual environment:

   ```bash
   python3 -m venv venv
   source venv/bin/activate
   ```

   On Windows PowerShell, activate it with:

   ```powershell
   venv\Scripts\Activate.ps1
   ```

2. Install the application dependencies:

   ```bash
   python -m pip install streamlit google-genai pypdf python-dotenv
   ```

   To enable PDF report downloads, also install:

   ```bash
   python -m pip install fpdf2
   ```

3. Create a `.env` file in the `paper-agent` directory and add your Gemini API key:

   ```env
   GEMINI_API_KEY=your_api_key_here
   ```

   Keep this key private. Don’t commit your `.env` file or share its contents.

## Run the app

From the `paper-agent` directory:

```bash
streamlit run app.py
```

Streamlit will print a local URL to open in your browser.

## Use the app

1. Upload a text-based research paper PDF.
2. Select **Analyse paper** to generate the report.
3. Read the report or download it.
4. Open **Ask the paper** to ask follow-up questions.

Scanned PDFs may not contain extractable text and may not work.

## Utility scripts

Run these from the `paper-agent` directory after setting `GEMINI_API_KEY`:

```bash
python list_models.py
python test_ai.py
```