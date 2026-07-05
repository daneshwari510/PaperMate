// PaperMate App JavaScript - Frontend Logic

document.addEventListener("DOMContentLoaded", () => {
    // State management
    let currentPaper = null;
    let zoomLevel = 100;
    let selectedText = "";
    let activeSectionIndex = 0;
    let explanationsHistory = []; // Track AI explanations for the markdown download
    let highlightMode = "pen"; // "pen" or "box"
    
    // NotebookLM State
    let notebooklmSuite = null;
    let isPlayingPodcast = false;
    let currentPodcastIndex = 0;
    let speechUtterance = null;
    let elevenLabsAudio = null;
    
    // Box Drawing State
    let isDrawing = false;
    let startX = 0, startY = 0;
    let selectionBoxEl = null;

    // DOM Elements
    const urlForm = document.getElementById("url-form");
    const arxivUrlInput = document.getElementById("arxiv-url");
    const submitBtn = document.getElementById("submit-btn");
    const errorContainer = document.getElementById("error-container");
    const recentPapersGrid = document.getElementById("recent-papers-grid");
    const loadingOverlay = document.getElementById("loading-overlay");
    const workspace = document.getElementById("workspace");
    
    const paperTitle = document.getElementById("paper-title");
    const paperAuthors = document.getElementById("paper-authors");
    const paperContentArea = document.getElementById("paper-content-area");
    const paperScrollContainer = document.querySelector(".paper-scroll-container");
    
    const zoomInBtn = document.getElementById("zoom-in-btn");
    const zoomOutBtn = document.getElementById("zoom-out-btn");
    const zoomLevelEl = document.getElementById("zoom-level");
    const toggleFocusBtn = document.getElementById("toggle-focus-btn");
    
    const highlightContextBox = document.getElementById("highlight-context-box");
    const selectedTextQuote = document.getElementById("selected-text-quote");
    const explanationTextContainer = document.getElementById("explanation-text-container");
    const explainerLoader = document.getElementById("explainer-loader");
    const downloadMdBtn = document.getElementById("download-md-btn");
    const saveGdriveBtn = document.getElementById("save-gdrive-btn");
    
    const explainTooltip = document.getElementById("explain-tooltip");
    const explainBtn = document.getElementById("explain-btn");
    
    const toolPen = document.getElementById("tool-pen");
    const toolBox = document.getElementById("tool-box");

    // NotebookLM DOM elements
    const tabExplainer = document.getElementById("tab-explainer");
    const tabNotebookLM = document.getElementById("tab-notebooklm");
    const pageExplainer = document.getElementById("page-explainer");
    const pageNotebookLM = document.getElementById("page-notebooklm");
    const notebooklmInitial = document.getElementById("notebooklm-initial");
    const notebooklmLoader = document.getElementById("notebooklm-loader");
    const notebooklmContent = document.getElementById("notebooklm-content");
    const generateNotebooklmBtn = document.getElementById("generate-notebooklm-btn");
    
    const subtabBriefing = document.getElementById("subtab-briefing");
    const subtabPodcast = document.getElementById("subtab-podcast");
    const subtabFaq = document.getElementById("subtab-faq");
    
    const suitePageBriefing = document.getElementById("suite-page-briefing");
    const suitePagePodcast = document.getElementById("suite-page-podcast");
    const suitePageFaq = document.getElementById("suite-page-faq");
    
    const podcastPlayBtn = document.getElementById("podcast-play-btn");
    const podcastPauseBtn = document.getElementById("podcast-pause-btn");
    const podcastStopBtn = document.getElementById("podcast-stop-btn");
    const playerStatusText = document.getElementById("player-status-text");
    const voiceSelect = document.getElementById("voice-select");
    
    const podcastScriptTimeline = document.getElementById("podcast-script-timeline");
    const faqListContainer = document.getElementById("faq-list-container");

    // Initialize recent papers
    fetchRecentPapers();

    // Fetch active model config and update header & loading state dynamically
    fetch("/api/config")
        .then(res => res.json())
        .then(config => {
            const modelStatusText = document.getElementById("model-status-text");
            if (modelStatusText) {
                const modelFriendly = config.model.includes('/') ? config.model.split('/').pop() : config.model;
                modelStatusText.textContent = `${config.provider} (${modelFriendly}) Active`;
            }
            
            // Also update loading overlay text to match provider
            const loadingStatusTitle = document.getElementById("loading-status-title");
            if (loadingStatusTitle) {
                loadingStatusTitle.textContent = `Parsing & Analyzing PDF via ${config.provider}...`;
            }

            // Also update the tooltip button text dynamically to bypass HTML caching
            const explainBtn = document.getElementById("explain-btn");
            if (explainBtn) {
                explainBtn.innerHTML = `<i class="fa-solid fa-brain"></i> Explain with ${config.provider}`;
            }
        })
        .catch(err => console.error("Error fetching config:", err));

    // Mode Toggle Event Listeners
    toolPen.addEventListener("click", () => {
        highlightMode = "pen";
        toolPen.classList.add("active");
        toolBox.classList.remove("active");
        paperScrollContainer.classList.remove("box-mode");
        clearBoxHighlights();
        hideTooltip();
    });

    toolBox.addEventListener("click", () => {
        highlightMode = "box";
        toolBox.classList.add("active");
        toolPen.classList.remove("active");
        paperScrollContainer.classList.add("box-mode");
        window.getSelection().removeAllRanges();
        hideTooltip();
    });

    // Event Listeners
    urlForm.addEventListener("submit", (e) => {
        e.preventDefault();
        const url = arxivUrlInput.value.trim();
        if (url) {
            analyzePaper(url);
        }
    });

    // Collapsible recent section
    const recentHeader = document.getElementById("recent-header");
    const recentCollapsible = document.getElementById("recent-papers-collapsible");
    const recentToggleBtn = document.getElementById("recent-toggle-btn");

    if (recentHeader && recentCollapsible && recentToggleBtn) {
        recentHeader.addEventListener("click", () => {
            recentCollapsible.classList.toggle("collapsed");
            recentToggleBtn.classList.toggle("collapsed");
        });
    }

    // Zoom Controls
    zoomInBtn.addEventListener("click", () => {
        if (zoomLevel < 150) {
            zoomLevel += 10;
            updateZoom();
        }
    });

    zoomOutBtn.addEventListener("click", () => {
        if (zoomLevel > 75) {
            zoomLevel -= 10;
            updateZoom();
        }
    });

    // Toggle Focus Mode
    if (toggleFocusBtn) {
        toggleFocusBtn.addEventListener("click", () => {
            document.body.classList.toggle("focus-mode");
            
            const isFocus = document.body.classList.contains("focus-mode");
            if (isFocus) {
                toggleFocusBtn.innerHTML = '<i class="fa-solid fa-minimize"></i> Default View';
                toggleFocusBtn.setAttribute("title", "Exit Focus Mode (Show Controls)");
                toggleFocusBtn.classList.add("active");
            } else {
                toggleFocusBtn.innerHTML = '<i class="fa-solid fa-maximize"></i> Focus Mode';
                toggleFocusBtn.setAttribute("title", "Enter Focus Mode (Fullscreen Workspace)");
                toggleFocusBtn.classList.remove("active");
            }
        });
    }

    // --- NotebookLM Tab Switching ---
    if (tabExplainer && tabNotebookLM) {
        tabExplainer.addEventListener("click", () => {
            tabExplainer.classList.add("active");
            tabNotebookLM.classList.remove("active");
            pageExplainer.classList.remove("hide");
            pageNotebookLM.classList.add("hide");
        });

        tabNotebookLM.addEventListener("click", () => {
            tabNotebookLM.classList.add("active");
            tabExplainer.classList.remove("active");
            pageNotebookLM.classList.remove("hide");
            pageExplainer.classList.add("hide");
            
            // Check if study suite already loaded for this paper
            checkNotebooklmCache();
        });
    }

    // Sub-tabs switching inside NotebookLM
    if (subtabBriefing && subtabPodcast && subtabFaq) {
        subtabBriefing.addEventListener("click", () => {
            setActiveSubtab(subtabBriefing, suitePageBriefing);
        });
        subtabPodcast.addEventListener("click", () => {
            setActiveSubtab(subtabPodcast, suitePagePodcast);
        });
        subtabFaq.addEventListener("click", () => {
            setActiveSubtab(subtabFaq, suitePageFaq);
        });
    }

    function setActiveSubtab(activeBtn, activePage) {
        if (subtabBriefing) subtabBriefing.classList.remove("active");
        if (subtabPodcast) subtabPodcast.classList.remove("active");
        if (subtabFaq) subtabFaq.classList.remove("active");
        
        if (suitePageBriefing) suitePageBriefing.classList.add("hide");
        if (suitePagePodcast) suitePagePodcast.classList.add("hide");
        if (suitePageFaq) suitePageFaq.classList.add("hide");
        
        activeBtn.classList.add("active");
        activePage.classList.remove("hide");
    }

    // Generate NotebookLM Suite Trigger
    if (generateNotebooklmBtn) {
        generateNotebooklmBtn.addEventListener("click", generateNotebooklmSuite);
    }

    // Audio Overview / Podcast controls
    if (podcastPlayBtn) {
        podcastPlayBtn.addEventListener("click", playPodcastScript);
        podcastPauseBtn.addEventListener("click", pausePodcastScript);
        podcastStopBtn.addEventListener("click", stopPodcastScript);
    }

    // Speech Synthesis initialization
    function populateVoiceList() {
        if (typeof speechSynthesis === 'undefined' || !voiceSelect) return;
        const voices = speechSynthesis.getVoices();
        voiceSelect.innerHTML = '<option value="default">Default Alternating Voices</option>';
        voices.forEach((voice, index) => {
            if (voice.lang.startsWith("en")) {
                const option = document.createElement("option");
                option.value = index;
                option.textContent = `${voice.name} (${voice.lang})`;
                voiceSelect.appendChild(option);
            }
        });
    }
    
    populateVoiceList();
    if (typeof speechSynthesis !== 'undefined' && speechSynthesis.onvoiceschanged !== undefined) {
        speechSynthesis.onvoiceschanged = populateVoiceList;
    }

    function updateZoom() {
        zoomLevelEl.textContent = `${zoomLevel}%`;
        paperContentArea.style.fontSize = `${zoomLevel / 100}rem`;
    }

    // Selection tracking in Paper contents
    paperScrollContainer.addEventListener("mouseup", (e) => {
        if (highlightMode === "pen") {
            handleTextSelection(e);
        } else {
            handleBoxMouseUp(e);
        }
    });
    
    paperScrollContainer.addEventListener("touchend", (e) => {
        if (highlightMode === "pen") {
            handleTextSelection(e);
        }
    });

    // Box Mode Drawing Listeners
    paperScrollContainer.addEventListener("mousedown", (e) => {
        if (highlightMode !== "box") return;
        if (e.target.closest("#explain-tooltip") || e.target === explainBtn) return;
        
        clearBoxHighlights();
        hideTooltip();
        isDrawing = true;

        const rect = paperScrollContainer.getBoundingClientRect();
        startX = e.clientX - rect.left + paperScrollContainer.scrollLeft;
        startY = e.clientY - rect.top + paperScrollContainer.scrollTop;

        selectionBoxEl = document.createElement("div");
        selectionBoxEl.className = "selection-box";
        selectionBoxEl.style.left = `${startX}px`;
        selectionBoxEl.style.top = `${startY}px`;
        selectionBoxEl.style.width = "0px";
        selectionBoxEl.style.height = "0px";
        paperScrollContainer.appendChild(selectionBoxEl);
    });

    paperScrollContainer.addEventListener("mousemove", (e) => {
        if (!isDrawing || !selectionBoxEl) return;

        const rect = paperScrollContainer.getBoundingClientRect();
        const currentX = e.clientX - rect.left + paperScrollContainer.scrollLeft;
        const currentY = e.clientY - rect.top + paperScrollContainer.scrollTop;

        const width = Math.abs(currentX - startX);
        const height = Math.abs(currentY - startY);
        const left = Math.min(currentX, startX);
        const top = Math.min(currentY, startY);

        selectionBoxEl.style.width = `${width}px`;
        selectionBoxEl.style.height = `${height}px`;
        selectionBoxEl.style.left = `${left}px`;
        selectionBoxEl.style.top = `${top}px`;
    });

    function handleBoxMouseUp(e) {
        if (!isDrawing) return;
        isDrawing = false;

        if (selectionBoxEl) {
            const boxRect = selectionBoxEl.getBoundingClientRect();
            selectionBoxEl.remove();
            selectionBoxEl = null;

            // Only trigger if drawn area is larger than a simple click (e.g. 12x12px)
            if (boxRect.width > 12 && boxRect.height > 12) {
                selectElementsInBox(boxRect);
            }
        }
    }

    // Hide tooltip when clicking elsewhere
    document.addEventListener("mousedown", (e) => {
        if (e.target.closest(".selection-box")) return;
        if (!explainTooltip.contains(e.target) && e.target !== explainBtn) {
            hideTooltip();
        }
    });

    explainBtn.addEventListener("click", () => {
        if (selectedText) {
            hideTooltip();
            explainConcept(selectedText);
        }
    });

    // Download Review Guide Markdown
    downloadMdBtn.addEventListener("click", downloadReviewGuide);
    if (saveGdriveBtn) {
        saveGdriveBtn.addEventListener("click", saveToGoogleDrive);
    }

    // Fetch and render recent papers & history of parsed papers
    async function fetchRecentPapers() {
        try {
            const response = await fetch("/api/recent-papers");
            const res = await response.json();
            
            if (res.status === "success") {
                recentPapersGrid.innerHTML = "";
                
                // 1. Render exactly 2 recent papers
                const recentSlice = res.papers ? res.papers.slice(0, 2) : [];
                recentSlice.forEach(paper => {
                    const card = document.createElement("div");
                    card.className = "paper-card";
                    card.innerHTML = `
                        <h4>${paper.title}</h4>
                        <div class="authors"><i class="fa-regular fa-user"></i> ${paper.authors.slice(0, 3).join(", ")}${paper.authors.length > 3 ? ' et al.' : ''}</div>
                        <div class="summary">${paper.summary}</div>
                    `;
                    card.addEventListener("click", () => {
                        arxivUrlInput.value = `https://arxiv.org/abs/${paper.id}`;
                        analyzePaper(paper.id);
                    });
                    recentPapersGrid.appendChild(card);
                });
                
                // 2. Render History Card in the 3rd column space
                const historyCard = document.createElement("div");
                historyCard.className = "paper-card history-card";
                
                let historyHtml = `
                    <h4><i class="fa-solid fa-history"></i> Parsed Papers History</h4>
                    <div class="history-list-container">
                `;
                
                if (res.history && res.history.length > 0) {
                    res.history.forEach(item => {
                        historyHtml += `
                            <div class="history-item" data-id="${item.id}">
                                <div class="history-item-title">${item.title}</div>
                                <div class="history-item-authors">${item.authors.slice(0, 2).join(", ")}${item.authors.length > 2 ? ' et al.' : ''}</div>
                            </div>
                        `;
                    });
                } else {
                    historyHtml += `<div class="history-empty-state">No previously parsed papers.</div>`;
                }
                
                historyHtml += `</div>`;
                historyCard.innerHTML = historyHtml;
                
                // Bind click listeners to history items
                historyCard.querySelectorAll(".history-item").forEach(item => {
                    item.addEventListener("click", (e) => {
                        e.stopPropagation();
                        const paperId = item.getAttribute("data-id");
                        arxivUrlInput.value = `https://arxiv.org/abs/${paperId}`;
                        analyzePaper(paperId);
                    });
                });
                
                recentPapersGrid.appendChild(historyCard);
            } else {
                recentPapersGrid.innerHTML = "<p>No recent papers found. Try reloading.</p>";
            }
        } catch (err) {
            console.error("Error loading recent papers:", err);
            recentPapersGrid.innerHTML = "<p class='error-text'>Failed to fetch recent papers. Check connection.</p>";
        }
    }

    // Call API to analyze paper
    async function analyzePaper(urlOrId) {
        hideError();
        showLoading();
        
        try {
            const response = await fetch("/api/analyze", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ url: urlOrId })
            });
            
            const res = await response.json();
            if (!response.ok) {
                throw new Error(res.detail || "Failed to analyze paper.");
            }
            
            if (res.status === "success") {
                currentPaper = res.data;
                currentPaper.id = res.arxiv_id;
                explanationsHistory = []; // Reset explanations
                
                // Populate Paper details
                paperTitle.textContent = currentPaper.title;
                paperAuthors.textContent = `By: ${currentPaper.authors.join(", ")}`;
                
                // Render sections in Tab 1
                renderPaperSections(currentPaper.sections);
                
                // Clear previous explanations
                clearBoxHighlights();
                explanationTextContainer.innerHTML = `<p class="placeholder-text">Highlight any equation, concept, or paragraph in the reader panel and click the popup to get a breakdown, terms definition, and 2 concrete examples here.</p>`;
                highlightContextBox.classList.add("hide");

                // Reset NotebookLM state for new paper
                notebooklmSuite = null;
                stopPodcastScript();
                if (notebooklmContent) notebooklmContent.classList.add("hide");
                if (notebooklmLoader) notebooklmLoader.classList.add("hide");
                if (notebooklmInitial) notebooklmInitial.classList.remove("hide");
                if (tabExplainer) {
                    tabExplainer.classList.add("active");
                    tabNotebookLM.classList.remove("active");
                    pageExplainer.classList.remove("hide");
                    pageNotebookLM.classList.add("hide");
                }

                // Show workspace
                workspace.classList.remove("hide");
                
                // Smooth scroll to workspace
                workspace.scrollIntoView({ behavior: "smooth" });
                
                // Refresh recent papers and history card
                fetchRecentPapers();
            }
        } catch (err) {
            showError(err.message || "An error occurred while analyzing the paper.");
        } finally {
            hideLoading();
        }
    }

    // Render paper sections in Tab 1
    function renderPaperSections(sections) {
        paperContentArea.innerHTML = "";
        
        sections.forEach((section, index) => {
            const sectionDiv = document.createElement("div");
            sectionDiv.className = "paper-section";
            sectionDiv.id = `section-${index}`;
            sectionDiv.dataset.index = index;
            
            sectionDiv.innerHTML = `
                <h2>${section.title}</h2>
                <div class="section-content">${marked.parse(section.content)}</div>
            `;
            
            paperContentArea.appendChild(sectionDiv);
        });
        
        // Trigger LaTeX MathJax rendering
        triggerMathJax();
    }

    // Handle highlighted text selection
    function handleTextSelection(e) {
        const selection = window.getSelection();
        const text = selection.toString().trim();
        
        if (text && text.length > 5 && selection.rangeCount > 0) {
            selectedText = text;
            
            // Get selection coordinates to position tooltip
            const range = selection.getRangeAt(0);
            const rect = range.getBoundingClientRect();
            
            // Calculate absolute position
            const scrollTop = window.pageYOffset || document.documentElement.scrollTop;
            const scrollLeft = window.pageXOffset || document.documentElement.scrollLeft;
            
            explainTooltip.style.top = `${rect.top + scrollTop - 40}px`;
            explainTooltip.style.left = `${rect.left + scrollLeft + (rect.width / 2) - 60}px`;
            explainTooltip.classList.remove("hide");
        } else {
            hideTooltip();
        }
    }

    function hideTooltip() {
        explainTooltip.classList.add("hide");
    }

    // Select elements that overlap with Box drawing rectangle
    function selectElementsInBox(boxRect) {
        // Clear previous highlights
        clearBoxHighlights();

        const textNodes = [];
        function findTextNodes(node) {
            if (node.nodeType === Node.TEXT_NODE) {
                if (node.textContent.trim().length > 0) {
                    textNodes.push(node);
                }
            } else if (node.nodeType === Node.ELEMENT_NODE) {
                const style = window.getComputedStyle(node);
                if (style.display === "none" || style.visibility === "hidden") return;
                if (node.tagName === "SCRIPT" || node.tagName === "STYLE") return;

                for (let child of node.childNodes) {
                    findTextNodes(child);
                }
            }
        }

        findTextNodes(paperContentArea);

        const matchedRanges = [];
        const selectedWords = [];

        textNodes.forEach(node => {
            const textVal = node.textContent;
            let wordStart = -1;
            
            for (let i = 0; i <= textVal.length; i++) {
                const char = textVal[i] || ' ';
                const isWordChar = /\S/.test(char);
                
                if (isWordChar && wordStart === -1) {
                    wordStart = i;
                } else if (!isWordChar && wordStart !== -1) {
                    const wordEnd = i;
                    const wordText = textVal.substring(wordStart, wordEnd);
                    
                    try {
                        const wordRange = document.createRange();
                        wordRange.setStart(node, wordStart);
                        wordRange.setEnd(node, wordEnd);
                        
                        const rects = wordRange.getClientRects();
                        let overlap = false;
                        for (let r of rects) {
                            if (isOverlapping(boxRect, r)) {
                                overlap = true;
                                break;
                            }
                        }
                        
                        if (overlap) {
                            const parent = node.parentElement;
                            const mjx = parent ? parent.closest("mjx-container") : null;
                            if (mjx) {
                                mjx.classList.add("box-highlighted-el");
                                selectedWords.push(node.textContent.trim());
                            } else {
                                matchedRanges.push({
                                    node: node,
                                    start: wordStart,
                                    end: wordEnd,
                                    text: wordText
                                });
                                selectedWords.push(wordText);
                            }
                        }
                    } catch (e) {
                        console.error("Error checking word range:", e);
                    }
                    
                    wordStart = -1;
                }
            }
        });

        // Group ranges by node so we can split each node from right to left
        const nodeMap = new Map();
        matchedRanges.forEach(r => {
            if (!nodeMap.has(r.node)) {
                nodeMap.set(r.node, []);
            }
            nodeMap.get(r.node).push(r);
        });

        // Split and wrap nodes
        nodeMap.forEach((ranges, node) => {
            // Sort ranges in descending order of start offset
            ranges.sort((a, b) => b.start - a.start);
            
            ranges.forEach(r => {
                try {
                    const parent = r.node.parentNode;
                    if (!parent) return;
                    
                    // Split the text node around the word
                    const wordNode = r.node.splitText(r.start);
                    wordNode.splitText(r.end - r.start);
                    
                    const span = document.createElement("span");
                    span.className = "box-highlighted";
                    parent.insertBefore(span, wordNode);
                    span.appendChild(wordNode);
                } catch (e) {
                    console.error("Failed to split and highlight text node:", e);
                }
            });
        });

        // Update selected text and show tooltip
        if (selectedWords.length > 0) {
            selectedText = selectedWords.join(" ");
            
            const scrollTop = window.pageYOffset || document.documentElement.scrollTop;
            const scrollLeft = window.pageXOffset || document.documentElement.scrollLeft;
            
            explainTooltip.style.top = `${boxRect.bottom + scrollTop + 10}px`;
            explainTooltip.style.left = `${boxRect.left + scrollLeft + (boxRect.width / 2) - 60}px`;
            explainTooltip.classList.remove("hide");
        }
    }

    // Helper: checks AABB intersection
    function isOverlapping(rect1, rect2) {
        return !(rect1.right < rect2.left || 
                 rect1.left > rect2.right || 
                 rect1.bottom < rect2.top || 
                 rect1.top > rect2.bottom);
    }

    // Helper: clear all selection highlights
    function clearBoxHighlights() {
        // 1. Unwrap text node spans
        const highlightedSpans = paperContentArea.querySelectorAll(".box-highlighted");
        highlightedSpans.forEach(span => {
            const parent = span.parentNode;
            if (parent) {
                while (span.firstChild) {
                    parent.insertBefore(span.firstChild, span);
                }
                span.remove();
            }
        });

        // 2. Remove highlighted class from containers (e.g. MathJax blocks)
        const highlightedEls = paperContentArea.querySelectorAll(".box-highlighted-el");
        highlightedEls.forEach(el => el.classList.remove("box-highlighted-el"));
    }

    // Request concept explanation from backend
    async function explainConcept(text) {
        if (!currentPaper) return;
        
        // Show highlighted context
        selectedTextQuote.textContent = text;
        highlightContextBox.classList.remove("hide");
        
        // Loader
        explanationTextContainer.innerHTML = "";
        explainerLoader.classList.remove("hide");
        
        try {
            const response = await fetch("/api/explain", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({
                    text: text,
                    paper_title: currentPaper.title
                })
            });
            
            const res = await response.json();
            if (!response.ok) {
                throw new Error(res.detail || "Failed to explain concept.");
            }
            
            if (res.status === "success") {
                const explanationHtml = marked.parse(res.explanation);
                explanationTextContainer.innerHTML = explanationHtml;
                
                // Track this explanation in session history for download
                explanationsHistory.push({
                    concept: text,
                    explanation: res.explanation
                });
                
                triggerMathJax();
            }
        } catch (err) {
            explanationTextContainer.innerHTML = `<p class="error-text">Error: ${err.message}</p>`;
        } finally {
            explainerLoader.classList.add("hide");
        }
    }

    // Compile and download markdown file
    async function downloadReviewGuide() {
        if (!currentPaper) return;
        
        // Visual feedback
        const originalHTML = downloadMdBtn.innerHTML;
        downloadMdBtn.innerHTML = '<i class="fa-solid fa-spinner fa-spin"></i> Downloading & Saving...';
        downloadMdBtn.disabled = true;
        
        let markdownContent = `# Paper Study Guide: ${currentPaper.title}\n`;
        markdownContent += `**Authors:** ${currentPaper.authors.join(", ")}\n\n`;
        markdownContent += `*Generated automatically by PaperMate AI Dashboard.*\n\n`;
        markdownContent += `## Section-by-Section Simplified Summaries\n\n`;
        
        currentPaper.sections.forEach(section => {
            markdownContent += `### ${section.title}\n`;
            markdownContent += `${section.summary}\n\n`;
        });
        
        if (explanationsHistory.length > 0) {
            markdownContent += `## Explained Concepts & Formulas\n\n`;
            explanationsHistory.forEach((item, index) => {
                markdownContent += `### Concept ${index + 1}: "${item.concept}"\n`;
                markdownContent += `${item.explanation}\n\n`;
            });
        }
        
        // Append NotebookLM Podcast Script if available
        if (typeof notebooklmSuite !== 'undefined' && notebooklmSuite && notebooklmSuite.podcast_script) {
            markdownContent += `## NotebookLM Podcast Script\n\n`;
            notebooklmSuite.podcast_script.forEach((turn) => {
                const speakerName = turn.speaker || turn.host || "Host";
                markdownContent += `**${speakerName}:** ${turn.dialogue}\n\n`;
            });
        }
        
        // Create file download in browser
        const blob = new Blob([markdownContent], { type: "text/markdown;charset=utf-8;" });
        const url = URL.createObjectURL(blob);
        
        const link = document.createElement("a");
        link.href = url;
        
        // Clean paper title for filename
        const cleanTitle = currentPaper.title.toLowerCase().replace(/[^a-z0-9]+/g, "_").slice(0, 50);
        link.setAttribute("download", `${cleanTitle}_review_guide.md`);
        
        document.body.appendChild(link);
        link.click();
        document.body.removeChild(link);
        
        // Save to Google Drive in the backend
        try {
            await fetch("/api/drive/save_review_guide", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({
                    arxiv_id: currentPaper.id || "paper",
                    paper_title: currentPaper.title,
                    markdown_content: markdownContent
                })
            });
        } catch (err) {
            console.error("Failed to save to Google Drive", err);
        }
        
        // Restore button state
        downloadMdBtn.innerHTML = originalHTML;
        downloadMdBtn.disabled = false;
    }

    async function saveToGoogleDrive() {
        if (!currentPaper || explanationsHistory.length === 0) {
            alert("No AI tutor explanation available to save. Highlight some text first!");
            return;
        }

        const lastExp = explanationsHistory[explanationsHistory.length - 1];
        
        // Visual feedback: Saving state
        const originalHTML = saveGdriveBtn.innerHTML;
        saveGdriveBtn.innerHTML = '<i class="fa-solid fa-spinner fa-spin"></i> Saving...';
        saveGdriveBtn.disabled = true;

        try {
            const response = await fetch("/api/drive/save", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({
                    arxiv_id: currentPaper.id || "paper",
                    paper_title: currentPaper.title,
                    concept_name: lastExp.concept,
                    markdown_content: lastExp.explanation
                })
            });

            const res = await response.json();
            if (!response.ok) {
                throw new Error(res.detail || "Upload failed.");
            }

            if (res.status === "success") {
                // Success visual state
                saveGdriveBtn.innerHTML = '<i class="fa-solid fa-check"></i> Saved!';
                saveGdriveBtn.style.color = "#2ecc71";
                saveGdriveBtn.style.borderColor = "#2ecc71";
                
                setTimeout(() => {
                    saveGdriveBtn.innerHTML = originalHTML;
                    saveGdriveBtn.disabled = false;
                    saveGdriveBtn.style.color = "";
                    saveGdriveBtn.style.borderColor = "";
                }, 2500);
            }
        } catch (err) {
            console.error("Google Drive save error:", err);
            alert(`Failed to save to Google Drive: ${err.message}`);
            saveGdriveBtn.innerHTML = '<i class="fa-solid fa-xmark"></i> Failed';
            saveGdriveBtn.style.color = "#e74c3c";
            saveGdriveBtn.style.borderColor = "#e74c3c";
            
            setTimeout(() => {
                saveGdriveBtn.innerHTML = originalHTML;
                saveGdriveBtn.disabled = false;
                saveGdriveBtn.style.color = "";
                saveGdriveBtn.style.borderColor = "";
            }, 3000);
        }
    }

    // Trigger MathJax equation rendering
    function triggerMathJax() {
        // Now handled by marked-katex-extension automatically!
    }

    // Helpers
    function showError(msg) {
        errorContainer.textContent = msg;
        errorContainer.classList.remove("hide");
    }

    function hideError() {
        errorContainer.classList.add("hide");
    }

    function showLoading() {
        loadingOverlay.classList.remove("hide");
        submitBtn.disabled = true;
    }

    function hideLoading() {
        loadingOverlay.classList.add("hide");
        submitBtn.disabled = false;
    }
    // --- NotebookLM Helpers & Speech Synthesis Implementation ---
    
    async function checkNotebooklmCache() {
        if (!currentPaper) return;
        
        // If already loaded in memory, just skip
        if (notebooklmSuite) return;
        
        // Silently check if the cached JSON exists on backend
        try {
            const response = await fetch("/api/notebooklm", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ url: currentPaper.id })
            });
            const res = await response.json();
            
            // If it returns success, it means the cache was hit and generated!
            if (response.ok && res.status === "success") {
                notebooklmSuite = res.data;
                renderNotebooklmContent();
            }
        } catch (err) {
            console.log("Cached NotebookLM suite not found or failed to load:", err);
        }
    }

    async function generateNotebooklmSuite() {
        if (!currentPaper) return;
        
        if (notebooklmInitial) notebooklmInitial.classList.add("hide");
        if (notebooklmLoader) notebooklmLoader.classList.remove("hide");
        
        try {
            const response = await fetch("/api/notebooklm", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ url: currentPaper.id })
            });
            
            const res = await response.json();
            if (!response.ok) {
                throw new Error(res.detail || "Failed to generate study materials.");
            }
            
            if (res.status === "success") {
                notebooklmSuite = res.data;
                renderNotebooklmContent();
            }
        } catch (err) {
            alert("Error: " + (err.message || "An error occurred while generating study materials."));
            if (notebooklmInitial) notebooklmInitial.classList.remove("hide");
        } finally {
            if (notebooklmLoader) notebooklmLoader.classList.add("hide");
        }
    }

    function renderNotebooklmContent() {
        if (!notebooklmSuite) return;
        
        // 1. Render Briefing Doc
        if (suitePageBriefing) {
            suitePageBriefing.innerHTML = marked.parse(notebooklmSuite.briefing_doc);
        }
        
        // 2. Render Podcast Timeline script bubbles
        if (podcastScriptTimeline) {
            podcastScriptTimeline.innerHTML = "";
            notebooklmSuite.podcast_script.forEach((turn, index) => {
                const bubble = document.createElement("div");
                const speakerName = turn.speaker || turn.host || "Host";
                const hostClass = speakerName.toLowerCase().replace(" ", "-");
                bubble.className = `podcast-bubble ${hostClass}`;
                bubble.dataset.index = index;
                
                const speakerIcon = speakerName === "Sarah" ? '<i class="fa-solid fa-microphone"></i>' : '<i class="fa-solid fa-user-doctor"></i>';
                
                bubble.innerHTML = `
                    <div class="speaker-name">${speakerIcon} ${speakerName}</div>
                    <div class="dialogue-text">${turn.dialogue}</div>
                `;
                
                // Add click-to-play-from-here capability!
                bubble.addEventListener("click", () => {
                    if (typeof speechSynthesis !== 'undefined') {
                        speechSynthesis.cancel();
                    }
                    currentPodcastIndex = index;
                    // Introduce a short timeout to prevent asynchronous race conditions in SpeechSynthesis on Chrome
                    setTimeout(() => {
                        playPodcastScript();
                    }, 80);
                });
                
                podcastScriptTimeline.appendChild(bubble);
            });
        }
        
        // 3. Render FAQs
        if (faqListContainer) {
            faqListContainer.innerHTML = "";
            notebooklmSuite.faqs.forEach(item => {
                const faqDiv = document.createElement("div");
                faqDiv.className = "faq-item";
                faqDiv.innerHTML = `
                    <div class="faq-question"><i class="fa-regular fa-circle-question"></i> ${item.question}</div>
                    <div class="faq-answer">${item.answer}</div>
                `;
                faqListContainer.appendChild(faqDiv);
            });
        }
        
        // Show Content layout
        if (notebooklmInitial) notebooklmInitial.classList.add("hide");
        if (notebooklmContent) {
            notebooklmContent.classList.remove("hide");
        }
        
        // Refresh LaTeX rendering
        triggerMathJax();
    }

    function playPodcastScript() {
        if (!notebooklmSuite || !notebooklmSuite.podcast_script) return;
        isPlayingPodcast = true;
        if (podcastPlayBtn) podcastPlayBtn.classList.add("hide");
        if (podcastPauseBtn) podcastPauseBtn.classList.remove("hide");
        
        speakTurn();
    }

    function speakTurn() {
        if (!isPlayingPodcast) return;
        if (currentPodcastIndex >= notebooklmSuite.podcast_script.length) {
            stopPodcastScript();
            return;
        }
        
        const turn = notebooklmSuite.podcast_script[currentPodcastIndex];
        highlightPodcastBubble(currentPodcastIndex);
        
        const speakerName = turn.speaker || turn.host || "Host";
        if (playerStatusText) {
            playerStatusText.textContent = `Loading audio for ${speakerName}...`;
        }
        
        // 1. Try to fetch ElevenLabs TTS from backend first
        fetch("/api/tts", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                arxiv_id: currentPaper.id || "paper",
                turn_index: currentPodcastIndex,
                speaker: speakerName,
                text: turn.dialogue
            })
        })
        .then(async response => {
            const res = await response.json();
            if (response.ok && res.status === "success") {
                playAudioUrl(res.audio_url + "?cb=" + new Date().getTime());
            } else {
                // Fallback to local browser speech synthesis
                if (playerStatusText) playerStatusText.textContent = `Speaking: ${speakerName}...`;
                speakTurnSpeechSynthesis(turn);
            }
        })
        .catch(err => {
            console.warn("ElevenLabs TTS failed, falling back to local speech:", err);
            if (playerStatusText) playerStatusText.textContent = `Speaking: ${speakerName}...`;
            speakTurnSpeechSynthesis(turn);
        });
    }

    function playAudioUrl(url) {
        if (elevenLabsAudio) {
            elevenLabsAudio.pause();
        }
        
        elevenLabsAudio = new Audio(url);
        
        elevenLabsAudio.addEventListener('play', () => {
            const turn = notebooklmSuite.podcast_script[currentPodcastIndex];
            const speakerName = turn.speaker || turn.host || "Host";
            if (playerStatusText) playerStatusText.textContent = `Speaking: ${speakerName}...`;
        });
        
        elevenLabsAudio.onended = () => {
            if (isPlayingPodcast) {
                currentPodcastIndex++;
                speakTurn();
            }
        };
        
        elevenLabsAudio.onerror = (e) => {
            console.error("Audio playback error:", e);
            const turn = notebooklmSuite.podcast_script[currentPodcastIndex];
            speakTurnSpeechSynthesis(turn);
        };
        
        elevenLabsAudio.play().catch(err => {
            console.error("Audio play failed:", err);
            const turn = notebooklmSuite.podcast_script[currentPodcastIndex];
            speakTurnSpeechSynthesis(turn);
        });
    }

    function speakTurnSpeechSynthesis(turn) {
        if (!isPlayingPodcast) return;
        
        const speakerName = turn.speaker || turn.host || "Host";
        const utterance = new SpeechSynthesisUtterance(turn.dialogue);
        utterance.rate = 0.95; // Relaxed speed rate for natural pacing
        utterance.pitch = 1.0;
        speechUtterance = utterance;
        
        // Handle voice mapping
        const selectedVoiceVal = voiceSelect ? voiceSelect.value : "default";
        if (selectedVoiceVal === "default") {
            const voices = speechSynthesis.getVoices();
            const englishVoices = voices.filter(v => v.lang.toLowerCase().startsWith("en"));
            
            if (englishVoices.length > 0) {
                let sarahVoice = englishVoices.find(v => v.name.includes("Siri") && v.name.includes("Female")) || 
                                 englishVoices.find(v => v.name.toLowerCase().includes("samantha")) || 
                                 englishVoices.find(v => v.name.toLowerCase().includes("zira")) || 
                                 englishVoices.find(v => v.name.toLowerCase().includes("female"));
                
                let danVoice = englishVoices.find(v => v.name.toLowerCase().includes("alex")) || 
                               englishVoices.find(v => v.name.includes("Siri") && v.name.includes("Male")) || 
                               englishVoices.find(v => v.name.toLowerCase().includes("daniel")) || 
                               englishVoices.find(v => v.name.toLowerCase().includes("male") || v.name.toLowerCase().includes("david"));
                
                const firstSpeakerName = notebooklmSuite.podcast_script[0] ? (notebooklmSuite.podcast_script[0].speaker || notebooklmSuite.podcast_script[0].host || "Sarah") : "Sarah";
                const isPrimaryHost = (speakerName === firstSpeakerName);
                
                if (isPrimaryHost) {
                    utterance.voice = sarahVoice || englishVoices[0];
                } else {
                    if (!danVoice && englishVoices.length > 1) {
                        const sarahIdx = englishVoices.indexOf(sarahVoice || englishVoices[0]);
                        danVoice = englishVoices[sarahIdx === 0 ? 1 : 0];
                    }
                    utterance.voice = danVoice || englishVoices[englishVoices.length - 1];
                }
            }
        } else {
            const voices = speechSynthesis.getVoices();
            const voiceIndex = parseInt(selectedVoiceVal);
            if (voices[voiceIndex]) {
                utterance.voice = voices[voiceIndex];
            }
        }
        
        utterance.onend = () => {
            currentPodcastIndex++;
            speakTurn();
        };
        
        utterance.onerror = (e) => {
            console.error("Speech Synthesis error:", e);
            currentPodcastIndex++;
            speakTurn();
        };
        
        speechSynthesis.speak(utterance);
    }

    function pausePodcastScript() {
        isPlayingPodcast = false;
        if (podcastPauseBtn) podcastPauseBtn.classList.add("hide");
        if (podcastPlayBtn) podcastPlayBtn.classList.remove("hide");
        if (playerStatusText) playerStatusText.textContent = "Paused";
        
        if (elevenLabsAudio) {
            elevenLabsAudio.pause();
        }
        if (speechSynthesis) {
            speechSynthesis.cancel();
        }
    }

    function stopPodcastScript() {
        isPlayingPodcast = false;
        currentPodcastIndex = 0;
        if (podcastPauseBtn) podcastPauseBtn.classList.add("hide");
        if (podcastPlayBtn) podcastPlayBtn.classList.remove("hide");
        if (playerStatusText) playerStatusText.textContent = "Stopped";
        
        if (elevenLabsAudio) {
            elevenLabsAudio.pause();
            elevenLabsAudio = null;
        }
        if (speechSynthesis) {
            speechSynthesis.cancel();
        }
        
        if (podcastScriptTimeline) {
            const speakingBubbles = podcastScriptTimeline.querySelectorAll(".podcast-bubble.speaking");
            speakingBubbles.forEach(b => b.classList.remove("speaking"));
        }
    }

    function highlightPodcastBubble(index) {
        if (!podcastScriptTimeline) return;
        const bubbles = podcastScriptTimeline.querySelectorAll(".podcast-bubble");
        bubbles.forEach((bubble, i) => {
            if (i === index) {
                bubble.classList.add("speaking");
                bubble.scrollIntoView({ behavior: "smooth", block: "nearest" });
            } else {
                bubble.classList.remove("speaking");
            }
        });
    }
});
