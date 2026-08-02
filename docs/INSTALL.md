# Install and Launch

Install Python 3.12+ and Node.js 18+ (Node 22 recommended). Ollama is optional for this deterministic release; if installed, run `ollama pull llama3.2` before launch.

From the repository root, run exactly one command:

```powershell
.\start.ps1
```

macOS/Linux users can run `./start.sh`; Windows Command Prompt users can run `start.bat`. The launcher creates a virtual environment, installs missing backend/frontend dependencies, checks Ollama without failing when it is absent, starts both services, waits for them, and opens Mission Control.

URLs: Mission Control `http://127.0.0.1:3000`, Swagger `http://127.0.0.1:8000/docs`, health `http://127.0.0.1:8000/health`.
