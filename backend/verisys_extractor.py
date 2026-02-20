"""
Verisys Data Extractor Module
Extracts CNIC and verification data from NADRA Verisys verification PDFs
Uses OCR to read Card Status and Name from embedded images
"""

import re
import io
from typing import Dict, Optional, Any, Tuple
from dataclasses import dataclass, asdict
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Try to import OCR libraries
try:
    import pdfplumber
    PDFPLUMBER_AVAILABLE = True
except ImportError:
    PDFPLUMBER_AVAILABLE = False
    logger.warning("pdfplumber not available - OCR features disabled")

try:
    import pytesseract
    from PIL import Image
    TESSERACT_AVAILABLE = True
except ImportError:
    TESSERACT_AVAILABLE = False
    logger.warning("pytesseract/PIL not available - OCR features disabled")

# If pytesseract is available, try to point to the typical Windows install path
if TESSERACT_AVAILABLE:
    try:
        import os
        default_tesseract_path = r"C:\Program Files\Tesseract-OCR\tesseract.exe"
        if os.path.exists(default_tesseract_path):
            try:
                pytesseract.pytesseract.tesseract_cmd = default_tesseract_path
                logger.info(f"Set pytesseract executable to {default_tesseract_path}")
            except Exception:
                logger.warning("Could not set pytesseract.tesseract_cmd")
        
        # Use local tessdata folder in project (has eng.traineddata)
        local_tessdata = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'tessdata')
        if os.path.exists(local_tessdata) and os.path.exists(os.path.join(local_tessdata, 'eng.traineddata')):
            os.environ['TESSDATA_PREFIX'] = local_tessdata
            logger.info(f"Set TESSDATA_PREFIX to local {local_tessdata}")
        else:
            # Fall back to system tessdata
            tessdata_dir = os.path.join(os.path.dirname(default_tesseract_path), 'tessdata')
            if os.path.exists(tessdata_dir):
                try:
                    os.environ['TESSDATA_PREFIX'] = tessdata_dir
                    logger.info(f"Set TESSDATA_PREFIX to {tessdata_dir}")
                except Exception:
                    logger.warning("Could not set TESSDATA_PREFIX environment variable")
    except Exception:
        pass


@dataclass
class VerisysData:
    """Data class for extracted Verisys verification fields"""
    cnic: Optional[str] = None
    verification_date: Optional[str] = None
    name: Optional[str] = None  # Name from CNIC card image via OCR
    father_name: Optional[str] = None  # Father name from CNIC card
    card_status: Optional[str] = None  # "Verified" or "Not Verified"
    verisys_status: str = "NOT_VERIFIED"  # Final status for classification
    
    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


class VerisysExtractor:
    """Extracts Verisys CNIC verification data using regex patterns and OCR"""
    
    # CNIC Patterns - standard format 12345-1234567-1
    CNIC_PATTERNS = [
        r'Identity\s*Card\s*Number\s*:\s*(\d{5}-\d{7}-\d)',
        r'Citizen\s*Number\s*[:\s]*(\d{5}-\d{7}-\d)',
        r'CNIC\s*[#:\s]*(\d{5}-\d{7}-\d)',
        r'\b(\d{5}-\d{7}-\d)\b',
    ]
    
    # Verification Date Patterns
    DATE_PATTERNS = [
        r'Verification\s*Date\s*:\s*([A-Za-z]+\s+\d{1,2},?\s*\d{4})',
        r'Verification\s*Date\s*:\s*(\d{1,2}[/-]\d{1,2}[/-]\d{4})',
        r'Verified\s*on\s*:\s*([A-Za-z]+\s+\d{1,2},?\s*\d{4})',
    ]
    
    # Name Patterns for OCR text
    NAME_PATTERNS = [
        r'Name\s*[:\s]+([A-Za-z][A-Za-z\s\.]+?)(?:\s*Father|\s*$|\n)',
        r'^Name\s+([A-Za-z][A-Za-z\s]+)',
        r'Name\s+([A-Za-z]+(?:\s+[A-Za-z]+)*)',
    ]
    
    # Father Name Patterns
    FATHER_NAME_PATTERNS = [
        r'Father\s*Name\s*[:\s]+([A-Za-z][A-Za-z\s\.]+?)(?:\s*Gender|\s*$|\n)',
        r'Father\s+Name\s+([A-Za-z]+(?:\s+[A-Za-z]+)*)',
    ]
    
    # Card Status patterns - looking for "Verified" text
    CARD_STATUS_PATTERNS = [
        r'Card\s*Status\s*[:\s]*(\w+)',
        r'Status\s*[:\s]*(Verified|Not\s*Verified|Valid|Invalid)',
        r'\b(Verified|verified|VERIFIED)\b',
    ]
    
    def __init__(self):
        self.compiled_patterns = {}
        self._compile_patterns()
    
    def _compile_patterns(self):
        """Pre-compile all regex patterns for performance"""
        pattern_groups = {
            'cnic': self.CNIC_PATTERNS,
            'date': self.DATE_PATTERNS,
            'name': self.NAME_PATTERNS,
            'father_name': self.FATHER_NAME_PATTERNS,
            'card_status': self.CARD_STATUS_PATTERNS,
        }
        
        for key, patterns in pattern_groups.items():
            self.compiled_patterns[key] = [
                re.compile(p, re.IGNORECASE | re.MULTILINE | re.DOTALL)
                for p in patterns
            ]
    
    def _extract_with_patterns(self, text: str, pattern_key: str) -> Optional[str]:
        """Try multiple patterns and return first match"""
        patterns = self.compiled_patterns.get(pattern_key, [])
        for pattern in patterns:
            match = pattern.search(text)
            if match:
                result = match.group(1).strip()
                # Clean up the result
                result = re.sub(r'\s+', ' ', result)
                return result
        return None
    
    def _normalize_cnic(self, cnic: Optional[str]) -> Optional[str]:
        """Normalize CNIC to standard format (12345-1234567-1)"""
        if not cnic:
            return None
        
        # Remove all non-digits
        digits = re.sub(r'\D', '', cnic)
        
        if len(digits) == 13:
            return f"{digits[:5]}-{digits[5:12]}-{digits[12]}"
        
        return cnic
    
    def _extract_from_image_ocr(self, pdf_content: bytes) -> Tuple[Optional[str], Optional[str], Optional[str], Optional[str]]:
        """
        Extract text from PDF images using OCR.
        Returns: (name, father_name, card_status, cnic_from_image)
        """
        name = None
        father_name = None
        card_status = None
        cnic_from_image = None
        
        if not PDFPLUMBER_AVAILABLE or not TESSERACT_AVAILABLE:
            logger.warning("OCR not available - skipping image extraction")
            return name, father_name, card_status, cnic_from_image
        
        try:
            pdf_file = io.BytesIO(pdf_content)
            with pdfplumber.open(pdf_file) as pdf:
                # Check page 2 first (usually contains CNIC card image)
                for page_num in [1, 0]:  # Page 2 (index 1), then page 1 (index 0)
                    if page_num >= len(pdf.pages):
                        continue
                    
                    page = pdf.pages[page_num]
                    
                    # Convert page to image for OCR
                    try:
                        page_image = page.to_image(resolution=200)
                        # Convert to PIL Image
                        pil_image = page_image.original
                        
                        # Run OCR
                        ocr_text = pytesseract.image_to_string(pil_image)
                        logger.info(f"OCR text from page {page_num + 1}: {ocr_text[:200]}...")
                        
                        # Extract fields from OCR text
                        if not name:
                            name = self._extract_with_patterns(ocr_text, 'name')
                        if not father_name:
                            father_name = self._extract_with_patterns(ocr_text, 'father_name')
                        if not card_status:
                            card_status = self._extract_with_patterns(ocr_text, 'card_status')
                        if not cnic_from_image:
                            cnic_from_image = self._extract_with_patterns(ocr_text, 'cnic')
                            
                    except Exception as e:
                        logger.warning(f"OCR failed for page {page_num + 1}: {e}")
                        continue
                        
        except Exception as e:
            logger.warning(f"Image OCR extraction failed: {e}")
        
        return name, father_name, card_status, cnic_from_image
    
    def is_verisys_document(self, text: str) -> bool:
        """
        Check if the text is from a Verisys CNIC verification document.
        
        Args:
            text: Extracted text from PDF
            
        Returns:
            True if this appears to be a Verisys document
        """
        verisys_indicators = [
            'NADRA',
            'Identity Card',
            'CNIC Verification',
            'Card Verification',
            'Online Service for verification',
            'NATIONAL DATABASE AND REGISTRATION AUTHORITY',
            'verisys',
            'Citizen Number',
        ]
        
        text_lower = text.lower()
        matches = sum(1 for indicator in verisys_indicators if indicator.lower() in text_lower)
        
        return matches >= 2
    
    def extract(self, text: str, pdf_content: bytes = None) -> VerisysData:
        """
        Extract Verisys data from text and optionally from PDF images via OCR.
        
        Args:
            text: Raw text extracted from Verisys PDF
            pdf_content: Optional raw PDF bytes for OCR extraction
            
        Returns:
            VerisysData object with extracted fields
        """
        # Extract CNIC from text
        raw_cnic = self._extract_with_patterns(text, 'cnic')
        cnic = self._normalize_cnic(raw_cnic)
        
        # Extract verification date from text
        verification_date = self._extract_with_patterns(text, 'date')
        
        # Try to extract card status from text first
        card_status = self._extract_with_patterns(text, 'card_status')
        
        # Extract name from text (usually not available in text layer)
        name = self._extract_with_patterns(text, 'name')
        father_name = None
        
        # If we have PDF content, try OCR for better extraction
        if pdf_content and (not name or not card_status):
            ocr_name, ocr_father, ocr_status, ocr_cnic = self._extract_from_image_ocr(pdf_content)
            
            if not name and ocr_name:
                name = ocr_name
            if not father_name and ocr_father:
                father_name = ocr_father
            if not card_status and ocr_status:
                card_status = ocr_status
            if not cnic and ocr_cnic:
                cnic = self._normalize_cnic(ocr_cnic)
        
        # Determine verification status - ONLY mark verified if we actually find "Verified" text
        is_verified = False
        verified_source = None
        
        # Check card_status from OCR
        if card_status and 'verif' in card_status.lower():
            is_verified = True
            verified_source = "card_status"
        # Check if "verified" appears in the raw PDF text (not just "verification")
        # Must be standalone "verified" not part of "verification"
        elif re.search(r'\bverified\b', text.lower()) and not re.search(r'verification', text.lower().replace('verified', '')):
            # Only if "verified" appears outside of "CNIC Verification" context
            if 'card status' in text.lower() or 'status:' in text.lower():
                is_verified = True
                verified_source = "text"
        
        verisys_status = "VERIFIED" if is_verified else "NOT_VERIFIED"
        
        data = VerisysData(
            cnic=cnic,
            verification_date=verification_date,
            name=name,
            father_name=father_name,
            card_status=card_status if card_status else (verified_source if is_verified else None),
            verisys_status=verisys_status
        )
        
        logger.info(f"Extracted Verisys: CNIC={data.cnic}, Name={data.name}, Status={data.card_status}, Final={data.verisys_status}")
        
        return data


# Singleton instance
_verisys_extractor = None


def get_verisys_extractor() -> VerisysExtractor:
    """Get or create Verisys extractor singleton"""
    global _verisys_extractor
    if _verisys_extractor is None:
        _verisys_extractor = VerisysExtractor()
    return _verisys_extractor


def extract_verisys_data(text: str, pdf_content: bytes = None) -> VerisysData:
    """Convenience function to extract Verisys data"""
    return get_verisys_extractor().extract(text, pdf_content)


def is_verisys_document(text: str) -> bool:
    """Convenience function to check if text is Verisys document"""
    return get_verisys_extractor().is_verisys_document(text)
