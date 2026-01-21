from youtube_transcript_api import YouTubeTranscriptApi

print("Testing Library Version...")

# Check if the correct methods exist now
if hasattr(YouTubeTranscriptApi, "list_transcripts"):
    print("✅ SUCCESS: 'list_transcripts' found!")

    # Try fetching real data
    try:
        # React in 100 Seconds video ID
        t = YouTubeTranscriptApi.get_transcript("SqcY0GlETPk")
        print(f"✅ SUCCESS: Fetched {len(t)} lines of text.")
    except Exception as e:
        print(f"⚠️ Warning: Method exists but fetch failed: {e}")
else:
    print("❌ FAILURE: Still seeing the old/broken version.")
    print(f"Attributes found: {dir(YouTubeTranscriptApi)}")
