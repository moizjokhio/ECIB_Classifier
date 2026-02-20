# ECIB Classification System

A complete document processing system for ECIB (Electronic Credit Information Bureau) PDF documents. The system extracts data using regex patterns and classifies documents using a BERT-based neural network.

## Features

- **PDF Processing**: Upload and process up to 2000 ECIB PDF files at once
- **Regex Extraction**: Extract CNIC, customer name, balance, overdue status, and more
- **BERT Classification**: Secondary validation using bert-base-multilingual-cased
- **Excel Output**: Generate both complete and filtered (TRUE only) Excel reports
- **Modern UI**: React + Tailwind CSS frontend with drag-and-drop upload
- **REST API**: FastAPI backend with async processing

## Tech Stack

### Backend
- **FastAPI** - Modern Python web framework
- **PyPDF2** - PDF text extraction
- **Transformers** - BERT model from HuggingFace
- **PyTorch** - Deep learning framework
- **Pandas + OpenPyXL** - Excel file generation

### Frontend
- **React 18** - UI library
- **Tailwind CSS** - Utility-first CSS framework
- **Axios** - HTTP client
- **React Dropzone** - Drag-and-drop file upload

## Project Structure

```
ECIB_Classifier/
├── backend/
│   ├── main.py           # FastAPI entry point
│   ├── pdf_reader.py     # PDF text extraction
│   ├── extractor.py      # Regex-based data extraction
│   ├── model.py          # BERT classifier
│   ├── pipeline.py       # Processing pipeline
│   ├── utils.py          # Utility functions
│   ├── requirements.txt  # Python dependencies
│   └── outputs/          # Generated Excel files
│
├── frontend/
│   ├── src/
│   │   ├── components/
│   │   │   ├── Header.js
│   │   │   ├── FileUploader.js
│   │   │   ├── ProgressBar.js
│   │   │   ├── ResultsTable.js
│   │   │   ├── Summary.js
│   │   │   └── DownloadButtons.js
│   │   ├── App.js
│   │   ├── api.js
│   │   ├── index.js
│   │   └── index.css
│   ├── public/
│   ├── package.json
│   ├── tailwind.config.js
│   └── postcss.config.js
│
└── README.md
```

## Installation

### Prerequisites
- Python 3.9+
- Node.js 16+
- pip and npm

### Backend Setup

```bash
cd backend

# Create virtual environment
python -m venv venv

# Activate virtual environment
# Windows:
venv\Scripts\activate
# Linux/Mac:
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Start the server
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

### Frontend Setup

```bash
cd frontend

# Install dependencies
npm install

# Start development server
npm start
```

The frontend will be available at http://localhost:3000
The backend API will be available at http://localhost:8000

## API Endpoints

### POST /upload
Upload and process ECIB PDF files.

**Request:**
- Content-Type: multipart/form-data
- Body: Multiple PDF files

**Response:**
```json
{
  "success": true,
  "batch_id": "20231127_120000",
  "total_files": 100,
  "processed_files": 100,
  "results": [...],
  "summary": {
    "total": 100,
    "true_count": 75,
    "false_count": 25,
    "true_percentage": 75.0
  },
  "output_file": "ecib_output_20231127_120000.xlsx",
  "clean_file": "ecib_clean_20231127_120000.xlsx"
}
```

### GET /download/{filename}
Download generated Excel files.

### GET /status
Get current processing status.

### GET /files
List available output files.

### GET /health
Health check endpoint.

## Classification Rules

A record is classified as **TRUE** when ALL conditions are met:
1. CurrentOverdue == "N" (No current overdue)
2. TimesOverdue == 0 (Never went overdue)
3. WriteoffAmount == 0 (No write-off)

The BERT classifier runs as secondary validation:
- Final classification is TRUE only if both regex rules AND BERT agree
- Otherwise, the record is classified as FALSE

## Extracted Fields

| Field | Description |
|-------|-------------|
| CNIC | 13-digit National ID |
| CustomerName | Name of the customer |
| PresentBalance | Current outstanding balance |
| CurrentOverdue | Y/N - Is currently overdue |
| TimesOverdue | Number of times account went overdue |
| WriteoffAmount | Amount written off or waived |
| Principal | Principal amount |
| Markup | Interest/markup amount |
| TotalLoans | Number of loan entries |
| Limit | Sanctioned credit limit |

## Output Files

1. **ecib_output_{timestamp}.xlsx** - All processed records
2. **ecib_clean_{timestamp}.xlsx** - Only TRUE (approved) records

## Usage

1. Open the web application at http://localhost:3000
2. Drag and drop ECIB PDF files (up to 2000 files)
3. Click "Process Files" to start processing
4. View results in the table
5. Download Excel files using the download buttons

## Development

### Running Tests
```bash
# Backend
cd backend
pytest

# Frontend
cd frontend
npm test
```

### Building for Production
```bash
# Frontend
cd frontend
npm run build

# Backend - use gunicorn for production
pip install gunicorn
gunicorn main:app -w 4 -k uvicorn.workers.UvicornWorker
```

## Environment Variables

### Backend
- `MODEL_PATH` - Path to fine-tuned BERT weights (optional)

### Frontend
- `REACT_APP_API_URL` - Backend API URL (default: http://localhost:8000)

## License

MIT License

## Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Submit a pull request
