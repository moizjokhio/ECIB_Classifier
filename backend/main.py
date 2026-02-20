"""
FastAPI Backend for ECIB Processing System
Main entry point with API routes
"""

import os
import asyncio
from typing import List, Optional
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor
import logging

from fastapi import FastAPI, UploadFile, File, HTTPException, BackgroundTasks
from fastapi.responses import FileResponse, JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from pipeline import get_pipeline, ECIBResult, process_files_with_merge
from utils import (
    save_to_excel, 
    get_file_path, 
    file_exists, 
    get_summary_stats,
    ensure_output_dir,
    validate_pdf,
    generate_timestamp_filename,
    OUTPUT_DIR
)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Initialize FastAPI app
app = FastAPI(
    title="ECIB Processing System",
    description="API for processing ECIB PDF documents with regex extraction and BERT classification",
    version="1.0.0"
)

# CORS configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # In production, specify actual origins
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Thread pool for async processing
executor = ThreadPoolExecutor(max_workers=8)

# Global processing state
processing_status = {
    'is_processing': False,
    'total': 0,
    'completed': 0,
    'current_batch_id': None,
}


# Response models
class ProcessingResult(BaseModel):
    filename: str
    true_false: str
    cnic: Optional[str]
    customer_name: Optional[str]
    present_balance: Optional[float]
    current_overdue: Optional[str]
    times_overdue: Optional[int]
    writeoff_amount: Optional[float]
    principal: Optional[float]
    markup: Optional[float]
    total_loans: Optional[int]


class UploadResponse(BaseModel):
    success: bool
    message: str
    batch_id: str
    total_files: int
    processed_files: int
    results: List[dict]
    summary: dict
    output_file: str
    clean_file: str


class StatusResponse(BaseModel):
    is_processing: bool
    total: int
    completed: int
    percentage: float
    batch_id: Optional[str]


@app.on_event("startup")
async def startup_event():
    """Initialize on startup"""
    logger.info("Starting ECIB Processing System...")
    ensure_output_dir()
    
    # Pre-load the pipeline (BERT loading is deferred to first request)
    try:
        # Set use_bert=False for faster startup - BERT will load on first upload
        get_pipeline(use_bert=False)
        logger.info("Pipeline initialized successfully (BERT will load on first use)")
    except Exception as e:
        logger.warning(f"Could not pre-load pipeline: {e}")


@app.get("/")
async def root():
    """Health check endpoint"""
    return {
        "status": "healthy",
        "service": "ECIB Processing System",
        "version": "1.0.0"
    }


@app.get("/health")
async def health_check():
    """Detailed health check"""
    return {
        "status": "healthy",
        "pipeline_ready": get_pipeline() is not None,
        "output_dir": OUTPUT_DIR,
        "output_dir_exists": os.path.exists(OUTPUT_DIR),
    }


@app.get("/status", response_model=StatusResponse)
async def get_processing_status():
    """Get current processing status"""
    percentage = 0.0
    if processing_status['total'] > 0:
        percentage = (processing_status['completed'] / processing_status['total']) * 100
    
    return StatusResponse(
        is_processing=processing_status['is_processing'],
        total=processing_status['total'],
        completed=processing_status['completed'],
        percentage=percentage,
        batch_id=processing_status['current_batch_id']
    )


def process_files_sync(files_data: List[tuple]) -> List[dict]:
    """
    Synchronous file processing function for thread pool.
    Auto-detects ECIB and Verisys documents and merges by CNIC.
    
    Args:
        files_data: List of (filename, content) tuples
        
    Returns:
        List of result dictionaries (merged by CNIC)
    """
    global processing_status
    
    # Try to enable BERT, but don't fail if it can't load
    try:
        pipeline = get_pipeline(use_bert=True)
    except Exception as e:
        logger.warning(f"Could not enable BERT: {e}. Falling back to regex-only")
        pipeline = get_pipeline(use_bert=False)
    
    def progress_callback(completed, total):
        processing_status['completed'] = completed
    
    # Use the new merged processing function
    results = pipeline.process_all_files_with_merge(
        files_data, 
        max_workers=4,
        progress_callback=progress_callback
    )
    
    return results


@app.post("/upload", response_model=UploadResponse)
async def upload_files(files: List[UploadFile] = File(...)):
    """
    Upload and process multiple ECIB PDF files.
    
    Accepts up to 2000 PDF files at once.
    Returns processing results with download links.
    """
    global processing_status
    
    if processing_status['is_processing']:
        raise HTTPException(
            status_code=429,
            detail="Another batch is currently being processed. Please wait."
        )
    
    if not files:
        raise HTTPException(status_code=400, detail="No files uploaded")
    
    if len(files) > 2000:
        raise HTTPException(
            status_code=400, 
            detail="Maximum 2000 files allowed per batch"
        )
    
    # Generate batch ID
    batch_id = datetime.now().strftime("%Y%m%d_%H%M%S")
    
    # Update processing status
    processing_status['is_processing'] = True
    processing_status['total'] = len(files)
    processing_status['completed'] = 0
    processing_status['current_batch_id'] = batch_id
    
    try:
        # Read all files
        files_data = []
        for file in files:
            if not file.filename.lower().endswith('.pdf'):
                logger.warning(f"Skipping non-PDF file: {file.filename}")
                continue
            
            content = await file.read()
            
            if not validate_pdf(content):
                logger.warning(f"Invalid PDF: {file.filename}")
                continue
            
            files_data.append((file.filename, content))
        
        if not files_data:
            raise HTTPException(
                status_code=400, 
                detail="No valid PDF files found in upload"
            )
        
        logger.info(f"Processing {len(files_data)} files (batch: {batch_id})")
        
        # Process files in thread pool
        loop = asyncio.get_event_loop()
        results = await loop.run_in_executor(
            executor, 
            process_files_sync, 
            files_data
        )
        
        # Generate output files
        output_filename = f"ecib_output_{batch_id}.xlsx"
        clean_filename = f"ecib_clean_{batch_id}.xlsx"
        
        output_path, clean_path = save_to_excel(
            results,
            output_filename=output_filename,
            clean_filename=clean_filename
        )
        
        # Generate summary
        summary = get_summary_stats(results)
        
        logger.info(f"Batch {batch_id} completed: {summary}")
        
        return UploadResponse(
            success=True,
            message=f"Successfully processed {len(results)} files",
            batch_id=batch_id,
            total_files=len(files),
            processed_files=len(results),
            results=results,
            summary=summary,
            output_file=output_filename,
            clean_file=clean_filename
        )
        
    except Exception as e:
        logger.error(f"Error processing batch {batch_id}: {e}")
        raise HTTPException(status_code=500, detail=str(e))
    
    finally:
        # Reset processing status
        processing_status['is_processing'] = False
        processing_status['completed'] = processing_status['total']


@app.get("/download/{filename}")
async def download_file(filename: str):
    """
    Download a generated Excel file.
    
    Args:
        filename: Name of the file to download
    """
    # Security check - prevent directory traversal
    if '..' in filename or '/' in filename or '\\' in filename:
        raise HTTPException(status_code=400, detail="Invalid filename")
    
    file_path = get_file_path(filename)
    
    if not file_exists(filename):
        raise HTTPException(status_code=404, detail="File not found")
    
    return FileResponse(
        path=file_path,
        filename=filename,
        media_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    )


@app.get("/files")
async def list_files():
    """List all available output files"""
    ensure_output_dir()
    
    files = []
    for filename in os.listdir(OUTPUT_DIR):
        if filename.endswith('.xlsx'):
            filepath = os.path.join(OUTPUT_DIR, filename)
            stat = os.stat(filepath)
            files.append({
                'filename': filename,
                'size': stat.st_size,
                'created': datetime.fromtimestamp(stat.st_ctime).isoformat(),
                'download_url': f"/download/{filename}"
            })
    
    return {'files': sorted(files, key=lambda x: x['created'], reverse=True)}


@app.delete("/files/{filename}")
async def delete_file(filename: str):
    """Delete an output file"""
    # Security check
    if '..' in filename or '/' in filename or '\\' in filename:
        raise HTTPException(status_code=400, detail="Invalid filename")
    
    file_path = get_file_path(filename)
    
    if not file_exists(filename):
        raise HTTPException(status_code=404, detail="File not found")
    
    try:
        os.remove(file_path)
        return {'success': True, 'message': f"Deleted {filename}"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# Run with: uvicorn main:app --reload --host 0.0.0.0 --port 8000
if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000, reload=True)
