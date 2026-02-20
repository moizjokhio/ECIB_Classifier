# Quick Start Guide - ECIB Classification System

## Prerequisites Check

Make sure you have installed:
- **Python 3.9+** - Download from https://www.python.org/downloads/
- **Node.js 16+** - Download from https://nodejs.org/

Verify installation:
```powershell
python --version
node --version
npm --version
```

## Installation & Running (Windows)

### Option 1: Automated Startup (Recommended)

From PowerShell in the project directory:

```powershell
# Navigate to project
cd C:\Users\dell\ECIB_Classifier

# Run the startup script
& .\start.bat
```

This will:
1. Create Python virtual environment
2. Install all Python dependencies
3. Install all Node.js dependencies
4. Start the backend server on http://localhost:8000
5. Start the frontend server on http://localhost:3000

### Option 2: Manual Setup

**Terminal 1 - Backend Setup:**
```powershell
cd C:\Users\dell\ECIB_Classifier\backend

# Create virtual environment
python -m venv venv

# Activate it
venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Start server
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

**Terminal 2 - Frontend Setup:**
```powershell
cd C:\Users\dell\ECIB_Classifier\frontend

# Install dependencies (first time only)
npm install

# Start development server
npm start
```

## Access the Application

Once both servers are running:
- **Frontend UI**: Open http://localhost:3000 in your browser
- **Backend API**: http://localhost:8000
- **API Documentation**: http://localhost:8000/docs

## First Time Setup Tips

1. **PyTorch Download**: The first `pip install` will download PyTorch (~2GB). This may take 5-10 minutes depending on internet speed.

2. **BERT Model**: When you process your first batch, the BERT model will be downloaded (~600MB). This only happens once.

3. **npm packages**: First-time npm install may take 2-3 minutes.

## Troubleshooting

### "start.bat not recognized"
Use PowerShell command directly:
```powershell
& .\start.bat
```

### "Python not found"
- Check if Python is in PATH: `python --version`
- If not, reinstall Python and check "Add Python to PATH" during installation

### "npm not found"
- Reinstall Node.js from https://nodejs.org/
- Make sure to restart PowerShell after installation

### Port already in use (8000 or 3000)
```powershell
# Kill process on port 8000 (backend)
Get-Process | Where-Object {$_.ProcessName -eq "uvicorn"} | Stop-Process -Force

# For port 3000 (frontend), close the browser or kill node processes
Get-Process | Where-Object {$_.ProcessName -eq "node"} | Stop-Process -Force
```

### torch installation fails
The requirements.txt has been updated to use torch==2.2.0 which is more widely available. If issues persist:
```powershell
pip install torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cpu
```

## File Structure Reminder

```
ECIB_Classifier/
├── backend/              # FastAPI server
│   ├── main.py          # API routes
│   ├── pipeline.py      # Processing logic
│   ├── model.py         # BERT classifier
│   ├── extractor.py     # Regex extraction
│   ├── venv/            # Python virtual env (created by setup)
│   └── outputs/         # Generated Excel files
│
├── frontend/            # React app
│   ├── src/
│   ├── public/
│   ├── node_modules/    # npm packages (created by npm install)
│   └── package.json
│
└── start.bat           # Startup script
```

## Basic Workflow

1. **Launch Application**: Run `start.bat` or manually start both servers
2. **Open UI**: Visit http://localhost:3000
3. **Upload PDFs**: Drag and drop up to 2000 ECIB PDF files
4. **Process**: Click "Process Files"
5. **Monitor**: Watch progress bar and results table
6. **Download**: Download Excel files (Full or Clean/TRUE only)

## API Testing

Once backend is running, test with:

```powershell
# Health check
curl http://localhost:8000/health

# List files
curl http://localhost:8000/files

# View API docs (interactive)
# Open http://localhost:8000/docs in browser
```

## Next Steps

- Read the main `README.md` for complete documentation
- Check `backend/` for Python module documentation
- Review `frontend/src/` for React component code
- See `backend/requirements.txt` for dependencies

## Need Help?

- Backend logs: Check terminal where `uvicorn` is running
- Frontend logs: Check terminal where `npm start` is running
- API errors: Check http://localhost:8000/docs for endpoint details
- Browser console: Press F12 in your browser for frontend errors
