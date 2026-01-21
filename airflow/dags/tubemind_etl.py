from airflow import DAG
from airflow.providers.standard.operators.python import PythonOperator
from datetime import datetime, timedelta
import chromadb
from sentence_transformers import SentenceTransformer
import os


# --- THE ETL LOGIC (Wrapped in a function) ---
def run_ingest_process():
    print("🚀 Starting TubeMind ETL Job...")

    # 1. Setup
    # Note: In Airflow, we use absolute paths to be safe
    db_path = os.path.expanduser("~/tudemind/video_db")

    print(f"Connecting to DB at: {db_path}")
    model = SentenceTransformer("all-MiniLM-L6-v2")
    chroma_client = chromadb.PersistentClient(path=db_path)
    collection = chroma_client.get_or_create_collection(name="youtube_transcripts")

    # 2. Mock Data (The "New Video" simulated)
    # In a real job, this part would call the YouTube API
    video_id = "SqcY0GlETPk"
    print(f"Processing Video: {video_id}")

    raw_transcript = [
        {
            "start": 0.0,
            "duration": 5.0,
            "text": "React is a JavaScript library for building user interfaces.",
        },
        {
            "start": 29.0,
            "duration": 5.0,
            "text": "React solves this with the Virtual DOM. It keeps a lightweight copy.",
        },
        {
            "start": 40.0,
            "duration": 5.0,
            "text": "This process is called Reconciliation. It makes React incredibly fast.",
        },
        {
            "start": 50.0,
            "duration": 6.0,
            "text": "You can use Hooks like useState to manage data and useEffect for API calls.",
        },
    ]

    # 3. Transform & Load
    ids = []
    documents = []
    metadatas = []

    for item in raw_transcript:
        # Create a unique ID based on time so we don't duplicate
        unique_id = f"{video_id}_{item['start']}"

        # Check if exists (Simple Idempotency)
        existing = collection.get(ids=[unique_id])
        if len(existing["ids"]) > 0:
            print(f"Skipping {unique_id} (Already exists)")
            continue

        ids.append(unique_id)
        documents.append(item["text"])
        metadatas.append(
            {
                "video_id": video_id,
                "start_time": item["start"],
                "url": f"https://www.youtube.com/watch?v={video_id}&t={int(item['start'])}s",
            }
        )

    if documents:
        print(f"Inserting {len(documents)} new chunks...")
        collection.add(ids=ids, documents=documents, metadatas=metadatas)
        print("✅ Data Inserted Successfully")
    else:
        print("⚠️ No new data to insert.")


# --- THE AIRFLOW DAG DEFINITION ---
default_args = {
    "owner": "admin",
    "retries": 1,
    "retry_delay": timedelta(minutes=5),
}

with DAG(
    dag_id="tubemind_daily_ingest",
    default_args=default_args,
    description="A pipeline to ingest YouTube transcripts into Vector DB",
    start_date=datetime(2023, 1, 1),  # Start date in the past so it runs immediately
    schedule="@daily",  # Run once a day (updated for Airflow 3.x)
    catchup=False,  # Don't run for past dates
) as dag:

    # Define the Task
    ingest_task = PythonOperator(
        task_id="ingest_video_data", python_callable=run_ingest_process
    )

    # If we had multiple steps, we would set dependencies here
    # extract_task >> transform_task >> load_task
    ingest_task
