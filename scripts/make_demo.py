#!/usr/bin/env python3
"""
Thinkerbell Demo Launcher
=========================

Starts the FastAPI backend with integrated HTML frontend for local development and demo.

The current Thinkerbell setup uses:
- FastAPI backend at service/search_api.py (serves API + HTML frontend)
- Custom HTML frontend served directly at http://localhost:8000/

This script launches the unified service and optionally opens the browser.
"""

import argparse
import os
import signal
import subprocess
import sys
import time
import webbrowser
from pathlib import Path


class ThinkerBellDemo:
    """Demo launcher for Thinkerbell search system."""
    
    def __init__(self, api_port=8000, open_ui=False):
        self.api_port = api_port
        self.open_ui = open_ui
        self.backend_process = None
        self.repo_root = self._get_repo_root()
        self.logs_dir = self.repo_root / "logs"
        
        # Ensure logs directory exists
        self.logs_dir.mkdir(exist_ok=True)
        
        # Setup signal handling for clean shutdown
        signal.signal(signal.SIGINT, self._signal_handler)
        signal.signal(signal.SIGTERM, self._signal_handler)
    
    def _get_repo_root(self) -> Path:
        """Dynamically determine repository root."""
        current = Path(__file__).resolve()
        
        # Look for key files that indicate repo root
        indicators = [
            "service/search_api.py",
            "frontend/index.html", 
            "thinkerbell_config.yaml",
            "config.toml"
        ]
        
        # Walk up from script location
        for parent in [current.parent.parent] + list(current.parents):
            if any((parent / indicator).exists() for indicator in indicators):
                return parent
        
        # Fallback to script's parent directory
        return current.parent.parent
    
    def _signal_handler(self, signum, frame):
        """Handle shutdown signals gracefully."""
        print(f"\n🛑 Received signal {signum}, shutting down...")
        self.stop()
        sys.exit(0)
    
    def _check_dependencies(self) -> bool:
        """Check if required files exist."""
        backend_path = self.repo_root / "service" / "search_api.py"
        frontend_path = self.repo_root / "frontend" / "index.html"
        
        missing = []
        if not backend_path.exists():
            missing.append(f"Backend: {backend_path}")
        if not frontend_path.exists():
            missing.append(f"Frontend: {frontend_path}")
        
        if missing:
            print("❌ Missing required files:")
            for item in missing:
                print(f"   {item}")
            return False
        
        return True
    
    def _start_backend(self) -> bool:
        """Start the FastAPI backend server."""
        backend_script = self.repo_root / "service" / "search_api.py"
        log_file = self.logs_dir / "backend.log"
        
        print(f"🚀 Starting backend: {backend_script}")
        print(f"📝 Backend logs: {log_file}")
        
        try:
            # Build uvicorn command
            cmd = [
                sys.executable, "-m", "uvicorn",
                "service.search_api:app",
                "--reload",
                "--port", str(self.api_port),
                "--host", "127.0.0.1"
            ]
            
            # Open log file
            with open(log_file, 'w') as log:
                log.write(f"=== Thinkerbell Backend Log - {time.strftime('%Y-%m-%d %H:%M:%S')} ===\n")
                log.flush()
                
                # Start process with logs
                self.backend_process = subprocess.Popen(
                    cmd,
                    cwd=self.repo_root,
                    stdout=log,
                    stderr=subprocess.STDOUT,
                    universal_newlines=True
                )
            
            # Wait a moment for startup
            time.sleep(2)
            
            # Check if process is still running
            if self.backend_process.poll() is None:
                print(f"✅ Backend started successfully (PID: {self.backend_process.pid})")
                return True
            else:
                print("❌ Backend failed to start")
                return False
                
        except Exception as e:
            print(f"❌ Failed to start backend: {e}")
            return False
    
    def _wait_for_backend(self, timeout=30) -> bool:
        """Wait for backend to be ready."""
        import urllib.request
        import urllib.error
        
        backend_url = f"http://127.0.0.1:{self.api_port}/health"
        print(f"⏳ Waiting for backend to be ready at {backend_url}")
        
        start_time = time.time()
        while time.time() - start_time < timeout:
            try:
                urllib.request.urlopen(backend_url, timeout=2)
                print("✅ Backend is ready!")
                return True
            except urllib.error.URLError:
                time.sleep(1)
                print(".", end="", flush=True)
        
        print(f"\n❌ Backend not ready after {timeout} seconds")
        return False
    
    def _open_browser(self):
        """Open browser to the frontend."""
        if not self.open_ui:
            return
        
        frontend_url = f"http://127.0.0.1:{self.api_port}/"
        print(f"🌐 Opening browser: {frontend_url}")
        
        try:
            webbrowser.open(frontend_url)
        except Exception as e:
            print(f"⚠️ Failed to open browser: {e}")
            print(f"   Please manually navigate to: {frontend_url}")
    
    def start(self) -> bool:
        """Start the demo environment."""
        print("🎯 Thinkerbell Demo Launcher")
        print("=" * 50)
        print(f"📁 Repository root: {self.repo_root}")
        print(f"🔧 API port: {self.api_port}")
        print(f"🌐 Open browser: {self.open_ui}")
        print()
        
        # Check dependencies
        if not self._check_dependencies():
            return False
        
        # Start backend
        if not self._start_backend():
            return False
        
        # Wait for backend to be ready
        if not self._wait_for_backend():
            self.stop()
            return False
        
        # Open browser if requested
        self._open_browser()
        
        # Print final status
        print("\n" + "=" * 50)
        print("🎯 Thinkerbell Demo Ready!")
        print(f"🔧 Backend API: http://127.0.0.1:{self.api_port}")
        print(f"🌐 Frontend UI: http://127.0.0.1:{self.api_port}/")
        print(f"📖 API Docs: http://127.0.0.1:{self.api_port}/docs")
        print(f"💾 Backend logs: {self.logs_dir}/backend.log")
        print()
        print("Press Ctrl+C to stop all services.")
        print("=" * 50)
        
        return True
    
    def stop(self):
        """Stop all running services."""
        print("\n🛑 Stopping services...")
        
        if self.backend_process:
            try:
                print(f"⏹️ Stopping backend (PID: {self.backend_process.pid})")
                
                # Try graceful shutdown first
                self.backend_process.terminate()
                
                # Wait up to 5 seconds for graceful shutdown
                try:
                    self.backend_process.wait(timeout=5)
                    print("✅ Backend stopped gracefully")
                except subprocess.TimeoutExpired:
                    print("⚠️ Force killing backend")
                    self.backend_process.kill()
                    self.backend_process.wait()
                    
            except Exception as e:
                print(f"❌ Error stopping backend: {e}")
        
        print("✅ All services stopped")
    
    def run_forever(self):
        """Run the demo until interrupted."""
        try:
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            pass  # Handled by signal handler


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(
        description="Launch Thinkerbell demo with FastAPI backend and HTML frontend",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python scripts/make_demo.py                    # Start with defaults
  python scripts/make_demo.py --open-ui          # Start and open browser
  python scripts/make_demo.py --api-port 9000    # Use custom port
  
The demo serves both API and frontend from the same port:
  - API endpoints: http://localhost:8000/search, /health
  - Frontend UI: http://localhost:8000/
  - API docs: http://localhost:8000/docs
        """
    )
    
    parser.add_argument(
        "--api-port", 
        type=int, 
        default=8000,
        help="Port for FastAPI backend (also serves frontend) [default: 8000]"
    )
    
    parser.add_argument(
        "--open-ui",
        action="store_true",
        help="Automatically open browser to frontend"
    )
    
    args = parser.parse_args()
    
    # Create and start demo
    demo = ThinkerBellDemo(
        api_port=args.api_port,
        open_ui=args.open_ui
    )
    
    if demo.start():
        demo.run_forever()
    else:
        print("❌ Failed to start demo")
        sys.exit(1)


if __name__ == "__main__":
    main()
