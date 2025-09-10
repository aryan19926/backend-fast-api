# HLS Live Audio Server

A FastAPI-based server that provides gapless HLS live streaming following RFC 8216 specifications.

## Features

- **RFC 8216 Compliant**: Uses EVENT playlist type for true live streaming
- **Gapless Playback**: No gaps between segments through proper HLS protocol
- **Low Latency**: 2-second target duration for minimal delay
- **CORS Support**: Configured for React Native clients
- **Background Fetching**: Continuously updates segments in the background
- **Health Monitoring**: Built-in health checks and segment monitoring

## Quick Start

1. **Install Dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

2. **Configure Environment** (optional):
   ```bash
   cp .env.example .env
   # Edit .env with your settings
   ```

3. **Run the Server**:
   ```bash
   python main.py
   ```

   Or with uvicorn directly:
   ```bash
   uvicorn main:app --host 0.0.0.0 --port 8001 --reload
   ```

## API Endpoints

### HLS Playlist
- **GET** `/live/stream.m3u8` - Main HLS playlist for live streaming
  - Returns RFC 8216 compliant EVENT playlist
  - No caching headers for live updates
  - Automatically updates with new segments

### Monitoring
- **GET** `/api/segments` - Get current segments data
- **GET** `/api/health` - Health check and server status
- **GET** `/` - Basic server info

## HLS Playlist Format

The server generates playlists in this format:

```
#EXTM3U
#EXT-X-VERSION:6
#EXT-X-TARGETDURATION:2
#EXT-X-MEDIA-SEQUENCE:123
#EXT-X-PLAYLIST-TYPE:EVENT
#EXTINF:2.000,
segment-123.ts
#EXTINF:2.000,
segment-124.ts
# NO EXT-X-ENDLIST for live streams
```

## Key Features for Gapless Streaming

1. **EVENT Playlist Type**: Allows appending segments without removing them
2. **No EXT-X-ENDLIST**: Tells players the stream is still live
3. **Proper Media Sequence**: Maintains segment ordering
4. **Low Target Duration**: 2-second segments for minimal latency
5. **No Caching**: Playlist updates are immediately available

## React Native Integration

Update your React Native client to use the HLS endpoint:

```typescript
const HLS_URL = 'http://your-server:8001/live/stream.m3u8';

const player = useVideoPlayer(HLS_URL, (p) => {
    // Player configuration
    p.staysActiveInBackground = true;
    p.showNowPlayingNotification = true;
    // No need for manual playlist updates!
});
```

## Configuration

Environment variables:

- `API_URL`: External API endpoint for segments
- `SEGMENT_FETCH_LIMIT`: Number of segments to fetch
- `TARGET_DURATION`: HLS target duration in seconds
- `PLAYLIST_CACHE_DURATION`: How often to update playlist

## Architecture

```
External API → FastAPI Server → HLS Playlist → React Native Player
     ↓              ↓              ↓              ↓
  Segments    Background Fetch  RFC 8216    Automatic
  Database    & Caching        EVENT        Reloading
```

The server acts as a proxy that:
1. Fetches segments from your external API
2. Generates RFC 8216 compliant HLS playlists
3. Serves them with proper headers for live streaming
4. Updates automatically in the background

This eliminates the need for client-side playlist manipulation and provides true gapless streaming.
