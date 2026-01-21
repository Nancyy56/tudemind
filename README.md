# TubeMind

> An intelligent YouTube video search platform powered by AI semantic search and vector databases.

[![Python 3.10+](https://img.shields.io/badge/python-3.10+-blue.svg)](https://www.python.org/downloads/)
[![Streamlit](https://img.shields.io/badge/Streamlit-1.53-FF4B4B.svg)](https://streamlit.io/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

## Demo

![TubeMind Demo](demo.gif)

*Video ingestion and semantic search in action*

## Overview

TubeMind enables natural language search across YouTube video transcripts using state-of-the-art AI embeddings and vector databases. Extract, index, and semantically search video content with an intuitive web interface.

**Key Features:**
- AI-powered semantic search using sentence transformers
- Interactive Streamlit web interface
- Automatic transcript extraction and processing
- ChromaDB vector database for efficient similarity search
- Apache Airflow integration for workflow automation
- Multi-video support with filtering capabilities

## Architecture

```
tudemind-code/
├── app.py                      # Streamlit web application (main interface)
├── requirements.txt            # Python dependencies
├── README.md                   # Project documentation
│
├── scripts/                    # Core processing scripts
│   ├── ingest.py              # Video transcript ingestion pipeline
│   ├── search.py              # Command-line search interface
│   └── debug.py               # Database debugging utilities
│
├── airflow/                    # Workflow orchestration
│   ├── dags/
│   │   ├── youtube_ingest_dag.py    # Automated video ingestion DAG
│   │   └── tubemind_etl.py          # ETL workflow definitions
│   └── airflow.cfg            # Airflow configuration
│
└── video_db/                   # ChromaDB vector database storage
    └── chroma.sqlite3         # Persistent vector embeddings
```

## Quick Start

**Prerequisites:** Python 3.10+, pip, virtual environment

```bash
# Clone and navigate
git clone https://github.com/Nancyy56/tudemind.git
cd tudemind-code

# Setup environment
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Launch application
streamlit run app.py
```

Access the web interface at `http://localhost:8501`

## Usage

**Web Interface:**
1. Navigate to "Ingest" tab and paste a YouTube URL
2. Click "Process Video" to extract and index the transcript
3. Navigate to "Search" tab and enter natural language queries
4. View ranked results with timestamps and relevance scores

**Command Line:**
```bash
python scripts/ingest.py <VIDEO_ID>  # Ingest video
python scripts/search.py              # Search database
```

## Technology Stack

### Core Technologies

| Layer | Technology | Version | Purpose |
|-------|-----------|---------|---------|
| **Frontend** | Streamlit | 1.53.0 | Web UI framework for interactive interface |
| **Backend** | Python | 3.10+ | Core application language |
| **AI/ML Model** | Sentence Transformers | 5.2.0 | Text embedding generation |
| **Embedding Model** | all-MiniLM-L6-v2 | - | 384-dim sentence embeddings (SBERT) |
| **Vector Database** | ChromaDB | 1.3.7 | Persistent vector storage & similarity search |
| **Data Source** | YouTube Transcript API | 1.2.3 | Transcript extraction from YouTube |
| **Workflow Engine** | Apache Airflow | 3.1.5 | DAG-based task orchestration |

### Python Libraries

- **chromadb**: Vector database for semantic similarity search
- **sentence-transformers**: Pre-trained models for sentence embeddings
- **youtube-transcript-api**: Fetches video transcripts from YouTube
- **streamlit**: Rapid web app development framework
- **apache-airflow**: Workflow automation and scheduling
- **requests**: HTTP library for API calls
- **torch**: PyTorch backend for transformer models

### Infrastructure

- **Storage**: SQLite-based ChromaDB persistence
- **Embeddings**: 384-dimensional dense vectors
- **Chunking Strategy**: 30-second transcript segments
- **Search Algorithm**: Cosine similarity on vector embeddings

## Data Processing Workflow

### Ingestion Pipeline

```
┌─────────────────────────────────────────────────────────────────┐
│                      VIDEO INGESTION WORKFLOW                    │
└─────────────────────────────────────────────────────────────────┘

1. INPUT
   │
   └─► User provides YouTube URL
        │
        ▼
   ┌─────────────────────────┐
   │  Extract Video ID       │  ← Parse URL pattern
   │  (e.g., dQw4w9WgXcQ)   │
   └───────────┬─────────────┘
               │
               ▼
2. EXTRACTION
   │
   ├─► Fetch Video Metadata
   │    │
   │    └─► YouTube API Request → Get video title
   │
   └─► Fetch Transcript
        │
        ├─► Try: English transcript
        ├─► Fallback: Other languages (hi, es, fr, de, etc.)
        ├─► Fallback: Auto-generated transcripts
        └─► Returns: List of {text, start, duration}
               │
               ▼
   ┌─────────────────────────────────────────────┐
   │  Raw Transcript Data                        │
   │  [                                          │
   │    {text: "Hello...", start: 0, duration: 3}│
   │    {text: "World...", start: 3, duration: 2}│
   │    ...                                       │
   │  ]                                           │
   └───────────────────┬─────────────────────────┘
                       │
                       ▼
3. TRANSFORMATION
   │
   └─► Intelligent Chunking (30-second windows)
        │
        ├─► Combine sequential transcript segments
        ├─► Preserve temporal context
        ├─► Create metadata (video_id, title, timestamp, URL)
        └─► Generate unique IDs
               │
               ▼
   ┌─────────────────────────────────────────────┐
   │  Text Chunks + Metadata                     │
   │  [                                          │
   │    {text: "Chunk 1...",                     │
   │     metadata: {video_id, start_time, url}}  │
   │    ...                                       │
   │  ]                                           │
   └───────────────────┬─────────────────────────┘
                       │
                       ▼
4. EMBEDDING GENERATION
   │
   └─► Sentence Transformer (all-MiniLM-L6-v2)
        │
        ├─► Convert each chunk to 384-dim vector
        ├─► Semantic representation of content
        └─► Batch processing for efficiency
               │
               ▼
   ┌─────────────────────────────────────────────┐
   │  Vector Embeddings                          │
   │  [[0.23, -0.11, 0.45, ...],  ← 384 dims    │
   │   [0.12, 0.33, -0.21, ...],                 │
   │   ...]                                       │
   └───────────────────┬─────────────────────────┘
                       │
                       ▼
5. STORAGE
   │
   └─► ChromaDB Vector Database
        │
        ├─► Store embeddings
        ├─► Store original text chunks
        ├─► Store metadata (for filtering/display)
        └─► Index for fast similarity search
               │
               ▼
   ┌─────────────────────────────────────────────┐
   │  ChromaDB Collection: youtube_transcripts   │
   │  Ready for semantic search queries          │
   └─────────────────────────────────────────────┘
```

### Search Workflow

```
┌─────────────────────────────────────────────────────────────────┐
│                       SEARCH WORKFLOW                            │
└─────────────────────────────────────────────────────────────────┘

1. USER QUERY
   │
   └─► Natural language query (e.g., "machine learning tutorials")
        │
        ▼
2. QUERY EMBEDDING
   │
   └─► Sentence Transformer Model
        │
        └─► Convert query to 384-dim vector [0.15, -0.32, ...]
               │
               ▼
3. SIMILARITY SEARCH
   │
   └─► ChromaDB Vector Search
        │
        ├─► Compute cosine similarity with all stored vectors
        ├─► Rank by similarity score
        ├─► Apply filters (optional: video_id filter)
        └─► Return top 20 results
               │
               ▼
4. RESULTS DISPLAY
   │
   └─► Streamlit UI
        │
        ├─► Show ranked segments
        ├─► Display similarity scores
        ├─► Provide YouTube links with timestamps
        └─► Enable direct video navigation
```

## License

MIT License - see LICENSE file for details.

---

Made by Nancy
