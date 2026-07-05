from fastapi.testclient import TestClient
from pathlib import Path
import json
import shutil
import re

# Import app BEFORE modifying globals
from main import app, PARSED_PAPERS_DIR

client = TestClient(app)

def test_paper_workflow():
    test_papers = ["1706.03762v5"] # Use just one for faster end-to-end test
    
    for paper_id in test_papers:
        print(f"\n--- Testing Paper: {paper_id} ---")
        paper_dir = PARSED_PAPERS_DIR / paper_id
        
        # Cleanup
        if paper_dir.exists():
            shutil.rmtree(paper_dir)
            
        # 1. Analyze Paper
        print(f"1. Calling /api/analyze for {paper_id}...")
        res = client.post("/api/analyze", json={"url": f"https://arxiv.org/abs/{paper_id}"})
        assert res.status_code == 200, res.text
        data = res.json()
        print("API Response:", data["status"])
        assert data["status"] == "success"
        
        # 2. Generate NotebookLM
        print(f"2. Calling /api/notebooklm for {paper_id}...")
        res = client.post("/api/notebooklm", json={"url": f"https://arxiv.org/abs/{paper_id}"})
        assert res.status_code == 200, res.text
        nl_data = res.json()
        assert nl_data["status"] == "success"
        
        # 3. Explain concept
        print(f"3. Calling /api/explain for {paper_id}...")
        res = client.post("/api/explain", json={
            "paper_title": "Attention Is All You Need",
            "text": "Scaled Dot-Product Attention"
        })
        assert res.status_code == 200, res.text
        assert res.json()["status"] == "success"
        
        # 4. Save Concept to Drive
        print(f"4. Calling /api/drive/save for {paper_id}...")
        res = client.post("/api/drive/save", json={
            "arxiv_id": paper_id,
            "paper_title": "Attention Is All You Need",
            "concept_name": "Scaled Dot-Product Attention",
            "markdown_content": "This is a mock concept."
        })
        assert res.status_code == 200, res.text
        
        # 5. Save Review Guide to Drive
        print(f"5. Calling /api/drive/save_review_guide for {paper_id}...")
        res = client.post("/api/drive/save_review_guide", json={
            "arxiv_id": paper_id,
            "paper_title": "Attention Is All You Need",
            "markdown_content": "# Full Review Guide\n\nContent..."
        })
        assert res.status_code == 200, res.text

if __name__ == "__main__":
    test_paper_workflow()
    print("\n🎉 ALL TESTS PASSED! End-to-End verified.")

