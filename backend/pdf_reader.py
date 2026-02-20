"""
PDF Reader Module for ECIB Processing
Extracts text from PDF files using PyPDF2
"""

import PyPDF2
from typing import Optional
import io
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def extract_text_from_pdf(file_content: bytes) -> str:
    """
    Extract all text from a PDF file.
    
    Args:
        file_content: Raw bytes of the PDF file
        
    Returns:
        Extracted text as string
    """
    try:
        pdf_file = io.BytesIO(file_content)
        pdf_reader = PyPDF2.PdfReader(pdf_file)
        
        text_content = []
        for page_num, page in enumerate(pdf_reader.pages):
            try:
                page_text = page.extract_text()
                if page_text:
                    text_content.append(page_text)
            except Exception as e:
                logger.warning(f"Error extracting text from page {page_num}: {e}")
                continue
        
        full_text = "\n".join(text_content)
        return full_text
    
    except Exception as e:
        logger.error(f"Error reading PDF: {e}")
        return ""


def extract_text_from_pdf_path(file_path: str) -> str:
    """
    Extract text from a PDF file path.
    
    Args:
        file_path: Path to the PDF file
        
    Returns:
        Extracted text as string
    """
    try:
        with open(file_path, 'rb') as f:
            return extract_text_from_pdf(f.read())
    except Exception as e:
        logger.error(f"Error reading PDF from path {file_path}: {e}")
        return ""


def get_pdf_page_count(file_content: bytes) -> int:
    """
    Get the number of pages in a PDF.
    
    Args:
        file_content: Raw bytes of the PDF file
        
    Returns:
        Number of pages
    """
    try:
        pdf_file = io.BytesIO(file_content)
        pdf_reader = PyPDF2.PdfReader(pdf_file)
        return len(pdf_reader.pages)
    except Exception as e:
        logger.error(f"Error counting PDF pages: {e}")
        return 0
