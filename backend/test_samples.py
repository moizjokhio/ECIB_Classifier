"""Test script for ECIB classification on sample files"""
import os
from pdf_reader import extract_text_from_pdf_path
from extractor import ECIBExtractor

sample_dir = r'C:\Users\dell\ECIB_Classifier\sample'
ext = ECIBExtractor()

print('ECIB CLASSIFICATION - FINAL RESULTS')
print('='*100)

results = []
for filename in sorted(os.listdir(sample_dir)):
    if filename.endswith('.pdf'):
        filepath = os.path.join(sample_dir, filename)
        try:
            text = extract_text_from_pdf_path(filepath)
            data = ext.extract(text)
            
            # Determine result
            if data.any_loan_overdue or data.any_loan_times_overdue or data.any_loan_writeoff:
                result = 'FALSE'
                reasons = []
                if data.any_loan_overdue:
                    reasons.append('CurrentOverdue=Y')
                if data.any_loan_times_overdue:
                    reasons.append(f'TimesOverdue={data.times_overdue}')
                if data.any_loan_writeoff:
                    reasons.append(f'Writeoff={data.writeoff_amount}')
                reason = ', '.join(reasons)
            else:
                result = 'TRUE'
                reason = 'All conditions met (Overdue=N, Times=0, Writeoff=0)'
            
            results.append({
                'file': filename,
                'result': result,
                'cnic': data.cnic,
                'name': data.customer_name,
                'overdue': data.current_overdue,
                'times': data.times_overdue,
                'late_1_30': data.times_late_1_30 or 0,
                'times_90_180': data.times_overdue_90_180_plus or 0,
                'writeoff': data.writeoff_amount,
                'reason': reason
            })
        except Exception as e:
            results.append({'file': filename, 'result': 'ERROR', 'reason': str(e)})

# Print summary table
print(f"{'File':<20} {'Result':<8} {'OD':<4} {'Late1-30':<10} {'90+/180+':<10} {'Writeoff':<12} {'CNIC'}")
print('-'*100)
for r in results:
    if r['result'] == 'ERROR':
        print(f"{r['file']:<20} ERROR: {r['reason']}")
    else:
        overdue = r['overdue'] or '?'
        late_1_30 = r.get('late_1_30', 0)
        times_90_180 = r.get('times_90_180', 0)
        writeoff = r['writeoff'] or 0
        print(f"{r['file']:<20} {r['result']:<8} {overdue:<4} {late_1_30:<10} {times_90_180:<10} {writeoff:<12.0f} {r['cnic']}")

print('='*100)
print()
print('DETAILED CLASSIFICATION REASONS:')
print('-'*100)
for r in results:
    if r['result'] != 'ERROR':
        print(f"{r['file']}: {r['result']} - {r['reason']}")
