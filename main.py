from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response
from pydantic import BaseModel
from typing import List, Optional
import asyncio
import httpx
import time
from datetime import datetime, timedelta
import json
import os
from dotenv import load_dotenv

load_dotenv()

app = FastAPI(title="HLS Live Audio Server", version="1.0.0")

# CORS middleware for React Native
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # In production, specify your React Native app's origin
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Configuration
API_URL = os.getenv("API_URL", "http://54.225.45.233:8000/api/v1/db/segments/latest/aryan")
SEGMENT_FETCH_LIMIT = int(os.getenv("SEGMENT_FETCH_LIMIT", "20"))

# Global state for segment management
segments_cache = []
playlist_version = 1
stream_active = False

class Segment(BaseModel):
    segment_number: int
    duration_seconds: float
    s3_url: str
    quality_levels: Optional[List[int]] = None

class SegmentResponse(BaseModel):
    segments: List[Segment]
    total_count: int
    latest_segment: Optional[int] = None

async def fetch_segments_from_api() -> List[Segment]:
    """Fetch segments from the external API"""
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.get(f"{API_URL}?limit={SEGMENT_FETCH_LIMIT}")
            response.raise_for_status()
            data = response.json()
            
            if data.get("segments"):
                return [Segment(**segment) for segment in data["segments"]]
            return []
    except Exception as e:
        print(f"Error fetching segments: {e}")
        return []

def generate_hls_playlist(segments: List[Segment], is_live: bool = True) -> str:
    """
    Generate HLS playlist following RFC 8216 specification
    For live streams, use EVENT playlist type without EXT-X-ENDLIST
    Use individual segments with proper durations for smooth playback
    """
    if not segments:
        return "#EXTM3U\n#EXT-X-VERSION:3\n"
    
    # Sort segments by segment number
    sorted_segments = sorted(segments, key=lambda x: x.segment_number)
    
    playlist = "#EXTM3U\n"
    playlist += "#EXT-X-VERSION:3\n"  # Use version 3 for better compatibility
    playlist += f"#EXT-X-TARGETDURATION:2\n"  # 2 seconds target duration
    playlist += f"#EXT-X-MEDIA-SEQUENCE:{sorted_segments[0].segment_number}\n"
    
    # Try without EVENT type for better iOS compatibility
    # if is_live:
    #     playlist += "#EXT-X-PLAYLIST-TYPE:EVENT\n"
    #     # NO EXT-X-ENDLIST for live streams - this tells the player to keep fetching
    
    # Add individual segments with their actual durations
    for segment in sorted_segments:
        playlist += f"#EXTINF:{segment.duration_seconds:.3f},\n"
        playlist += f"{segment.s3_url}\n"
    
    # Add a comment to help with debugging
    playlist += f"# Generated at {datetime.now().isoformat()}\n"
    
    return playlist

@app.get("/")
async def root():
    return {"message": "HLS Live Audio Server", "version": "1.0.0"}

@app.get("/live/stream.m3u8", response_class=Response)
async def get_hls_playlist():
    """
    Serve HLS playlist for live streaming
    This endpoint follows RFC 8216 for EVENT playlists
    Continuously fetch new segments to keep the stream alive
    """
    global segments_cache, playlist_version
    
    # If we have segments, try to fetch new ones to keep the stream alive
    if segments_cache:
        try:
            new_segments = await fetch_segments_from_api()
            if new_segments:
                # Check if we have newer segments
                latest_cached = max(seg.segment_number for seg in segments_cache)
                latest_new = max(seg.segment_number for seg in new_segments)
                
                if latest_new > latest_cached:
                    segments_cache = new_segments
                    playlist_version += 1
                    print(f"Auto-updated playlist with {len(new_segments)} segments (version {playlist_version})")
        except Exception as e:
            print(f"Auto-fetch error: {e}")
            # Continue with cached segments if fetch fails
    
    # Generate playlist from cached segments
    playlist_content = generate_hls_playlist(segments_cache, is_live=True)
    
    return Response(
        content=playlist_content,
        media_type="application/vnd.apple.mpegurl",
        headers={
            "Cache-Control": "no-cache, no-store, must-revalidate",
            "Pragma": "no-cache",
            "Expires": "0",
            "Access-Control-Allow-Origin": "*",
            "Access-Control-Allow-Methods": "GET",
            "Access-Control-Allow-Headers": "*",
        }
    )

@app.get("/api/segments", response_model=SegmentResponse)
async def get_segments():
    """Get current segments data (for debugging/monitoring)"""
    global segments_cache
    
    latest_segment = None
    if segments_cache:
        latest_segment = max(segment.segment_number for segment in segments_cache)
    
    return SegmentResponse(
        segments=segments_cache,
        total_count=len(segments_cache),
        latest_segment=latest_segment
    )

@app.get("/api/health")
async def health_check():
    """Health check endpoint"""
    return {
        "status": "healthy",
        "timestamp": datetime.now().isoformat(),
        "cached_segments": len(segments_cache),
        "playlist_version": playlist_version
    }

@app.post("/api/start-generation")
async def start_playlist_generation():
    """Manually trigger playlist generation and fetch new segments"""
    global segments_cache, playlist_version, stream_active
    
    try:
        print("Play button pressed - fetching new segments")
        
        # Fetch new segments immediately when play button is pressed
        new_segments = await fetch_segments_from_api()
        if new_segments:
            segments_cache = new_segments
            playlist_version += 1
            stream_active = True  # Mark stream as active
            print(f"Play button: Updated with {len(new_segments)} segments (version {playlist_version})")
            
            return {
                "status": "success",
                "message": "Playlist generation started with fresh segments",
                "timestamp": datetime.now().isoformat(),
                "cached_segments": len(segments_cache),
                "playlist_version": playlist_version,
                "latest_segment": max(seg.segment_number for seg in new_segments) if new_segments else None
            }
        else:
            return {
                "status": "warning",
                "message": "No new segments available",
                "timestamp": datetime.now().isoformat(),
                "cached_segments": len(segments_cache),
                "playlist_version": playlist_version
            }
    except Exception as e:
        print(f"Play button generation error: {e}")
        return {
            "status": "error",
            "message": f"Failed to generate playlist: {str(e)}",
            "timestamp": datetime.now().isoformat(),
            "cached_segments": len(segments_cache),
            "playlist_version": playlist_version
        }

# Background task to keep stream alive when active
async def keep_stream_alive():
    """Background task to continuously fetch new segments when stream is active"""
    global segments_cache, playlist_version, stream_active
    
    while True:
        if stream_active and segments_cache:
            try:
                new_segments = await fetch_segments_from_api()
                if new_segments:
                    # Check if we have newer segments
                    latest_cached = max(seg.segment_number for seg in segments_cache)
                    latest_new = max(seg.segment_number for seg in new_segments)
                    
                    if latest_new > latest_cached:
                        segments_cache = new_segments
                        playlist_version += 1
                        print(f"Stream alive: Updated with {len(new_segments)} segments (version {playlist_version})")
            except Exception as e:
                print(f"Stream alive fetch error: {e}")
        
        # Wait 3 seconds before next check (slightly longer than segment duration)
        await asyncio.sleep(3)

@app.on_event("startup")
async def startup_event():
    """Initialize the application"""
    print("Starting HLS Live Audio Server...")
    print("Server ready - segments will be fetched when play button is pressed")
    
    # Start background task to keep stream alive
    asyncio.create_task(keep_stream_alive())
    print("Stream keep-alive task started")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8001)
