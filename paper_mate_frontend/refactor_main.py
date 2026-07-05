import re
import os
import shutil
from pathlib import Path

with open('main.py', 'r') as f:
    content = f.read()

# 1. SaveConceptRequest
content = re.sub(
    r'class SaveConceptRequest\(BaseModel\):\n    paper_title: str',
    'class SaveConceptRequest(BaseModel):\n    arxiv_id: str\n    paper_title: str',
    content
)

# 2. sync_parsed_cache
old_sync = """    def sync_parsed_cache(self, local_cache_dir: Path):
        \"\"\"
        Background task to sync local parsed JSON cache files to Drive.
        \"\"\"
        if not self.is_ready():
            return
            
        try:
            # 1. Resolve parent PaperMate_Parsed_Cache folder in Drive
            parent_folder_id = self.get_or_create_folder("PaperMate_Parsed_Cache")
            if not parent_folder_id:
                return
                
            print("Syncing local parsed_papers cache to Google Drive...")
            for local_file in local_cache_dir.glob("*.json"):
                if local_file.is_file():
                    with open(local_file, "r", encoding="utf-8") as f:
                        file_content = f.read()
                    self.upload_or_update_file(
                        file_name=local_file.name,
                        content=file_content,
                        mime_type="application/json",
                        parent_id=parent_folder_id
                    )
            print("Sync completed successfully.")
        except Exception as e:
            print(f"Error syncing parsed cache to Google Drive: {e}")"""

new_sync = """    def sync_parsed_cache(self, local_cache_dir: Path):
        \"\"\"
        Background task to sync local parsed cache to Drive recursively.
        \"\"\"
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
                    
                    safe_paper_title = re.sub(r'[\\\\/*?:"<>|]', "", paper_title).strip()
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
            print(f"Error syncing parsed cache to Google Drive: {e}")"""
content = content.replace(old_sync, new_sync)

# 3. get_recent_papers
old_recent = """        # Scan PARSED_PAPERS_DIR to collect history of previously parsed papers
        history = []
        if PARSED_PAPERS_DIR.exists():
            for file_path in PARSED_PAPERS_DIR.glob("*.json"):
                if not file_path.name.endswith("_notebooklm.json"):
                    try:
                        with open(file_path, "r", encoding="utf-8") as f:
                            data = json.load(f)
                            history.append({
                                "id": file_path.stem,
                                "title": data.get("title", "Unknown Title"),
                                "authors": data.get("authors", []),
                                "summary": data.get("sections", [{}])[0].get("summary", "No summary available.") if data.get("sections") else "No summary available.",
                                "pdf_url": f"https://arxiv.org/pdf/{file_path.stem}.pdf"
                            })
                    except Exception:
                        continue"""
new_recent = """        # Scan PARSED_PAPERS_DIR to collect history of previously parsed papers
        history = []
        if PARSED_PAPERS_DIR.exists():
            for paper_folder in PARSED_PAPERS_DIR.iterdir():
                if paper_folder.is_dir():
                    parsed_path = paper_folder / "parsed_data.json"
                    if parsed_path.exists():
                        try:
                            with open(parsed_path, "r", encoding="utf-8") as f:
                                data = json.load(f)
                                history.append({
                                    "id": paper_folder.name,
                                    "title": data.get("title", "Unknown Title"),
                                    "authors": data.get("authors", []),
                                    "summary": data.get("sections", [{}])[0].get("summary", "No summary available.") if data.get("sections") else "No summary available.",
                                    "pdf_url": f"https://arxiv.org/pdf/{paper_folder.name}.pdf"
                                })
                        except Exception:
                            continue"""
content = content.replace(old_recent, new_recent)

# 4. analyze_paper
old_analyze = """    safe_id = arxiv_id.replace("/", "_")
    cache_path = PARSED_PAPERS_DIR / f"{safe_id}.json"
    
    # Check if we already parsed this paper
    if cache_path.exists():"""
new_analyze = """    safe_id = arxiv_id.replace("/", "_")
    paper_dir = PARSED_PAPERS_DIR / safe_id
    paper_dir.mkdir(parents=True, exist_ok=True)
    cache_path = paper_dir / "parsed_data.json"
    
    # Check if we already parsed this paper
    if cache_path.exists():"""
content = content.replace(old_analyze, new_analyze)

# 5. save_concept_to_drive
old_save = """# Save concept to Google Drive
@app.post("/api/drive/save")
async def save_concept_to_drive(req: SaveConceptRequest):
    if not drive_helper.is_ready():
        raise HTTPException(
            status_code=503,
            detail="Google Drive API client is not initialized. Please ensure GCP Application Default Credentials are configured."
        )
        
    try:
        import asyncio
        import re
        
        def perform_save():
            # 1. Resolve parent folder named after the paper
            safe_paper_title = re.sub(r'[\\\\/*?:"<>|]', "", req.paper_title).strip()
            paper_folder_id = drive_helper.get_or_create_folder(safe_paper_title)
            if not paper_folder_id:
                raise Exception("Failed to resolve or create paper folder on Google Drive.")
                
            # 2. Save the concept markdown file inside that folder
            safe_concept_name = re.sub(r'[\\\\/*?:"<>|]', "", req.concept_name).strip()[:100]
            file_name = f"{safe_concept_name}.md"
            file_id = drive_helper.upload_or_update_file(
                file_name=file_name,
                content=req.markdown_content,
                mime_type="text/markdown",
                parent_id=paper_folder_id
            )
            if not file_id:
                raise Exception("Failed to upload/update concept file on Google Drive.")
                
            return file_id
            
        file_id = await asyncio.to_thread(perform_save)
        return {"status": "success", "file_id": file_id}
        
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Failed to save to Google Drive: {str(e)}"
        )"""
new_save = """# Save concept to Google Drive
@app.post("/api/drive/save")
async def save_concept_to_drive(req: SaveConceptRequest):
    try:
        import re
        safe_id = req.arxiv_id.replace("/", "_")
        safe_concept_name = re.sub(r'[\\\\/*?:"<>|]', "", req.concept_name).strip()[:100]
        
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
        )"""
content = content.replace(old_save, new_save)

# 6. notebooklm
old_nl = """    safe_id = arxiv_id.replace("/", "_")
    paper_path = PARSED_PAPERS_DIR / f"{safe_id}.json"
    suite_path = PARSED_PAPERS_DIR / f"{safe_id}_notebooklm.json"
    
    if not paper_path.exists():"""
new_nl = """    safe_id = arxiv_id.replace("/", "_")
    paper_dir = PARSED_PAPERS_DIR / safe_id
    paper_dir.mkdir(parents=True, exist_ok=True)
    paper_path = paper_dir / "parsed_data.json"
    suite_path = paper_dir / "notebooklm.json"
    
    if not paper_path.exists():"""
content = content.replace(old_nl, new_nl)

with open('main.py', 'w') as f:
    f.write(content)

# Migrate old files
parsed_dir = Path("parsed_papers")
if parsed_dir.exists():
    for f in parsed_dir.glob("*.json"):
        if f.is_file():
            if f.name.endswith("_notebooklm.json"):
                base_id = f.name.replace("_notebooklm.json", "")
                target_dir = parsed_dir / base_id
                target_dir.mkdir(exist_ok=True)
                shutil.move(str(f), str(target_dir / "notebooklm.json"))
            else:
                base_id = f.stem
                target_dir = parsed_dir / base_id
                target_dir.mkdir(exist_ok=True)
                shutil.move(str(f), str(target_dir / "parsed_data.json"))
print("Done refactoring!")
