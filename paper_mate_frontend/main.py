import os
import re
import urllib.request
import xml.etree.ElementTree as ET
import json
from pathlib import Path
from typing import List, Optional
from dotenv import load_dotenv

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from google import genai
from google.genai import types

load_dotenv(override=True)

app = FastAPI(title="PaperMate Backend")

@app.on_event("startup")
async def startup_event():
    # Sync cached parsed papers to Drive on startup
    await trigger_drive_sync_background()


# Setup directories
PARSED_PAPERS_DIR = Path(__file__).parent / "parsed_papers"
PARSED_PAPERS_DIR.mkdir(exist_ok=True)
PDF_DIR = Path(__file__).parent / "pdfs"
PDF_DIR.mkdir(exist_ok=True)
STATIC_DIR = Path(__file__).parent / "static"
STATIC_DIR.mkdir(exist_ok=True)
EXTRACTED_DIR = STATIC_DIR / "extracted"
EXTRACTED_DIR.mkdir(exist_ok=True)

# Helper to initialize the GenAI Client based on available authentication
def get_genai_client() -> genai.Client:
    api_key = os.getenv("GEMINI_API_KEY")
    if api_key:
        return genai.Client(api_key=api_key)
    else:
        # Vertex AI / Google Cloud Default Credentials fallback
        import google.auth
        try:
            _, project_id = google.auth.default()
            if not os.getenv("GOOGLE_CLOUD_PROJECT"):
                os.environ["GOOGLE_CLOUD_PROJECT"] = project_id
        except Exception:
            pass
        if not os.getenv("GOOGLE_CLOUD_LOCATION"):
            os.environ["GOOGLE_CLOUD_LOCATION"] = "us-central1"
        return genai.Client(vertexai=True)

# Pydantic models for structured output and request/response validation
class Section(BaseModel):
    title: str = Field(description="The section header/title (e.g., '1. Introduction')")
    content: str = Field(description="The full detailed text content of this section, using Markdown formatting and LaTeX for equations")
    summary: str = Field(description="A simplified, easy-to-understand summary of this section in simple terms (1-2 paragraphs)")

class PaperAnalysis(BaseModel):
    title: str = Field(description="The overall title of the research paper")
    authors: List[str] = Field(description="List of authors who wrote the paper")
    sections: List[Section] = Field(description="List of parsed sections in sequential order")

class AnalyzeRequest(BaseModel):
    url: str

class ExplainRequest(BaseModel):
    text: str
    paper_title: str

class PodcastTurn(BaseModel):
    speaker: str = Field(description="Either 'Sarah' or 'Dan'")
    dialogue: str = Field(description="Conversation turn/dialogue explaining the paper's concepts in highly natural, engaging spoken English (using contractions, natural conversational transitions, and brief exclamation phrases).")

class FAQItem(BaseModel):
    question: str = Field(description="A frequent question a student might ask about this paper")
    answer: str = Field(description="The detailed explanation in simple terms")

class NotebookLMStudySuite(BaseModel):
    briefing_doc: str = Field(description="A high-level briefing document summarizing the paper's core contributions, methodology, experiments, and results in clean Markdown.")
    podcast_script: List[PodcastTurn] = Field(description="Dialogue turns between Sarah (interviewer) and Dan (expert) summarizing and debating the paper. Make it conversational, engaging, and around 15-20 turns total.")
    faqs: List[FAQItem] = Field(description="5 key frequently asked questions with clear, detailed answers.")

class TTSRequest(BaseModel):
    arxiv_id: str
    turn_index: int
    speaker: str
    text: str

def extract_pdf_text(pdf_path: Path) -> str:
    from pypdf import PdfReader
    try:
        reader = PdfReader(pdf_path)
        text = ""
        for i, page in enumerate(reader.pages):
            text += f"--- PAGE {i+1} ---\n"
            text += page.extract_text() or ""
            text += "\n"
        return text
    except Exception as e:
        print(f"Error extracting PDF text: {e}")
        return ""

async def generate_llm_content(prompt: str, response_schema=None, pdf_path: Path = None) -> str:
    openrouter_key = os.getenv("OPENROUTER_API_KEY")
    use_openrouter = bool(openrouter_key)
    
    if use_openrouter:
        import httpx
        import asyncio
        model_name = os.getenv("OPENROUTER_MODEL", "meta-llama/llama-3.1-70b-instruct")
        
        user_content = prompt
        if pdf_path:
            pdf_text = extract_pdf_text(pdf_path)
            user_content = f"{prompt}\n\nPDF Document Text Content:\n{pdf_text}"
            
        headers = {
            "Authorization": f"Bearer {openrouter_key}",
            "Content-Type": "application/json",
            "HTTP-Referer": "https://github.com/google/papermate",
            "X-Title": "PaperMate Studio Suite"
        }
        
        messages = [
            {"role": "user", "content": user_content}
        ]
        
        data = {
            "model": model_name,
            "messages": messages,
            "temperature": 0.1
        }
        
        if response_schema:
            import json
            schema_json = json.dumps(response_schema.model_json_schema(), indent=2)
            data["response_format"] = {"type": "json_object"}
            messages[0]["content"] += f"\n\nCRITICAL: You must return a valid JSON object matching exactly this JSON schema:\n{schema_json}\nDo not output any markdown formatting wrapper (like ```json) or explanation outside the JSON object. Output ONLY raw JSON."
            
        max_retries = 3
        for attempt in range(max_retries):
            try:
                print(f"Routing query to OpenRouter (Model: {model_name}, Attempt {attempt+1}/{max_retries})...")
                async with httpx.AsyncClient() as client:
                    response = await client.post(
                        "https://openrouter.ai/api/v1/chat/completions",
                        headers=headers,
                        json=data,
                        timeout=120.0
                    )
                    
                    if response.status_code == 429:
                        if attempt < max_retries - 1:
                            wait_time = 2 ** attempt
                            print(f"OpenRouter 429 Rate Limit. Retrying in {wait_time} seconds...")
                            await asyncio.sleep(wait_time)
                            continue
                        else:
                            print("OpenRouter rate limit exhausted. Falling back to Gemini...")
                            use_openrouter = False
                            break
                            
                    if response.status_code != 200:
                        raise Exception(f"OpenRouter API error {response.status_code}: {response.text}")
                        
                    res_json = response.json()
                    choices = res_json.get("choices", [])
                    if not choices:
                        raise Exception(f"OpenRouter returned empty choices: {response.text}")
                        
                    content = choices[0].get("message", {}).get("content", "").strip()
                    
                    if response_schema:
                        content_clean = content
                        if content_clean.startswith("```"):
                            start_idx = content_clean.find("{")
                            end_idx = content_clean.rfind("}")
                            if start_idx != -1 and end_idx != -1:
                                content_clean = content_clean[start_idx:end_idx+1]
                        return content_clean
                        
                    return content
            except Exception as e:
                if attempt < max_retries - 1:
                    wait_time = 2 ** attempt
                    print(f"OpenRouter request failed: {e}. Retrying in {wait_time}s...")
                    await asyncio.sleep(wait_time)
                else:
                    print(f"OpenRouter failed repeatedly: {e}. Falling back to Gemini...")
                    use_openrouter = False
                    break

    if not use_openrouter:
        print("Routing query to Gemini 2.5 Flash...")
        client = get_genai_client()
        contents = []
        if pdf_path:
            with open(pdf_path, "rb") as f:
                pdf_bytes = f.read()
            contents.append(types.Part.from_bytes(data=pdf_bytes, mime_type="application/pdf"))
        
        contents.append(prompt)
        
        config_args = {}
        if response_schema:
            config_args["response_mime_type"] = "application/json"
            config_args["response_schema"] = response_schema
            config_args["temperature"] = 0.1
        else:
            config_args["temperature"] = 0.2
            
        import asyncio
        loop = asyncio.get_event_loop()
        response = await loop.run_in_executor(
            None,
            lambda: client.models.generate_content(
                model="gemini-2.5-flash",
                contents=contents,
                config=types.GenerateContentConfig(**config_args)
            )
        )
        return response.text

class SaveConceptRequest(BaseModel):
    arxiv_id: str
    paper_title: str
    concept_name: str
    markdown_content: str

class SaveReviewGuideRequest(BaseModel):
    arxiv_id: str
    paper_title: str
    markdown_content: str

class GoogleDriveHelper:
    def __init__(self):
        self.service = None
        self.initialize_client()

    def initialize_client(self):
        try:
            # Attempt to use Application Default Credentials (ADC)
            # We explicitly request the drive.file scope so it only reads/writes files it creates
            scopes = ["https://www.googleapis.com/auth/drive.file"]
            import google.auth
            creds, project = google.auth.default(scopes=scopes)
            from googleapiclient.discovery import build
            self.service = build("drive", "v3", credentials=creds)
            print(f"Google Drive API initialized successfully using ADC. Project: {project}")
        except Exception as e:
            print(f"Warning: Failed to initialize Google Drive client via ADC: {e}")
            self.service = None

    def is_ready(self) -> bool:
        return self.service is not None

    def get_or_create_folder(self, folder_name: str, parent_id: str = None) -> str:
        if not self.is_ready():
            return None
            
        try:
            # Build query
            q = f"name = '{folder_name}' and mimeType = 'application/vnd.google-apps.folder' and trashed = false"
            if parent_id:
                q += f" and '{parent_id}' in parents"
                
            response = self.service.files().list(
                q=q,
                spaces="drive",
                fields="files(id, name)",
                pageSize=1
            ).execute()
            
            files = response.get("files", [])
            if files:
                return files[0]["id"]
                
            # If folder does not exist, create it
            file_metadata = {
                "name": folder_name,
                "mimeType": "application/vnd.google-apps.folder"
            }
            if parent_id:
                file_metadata["parents"] = [parent_id]
                
            folder = self.service.files().create(
                body=file_metadata,
                fields="id"
            ).execute()
            
            print(f"Created folder '{folder_name}' in Google Drive (ID: {folder.get('id')})")
            return folder.get("id")
            
        except Exception as e:
            print(f"Error in get_or_create_folder for '{folder_name}': {e}")
            return None

    def upload_or_update_file(
        self,
        file_name: str,
        content: str,
        mime_type: str = "text/markdown",
        parent_id: str = None
    ) -> str:
        if not self.is_ready():
            return None
            
        try:
            # Check if file already exists in this parent folder
            q = f"name = '{file_name}' and trashed = false"
            if parent_id:
                q += f" and '{parent_id}' in parents"
                
            response = self.service.files().list(
                q=q,
                spaces="drive",
                fields="files(id, name)",
                pageSize=1
            ).execute()
            
            files = response.get("files", [])
            
            # Prepare content media upload
            from googleapiclient.http import MediaInMemoryUpload
            media = MediaInMemoryUpload(
                content.encode("utf-8"),
                mimetype=mime_type,
                resumable=True
            )
            
            if files:
                # Update existing file content
                file_id = files[0]["id"]
                updated_file = self.service.files().update(
                    fileId=file_id,
                    media_body=media,
                    fields="id"
                ).execute()
                print(f"Updated file '{file_name}' in Google Drive (ID: {updated_file.get('id')})")
                return updated_file.get("id")
            else:
                # Create new file
                file_metadata = {
                    "name": file_name
                }
                if parent_id:
                    file_metadata["parents"] = [parent_id]
                    
                new_file = self.service.files().create(
                    body=file_metadata,
                    media_body=media,
                    fields="id"
                ).execute()
                print(f"Uploaded file '{file_name}' to Google Drive (ID: {new_file.get('id')})")
                return new_file.get("id")
                
        except Exception as e:
            print(f"Error in upload_or_update_file for '{file_name}': {e}")
            return None

    def sync_parsed_cache(self, local_cache_dir: Path):
        """
        Background task to sync local parsed cache to Drive recursively.
        """
        if not self.is_ready():
            return
            
        try:
            print("Syncing local parsed_papers cache to Google Drive...")
            import json
            import re
            root_folder_id = self.get_or_create_folder("PaperMate_Parsed_Cache")
            if not root_folder_id:
                return

            for paper_folder in local_cache_dir.iterdir():
                if paper_folder.is_dir():
                    parsed_data_path = paper_folder / "parsed_data.json"
                    paper_title = paper_folder.name
                    if parsed_data_path.exists():
                        try:
                            with open(parsed_data_path, "r", encoding="utf-8") as f:
                                data = json.load(f)
                                paper_title = data.get("title", paper_title)
                        except Exception:
                            pass
                    
                    safe_paper_title = re.sub(r'[\\/*?:"<>|]', "", paper_title).strip()
                    paper_drive_folder_id = self.get_or_create_folder(safe_paper_title, root_folder_id)
                    if not paper_drive_folder_id:
                        continue
                        
                    for local_file in paper_folder.iterdir():
                        if local_file.is_file() and local_file.name.endswith(".json"):
                            with open(local_file, "r", encoding="utf-8") as f:
                                file_content = f.read()
                            self.upload_or_update_file(
                                file_name=local_file.name,
                                content=file_content,
                                mime_type="application/json",
                                parent_id=paper_drive_folder_id
                            )
                            
                    concepts_dir = paper_folder / "concepts"
                    if concepts_dir.exists() and concepts_dir.is_dir():
                        for concept_file in concepts_dir.glob("*.md"):
                            with open(concept_file, "r", encoding="utf-8") as f:
                                content = f.read()
                            self.upload_or_update_file(
                                file_name=concept_file.name,
                                content=content,
                                mime_type="text/markdown",
                                parent_id=paper_drive_folder_id
                            )
                                
            print("Sync completed successfully.")
        except Exception as e:
            print(f"Error syncing parsed cache to Google Drive: {e}")

# Instantiate global helper
drive_helper = GoogleDriveHelper()

async def trigger_drive_sync_background():
    import asyncio
    if drive_helper.is_ready():
        asyncio.create_task(
            asyncio.to_thread(drive_helper.sync_parsed_cache, PARSED_PAPERS_DIR)
        )

# Extract arXiv ID from URL or return string if it's already an ID
def extract_arxiv_id(url: str) -> str:
    url_clean = url.strip()
    
    # Remove protocol
    url_clean = re.sub(r'^https?://', '', url_clean)
    # Remove www. or export. if present
    url_clean = re.sub(r'^(?:www\.|export\.)?', '', url_clean)
    # Remove leading "arxiv:" or "ARXIV:"
    url_clean = re.sub(r'^(?i:arxiv:)', '', url_clean)
    
    # If the URL contains arxiv.org
    if 'arxiv.org' in url_clean:
        # Match standard path structures
        match = re.search(r'arxiv\.org/(?:abs|pdf|html)/([^\s\?\#]+)', url_clean)
        if match:
            arxiv_id = match.group(1)
            # Remove trailing .pdf if it's a PDF link
            if arxiv_id.endswith('.pdf'):
                arxiv_id = arxiv_id[:-4]
            return arxiv_id
            
    # For a direct ID (possibly ending with .pdf)
    if url_clean.endswith('.pdf'):
        url_clean = url_clean[:-4]
        
    return url_clean


# Fetch recent papers from arXiv API
@app.get("/api/recent-papers")
def get_recent_papers():
    url = "http://export.arxiv.org/api/query?search_query=cat:cs.AI&sortBy=submittedDate&sortOrder=descending&max_results=2"
    try:
        req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0 (PaperMate/1.0)'})
        with urllib.request.urlopen(req) as response:
            xml_data = response.read()
        
        root = ET.fromstring(xml_data)
        papers = []
        
        # XML Namespace mapping
        ns = {'atom': 'http://www.w3.org/2005/Atom'}
        
        for entry in root.findall("atom:entry", ns):
            paper = {}
            
            # ID
            id_node = entry.find("atom:id", ns)
            if id_node is not None:
                paper["id"] = id_node.text.split("/abs/")[-1]
            
            # Title
            title_node = entry.find("atom:title", ns)
            if title_node is not None:
                paper["title"] = title_node.text.replace("\n", " ").strip()
                
            # Summary
            summary_node = entry.find("atom:summary", ns)
            if summary_node is not None:
                paper["summary"] = summary_node.text.replace("\n", " ").strip()
                
            # Authors
            authors = []
            for author_node in entry.findall("atom:author", ns):
                name_node = author_node.find("atom:name", ns)
                if name_node is not None:
                    authors.append(name_node.text)
            paper["authors"] = authors
            
            # PDF URL
            pdf_url = ""
            for link in entry.findall("atom:link", ns):
                if link.get("title") == "pdf":
                    pdf_url = link.get("href")
            paper["pdf_url"] = pdf_url or f"https://arxiv.org/pdf/{paper.get('id')}.pdf"
            
            papers.append(paper)
            
        # Scan PARSED_PAPERS_DIR to collect history of previously parsed papers
        history = []
        if PARSED_PAPERS_DIR.exists():
            for file_path in PARSED_PAPERS_DIR.glob("*.json"):
                try:
                    with open(file_path, "r", encoding="utf-8") as f:
                        data = json.load(f)
                        paper_id = file_path.stem.replace("_", "/")
                        history.append({
                            "id": paper_id,
                            "title": data.get("title", "Unknown Title"),
                            "authors": data.get("authors", []),
                            "parsed_at": os.path.getmtime(file_path)
                        })
                except Exception as e:
                    print(f"Error reading history file {file_path}: {e}")
                    
        # Sort history by parsed time descending
        history.sort(key=lambda x: x.get("parsed_at", 0), reverse=True)
        for item in history:
            item.pop("parsed_at", None)
            
        return {"status": "success", "papers": papers, "history": history}
    except Exception as e:
        return JSONResponse(
            status_code=500,
            content={"status": "error", "message": f"Failed to fetch recent papers: {str(e)}"}
        )

# Analyze paper (download PDF and structure using Gemini)
@app.post("/api/analyze")
async def analyze_paper(req: AnalyzeRequest):
    arxiv_id = extract_arxiv_id(req.url)
    if not arxiv_id:
        raise HTTPException(
            status_code=400,
            detail="Invalid arXiv link or ID format. Example: https://arxiv.org/abs/1706.03762"
        )
    
    # Safe filename for category-based old IDs (e.g. math/0111001 -> math_0111001)
    safe_id = arxiv_id.replace("/", "_")
    paper_dir = PARSED_PAPERS_DIR / safe_id
    paper_dir.mkdir(parents=True, exist_ok=True)
    cache_path = paper_dir / "parsed_data.json"
    pdf_path = PDF_DIR / f"{safe_id}.pdf"
    
    # Return cached results if available
    if cache_path.exists():
        try:
            with open(cache_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            return {"status": "success", "arxiv_id": arxiv_id, "data": data}
        except Exception:
            pass # Cache reading failed, rebuild
            
    # Check if PDF is already downloaded
    if pdf_path.exists():
        print(f"Loading local PDF from {pdf_path}...")
        try:
            with open(pdf_path, "rb") as f:
                pdf_bytes = f.read()
        except Exception as e:
            raise HTTPException(
                status_code=500,
                detail=f"Error reading local PDF: {str(e)}"
            )
    else:
        # Download PDF
        pdf_url = f"https://arxiv.org/pdf/{arxiv_id}.pdf"
        print(f"Downloading PDF from {pdf_url} to {pdf_path}...")
        try:
            headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'}
            request = urllib.request.Request(pdf_url, headers=headers)
            with urllib.request.urlopen(request) as response:
                pdf_bytes = response.read()
            
            with open(pdf_path, "wb") as f:
                f.write(pdf_bytes)
        except urllib.error.HTTPError as e:
            if e.code == 404:
                raise HTTPException(
                    status_code=404,
                    detail=f"arXiv paper not found (ID: {arxiv_id}). Check the ID/link."
                )
            raise HTTPException(
                status_code=500,
                detail=f"Error downloading PDF: {str(e)}"
            )
        except Exception as e:
            raise HTTPException(
                status_code=500,
                detail=f"Network error downloading PDF: {str(e)}"
            )

    # Extract images from PDF
    extracted_images = []
    paper_extracted_dir = EXTRACTED_DIR / safe_id
    try:
        from pypdf import PdfReader
        reader = PdfReader(pdf_path)
        for page_num, page in enumerate(reader.pages):
            for img_idx, image in enumerate(page.images):
                ext = Path(image.name).suffix or ".png"
                img_name = f"image_page_{page_num + 1}_{img_idx}{ext}"
                img_path = paper_extracted_dir / img_name
                img_path.parent.mkdir(parents=True, exist_ok=True)
                with open(img_path, "wb") as f:
                    f.write(image.data)
                extracted_images.append({
                    "name": img_name,
                    "page": page_num + 1,
                    "url": f"/extracted/{safe_id}/{img_name}"
                })
        print(f"Extracted {len(extracted_images)} images from PDF.")
    except Exception as e:
        print(f"Error extracting images: {e}")

    # Analyze PDF with Gemini
    try:
        # Build image context for Gemini
        if extracted_images:
            img_info_list = [f"- Page {img['page']}: `{img['url']}` (Name: {img['name']})" for img in extracted_images]
            img_info_str = "\n".join(img_info_list)
            image_instruction = (
                f"IMPORTANT: We have extracted the images/figures/diagrams/tables from the PDF pages. Below is the list of extracted images and their URLs:\n"
                f"{img_info_str}\n\n"
                f"For any section that references a figure, chart, table, diagram, or illustration from a page, you MUST insert the corresponding image tag "
                f"in the 'content' markdown. Example: `![Figure Description]({extracted_images[0]['url']})` using the exact URL path. "
                f"Place the figures naturally in the text where they are discussed. Do not invent figure names or paths not listed above."
            )
        else:
            image_instruction = ""

        prompt = (
            "Read this academic paper and analyze its content. Extract the overall paper title, authors, "
            "and divide the paper content into its main sections (e.g., Abstract, Introduction, Methodology, "
            "Experiments, Related Work, Conclusion). For each section, provide: \n"
            "1. 'title': The title of the section.\n"
            "2. 'content': The full text of the section in detail, formatted in beautiful, readable Markdown. Include any key equations in LaTeX format (e.g. using $...$ or $$...$$).\n"
            "3. 'summary': A simplified, easy-to-understand explanation of this section's core ideas in simple terms (1-2 paragraphs).\n\n"
            f"{image_instruction}\n\n"
            "Ensure the output conforms strictly to the JSON schema."
        )

        llm_response = await generate_llm_content(
            prompt=prompt,
            response_schema=PaperAnalysis,
            pdf_path=pdf_path
        )
        
        # Parse and cache response
        analysis_data = json.loads(llm_response)
        with open(cache_path, "w", encoding="utf-8") as f:
            json.dump(analysis_data, f, indent=2, ensure_ascii=False)
            
        # Trigger background sync to Google Drive
        await trigger_drive_sync_background()
            
        return {"status": "success", "arxiv_id": arxiv_id, "data": analysis_data}
        
    except Exception as e:
        # Clean up failed download
        if pdf_path.exists():
            pdf_path.unlink()
        raise HTTPException(
            status_code=500,
            detail=f"Failed to analyze paper via Gemini API: {str(e)}"
        )

# Save concept to Google Drive
@app.post("/api/drive/save")
async def save_concept_to_drive(req: SaveConceptRequest):
    try:
        import re
        safe_id = req.arxiv_id.replace("/", "_")
        safe_concept_name = re.sub(r'[\\/*?:"<>|]', "", req.concept_name).strip()[:100]
        
        paper_dir = PARSED_PAPERS_DIR / safe_id
        concepts_dir = paper_dir / "concepts"
        concepts_dir.mkdir(parents=True, exist_ok=True)
        concept_path = concepts_dir / f"{safe_concept_name}.md"
        
        with open(concept_path, "w", encoding="utf-8") as f:
            f.write(req.markdown_content)
            
        await trigger_drive_sync_background()
        
        return {"status": "success", "message": "Saved locally and sync triggered"}
        
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Failed to save concept: {str(e)}"
        )

# Save complete review guide to Google Drive
@app.post("/api/drive/save_review_guide")
async def save_review_guide_to_drive(req: SaveReviewGuideRequest):
    try:
        import re
        safe_id = req.arxiv_id.replace("/", "_")
        safe_title = re.sub(r'[\\/*?:"<>|]', "", req.paper_title).strip()[:100]
        
        paper_dir = PARSED_PAPERS_DIR / safe_id
        paper_dir.mkdir(parents=True, exist_ok=True)
        
        guide_path = paper_dir / f"{safe_title}_review_guide.md"
        
        with open(guide_path, "w", encoding="utf-8") as f:
            f.write(req.markdown_content)
            
        await trigger_drive_sync_background()
        
        return {"status": "success", "message": "Review guide saved locally and sync triggered"}
        
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Failed to save review guide: {str(e)}"
        )

# Explain highlighted concept
@app.post("/api/explain")
async def explain_concept(req: ExplainRequest):
    if not req.text.strip():
        raise HTTPException(status_code=400, detail="No text highlighted.")
        
    try:
        prompt = (
            f"You are an expert academic tutor. The user has highlighted the following text, phrase, or equation "
            f"from the paper '{req.paper_title}':\n\n"
            f"\"{req.text}\"\n\n"
            "Please explain this concept or equation in simple, clear terms. "
            "Your response MUST include:\n"
            "1. An explanation of any mathematical terms, symbols, or jargon used.\n"
            "2. A description of the overall concept or formula.\n"
            "3. At least 2 concrete, intuitive examples (including a simple toy example or analogy if it is an equation or complex algorithm).\n\n"
            "Format your response in beautiful, readable Markdown."
        )
        
        llm_response = await generate_llm_content(prompt=prompt)
        return {"status": "success", "explanation": llm_response}
        
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Failed to generate explanation: {str(e)}"
        )

# Generate NotebookLM Study Suite
@app.post("/api/notebooklm")
async def generate_notebooklm_suite(req: AnalyzeRequest):
    arxiv_id = extract_arxiv_id(req.url)
    if not arxiv_id:
        raise HTTPException(
            status_code=400,
            detail="Invalid paper ID or URL layout."
        )
        
    safe_id = arxiv_id.replace("/", "_")
    paper_dir = PARSED_PAPERS_DIR / safe_id
    paper_dir.mkdir(parents=True, exist_ok=True)
    paper_path = paper_dir / "parsed_data.json"
    suite_path = paper_dir / "notebooklm.json"
    
    if not paper_path.exists():
        raise HTTPException(
            status_code=404,
            detail="Paper must be analyzed first before generating Study Suite."
        )
        
    # Return cached study suite if available
    if suite_path.exists():
        try:
            with open(suite_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            return {"status": "success", "arxiv_id": arxiv_id, "data": data}
        except Exception:
            pass # Re-generate if reading fails
            
    # Load analyzed paper section contents
    try:
        with open(paper_path, "r", encoding="utf-8") as f:
            paper_data = json.load(f)
            
        sections_text = ""
        for sec in paper_data.get("sections", []):
            sections_text += f"## {sec.get('title')}\n{sec.get('content')}\n\n"
            
        prompt = (
            f"You are NotebookLM. Based on the following academic paper titled '{paper_data.get('title')}', "
            "generate a comprehensive study suite consisting of:\n"
            "1. A Briefing Document: An executive summary of the paper in structured Markdown.\n"
            "2. A Podcast Dialogue Script: An audio overview script between 'Sarah' (the show host, inquisitive, asks clarifying questions) "
            "and 'Dan' (the expert researcher, breaks down complex topics in simple analogies). The tone MUST be highly conversational, "
            "warm, and natural—just like a real podcast. The hosts should address each other by name (Sarah and Dan) naturally, "
            "and use spoken-English conventions (e.g., contractions, short exclamation phrases like 'Right!', 'Exactly!', 'Oh, interesting!', "
            "and brief remarks). Avoid any robotic or mechanical language. Never use 'Host A' or 'Host B'.\n"
            "3. FAQs: 5 key questions and detailed answers explaining the paper's core contributions.\n\n"
            "Paper Content:\n"
            f"{sections_text[:30000]}"
        )
        
        llm_response = await generate_llm_content(
            prompt=prompt,
            response_schema=NotebookLMStudySuite
        )
        
        suite_data = json.loads(llm_response)
        
        # Save to disk
        with open(suite_path, "w", encoding="utf-8") as f:
            json.dump(suite_data, f, indent=2, ensure_ascii=False)
            
        # Trigger background sync to Google Drive
        await trigger_drive_sync_background()
            
        return {"status": "success", "arxiv_id": arxiv_id, "data": suite_data}
        
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Failed to generate study suite: {str(e)}"
        )

# Helper to dynamically fetch voices that the user is actually authorized to use
async def get_user_voice_ids(api_key: str):
    import httpx
    try:
        print("Fetching authorized voices list from ElevenLabs API...")
        async with httpx.AsyncClient() as client:
            response = await client.get(
                "https://api.elevenlabs.io/v1/voices",
                headers={"xi-api-key": api_key},
                timeout=10.0
            )
            if response.status_code == 200:
                data = response.json()
                voices = data.get("voices", [])
                
                sarah_voice = None
                dan_voice = None
                
                # Check for female/male labels
                for v in voices:
                    labels = v.get("labels", {})
                    gender = str(labels.get("gender", "")).lower()
                    
                    if gender == "female" and not sarah_voice:
                        sarah_voice = v.get("voice_id")
                        print(f"Matched Sarah to user voice: '{v.get('name')}' ({sarah_voice})")
                    elif gender == "male" and not dan_voice:
                        dan_voice = v.get("voice_id")
                        print(f"Matched Dan to user voice: '{v.get('name')}' ({dan_voice})")
                
                # Fallback to order-based selection if gender labels aren't found
                if not sarah_voice and len(voices) > 0:
                    sarah_voice = voices[0].get("voice_id")
                    print(f"Fallback Sarah to first user voice: ({sarah_voice})")
                if not dan_voice and len(voices) > 1:
                    dan_voice = voices[1].get("voice_id")
                    print(f"Fallback Dan to second user voice: ({dan_voice})")
                elif not dan_voice and len(voices) > 0:
                    dan_voice = voices[0].get("voice_id")
                    print(f"Fallback Dan to first user voice: ({dan_voice})")
                    
                return sarah_voice, dan_voice
    except Exception as e:
        print(f"Error querying ElevenLabs authorized voices: {e}")
    return None, None

@app.post("/api/tts")
async def get_tts_audio(req: TTSRequest):
    api_key = os.getenv("ELEVEN_LABS_API_KEY")
    if not api_key:
        raise HTTPException(
            status_code=400,
            detail="ELEVEN_LABS_API_KEY is not configured in .env."
        )
        
    safe_id = req.arxiv_id.replace("/", "_")
    
    # Save audio files inside static/audio_cache/{safe_id}/
    cache_dir = STATIC_DIR / "audio_cache" / safe_id
    cache_dir.mkdir(parents=True, exist_ok=True)
    
    audio_file = cache_dir / f"turn_{req.turn_index}.mp3"
    audio_url = f"/audio_cache/{safe_id}/turn_{req.turn_index}.mp3"
    
    # Return from cache if exists
    if audio_file.exists():
        return {"status": "success", "audio_url": audio_url}
        
    # Map speaker to voice ID dynamically
    speaker_clean = req.speaker.lower().strip()
    is_sarah = (speaker_clean == "sarah" or speaker_clean == "host a")
    
    # Check if custom voice IDs are specified in .env
    custom_sarah = os.getenv("ELEVEN_LABS_SARAH_VOICE_ID")
    custom_dan = os.getenv("ELEVEN_LABS_DAN_VOICE_ID")
    
    sarah_voice_id = custom_sarah
    dan_voice_id = custom_dan
    
    if not sarah_voice_id or not dan_voice_id:
        # Dynamically fetch voices from ElevenLabs account
        dyn_sarah, dyn_dan = await get_user_voice_ids(api_key)
        if dyn_sarah:
            sarah_voice_id = sarah_voice_id or dyn_sarah
        if dyn_dan:
            dan_voice_id = dan_voice_id or dyn_dan
            
    # Ultimate static fallback
    # EXAVITQu4vr4xnSDxMaL (Bella - Female), ErXwobaYiN019PkySvjV (Antoni - Male)
    sarah_voice_id = sarah_voice_id or "EXAVITQu4vr4xnSDxMaL"
    dan_voice_id = dan_voice_id or "ErXwobaYiN019PkySvjV"
    
    voice_id = sarah_voice_id if is_sarah else dan_voice_id
    
    import httpx
    headers = {
        "xi-api-key": api_key,
        "Content-Type": "application/json"
    }
    data = {
        "text": req.text,
        "model_id": "eleven_turbo_v2_5",
        "voice_settings": {
            "stability": 0.5,
            "similarity_boost": 0.75
        }
    }
    
    try:
        print(f"Requesting ElevenLabs TTS: {req.speaker} -> Voice ID {voice_id}...")
        async with httpx.AsyncClient() as client:
            response = await client.post(
                f"https://api.elevenlabs.io/v1/text-to-speech/{voice_id}",
                headers=headers,
                json=data,
                timeout=30.0
            )
            
            if response.status_code != 200:
                raise HTTPException(
                    status_code=response.status_code,
                    detail=f"ElevenLabs TTS error: {response.text}"
                )
                
            # Write to disk
            with open(audio_file, "wb") as f:
                f.write(response.content)
                
            return {"status": "success", "audio_url": audio_url}
            
    except Exception as e:
        if isinstance(e, HTTPException):
            raise e
        raise HTTPException(
            status_code=500,
            detail=f"Failed to generate ElevenLabs TTS audio: {str(e)}"
        )

@app.get("/api/config")
async def get_config():
    openrouter_key = os.getenv("OPENROUTER_API_KEY")
    if openrouter_key:
        model_name = os.getenv("OPENROUTER_MODEL", "meta-llama/llama-3.1-70b-instruct")
        return {"provider": "OpenRouter", "model": model_name}
    return {"provider": "Gemini", "model": "gemini-2.5-flash"}

# Mount static directory
app.mount("/", StaticFiles(directory=str(STATIC_DIR), html=True), name="static")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
