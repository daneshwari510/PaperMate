# PaperMate Setup Instructions

PaperMate is an Agentic AI dashboard that parses academic papers from arXiv, generates simplified summaries, dynamically creates NotebookLM-style podcast audio using ElevenLabs, and syncs concepts and study guides to Google Drive.

## Prerequisites

Before running the application, ensure you have the following installed:
- Python 3.10+ (using `uv` is recommended)
- Node.js (optional, for frontend modifications)
- Google Cloud CLI (for Application Default Credentials)

## 1. Clone the Repository

```bash
git clone https://github.com/daneshwari510/PaperMate.git
cd PaperMate/paper_mate_frontend
```

## 2. Install Dependencies

PaperMate uses `uv` for lightning-fast package management.

```bash
# If you don't have uv installed, install it:
curl -LsSf https://astral.sh/uv/install.sh | sh

# Install Python dependencies
uv sync
```

## 3. Environment Variables

Create a `.env` file in the `paper_mate_frontend` directory and add the following keys:

```env
# Primary LLM API (OpenRouter)
OPENROUTER_API_KEY="your_openrouter_api_key_here"
OPENROUTER_MODEL="meta-llama/llama-3.1-70b-instruct"

# Fallback LLM API (Gemini)
GEMINI_API_KEY="your_gemini_api_key_here"

# ElevenLabs Text-to-Speech
ELEVEN_LABS_API_KEY="your_elevenlabs_api_key_here"
# Optional: Specific voice IDs to use for the podcast hosts
# ELEVEN_LABS_SARAH_VOICE_ID="your_female_voice_id"
# ELEVEN_LABS_DAN_VOICE_ID="your_male_voice_id"
```

## 4. Google Drive Authentication

PaperMate syncs generated study guides to Google Drive automatically in the background. It uses Application Default Credentials (ADC) to authenticate.

Run the following command and log in with the Google account where you want to save the study guides:

```bash
gcloud auth application-default login
```

## 5. Run the Application

Start the FastAPI backend server:

```bash
uv run uvicorn main:app --reload --port 8000
```

Once the server is running, open your browser and navigate to:
**http://127.0.0.1:8000**

## Project Structure
- `main.py`: The FastAPI backend containing all API endpoints, LLM orchestration, audio routing, and Google Drive syncing logic.
- `static/`: Contains the vanilla HTML, CSS, and JS frontend (`app.js`, `index.html`, `style.css`).
- `test_workflow.py`: End-to-end testing script that validates parsing, notebookLM generation, and drive syncing.
