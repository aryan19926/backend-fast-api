#!/usr/bin/env python3
"""
Startup script for HLS Live Audio Server
"""
import uvicorn
import os
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

if __name__ == "__main__":
    host = os.getenv("HOST", "0.0.0.0")
    port = int(os.getenv("PORT", "8001"))
    
    print(f"Starting HLS Live Audio Server on {host}:{port}")
    print(f"HLS Playlist URL: http://{host}:{port}/live/stream.m3u8")
    print(f"Health Check URL: http://{host}:{port}/api/health")
    print("Press Ctrl+C to stop the server")
    
    uvicorn.run(
        "main:app",
        host=host,
        port=port,
        reload=True,  # Enable auto-reload for development
        log_level="info"
    )
