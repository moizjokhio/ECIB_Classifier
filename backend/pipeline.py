"""
ECIB and Verisys Processing Pipeline
Combines PDF reading, regex extraction, and BERT classification
Handles both ECIB and Verisys document types and merges by CNIC
"""

import os
from typing import Dict, List, Any, Optional, Tuple
from dataclasses import dataclass, asdict, field
from concurrent.futures import ThreadPoolExecutor, as_completed
import logging

from pdf_reader import extract_text_from_pdf
from extractor import ECIBExtractor, ECIBData, get_extractor
from verisys_extractor import VerisysExtractor, VerisysData, get_verisys_extractor, is_verisys_document
from model import get_model, BERTModelWrapper

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@dataclass
class ECIBResult:
    """Complete result for a single ECIB file"""
    filename: str
    true_false: str  # "TRUE" or "FALSE"
    cnic: Optional[str]
    customer_name: Optional[str]
    present_balance: Optional[float]
    current_overdue: Optional[str]
    times_late_1_30: Optional[int]  # Late payments 1-30 days (column l)
    times_overdue: Optional[int]  # Times 30+, 60+, 90+, 180+ overdue (column n)
    times_overdue_90_180_plus: Optional[int]  # Count of months with 90+/180+ from Overdue Details table
    writeoff_amount: Optional[float]
    principal: Optional[float]
    markup: Optional[float]
    total_loans: Optional[int]
    limit: Optional[float]
    bert_prediction: Optional[str]
    bert_confidence: Optional[float]
    regex_prediction: Optional[str]
    processing_status: str  # "success", "error", "partial"
    error_message: Optional[str] = None
    # Verisys fields - will be populated when merging
    verisys_filename: Optional[str] = None
    verisys_name: Optional[str] = None
    verisys_status: Optional[str] = None  # "VERIFIED" or "NOT_VERIFIED"
    verisys_date: Optional[str] = None
    document_type: str = "ECIB"  # "ECIB" or "VERISYS"
    
    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class VerisysResult:
    """Complete result for a single Verisys file"""
    filename: str
    cnic: Optional[str]
    name: Optional[str]
    father_name: Optional[str]
    card_status: Optional[str]
    verisys_status: str  # "VERIFIED" or "NOT_VERIFIED"
    verification_date: Optional[str]
    processing_status: str
    error_message: Optional[str] = None
    document_type: str = "VERISYS"
    
    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


class ECIBPipeline:
    """
    Main pipeline for processing ECIB and Verisys PDF files.
    Combines regex extraction with BERT classification.
    Merges ECIB and Verisys data by CNIC.
    """
    
    def __init__(self, use_bert: bool = True, model_path: Optional[str] = None):
        """
        Initialize the pipeline.
        
        Args:
            use_bert: Whether to use BERT classification
            model_path: Optional path to fine-tuned BERT weights
        """
        self.extractor = get_extractor()
        self.verisys_extractor = get_verisys_extractor()
        self.use_bert = use_bert
        self.model_wrapper: Optional[BERTModelWrapper] = None
        self.model_path = model_path
        
        if use_bert:
            self._load_bert_model()
    
    def _load_bert_model(self):
        """Load BERT model"""
        try:
            self.model_wrapper = get_model()
            self.model_wrapper.load_model(self.model_path)
            logger.info("BERT model loaded successfully")
        except Exception as e:
            logger.error(f"Failed to load BERT model: {e}")
            self.use_bert = False
    
    def _apply_regex_rules(self, data: ECIBData) -> Tuple[bool, str]:
        """
        Apply classification rules based on regex-extracted data.
        
        A record is TRUE only when ALL conditions match for ALL loans:
            - CurrentOverdue == "N" for ALL loans
            - TimesOverdue (30+, 60+, 90+, 180+) == 0 for ALL loans
            - WriteoffAmount == 0 for ALL loans
        
        If ANY loan fails ANY condition, the customer is FALSE.
        
        Returns:
            Tuple of (is_true: bool, reason: str)
        """
        reasons = []
        is_true = True
        
        # Use the new flags that check across ALL loans
        if hasattr(data, 'any_loan_overdue') and data.any_loan_overdue:
            reasons.append("At least one loan has CurrentOverdue=Y")
            is_true = False
        elif data.current_overdue is not None and data.current_overdue == "Y":
            reasons.append(f"CurrentOverdue={data.current_overdue}")
            is_true = False
        elif data.current_overdue is None:
            reasons.append("CurrentOverdue not found")
            is_true = False
        
        # Check TimesOverdue across all loans
        if hasattr(data, 'any_loan_times_overdue') and data.any_loan_times_overdue:
            reasons.append(f"At least one loan went into overdue (30+/60+/90+/180+ days)")
            is_true = False
        elif data.times_overdue is not None and data.times_overdue > 0:
            reasons.append(f"TimesOverdue={data.times_overdue}")
            is_true = False
        
        # Check WriteoffAmount across all loans
        if hasattr(data, 'any_loan_writeoff') and data.any_loan_writeoff:
            reasons.append(f"At least one loan has Write-off amount")
            is_true = False
        elif data.writeoff_amount is not None and data.writeoff_amount > 0:
            reasons.append(f"WriteoffAmount={data.writeoff_amount}")
            is_true = False
        
        reason = ", ".join(reasons) if reasons else "All conditions met for all loans"
        return is_true, reason
    
    def _combine_predictions(
        self, 
        regex_is_true: bool, 
        bert_is_true: Optional[bool],
        bert_confidence: Optional[float]
    ) -> bool:
        """
        Combine regex and BERT predictions.
        
        Rule: Final is TRUE only if BOTH agree.
        """
        if not self.use_bert or bert_is_true is None:
            return regex_is_true
        
        # Both must agree for TRUE
        return regex_is_true and bert_is_true
    
    def process_single_file(
        self, 
        filename: str, 
        file_content: bytes
    ) -> ECIBResult:
        """
        Process a single ECIB PDF file.
        
        Args:
            filename: Name of the file
            file_content: Raw PDF bytes
            
        Returns:
            ECIBResult with all extracted and classified data
        """
        try:
            # Step 1: Extract text from PDF
            text = extract_text_from_pdf(file_content)
            
            if not text:
                return ECIBResult(
                    filename=filename,
                    true_false="FALSE",
                    cnic=None,
                    customer_name=None,
                    present_balance=None,
                    current_overdue=None,
                    times_late_1_30=None,
                    times_overdue=None,
                    times_overdue_90_180_plus=None,
                    writeoff_amount=None,
                    principal=None,
                    markup=None,
                    total_loans=None,
                    limit=None,
                    bert_prediction=None,
                    bert_confidence=None,
                    regex_prediction="FALSE",
                    processing_status="error",
                    error_message="Could not extract text from PDF"
                )
            
            # Step 2: Extract data using regex
            data = self.extractor.extract(text)
            
            # Step 3: Apply regex classification rules
            regex_is_true, regex_reason = self._apply_regex_rules(data)
            regex_prediction = "TRUE" if regex_is_true else "FALSE"
            
            # Step 4: BERT classification (if enabled)
            bert_is_true = None
            bert_confidence = None
            bert_prediction = None
            
            if self.use_bert and self.model_wrapper:
                try:
                    bert_text = self.extractor.get_text_for_bert(text)
                    bert_is_true, bert_confidence = self.model_wrapper.predict(bert_text)
                    bert_prediction = "TRUE" if bert_is_true else "FALSE"
                except Exception as e:
                    logger.warning(f"BERT prediction failed for {filename}: {e}")
            
            # Step 5: Combine predictions
            final_is_true = self._combine_predictions(
                regex_is_true, 
                bert_is_true, 
                bert_confidence
            )
            
            return ECIBResult(
                filename=filename,
                true_false="TRUE" if final_is_true else "FALSE",
                cnic=data.cnic,
                customer_name=data.customer_name,
                present_balance=data.present_balance,
                current_overdue=data.current_overdue,
                times_late_1_30=data.times_late_1_30 if data.times_late_1_30 else 0,
                times_overdue=data.times_overdue if data.times_overdue else 0,
                times_overdue_90_180_plus=data.times_overdue_90_180_plus if data.times_overdue_90_180_plus else 0,
                writeoff_amount=data.writeoff_amount if data.writeoff_amount else 0.0,
                principal=data.principal,
                markup=data.markup,
                total_loans=data.total_loans,
                limit=data.limit,
                bert_prediction=bert_prediction,
                bert_confidence=bert_confidence,
                regex_prediction=regex_prediction,
                processing_status="success",
                document_type="ECIB"
            )
            
        except Exception as e:
            logger.error(f"Error processing {filename}: {e}")
            return ECIBResult(
                filename=filename,
                true_false="FALSE",
                cnic=None,
                customer_name=None,
                present_balance=None,
                current_overdue=None,
                times_late_1_30=None,
                times_overdue=None,
                times_overdue_90_180_plus=None,
                writeoff_amount=None,
                principal=None,
                markup=None,
                total_loans=None,
                limit=None,
                bert_prediction=None,
                bert_confidence=None,
                regex_prediction="FALSE",
                processing_status="error",
                error_message=str(e),
                document_type="ECIB"
            )
    
    def process_verisys_file(
        self,
        filename: str,
        file_content: bytes
    ) -> VerisysResult:
        """
        Process a single Verisys PDF file.
        
        Args:
            filename: Name of the file
            file_content: Raw PDF bytes
            
        Returns:
            VerisysResult with extracted verification data
        """
        try:
            # Extract text from PDF
            text = extract_text_from_pdf(file_content)
            
            if not text:
                return VerisysResult(
                    filename=filename,
                    cnic=None,
                    name=None,
                    father_name=None,
                    card_status=None,
                    verisys_status="NOT_VERIFIED",
                    verification_date=None,
                    processing_status="error",
                    error_message="Could not extract text from PDF"
                )
            
            # Extract Verisys data (with OCR if available)
            data = self.verisys_extractor.extract(text, file_content)
            
            return VerisysResult(
                filename=filename,
                cnic=data.cnic,
                name=data.name,
                father_name=data.father_name,
                card_status=data.card_status,
                verisys_status=data.verisys_status,
                verification_date=data.verification_date,
                processing_status="success"
            )
            
        except Exception as e:
            logger.error(f"Error processing Verisys file {filename}: {e}")
            return VerisysResult(
                filename=filename,
                cnic=None,
                name=None,
                father_name=None,
                card_status=None,
                verisys_status="NOT_VERIFIED",
                verification_date=None,
                processing_status="error",
                error_message=str(e)
            )
    
    def detect_document_type(self, text: str) -> str:
        """
        Detect if the PDF is an ECIB or Verisys document.
        
        Args:
            text: Extracted text from PDF
            
        Returns:
            "ECIB" or "VERISYS"
        """
        if is_verisys_document(text):
            return "VERISYS"
        return "ECIB"
    
    def process_single_file_auto(
        self,
        filename: str,
        file_content: bytes
    ) -> Dict[str, Any]:
        """
        Process a single PDF file, auto-detecting the document type.
        
        Args:
            filename: Name of the file
            file_content: Raw PDF bytes
            
        Returns:
            Dictionary with result and document type
        """
        # Extract text to detect type
        text = extract_text_from_pdf(file_content)
        
        if not text:
            return {
                'type': 'UNKNOWN',
                'result': None,
                'error': 'Could not extract text from PDF'
            }
        
        doc_type = self.detect_document_type(text)
        
        if doc_type == "VERISYS":
            result = self.process_verisys_file(filename, file_content)
            return {'type': 'VERISYS', 'result': result}
        else:
            result = self.process_single_file(filename, file_content)
            return {'type': 'ECIB', 'result': result}
    
    def process_multiple_files(
        self, 
        files: List[Tuple[str, bytes]], 
        max_workers: int = 4,
        progress_callback: Optional[callable] = None
    ) -> List[ECIBResult]:
        """
        Process multiple ECIB PDF files concurrently.
        
        Args:
            files: List of (filename, content) tuples
            max_workers: Number of concurrent workers
            progress_callback: Optional callback for progress updates
            
        Returns:
            List of ECIBResult objects
        """
        results = []
        total = len(files)
        completed = 0
        
        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            # Submit all tasks
            future_to_file = {
                executor.submit(self.process_single_file, filename, content): filename
                for filename, content in files
            }
            
            # Process completed tasks
            for future in as_completed(future_to_file):
                filename = future_to_file[future]
                try:
                    result = future.result()
                    results.append(result)
                except Exception as e:
                    logger.error(f"Future failed for {filename}: {e}")
                    results.append(ECIBResult(
                        filename=filename,
                        true_false="FALSE",
                        cnic=None,
                        customer_name=None,
                        present_balance=None,
                        current_overdue=None,
                        times_late_1_30=None,
                        times_overdue=None,
                        times_overdue_90_180_plus=None,
                        writeoff_amount=None,
                        principal=None,
                        markup=None,
                        total_loans=None,
                        limit=None,
                        bert_prediction=None,
                        bert_confidence=None,
                        regex_prediction="FALSE",
                        processing_status="error",
                        error_message=str(e),
                        document_type="ECIB"
                    ))
                
                completed += 1
                if progress_callback:
                    progress_callback(completed, total)
        
        return results
    
    def process_all_files_with_merge(
        self,
        files: List[Tuple[str, bytes]],
        max_workers: int = 4,
        progress_callback: Optional[callable] = None
    ) -> List[Dict[str, Any]]:
        """
        Process all files (ECIB and Verisys), auto-detect types, and merge by CNIC.
        
        Args:
            files: List of (filename, content) tuples
            max_workers: Number of concurrent workers
            progress_callback: Optional callback for progress updates
            
        Returns:
            List of merged result dictionaries with both ECIB and Verisys data
        """
        ecib_results = []
        verisys_results = []
        total = len(files)
        completed = 0
        
        # Process all files and categorize
        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            future_to_file = {
                executor.submit(self.process_single_file_auto, filename, content): (filename, content)
                for filename, content in files
            }
            
            for future in as_completed(future_to_file):
                filename, content = future_to_file[future]
                try:
                    result = future.result()
                    if result['type'] == 'VERISYS':
                        verisys_results.append(result['result'])
                    elif result['type'] == 'ECIB':
                        ecib_results.append(result['result'])
                    else:
                        logger.warning(f"Unknown document type for {filename}")
                except Exception as e:
                    logger.error(f"Failed to process {filename}: {e}")
                
                completed += 1
                if progress_callback:
                    progress_callback(completed, total)
        
        logger.info(f"Processed {len(ecib_results)} ECIB files and {len(verisys_results)} Verisys files")
        
        # Merge results by CNIC
        merged_results = self._merge_by_cnic(ecib_results, verisys_results)
        
        return merged_results
    
    def _normalize_name(self, name: Optional[str]) -> Optional[str]:
        """Normalize name for comparison"""
        if not name:
            return None
        # Remove extra spaces, convert to lowercase
        return ' '.join(name.lower().split())
    
    def _merge_by_cnic(
        self,
        ecib_results: List[ECIBResult],
        verisys_results: List[VerisysResult]
    ) -> List[Dict[str, Any]]:
        """
        Merge ECIB and Verisys results by CNIC.
        Ensures data is structured in the same row when CNIC matches.
        
        Args:
            ecib_results: List of ECIB processing results
            verisys_results: List of Verisys processing results
            
        Returns:
            List of merged result dictionaries
        """
        # Create lookup by CNIC for Verisys results
        verisys_by_cnic = {}
        for v_result in verisys_results:
            if v_result.cnic:
                verisys_by_cnic[v_result.cnic] = v_result
        
        merged = []
        matched_verisys_cnics = set()
        
        # Process each ECIB result and try to match with Verisys
        for ecib_result in ecib_results:
            result_dict = ecib_result.to_dict()
            
            # Try to find matching Verisys by CNIC
            if ecib_result.cnic and ecib_result.cnic in verisys_by_cnic:
                v_result = verisys_by_cnic[ecib_result.cnic]
                matched_verisys_cnics.add(ecib_result.cnic)
                
                # Add Verisys fields to the result
                result_dict['verisys_filename'] = v_result.filename
                result_dict['verisys_name'] = v_result.name
                result_dict['verisys_status'] = v_result.verisys_status
                result_dict['verisys_date'] = v_result.verification_date
                result_dict['verisys_card_status'] = v_result.card_status
                
                # Log the match
                logger.info(f"Matched ECIB CNIC {ecib_result.cnic} with Verisys")
                
                # Validate name match if both names are available
                ecib_name = self._normalize_name(ecib_result.customer_name)
                verisys_name = self._normalize_name(v_result.name)
                if ecib_name and verisys_name:
                    # Check if names match (at least partially)
                    if ecib_name in verisys_name or verisys_name in ecib_name:
                        result_dict['name_match'] = 'MATCH'
                    else:
                        result_dict['name_match'] = 'MISMATCH'
                        logger.warning(f"Name mismatch for CNIC {ecib_result.cnic}: ECIB='{ecib_result.customer_name}' vs Verisys='{v_result.name}'")
                else:
                    result_dict['name_match'] = 'PARTIAL'
            else:
                # No Verisys match found
                result_dict['verisys_filename'] = None
                result_dict['verisys_name'] = None
                result_dict['verisys_status'] = None
                result_dict['verisys_date'] = None
                result_dict['verisys_card_status'] = None
                result_dict['name_match'] = None
            
            merged.append(result_dict)
        
        # Add unmatched Verisys results as separate entries
        for v_result in verisys_results:
            if v_result.cnic and v_result.cnic not in matched_verisys_cnics:
                # Verisys without matching ECIB
                result_dict = {
                    'filename': None,
                    'true_false': None,
                    'cnic': v_result.cnic,
                    'customer_name': v_result.name,
                    'present_balance': None,
                    'current_overdue': None,
                    'times_late_1_30': None,
                    'times_overdue': None,
                    'times_overdue_90_180_plus': None,
                    'writeoff_amount': None,
                    'principal': None,
                    'markup': None,
                    'total_loans': None,
                    'limit': None,
                    'bert_prediction': None,
                    'bert_confidence': None,
                    'regex_prediction': None,
                    'processing_status': 'verisys_only',
                    'error_message': None,
                    'verisys_filename': v_result.filename,
                    'verisys_name': v_result.name,
                    'verisys_status': v_result.verisys_status,
                    'verisys_date': v_result.verification_date,
                    'verisys_card_status': v_result.card_status,
                    'document_type': 'VERISYS_ONLY',
                    'name_match': None,
                }
                merged.append(result_dict)
                logger.info(f"Added unmatched Verisys CNIC {v_result.cnic}")
        
        return merged


# Singleton pipeline instance
_pipeline: Optional[ECIBPipeline] = None


def get_pipeline(use_bert: bool = True) -> ECIBPipeline:
    """Get or create pipeline singleton"""
    global _pipeline
    if _pipeline is None:
        _pipeline = ECIBPipeline(use_bert=use_bert)
    return _pipeline


def process_file(filename: str, content: bytes) -> ECIBResult:
    """Process a single file using the global pipeline"""
    return get_pipeline().process_single_file(filename, content)


def process_files(files: List[Tuple[str, bytes]], max_workers: int = 4) -> List[ECIBResult]:
    """Process multiple files using the global pipeline"""
    return get_pipeline().process_multiple_files(files, max_workers)


def process_files_with_merge(files: List[Tuple[str, bytes]], max_workers: int = 4) -> List[Dict[str, Any]]:
    """Process multiple files with auto-detection and merge by CNIC"""
    return get_pipeline().process_all_files_with_merge(files, max_workers)
