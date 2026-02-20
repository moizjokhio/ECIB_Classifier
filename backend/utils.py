"""
Utility functions for ECIB Processing System
"""

import os
import pandas as pd
from typing import List, Dict, Any
from datetime import datetime
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Output directory
OUTPUT_DIR = os.path.join(os.path.dirname(__file__), 'outputs')


def ensure_output_dir():
    """Ensure the output directory exists"""
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    return OUTPUT_DIR


def results_to_dataframe(results: List[Dict[str, Any]]) -> pd.DataFrame:
    """
    Convert list of ECIBResult dicts to pandas DataFrame.
    Handles both ECIB-only and merged ECIB+Verisys results.
    
    Args:
        results: List of result dictionaries
        
    Returns:
        pandas DataFrame with formatted columns
    """
    if not results:
        return pd.DataFrame()
    
    # Create DataFrame
    df = pd.DataFrame(results)
    
    # Rename columns to match expected output format
    column_mapping = {
        'filename': 'ECIB_FileName',
        'true_false': 'ECIB_TRUE_FALSE',
        'cnic': 'CNIC',
        'customer_name': 'CustomerName',
        'present_balance': 'PresentBalance',
        'current_overdue': 'CurrentOverdue',
        'times_late_1_30': 'Late_1_30_Days',
        'times_overdue': 'TimesOverdue_30_60_90_180',
        'times_overdue_90_180_plus': 'Overdue_90_180_Plus',
        'writeoff_amount': 'WriteoffAmount',
        'principal': 'Principal',
        'markup': 'Markup',
        'total_loans': 'TotalLoans',
        'limit': 'Limit',
        'bert_prediction': 'BERTPrediction',
        'bert_confidence': 'BERTConfidence',
        'regex_prediction': 'RegexPrediction',
        'processing_status': 'ProcessingStatus',
        'error_message': 'ErrorMessage',
        # Verisys columns
        'verisys_filename': 'Verisys_FileName',
        'verisys_name': 'Verisys_Name',
        'verisys_status': 'Verisys_Status',
        'verisys_date': 'Verisys_Date',
        'verisys_card_status': 'Verisys_CardStatus',
        'name_match': 'NameMatch',
        'document_type': 'DocumentType',
    }
    
    df = df.rename(columns=column_mapping)
    
    # Select and order columns for output - include Verisys columns
    output_columns = [
        'ECIB_FileName',
        'ECIB_TRUE_FALSE',
        'CNIC',
        'CustomerName',
        'Verisys_Name',
        'Verisys_Status',
        'Verisys_CardStatus',
        'NameMatch',
        'CurrentOverdue',
        'Late_1_30_Days',
        'TimesOverdue_30_60_90_180',
        'Overdue_90_180_Plus',
        'WriteoffAmount',
        'PresentBalance',
        'Principal',
        'Markup',
        'TotalLoans',
        'Verisys_FileName',
        'Verisys_Date',
    ]
    
    # Only include columns that exist
    available_columns = [col for col in output_columns if col in df.columns]
    
    return df[available_columns]


def save_to_excel(
    results: List[Dict[str, Any]], 
    output_filename: str = "ecib_output.xlsx",
    clean_filename: str = "ecib_clean.xlsx"
) -> tuple:
    """
    Save results to Excel files.
    
    Args:
        results: List of result dictionaries (can include Verisys data)
        output_filename: Name for all results file
        clean_filename: Name for TRUE-only results file
        
    Returns:
        Tuple of (output_path, clean_path)
    """
    ensure_output_dir()
    
    df = results_to_dataframe(results)
    
    if df.empty:
        logger.warning("No results to save")
        return None, None
    
    # Save all results
    output_path = os.path.join(OUTPUT_DIR, output_filename)
    df.to_excel(output_path, index=False, engine='openpyxl')
    logger.info(f"Saved all results to {output_path}")
    
    # Save clean results (ECIB TRUE only)
    if 'ECIB_TRUE_FALSE' in df.columns:
        clean_df = df[df['ECIB_TRUE_FALSE'] == 'TRUE']
    else:
        clean_df = df[df.get('TRUE_FALSE', pd.Series(['FALSE'])) == 'TRUE']
    
    clean_path = os.path.join(OUTPUT_DIR, clean_filename)
    clean_df.to_excel(clean_path, index=False, engine='openpyxl')
    logger.info(f"Saved clean results to {clean_path}")
    
    return output_path, clean_path


def generate_timestamp_filename(prefix: str, extension: str = "xlsx") -> str:
    """Generate filename with timestamp"""
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    return f"{prefix}_{timestamp}.{extension}"


def get_file_path(filename: str) -> str:
    """Get full path for a file in the output directory"""
    return os.path.join(OUTPUT_DIR, filename)


def file_exists(filename: str) -> bool:
    """Check if file exists in output directory"""
    return os.path.exists(get_file_path(filename))


def clean_old_files(max_age_hours: int = 24):
    """Remove old output files"""
    ensure_output_dir()
    now = datetime.now()
    
    for filename in os.listdir(OUTPUT_DIR):
        filepath = os.path.join(OUTPUT_DIR, filename)
        if os.path.isfile(filepath):
            file_time = datetime.fromtimestamp(os.path.getmtime(filepath))
            age_hours = (now - file_time).total_seconds() / 3600
            
            if age_hours > max_age_hours:
                try:
                    os.remove(filepath)
                    logger.info(f"Removed old file: {filename}")
                except Exception as e:
                    logger.warning(f"Could not remove {filename}: {e}")


def format_file_size(size_bytes: int) -> str:
    """Format file size in human-readable format"""
    for unit in ['B', 'KB', 'MB', 'GB']:
        if size_bytes < 1024:
            return f"{size_bytes:.1f} {unit}"
        size_bytes /= 1024
    return f"{size_bytes:.1f} TB"


def validate_pdf(content: bytes) -> bool:
    """
    Basic validation that content is a PDF.
    
    Args:
        content: File content bytes
        
    Returns:
        True if appears to be valid PDF
    """
    # PDF files start with %PDF-
    return content[:5] == b'%PDF-'


def get_summary_stats(results: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Generate summary statistics for processed results.
    Includes both ECIB and Verisys statistics.
    
    Args:
        results: List of result dictionaries
        
    Returns:
        Dictionary with summary statistics
    """
    if not results:
        return {
            'total': 0,
            'true_count': 0,
            'false_count': 0,
            'success_count': 0,
            'error_count': 0,
            'true_percentage': 0.0,
            'verisys_verified': 0,
            'verisys_not_verified': 0,
            'matched_count': 0,
        }
    
    total = len(results)
    true_count = sum(1 for r in results if r.get('true_false') == 'TRUE')
    false_count = total - true_count
    success_count = sum(1 for r in results if r.get('processing_status') == 'success')
    error_count = sum(1 for r in results if r.get('processing_status') == 'error')
    
    # Verisys statistics
    verisys_verified = sum(1 for r in results if r.get('verisys_status') == 'VERIFIED')
    verisys_not_verified = sum(1 for r in results if r.get('verisys_status') == 'NOT_VERIFIED')
    matched_count = sum(1 for r in results if r.get('verisys_status') is not None and r.get('true_false') is not None)
    
    return {
        'total': total,
        'true_count': true_count,
        'false_count': false_count,
        'success_count': success_count,
        'error_count': error_count,
        'true_percentage': (true_count / total * 100) if total > 0 else 0.0,
        'verisys_verified': verisys_verified,
        'verisys_not_verified': verisys_not_verified,
        'matched_count': matched_count,
    }
