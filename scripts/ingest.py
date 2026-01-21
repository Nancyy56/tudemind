import chromadb
from youtube_transcript_api import YouTubeTranscriptApi
from sentence_transformers import SentenceTransformer
import sys
import os
import requests
from urllib.parse import urljoin
import json
import re

# --- CONFIGURATION ---
if len(sys.argv) < 2:
    print("Usage: python ingest.py <VIDEO_ID>")
    print("Example: python ingest.py SqcY0GlETPk")
    sys.exit(1)

VIDEO_ID = sys.argv[1]

# Function to get video title
def get_video_title(video_id):
    """Fetch video title from YouTube"""
    try:
        url = f"https://www.youtube.com/watch?v={video_id}"
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
        }
        response = requests.get(url, headers=headers, timeout=5)
        
        if response.status_code == 200:
            # Extract title from the page
            match = re.search(r'"title":{"simpleText":"([^"]*)"', response.text)
            if match:
                return match.group(1)
            
            # Fallback: try another pattern
            match = re.search(r'<meta name="title" content="([^"]*)"', response.text)
            if match:
                return match.group(1)
        
        return f"Video {video_id[:8]}..."
    except Exception as e:
        print(f"⚠️  Could not fetch title: {e}")
        return f"Video {video_id[:8]}..."

# 1. SETUP
print("Loading AI model...")
model = SentenceTransformer("all-MiniLM-L6-v2")

# Get video title
print(f"Fetching video title for {VIDEO_ID}...")
video_title = get_video_title(VIDEO_ID)
print(f"✅ Video title: {video_title}")

# Use absolute path to video_db
script_dir = os.path.dirname(os.path.abspath(__file__))
video_db_path = os.path.join(script_dir, "..", "video_db")
chroma_client = chromadb.PersistentClient(path=video_db_path)
collection = chroma_client.get_or_create_collection(name="youtube_transcripts")

# Check if video is already processed
try:
    existing_results = collection.get(where={"video_id": {"$eq": VIDEO_ID}})
    if existing_results and existing_results["documents"]:
        print(f"⚠️  Video {VIDEO_ID} is already processed. Skipping...")
        print(f"Found {len(existing_results['documents'])} existing segments.")
        sys.exit(0)
except Exception as check_error:
    print(f"Note: Could not check existing videos: {check_error}")
    pass  # Collection might be empty or query might fail

# 2. EXTRACT
print(f"Extracting transcript for {VIDEO_ID}...")
transcript = []

try:
    # Create API instance
    api = YouTubeTranscriptApi()
    
    # Try to fetch with language priority
    try:
        # Try English first
        transcript = api.fetch(VIDEO_ID, languages=['en'])
        print(f"✅ Found English transcript")
    except Exception as en_error:
        print(f"English not available: {str(en_error)[:100]}")
        print("Trying other available languages...")
        
        try:
            # Get list of available transcripts
            transcript_list = api.list(VIDEO_ID)
            
            # Try to find any manually created transcript first
            try:
                transcript = transcript_list.find_manually_created_transcript(['en', 'hi', 'es', 'fr', 'de', 'pt', 'ja', 'zh', 'ru', 'ar']).fetch()
                print(f"✅ Found manually created transcript")
            except:
                # Try auto-generated transcripts
                try:
                    transcript = transcript_list.find_generated_transcript(['en', 'hi', 'es', 'fr', 'de', 'pt', 'ja', 'zh', 'ru', 'ar']).fetch()
                    print(f"✅ Found auto-generated transcript")
                except:
                    # Just get the first available transcript
                    for trans in transcript_list:
                        try:
                            transcript = trans.fetch()
                            print(f"✅ Found transcript in {trans.language}")
                            break
                        except:
                            continue
            
            if not transcript:
                raise Exception("No transcripts available for this video")
                
        except Exception as list_error:
            print(f"Could not list transcripts: {str(list_error)[:100]}")
            # Last resort: try without any language specification
            try:
                transcript = api.fetch(VIDEO_ID)
                print(f"✅ Got transcript with default settings")
            except Exception as default_error:
                raise Exception(f"All methods failed: {default_error}")
    
    # Ensure transcript is a list
    if hasattr(transcript, '__iter__') and not isinstance(transcript, (str, dict)):
        transcript = list(transcript)
    elif isinstance(transcript, dict) and 'entries' in transcript:
        transcript = transcript['entries']
    elif not isinstance(transcript, list):
        print(f"Warning: transcript type is {type(transcript)}, attempting to convert...")
        transcript = []
        
except Exception as e:
    print(f"\n❌ EXTRACTION FAILED: {e}")
    import traceback
    traceback.print_exc()
    sys.exit(1)

# Verify we actually got a list of data
if not transcript or not isinstance(transcript, list):
    print("❌ Error: Extracted data is not a valid list.")
    sys.exit(1)

# 3. TRANSFORM: Chunking (30-second windows)
print(f"Successfully extracted {len(transcript)} lines. Chunking...")
chunks = []
metadatas = []
ids = []

current_chunk = ""
start_time = 0
chunk_duration = 0
target_duration = 30

for item in transcript:
    # Handle FetchedTranscriptSnippet objects or dicts
    try:
        # Try to access as object attributes first
        if hasattr(item, 'text') and hasattr(item, 'duration'):
            text = item.text
            duration = item.duration
            start = item.start
        # Fall back to dict access
        elif isinstance(item, dict) and "text" in item and "duration" in item:
            text = item["text"]
            duration = item["duration"]
            start = item["start"]
        else:
            # Skip items that don't have required fields
            continue

        if current_chunk == "":
            start_time = start

        current_chunk += text + " "
        chunk_duration += duration

        if chunk_duration >= target_duration:
            chunks.append(current_chunk.strip())
            metadatas.append(
                {
                    "video_id": VIDEO_ID,
                    "video_title": video_title,
                    "start_time": start_time,
                    "url": f"https://www.youtube.com/watch?v={VIDEO_ID}&t={int(start_time)}s",
                }
            )
            ids.append(f"{VIDEO_ID}_{int(start_time)}")
            current_chunk = ""
            chunk_duration = 0
    except Exception as e:
        print(f"Warning: Could not process item: {e}")
        continue

# Don't forget the last chunk
if current_chunk.strip():
    chunks.append(current_chunk.strip())
    metadatas.append(
        {
            "video_id": VIDEO_ID,
            "video_title": video_title,
            "start_time": start_time,
            "url": f"https://www.youtube.com/watch?v={VIDEO_ID}&t={int(start_time)}s",
        }
    )
    ids.append(f"{VIDEO_ID}_{int(start_time)}")

# 4. LOAD
if chunks:
    print(f"Saving {len(chunks)} chunks to Vector DB...")
    # Generate embeddings for all chunks
    embeddings = model.encode(chunks)
    # Add to collection with embeddings
    collection.add(
        documents=chunks,
        embeddings=embeddings.tolist(),
        metadatas=metadatas,
        ids=ids
    )
    print("✅ Success! Video data stored.")
    sys.exit(0)
else:
    print("❌ No data extracted.")
    sys.exit(1)


