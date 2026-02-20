"""
ECIB Data Extractor Module
Uses regex patterns to extract required fields from ECIB text
Handles multiple loan rows - customer is FALSE if ANY loan is problematic
"""

import re
from typing import Dict, Optional, Any, List
from dataclasses import dataclass, asdict, field
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@dataclass
class LoanRecord:
    """Data class for a single loan record"""
    sr_no: int = 0
    product_code: Optional[str] = None
    limit: Optional[float] = None
    present_balance: Optional[float] = None
    current_overdue: Optional[str] = None  # Y or N
    times_30_plus: int = 0
    times_60_plus: int = 0
    times_90_plus: int = 0
    times_180_plus: int = 0
    writeoff_amount: float = 0.0
    
    @property
    def has_overdue(self) -> bool:
        """Check if this loan has any overdue issues"""
        return self.current_overdue == 'Y'
    
    @property
    def has_times_overdue(self) -> bool:
        """Check if this loan has gone into overdue (30+, 60+, 90+, 180+ days)"""
        return (self.times_30_plus > 0 or self.times_60_plus > 0 or 
                self.times_90_plus > 0 or self.times_180_plus > 0)
    
    @property
    def total_times_overdue(self) -> int:
        """Sum of all overdue occurrences"""
        return self.times_30_plus + self.times_60_plus + self.times_90_plus + self.times_180_plus
    
    @property
    def has_writeoff(self) -> bool:
        """Check if this loan has write-off"""
        return self.writeoff_amount > 0


@dataclass
class ECIBData:
    """Data class for extracted ECIB fields"""
    cnic: Optional[str] = None
    customer_name: Optional[str] = None
    present_balance: Optional[float] = None
    current_overdue: Optional[str] = None  # Y or N (worst case across all loans)
    times_overdue: Optional[int] = None  # Total times from Credit Details table (30+, 60+, 90+, 180+)
    times_late_1_30: Optional[int] = None  # Late payments 1-30 days from column (l)
    times_overdue_90_180_plus: Optional[int] = None  # Count of months with 90+/180+ overdue from Overdue Details table
    writeoff_amount: Optional[float] = None  # Total across all loans
    limit: Optional[float] = None
    principal: Optional[float] = None
    markup: Optional[float] = None
    total_loans: Optional[int] = None
    loans: List[LoanRecord] = field(default_factory=list)  # Individual loan records
    
    # Flags for classification
    any_loan_overdue: bool = False  # TRUE if ANY loan has CurrentOverdue = 'Y'
    any_loan_times_overdue: bool = False  # TRUE if ANY loan went into 30+/60+/90+/180+ overdue
    any_loan_writeoff: bool = False  # TRUE if ANY loan has write-off > 0
    
    def to_dict(self) -> Dict[str, Any]:
        result = asdict(self)
        # Convert loans to list of dicts
        result['loans'] = [asdict(loan) for loan in self.loans]
        return result


class ECIBExtractor:
    """Extracts ECIB data using regex patterns - handles multiple loans"""
    
    # CNIC Patterns
    CNIC_PATTERNS = [
        r'CNIC\s*#?\s*(\d{5}-\d{7}-\d)',  # CNIC # 34301-7881989-5
        r'\b(\d{5}-\d{7}-\d)\b',  # Format: 12345-1234567-1
        r'\b(\d{13})\b',  # 13 consecutive digits
        r'CNIC[:\s]*(\d{13})',
        r'National\s*ID[:\s]*(\d{5}-\d{7}-\d)',
        r'NIC[:\s]*(\d{5}-\d{7}-\d)',
    ]
    
    # Customer Name Patterns - look for Mr./Mrs./Ms. followed by name
    NAME_PATTERNS = [
        r'(?:Mr\.|Mrs\.|Ms\.|Miss)\s+([A-Z][A-Z\s]+?)(?:\s+Gender|\s+Male|\s+Female|\n)',
        r'Customer\s*Name[:\s]*([A-Za-z\s\.]+?)(?:\n|CNIC|Father|Address|$)',
        r'Name[:\s]*([A-Za-z\s\.]+?)(?:\n|CNIC|Father|Address|$)',
        r'Borrower[:\s]*([A-Za-z\s\.]+?)(?:\n|CNIC|Father|Address|$)',
    ]
    
    # Present Balance Patterns
    BALANCE_PATTERNS = [
        r'Present\s*Balance[:\s]*([\d,]+(?:\.\d{2})?)',
        r'Outstanding\s*Balance[:\s]*([\d,]+(?:\.\d{2})?)',
        r'Total\s*Outstanding[:\s]*([\d,]+(?:\.\d{2})?)',
    ]
    
    # Principal Patterns
    PRINCIPAL_PATTERNS = [
        r'Principal[:\s]*([\d,]+(?:\.\d{2})?)',
        r'Principal\s*Amount[:\s]*([\d,]+(?:\.\d{2})?)',
        r'Principal\s*Outstanding[:\s]*([\d,]+(?:\.\d{2})?)',
    ]
    
    # Markup Patterns
    MARKUP_PATTERNS = [
        r'Mark[\s\-]*up[:\s]*([\d,]+(?:\.\d{2})?)',
        r'Interest[:\s]*([\d,]+(?:\.\d{2})?)',
        r'Markup[:\s]*([\d,]+(?:\.\d{2})?)',
    ]
    
    # Pattern to match loan row data from Credit Details table
    # Format: Sr# Product T/E Position Date Date Sec Limit Balance MinDue Late(1-30) Overdue(Y/N) 30+ 60+ 90+ 180+ WriteOff ...
    # Example: 126T30-Sep-2025 03-Apr-2024 01-May-2024 U-22,500 23,383 0 Y N 0 0 0 0 5
    LOAN_ROW_PATTERN = r'(\d+)(\d{2})[TE](\d{2}-[A-Za-z]{3}-\d{4})\s+(\d{2}-[A-Za-z]{3}-\d{4})\s+(\d{2}-[A-Za-z]{3}-\d{4})\s+[US][-\s]*([\d,]+)\s+([\d,]+)\s+(\d+)\s+([YN])\s+([YN])\s+(\d+)\s+(\d+)\s+([,\d]+)\s+(\d+)'
    
    def __init__(self):
        self.compiled_patterns = {}
        self._compile_patterns()
    
    def _compile_patterns(self):
        """Pre-compile all regex patterns for performance"""
        pattern_groups = {
            'cnic': self.CNIC_PATTERNS,
            'name': self.NAME_PATTERNS,
            'balance': self.BALANCE_PATTERNS,
            'principal': self.PRINCIPAL_PATTERNS,
            'markup': self.MARKUP_PATTERNS,
        }
        
        for key, patterns in pattern_groups.items():
            self.compiled_patterns[key] = [
                re.compile(p, re.IGNORECASE | re.MULTILINE | re.DOTALL)
                for p in patterns
            ]
        
        # Compile loan row pattern
        self.loan_row_regex = re.compile(self.LOAN_ROW_PATTERN, re.IGNORECASE)
    
    def _extract_with_patterns(self, text: str, pattern_key: str) -> Optional[str]:
        """Try multiple patterns and return first match"""
        patterns = self.compiled_patterns.get(pattern_key, [])
        for pattern in patterns:
            match = pattern.search(text)
            if match:
                return match.group(1).strip()
        return None
    
    def _parse_number(self, value: Optional[str]) -> Optional[float]:
        """Parse number from string, handling commas"""
        if not value:
            return None
        try:
            clean_value = value.replace(',', '').strip()
            return float(clean_value)
        except (ValueError, AttributeError):
            return None
    
    def _parse_int(self, value: Optional[str]) -> Optional[int]:
        """Parse integer from string"""
        if not value:
            return None
        try:
            clean_value = value.replace(',', '').strip()
            return int(float(clean_value))
        except (ValueError, AttributeError):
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
    
    def _extract_loan_rows(self, text: str) -> List[LoanRecord]:
        """
        Extract all loan rows from the Credit Details table.
        Returns list of LoanRecord objects.
        """
        loans = []
        
        # Pattern to find each loan row
        # Looking for patterns like: 1 26 T 30-Sep-2025 ... Y N 0 0 0 0 5
        # or: 126T30-Sep-2025 (concatenated format from PDF extraction)
        
        # First, try to find standard structured loan data
        # Format from the PDF: Sr#ProductT/EPosition... Overdue(Y/N) 30+ 60+ 90+ 180+ WriteOff
        
        # Pattern to extract individual loan rows with Y/N overdue indicators
        # Example: "126T30-Sep-2025 03-Apr-2024 01-May-2024 U-22,500 23,383 0 Y N 0 0 0 0 5"
        
        # Simplified pattern to capture loan data with overdue Y/N
        simple_patterns = [
            # Pattern 1: Find rows with Y/N patterns for overdue
            r'(\d+)(\d{2})[TE].*?([YN])\s+([YN])\s+(\d+)\s+(\d+)\s+([\d,]+)\s+(\d+)',
            # Pattern 2: Alternative format
            r'[TE]\s*.*?([YN])\s+([YN])\s+(\d+)\s+(\d+)\s+([\d,]+)\s+(\d+)',
        ]
        
        # Alternative: Look for the overdue section directly
        # Current Overdue (Y/N) followed by 30+, 60+, 90+, 180+ columns then writeoff
        
        # Find all Y N or N N patterns followed by numbers (these are loan rows)
        loan_pattern = re.compile(
            r'([YN])\s+([YN])\s+(\d+)\s+(\d+)\s+([\d,]+)\s+(\d+)',
            re.IGNORECASE
        )
        
        matches = loan_pattern.findall(text)
        
        for idx, match in enumerate(matches, 1):
            late_1_30, current_overdue, times_30, times_60, times_90_or_writeoff, times_180_or_count = match
            
            # Parse the values
            try:
                loan = LoanRecord(
                    sr_no=idx,
                    current_overdue=current_overdue.upper(),
                    times_30_plus=int(times_30),
                    times_60_plus=int(times_60),
                    times_90_plus=int(times_90_or_writeoff.replace(',', '')),
                    times_180_plus=int(times_180_or_count),
                )
                loans.append(loan)
                logger.info(f"Found loan {idx}: Overdue={current_overdue}, 30+={times_30}, 60+={times_60}, 90+={times_90_or_writeoff}, 180+={times_180_or_count}")
            except (ValueError, IndexError) as e:
                logger.warning(f"Failed to parse loan row {idx}: {e}")
                continue
        
        # Also check for write-off amounts in separate section
        writeoff_pattern = re.compile(
            r'(\d{2}-[A-Za-z]{3}-\d{4})\s+([\d,]+)\s+(\d{2}-[A-Za-z]{3}-\d{4}).*?Write[\s\-]*Off',
            re.IGNORECASE
        )
        writeoff_matches = writeoff_pattern.findall(text)
        
        # Check for unsettled writeoff section
        unsettled_writeoff = re.compile(
            r'Unsettled\s+Write[\s\-]*off.*?(\d{2}-[A-Za-z]{3}-\d{4})\s+([\d,]+)',
            re.IGNORECASE | re.DOTALL
        )
        unsettled_matches = unsettled_writeoff.findall(text)
        
        for match in unsettled_matches:
            date, amount = match
            try:
                writeoff_val = float(amount.replace(',', ''))
                if loans:
                    # Add writeoff to the last loan or create aggregate
                    loans[-1].writeoff_amount = writeoff_val
                else:
                    # Create a loan record just for writeoff
                    loans.append(LoanRecord(sr_no=1, writeoff_amount=writeoff_val))
                logger.info(f"Found writeoff amount: {writeoff_val}")
            except ValueError:
                pass
        
        return loans
    
    def _extract_credit_details_table(self, text: str) -> tuple:
        """
        Extract data from the Credit Details table with correct column mapping.
        
        Based on actual ECIB PDF format (extracted text):
        Row 1: 126T30-Sep-2025 03-Apr-2024 01-May-2024 U-22,500 23,383 0 Y N 0 0 0 0 5
        Row 2: 238T30-Sep-2025 31-Oct-2022 01-Nov-2026 U-149,000 0 0 N N 0 0 146,517 14 5
        
        Parsing from RIGHT side (most consistent):
        - Last value: Times(n) - total times overdue 30+/60+/90+/180+
        - Second to last: Late 1-30 count
        - Third from last: WriteOff amount (if large number) or another count
        
        Y/N values indicate CurrentOverdue status (Y = overdue).
        
        Returns: (has_any_Y, total_late_1_30, total_times_overdue, writeoff_amount, loan_count)
        """
        has_any_Y = False
        total_late_1_30 = 0
        total_times_overdue = 0  # This is column (n) - combined 30+, 60+, 90+, 180+
        writeoff_amount = 0.0
        loan_count = 0
        
        # Pattern to find loan rows - starts with digit(s) for Sr# and product code, then T or E
        loan_row_pattern = re.compile(
            r'(\d)(\d{2})[TE](\d{2}-[A-Za-z]{3}-\d{4})\s+(\d{2}-[A-Za-z]{3}-\d{4})\s+(\d{2}-[A-Za-z]{3}-\d{4})\s+[US][\-\s]*([\d,]+)\s+([\d,]+)\s+(.*?)(?=\d\d{2}[TE]|\n|Outstanding|Overdue Details|$)',
            re.IGNORECASE | re.DOTALL
        )
        
        matches = loan_row_pattern.findall(text)
        logger.info(f"Found {len(matches)} loan row matches")
        
        for match in matches:
            sr_no, product, pos_date, appr_date, mat_date, limit, balance, rest = match
            rest = rest.strip()
            logger.info(f"Loan {sr_no}: Limit={limit}, Balance={balance}, Rest='{rest[:60]}...'")
            
            # Extract all tokens (numbers and Y/N)
            tokens = re.findall(r'[\d,]+|[YN]', rest, re.IGNORECASE)
            logger.info(f"Loan {sr_no} tokens: {tokens}")
            
            if len(tokens) >= 3:
                # Check for Y in tokens for CurrentOverdue
                current_overdue = 'N'
                for t in tokens:
                    if t.upper() == 'Y':
                        current_overdue = 'Y'
                        has_any_Y = True
                        logger.info(f"Found Current Overdue = Y in loan {sr_no}")
                        break
                
                # Parse from RIGHT (most reliable)
                # Get only numeric tokens
                numeric_tokens = [t for t in tokens if t.replace(',', '').isdigit()]
                logger.info(f"Loan {sr_no} numeric tokens: {numeric_tokens}")
                
                late_1_30 = 0
                times_n = 0
                writeoff = 0.0
                
                if len(numeric_tokens) >= 2:
                    # Last numeric: Times(n)
                    times_n = int(numeric_tokens[-1].replace(',', ''))
                    
                    # Second to last: Late 1-30
                    late_1_30 = int(numeric_tokens[-2].replace(',', ''))
                    
                    # Check if Late 1-30 is actually a large writeoff number
                    if late_1_30 > 100:
                        # This might be writeoff, not late1-30
                        writeoff = late_1_30
                        late_1_30 = 0
                        
                        # Try to find actual late1-30 further back
                        if len(numeric_tokens) >= 3:
                            potential_late = int(numeric_tokens[-3].replace(',', ''))
                            if potential_late <= 50:
                                late_1_30 = potential_late
                
                # Look for writeoff in remaining tokens (large numbers > 1000)
                for t in numeric_tokens[:-2]:  # Exclude last two already processed
                    val = int(t.replace(',', ''))
                    if val > 1000:
                        writeoff = max(writeoff, val)
                        logger.info(f"Loan {sr_no}: Found WriteOff={val}")
                
                total_late_1_30 += late_1_30
                total_times_overdue += times_n
                writeoff_amount += writeoff
                loan_count += 1
                
                logger.info(f"Loan {sr_no} parsed: Late1-30={late_1_30}, Overdue={current_overdue}, Times={times_n}, WriteOff={writeoff}")
        
        # Fallback: Look for simpler patterns if main pattern didn't match well
        if loan_count == 0:
            # Look for Y or N followed by numbers
            simple_pattern = re.compile(r'([YN])\s+([YN])\s+(\d+)\s+(\d+)\s+([\d,]+)\s+(\d+)', re.IGNORECASE)
            simple_matches = simple_pattern.findall(text)
            
            for match in simple_matches:
                first_yn, second_yn, n1, n2, n3, n4 = match
                
                if first_yn.upper() == 'Y' or second_yn.upper() == 'Y':
                    has_any_Y = True
                
                n3_val = int(n3.replace(',', ''))
                if n3_val > 1000:
                    writeoff_amount += n3_val
                
                total_times_overdue += int(n4)
                loan_count += 1
        
        # Also check for explicit writeoff in "Details of Write Off" section
        writeoff_detail = re.search(
            r'(?:Unsettled|Details\s+of)\s+Write[\s\-]*off.*?(\d{2}-[A-Za-z]{3}-\d{4})\s+([\d,]+)',
            text, re.IGNORECASE | re.DOTALL
        )
        if writeoff_detail:
            try:
                wo_val = float(writeoff_detail.group(2).replace(',', ''))
                if wo_val > 0:
                    writeoff_amount = max(writeoff_amount, wo_val)
                    logger.info(f"Found writeoff in details section: {wo_val}")
            except:
                pass
        
        return has_any_Y, total_late_1_30, total_times_overdue, writeoff_amount, max(loan_count, 1)
    
    def _extract_overdue_details_90_180(self, text: str) -> int:
        """
        Extract the count of months with 90+ or 180+ overdue from the Overdue Details table.
        
        The Overdue Details table shows monthly overdue amounts for each loan:
        - 180+ row: Shows amounts like "22500 22500 22500 22500 22500" for months in 180+ overdue
        - 90+ row: Shows amounts like "19019 23367 24083 28482 32553" for months in 90+ overdue
        
        Returns: Count of months with non-zero 90+ or 180+ overdue amounts
        """
        count_90_180_months = 0
        
        # Find the Overdue Details section
        overdue_section = re.search(
            r'Overdue\s+Details.*?(?:180\+|90\+).*?(?=Details\s+of\s+Write|Credit\s+Enquiries|Remarks|$)',
            text, 
            re.IGNORECASE | re.DOTALL
        )
        
        if not overdue_section:
            # Try alternative pattern
            overdue_section = re.search(
                r'(?:180\+|90\+).*?(?:Micro\s+Finance|Commercial\s+Bank|Private\s+Sector)',
                text,
                re.IGNORECASE | re.DOTALL
            )
        
        if overdue_section:
            section_text = overdue_section.group(0)
            
            # Pattern to find 180+ overdue row values
            # Format: "0 0 0 0 0 0 0 0 0 0 0 00 0 0 0 0 0 0 22500 22500 22500 22500 22500 180+"
            pattern_180 = re.compile(
                r'((?:\d+\s+)+)180\+',
                re.IGNORECASE
            )
            
            # Pattern to find 90+ overdue row values  
            # Format: "19019 23367 24083 28482 325530 0 0 0 0 0 00 0 0 0 0 0 0 0 0 0 0 0 90+"
            pattern_90 = re.compile(
                r'((?:\d+\s+)+)90\+',
                re.IGNORECASE
            )
            
            # Extract 180+ values
            match_180 = pattern_180.search(section_text)
            if match_180:
                values_str = match_180.group(1)
                values = re.findall(r'\d+', values_str)
                non_zero_count = sum(1 for v in values if int(v) > 0)
                count_90_180_months += non_zero_count
                logger.info(f"Found 180+ overdue: {non_zero_count} months with non-zero values")
            
            # Extract 90+ values
            match_90 = pattern_90.search(section_text)
            if match_90:
                values_str = match_90.group(1)
                values = re.findall(r'\d+', values_str)
                non_zero_count = sum(1 for v in values if int(v) > 0)
                count_90_180_months += non_zero_count
                logger.info(f"Found 90+ overdue: {non_zero_count} months with non-zero values")
        
        # Alternative: Search for patterns directly in text
        # Look for sequences of numbers followed by "180+" or "90+"
        if count_90_180_months == 0:
            # Try to find 180+ pattern
            all_180 = re.findall(r'(\d+)\s+(\d+)\s+(\d+)\s+(\d+)\s+(\d+).*?180\+', text, re.IGNORECASE)
            for match in all_180:
                non_zero = sum(1 for v in match if int(v) > 0)
                count_90_180_months += non_zero
            
            # Try to find 90+ pattern
            all_90 = re.findall(r'(\d+)\s+(\d+)\s+(\d+)\s+(\d+)\s+(\d+).*?90\+', text, re.IGNORECASE)
            for match in all_90:
                non_zero = sum(1 for v in match if int(v) > 0)
                count_90_180_months += non_zero
        
        logger.info(f"Total 90+/180+ overdue months: {count_90_180_months}")
        return count_90_180_months
    
    def _extract_late_1_30_days(self, text: str) -> int:
        """
        Extract the count of late payments (1-30 days) from column (l) in Credit Details.
        
        In the ECIB table, this is shown in patterns like:
        "Y N 0 0 0 0 5" where the first Y/N is "Late 1-30 days" indicator
        Or look for the "16-30 days late" section showing counts.
        
        Returns: Total count of late 1-30 day occurrences
        """
        total_late = 0
        
        # Pattern 1: Look for the Late Payment History section
        # "16-30 days late 1 1 1 1 1 1 1 1 1 1 1 11 1 0 0 0 0 0 0 0 0 0 0"
        late_pattern = re.compile(
            r'(?:16-30|1-30)\s*days?\s*late\s*((?:\d+\s*)+)',
            re.IGNORECASE
        )
        
        match = late_pattern.search(text)
        if match:
            values_str = match.group(1)
            values = re.findall(r'\d+', values_str)
            # Sum up all late payment counts (these are monthly counts)
            total_late = sum(int(v) for v in values if v.isdigit())
            logger.info(f"Found late 1-30 days from history: {total_late}")
        
        # Pattern 2: Count Y's in the "late 1-30 days" column from loan rows
        # In pattern "Y N 0 0 0 0 5", the first Y/N indicates late payments
        if total_late == 0:
            loan_pattern = re.compile(
                r'\b([YN])\s+[YN]\s+\d+\s+\d+\s+[\d,]+\s+\d+',
                re.IGNORECASE
            )
            matches = loan_pattern.findall(text)
            for late_indicator in matches:
                if late_indicator.upper() == 'Y':
                    total_late += 1
        
        return total_late
    
    def extract(self, text: str) -> ECIBData:
        """
        Extract all ECIB fields from text.
        Handles multiple loans - checks if ANY loan fails criteria.
        
        Args:
            text: Raw text extracted from ECIB PDF
            
        Returns:
            ECIBData object with extracted fields
        """
        # Extract basic fields
        raw_cnic = self._extract_with_patterns(text, 'cnic')
        raw_name = self._extract_with_patterns(text, 'name')
        raw_balance = self._extract_with_patterns(text, 'balance')
        raw_principal = self._extract_with_patterns(text, 'principal')
        raw_markup = self._extract_with_patterns(text, 'markup')
        
        # Extract Credit Details table data with correct column mapping
        has_any_Y, total_late_1_30, total_times_n, writeoff_amt, loan_count = self._extract_credit_details_table(text)
        
        # Column (n) from Credit Details is the "# of times account went into overdue by 30+, 60+, 90+, 180+ days"
        # This is the authoritative count - use it for both times_overdue and times_overdue_90_180_plus
        # (They represent the same data from column n)
        
        # Determine flags
        any_loan_overdue = has_any_Y
        any_loan_times_overdue = total_times_n > 0
        any_loan_writeoff = writeoff_amt > 0
        
        # Determine worst-case current overdue (Y if any loan is Y)
        current_overdue = 'Y' if any_loan_overdue else 'N'
        
        # Clean and normalize values
        data = ECIBData(
            cnic=self._normalize_cnic(raw_cnic),
            customer_name=raw_name[:100] if raw_name else None,
            present_balance=self._parse_number(raw_balance),
            current_overdue=current_overdue,
            times_overdue=total_times_n,  # Column (n) - times 30+, 60+, 90+, 180+
            times_late_1_30=total_late_1_30,  # Column (l) - late 1-30 days
            times_overdue_90_180_plus=total_times_n,  # Same as times_overdue - from column (n)
            writeoff_amount=writeoff_amt,
            limit=None,
            principal=self._parse_number(raw_principal),
            markup=self._parse_number(raw_markup),
            total_loans=loan_count,
            loans=[],  # Not using individual loan records anymore
            any_loan_overdue=any_loan_overdue,
            any_loan_times_overdue=any_loan_times_overdue,
            any_loan_writeoff=any_loan_writeoff,
        )
        
        logger.info(f"Extracted ECIB: CNIC={data.cnic}, Name={data.customer_name}, "
                   f"Overdue={data.current_overdue}, TimesN={data.times_overdue}, "
                   f"Late1-30={data.times_late_1_30}, Times90+180+={data.times_overdue_90_180_plus}, "
                   f"Writeoff={data.writeoff_amount}, Loans={data.total_loans}")
        logger.info(f"Flags: any_overdue={any_loan_overdue}, any_times={any_loan_times_overdue}, any_writeoff={any_loan_writeoff}")
        
        return data
    
    def get_text_for_bert(self, text: str, max_length: int = 512) -> str:
        """
        Prepare text for BERT classification.
        Extracts relevant portions of the ECIB for classification.
        """
        key_phrases = [
            'current overdue',
            'times account went',
            'write off',
            'waived off',
            'overdue',
            'outstanding',
            'balance',
        ]
        
        lines = text.split('\n')
        relevant_lines = []
        
        for line in lines:
            line_lower = line.lower()
            if any(phrase in line_lower for phrase in key_phrases):
                relevant_lines.append(line.strip())
        
        if relevant_lines:
            result = ' '.join(relevant_lines)
        else:
            result = text
        
        if len(result) > max_length:
            result = result[:max_length]
        
        return result


# Singleton instance
_extractor = None

def get_extractor() -> ECIBExtractor:
    """Get or create extractor singleton"""
    global _extractor
    if _extractor is None:
        _extractor = ECIBExtractor()
    return _extractor


def extract_ecib_data(text: str) -> ECIBData:
    """Convenience function to extract ECIB data"""
    return get_extractor().extract(text)
