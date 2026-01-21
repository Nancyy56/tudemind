import streamlit as st
import chromadb
from sentence_transformers import SentenceTransformer
import os
import subprocess
import re

# --- PAGE CONFIG ---
st.set_page_config(page_title="TubeMind - Video Search", page_icon="🎥", layout="wide")

# --- HEADER ---
st.title("🎥 TubeMind: AI-Powered Video Search")
st.markdown(
    "Process YouTube videos and search through transcripts using natural language queries"
)


# --- CACHED RESOURCE LOADING ---
@st.cache_resource
def load_model():
    """Load the AI model with caching"""
    return SentenceTransformer("all-MiniLM-L6-v2")


def get_collection():
    """Get collection instance - reload on each call to ensure fresh data"""
    db_path = os.path.join(os.path.dirname(__file__), "video_db")
    chroma_client = chromadb.PersistentClient(path=db_path)
    try:
        collection = chroma_client.get_collection(name="youtube_transcripts")
    except Exception:
        collection = chroma_client.get_or_create_collection(name="youtube_transcripts")
    return collection


# Global variables for loaded resources
model = None


def load_resources():
    global model
    if model is None:
        try:
            with st.spinner("Loading AI model..."):
                model = load_model()
            st.success("✅ AI Model loaded successfully")
        except Exception as e:
            st.error(f"❌ Failed to load AI model: {e}")
            return False
    return True


# --- VIDEO ID EXTRACTION ---
def extract_video_id(url):
    """Extract video ID from YouTube URL"""
    patterns = [
        r"(?:youtube\.com\/watch\?v=|youtu\.be\/|youtube\.com\/embed\/)([a-zA-Z0-9_-]{11})",
        r"youtube\.com\/v\/([a-zA-Z0-9_-]{11})",
    ]

    for pattern in patterns:
        match = re.search(pattern, url)
        if match:
            return match.group(1)
    return None


# --- VIDEO PROCESSING ---
def process_video(video_id):
    """Process a YouTube video and add it to the database"""
    try:
        # Get the project root directory dynamically
        project_root = os.path.dirname(os.path.abspath(__file__))
        ingest_script = os.path.join(project_root, "scripts", "ingest.py")
        
        # Get the Python executable from the virtual environment
        python_executable = os.sys.executable
        
        # Run the ingest script with the video ID using the correct Python environment
        result = subprocess.run(
            [python_executable, ingest_script, video_id],
            capture_output=True,
            text=True,
            cwd=project_root,
        )

        if result.returncode == 0:
            return True, "Video processed successfully!"
        else:
            error_msg = result.stderr if result.stderr else result.stdout
            return False, f"Processing failed:\n{error_msg}"
    except Exception as e:
        return False, f"Error: {str(e)}"


# --- SEARCH FUNCTION ---
def search_transcripts(query, n_results=5, video_id_filter=None):
    """Search transcripts with optional video ID filtering"""
    if model is None:
        return {"documents": [], "metadatas": [], "distances": []}

    collection = get_collection()
    
    try:
        # Generate embedding for the query
        query_embedding = model.encode([query])[0].tolist()

        if video_id_filter:
            # When filtering by video, get more results and filter manually
            # This is more reliable than ChromaDB's where clause
            results = collection.query(
                query_embeddings=[query_embedding],
                n_results=500,  # Get many results to ensure we find matches in the target video
                include=["documents", "metadatas", "distances"],
            )

            # Manually filter results by video ID
            filtered_docs = []
            filtered_metadatas = []
            filtered_distances = []

            if results and results.get("documents") and results["documents"][0]:
                for doc, metadata, distance in zip(
                    results["documents"][0], 
                    results["metadatas"][0], 
                    results["distances"][0]
                ):
                    if metadata.get("video_id") == video_id_filter:
                        filtered_docs.append(doc)
                        filtered_metadatas.append(metadata)
                        filtered_distances.append(distance)
                        
                        # Stop after finding 20 results
                        if len(filtered_docs) >= 20:
                            break

            return {
                "documents": [filtered_docs],
                "metadatas": [filtered_metadatas],
                "distances": [filtered_distances],
            }
        else:
            # Search across all videos
            results = collection.query(
                query_embeddings=[query_embedding],
                n_results=20,
                include=["documents", "metadatas", "distances"],
            )
            return results if results else {"documents": [], "metadatas": [], "distances": []}
            
    except Exception as e:
        st.error(f"Search error: {str(e)}")
        return {"documents": [], "metadatas": [], "distances": []}


# --- GET PROCESSED VIDEOS ---
def get_processed_videos():
    """Get list of processed video IDs with titles"""
    collection = get_collection()

    try:
        import requests
        import re
        
        # Get all documents to extract unique video IDs and titles
        results = collection.get(include=["metadatas"])
        videos = {}  # {video_id: title}
        
        for metadata in results["metadatas"]:
            if "video_id" in metadata:
                video_id = metadata["video_id"]
                
                # Skip if already processed
                if video_id in videos:
                    continue
                
                # Try to get title from metadata first
                video_title = metadata.get("video_title")
                
                # If no title in metadata or it's a default, try to fetch from YouTube
                if not video_title or video_title.startswith("Video "):
                    try:
                        with st.spinner(f"Fetching title for {video_id[:8]}..."):
                            url = f"https://www.youtube.com/watch?v={video_id}"
                            headers = {
                                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
                            }
                            response = requests.get(url, headers=headers, timeout=5)
                            
                            if response.status_code == 200:
                                # Try multiple patterns to extract title
                                patterns = [
                                    r'"title":{"simpleText":"([^"]+)"',
                                    r'<meta name="title" content="([^"]+)"',
                                    r'<title>([^<]+)</title>',
                                ]
                                
                                for pattern in patterns:
                                    match = re.search(pattern, response.text)
                                    if match:
                                        extracted_title = match.group(1).strip()
                                        # Clean up YouTube's added " - YouTube" suffix
                                        if " - YouTube" in extracted_title:
                                            extracted_title = extracted_title.replace(" - YouTube", "")
                                        if extracted_title and not extracted_title.startswith("Video"):
                                            video_title = extracted_title
                                            break
                    except Exception as fetch_err:
                        pass
                
                # Final fallback if still no title
                if not video_title or video_title.startswith("Video"):
                    video_title = f"Video {video_id}"
                
                videos[video_id] = video_title
        
        return videos
    except Exception as e:
        st.sidebar.error(f"Error fetching videos: {str(e)[:50]}")
        return {}


# --- MAIN UI ---
st.markdown("---")

# Create tabs for different functionalities
tab1, tab2 = st.tabs(["🎬 Process New Video", "🔍 Search Videos"])

with tab1:
    st.header("Process a New YouTube Video")

    # Video URL input
    video_url = st.text_input(
        "Enter YouTube Video URL:",
        placeholder="https://www.youtube.com/watch?v=VIDEO_ID",
        help="Paste the full YouTube video URL you want to process",
    )

    # Process button
    if st.button("🚀 Process Video", type="primary"):
        if video_url.strip():
            # Load resources if not already loaded
            if not load_resources():
                st.error("Cannot process video - resources failed to load")
            else:
                video_id = extract_video_id(video_url.strip())
                if video_id:
                    st.info(f"Extracted Video ID: {video_id}")

                    with st.spinner(
                        "Processing video transcript... This may take a few minutes."
                    ):
                        success, message = process_video(video_id)

                    if success:
                        st.success(message)
                        st.rerun()  # Refresh to update the database stats
                    else:
                        st.error(message)
                else:
                    st.error("Invalid YouTube URL. Please check the format.")
        else:
            st.warning("Please enter a YouTube URL.")

with tab2:
    st.header("Search Through Processed Videos")
    
    # Add refresh button to reload database
    col1, col2 = st.columns([0.9, 0.1])
    with col2:
        if st.button("🔄 Refresh", help="Reload database to see newly processed videos"):
            st.rerun()

    # Load resources if not already loaded
    if not load_resources():
        st.error("Cannot search - resources failed to load")
    else:
        # Get available videos
        processed_videos = get_processed_videos()

        if processed_videos:
            # Create display options with video titles
            video_options = ["All Videos"]
            video_mapping = {"All Videos": None}
            
            for video_id, title in sorted(processed_videos.items()):
                display_text = f"{title} ({video_id[:8]}...)"
                video_options.append(display_text)
                video_mapping[display_text] = video_id
            
            # Video selection
            selected_video = st.selectbox(
                "Select a video to search in (or leave empty to search all):",
                video_options,
                help="Choose a specific video or search across all processed videos",
            )

            video_id_filter = video_mapping[selected_video]

            # Search input
            query = st.text_input(
                "Enter your search query:",
                placeholder="e.g., 'How does machine learning work?'",
                help="Search through video transcripts using natural language",
                key="search_query",
            )

            # Search button
            if st.button("🔍 Search", type="primary"):
                if query.strip():
                    with st.spinner("Searching transcripts..."):
                        results = search_transcripts(
                            query.strip(), n_results=10, video_id_filter=video_id_filter
                        )

                    if results and results.get("documents") and len(results["documents"][0]) > 0:
                        video_filter_text = (
                            f" in {selected_video}"
                            if video_id_filter
                            else " across all videos"
                        )
                        st.success(
                            f"Found {len(results['documents'][0])} relevant segments{video_filter_text}"
                        )

                        # Display results
                        for i, (doc, metadata, distance) in enumerate(
                            zip(
                                results["documents"][0],
                                results["metadatas"][0],
                                results["distances"][0],
                            )
                        ):
                            with st.expander(
                                f"📺 Segment {i+1} (Relevance: {1-distance:.3f})",
                                expanded=i == 0,
                            ):
                                # Video info
                                video_id = metadata.get("video_id", "Unknown")
                                start_time = metadata.get("start_time", 0)
                                url = metadata.get(
                                    "url",
                                    f"https://www.youtube.com/watch?v={video_id}&t={int(start_time)}s",
                                )

                                col1, col2 = st.columns([3, 1])
                                with col1:
                                    st.markdown(f"**Video ID:** {video_id}")
                                    st.markdown(f"**Timestamp:** {start_time}s")
                                with col2:
                                    st.markdown(f"[🎬 Watch Video]({url})")

                                st.markdown("---")
                                st.markdown("**Transcript:**")
                                st.info(doc)

                    else:
                        st.warning(
                            "No results found. Try a different search query or video selection."
                        )
                else:
                    st.info("Enter a search query to get started!")
        else:
            st.info(
                "No videos processed yet. Go to the 'Process New Video' tab to add your first video!"
            )

# --- SIDEBAR INFO ---
st.sidebar.markdown("## 📊 Database Stats")

# Load resources before showing stats
load_resources()

try:
    collection = get_collection()
    total_docs = collection.count()
    processed_videos = get_processed_videos()
    st.sidebar.success(f"📚 Total segments: {total_docs}")
    st.sidebar.success(f"🎬 Processed videos: {len(processed_videos)}")
    if processed_videos:
        st.sidebar.markdown("**Processed Videos:**")
        for vid, title in sorted(processed_videos.items()):
            # Clean display - show full title, truncate if needed
            display_title = title if len(title) <= 35 else title[:32] + "..."
            st.sidebar.markdown(f"📹 {display_title}")
except Exception as e:
    st.sidebar.info("Database not loaded yet")

st.sidebar.markdown("## 🔧 How it works")
st.sidebar.markdown(
    """
1. **Process Videos**: Extract transcripts from YouTube
2. **AI Embeddings**: Convert text to semantic vectors
3. **Smart Search**: Find relevant content by meaning
4. **Instant Results**: Get video segments with timestamps
"""
)

st.sidebar.markdown("## 🎯 Tips")
st.sidebar.markdown(
    """
- Process videos first, then search
- Use natural language queries
- Filter by video for targeted results
- Check timestamps to jump to relevant parts
"""
)

# --- FOOTER ---
st.markdown("---")
st.markdown("*Built with Streamlit, ChromaDB, and Sentence Transformers*")
