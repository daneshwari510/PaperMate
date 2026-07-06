# 🎓 PaperMate: The Next-Generation AI Academic Companion

[![Python 3.10+](https://img.shields.io/badge/python-3.10+-blue.svg)](https://www.python.org/downloads/release/python-3100/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.100.0+-00a393.svg)](https://fastapi.tiangolo.com)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

**An Agentic AI approach to transforming academic research workflows through automated parsing, NotebookLM-style audio generation, and Google Drive integrations.**

---

## 🎯 The Problem

The modern academic landscape is saturated with thousands of research papers published daily. Researchers, students, and professionals struggle to keep pace with the influx of complex, jargon-heavy literature. The high cognitive load required to read dense methodologies and mathematical proofs leads to fatigue and slower scientific progress.

## 💡 The Solution

**PaperMate** is an autonomous, agentic AI dashboard designed to drastically reduce the friction of digesting academic papers. By seamlessly bridging arXiv paper ingestion, advanced LLM-powered summarization, and state-of-the-art Text-to-Speech (TTS), PaperMate provides a comprehensive, multi-modal reading and listening experience.

### Key Features
1. **Automated Academic Analysis**: Provide an arXiv link and PaperMate autonomously fetches the PDF, parses its text, and feeds it into cutting-edge Large Language Models (LLMs) for section-by-section summaries.
2. **The NotebookLM Audio Experience**: Generates an engaging, conversational podcast script featuring two virtual hosts (Sarah and Dan). Using the **ElevenLabs API**, it synthesizes incredibly lifelike, natural-sounding conversational audio.
3. **Interactive Contextual Explanations**: Highlight any text within the paper to instantly generate clear explanations, intuitive analogies, and toy examples on the fly.
4. **Seamless Google Drive Synchronization**: Automatically syncs generated study guides (Markdown format) directly into organized folders in your Google Drive.

---

## 🏗️ Architecture

PaperMate is built on a robust, asynchronous Python backend (FastAPI) and a dynamic vanilla JavaScript frontend, optimized for performance and reliability.

```mermaid
graph TD
    User([👨‍🔬 User]) -->|Input arXiv URL| UI(🖥️ Frontend App)
    UI -->|Fetch & Parse| API(⚙️ FastAPI Backend)
    
    API <-->|Fetch PDF| Arxiv(📚 arXiv API)
    API <-->|Rate Limit Retry / Fallback| LLM(🧠 OpenRouter / Gemini)
    API <-->|TTS Generation| Eleven(🗣️ ElevenLabs API)
    API <-->|Sync Study Guide| GDrive(☁️ Google Drive)
    
    LLM -->|Podcast Script & Analysis| API
    Eleven -->|Generated Audio Mp3| API
    
    API -->|Deliver Markdown & Audio| UI
```

### Resiliency & Fallbacks
Built with agentic reliability in mind, the backend features exponential backoff retries for rate limits (e.g., `429 Too Many Requests`). If the primary LLM fails completely, the system automatically falls back to `google/gemini-2.5-flash`, ensuring zero downtime for the user.

---

## 🚀 Setup Instructions

### Prerequisites
- Python 3.10+ (using `uv` is recommended)
- Google Cloud CLI (for Application Default Credentials)

### 1. Clone the Repository
```bash
git clone https://github.com/daneshwari510/PaperMate.git
cd PaperMate/paper_mate_frontend
```

### 2. Install Dependencies
PaperMate uses `uv` for lightning-fast package management.
```bash
# If you don't have uv installed, install it:
curl -LsSf https://astral.sh/uv/install.sh | sh

# Install Python dependencies
uv sync
```

### 3. Environment Variables
Create a `.env` file in the `paper_mate_frontend` directory and add the following keys:
```env
# Primary LLM API (OpenRouter)
OPENROUTER_API_KEY="your_openrouter_api_key_here"
OPENROUTER_MODEL="meta-llama/llama-3.1-70b-instruct"

# Fallback LLM API (Gemini)
GEMINI_API_KEY="your_gemini_api_key_here"

# ElevenLabs Text-to-Speech
ELEVEN_LABS_API_KEY="your_elevenlabs_api_key_here"
```

### 4. Google Drive Authentication
PaperMate syncs generated study guides to Google Drive automatically in the background. It uses Application Default Credentials (ADC) to authenticate. Run the following command and log in:
```bash
gcloud auth application-default login
```

### 5. Run the Application
Start the FastAPI backend server:
```bash
uv run uvicorn main:app --reload --port 8000
```
Once the server is running, open your browser and navigate to: **http://127.0.0.1:8000**

---

## 📂 Project Structure
- `paper_mate_frontend/main.py`: The FastAPI backend containing all API endpoints, LLM orchestration, audio routing, and Google Drive syncing logic.
- `paper_mate_frontend/static/`: Contains the vanilla HTML, CSS, and JS frontend (`app.js`, `index.html`, `style.css`).
- `paper_mate_frontend/test_workflow.py`: End-to-end testing script that validates parsing, notebookLM generation, and drive syncing.
- `paper-mate-agent/`: Directory containing agentic infrastructure for automated background processing.
