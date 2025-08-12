# ThinkerBell Search Frontend

Custom HTML frontend that integrates with the Thinkerbell FastAPI backend for semantic search.

## Features

✅ **Custom HTML Interface** - No Streamlit dependency  
✅ **Thinkerbell Design** - Maintains the existing visual styling  
✅ **FastAPI Integration** - Served directly from `/` route  
✅ **Live Search** - Real-time API calls to `/search` endpoint  
✅ **Health Monitoring** - Auto-refreshing service status  
✅ **CORS Enabled** - Frontend can call backend APIs  
✅ **Responsive Design** - Works on desktop and mobile  

## Quick Start

### 1. Start the Backend

```bash
# From the Thinkerbell repository root
uvicorn service.search_api:app --reload --port 8000
```

### 2. Open Frontend

Navigate to: **http://localhost:8000/**

The HTML frontend will be served directly by FastAPI.

## Frontend Structure

```
frontend/
├── index.html          # Main search interface
└── README.md          # This file
```

## API Integration

The frontend JavaScript makes the following API calls:

### Health Check (Auto-refreshing)
```javascript
fetch('/health')
  .then(response => response.json())
  .then(data => updateStatusBar(data))
```

### Search Request
```javascript
fetch('/search', {
  method: 'POST',
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify({
    text: "query string",
    k: 5,
    filters: { template: "optional" }
  })
})
```

## UI Components

### 🎯 Status Bar
- Service status (Online/Degraded/Offline)
- Index sizes (Main and BONES)
- Device information (CUDA/CPU)
- Auto-updates every 30 seconds

### 🔍 Search Form
- **Query Text**: Multi-line text area for search queries
- **Results Count (k)**: Number of results to return (1-100)
- **Template Filter**: Optional dropdown to filter by template
- **efSearch**: Advanced HNSW parameter for accuracy/speed tradeoff
- **Search Button**: Submit with keyboard shortcut (Ctrl+Enter)

### 📊 Results Table
- **Rank**: Result position
- **Template**: Template/class name with badge styling
- **Score**: Visual score bar + numeric value
- **Sample ID**: Unique identifier
- **Path**: Truncated file path with tooltip

### ⏱️ Performance Info
- Search timing breakdown
- Network vs server latency
- efSearch value used
- Fallback status (Main vs BONES)

## Features

### 🎨 Visual Design
- Maintains Thinkerbell gradient background
- Clean white container with rounded corners
- Color-coded status indicators
- Responsive table layout

### ⌨️ Keyboard Shortcuts
- **Ctrl+Enter** / **Cmd+Enter**: Submit search
- **Escape**: Hide results

### 📱 Responsive Design
- Mobile-friendly form layout
- Scrollable results table
- Adaptive text sizing

### 🔄 Auto-Features
- Health status auto-refresh (30s)
- Error message auto-dismiss (5s)
- Smooth scrolling to results

## Configuration

The frontend automatically adapts to backend configuration:

- Uses relative paths (`/search`, `/health`) - no hardcoded URLs
- Respects efSearch limits from backend
- Handles template options dynamically

## Development

### Backend Changes Made

1. **Static File Mounting**:
   ```python
   app.mount("/static", StaticFiles(directory="frontend"), name="static")
   ```

2. **Root Route**:
   ```python
   @app.get("/", response_class=HTMLResponse)
   async def root():
       return HTMLResponse(content=html_content)
   ```

3. **CORS Configuration**:
   ```python
   app.add_middleware(
       CORSMiddleware,
       allow_origins=["*"],
       allow_methods=["GET", "POST", "OPTIONS"],
       allow_headers=["*"]
   )
   ```

### Testing the Integration

Use the provided test script:

```bash
# Start server in one terminal
uvicorn service.search_api:app --port 8000

# Test in another terminal
python test_server.py --wait
```

## Error Handling

The frontend handles various error conditions:

- **Service Offline**: Shows offline status in red
- **Search Failures**: Displays error messages
- **No Results**: Shows helpful "no results" message
- **Network Issues**: Graceful degradation with retry logic

## Browser Compatibility

Tested and working in:
- Chrome/Chromium
- Firefox
- Safari
- Edge

Requires modern JavaScript (ES6+) for fetch API and template literals.

## Next Steps

Once the backend is running with FAISS indices loaded:

1. Visit http://localhost:8000/
2. Enter a search query (e.g., "influencer campaign for fashion brand")
3. Adjust k value and filters as needed
4. Click Search or press Ctrl+Enter
5. View results with scores and metadata

The frontend will work even if indices aren't loaded - it will show appropriate error messages for debugging.
