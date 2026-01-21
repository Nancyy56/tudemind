import chromadb

# 1. Connect to the Database
chroma_client = chromadb.PersistentClient(path="./video_db")
collection = chroma_client.get_collection(name="youtube_transcripts")

# 2. Get User Query
print("\n--- TubeMind Search ---")
query = input("What are you looking for? (e.g., 'how does useEffect work'): ")

# 3. Search the Database
# ChromaDB handles the vector comparison automatically
results = collection.query(
    query_texts=[query],
    n_results=3  # Return the top 3 best matches
)

# 4. Show Results
print("\n--- Results ---")
for i in range(len(results['documents'][0])):
    text = results['documents'][0][i]
    meta = results['metadatas'][0][i]
    score = results['distances'][0][i] # Lower score = better match
    
    print(f"Timestamp: {int(meta['start_time'])}s")
    print(f"Content: ...{text}...")
    print(f"Link: {meta['url']}")
    print("-------------------------------")
