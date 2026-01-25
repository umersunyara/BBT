from django.core.management.base import BaseCommand
from core.models import Student, Batch, Course, CSRProfile
from django.contrib.auth.models import User
from django.utils import timezone
from datetime import datetime
import openpyxl
import sys

class Command(BaseCommand):
    help = 'Import students from Excel'

    def handle(self, *args, **options):
        file_path = "/Users/ahmadabdullah/Downloads/akti management system/Copy of student_All details_report-159.xlsx"
        self.stdout.write(f"Reading {file_path}...")
        
        try:
            wb = openpyxl.load_workbook(file_path, data_only=True)
            sheet = wb.active
        except Exception as e:
            self.stdout.write(self.style.ERROR(f"Failed to load excel: {e}"))
            return

        headers = [cell.value for cell in sheet[1]]
        # Simple column mapping by index based on previous inspection
        # 0: ID, 1: Name, 2: Course, 3: Status, 4: CSR, 5: Phone, 6: Email(skip)
        # 7: Batch, 8: Reg Date, 9: Due Date
        # 10: Orig Price, 11: Disc Price, 12: Adv Pay, 13: 2nd Inst, 14: Bal, 15: Total
        
        # Start from row 2
        count_created = 0
        count_updated = 0
        
        for row_idx, row in enumerate(sheet.iter_rows(min_row=2, values_only=True), start=2):
            try:
                # Extract values
                s_name = row[1]
                if not s_name: continue # Skip empty rows
                
                course_name = row[2]
                status_str = row[3] # "Paid" or "Pending"
                csr_name = row[4]
                phone = str(row[5]) if row[5] else ""
                batch_str = row[7]
                reg_date_val = row[8]
                due_date_val = row[9]
                
                orig_price = row[10] or 0
                disc_price = row[11] or 0
                adv_payment = row[12] or 0
                sec_inst = row[13] or 0
                balance = row[14] or 0
                total_amt = row[15] or 0
                
                # --- Map Fields ---
                
                # 1. Batch
                batch = None
                if batch_str:
                    batch, _ = Batch.objects.get_or_create(batch_number=batch_str)
                else:
                    # Fallback batch
                    batch, _ = Batch.objects.get_or_create(batch_number="Unknown Batch")

                # 2. Course
                course = None
                if course_name:
                    # Try exact match first, then case insensitive
                    course = Course.objects.filter(name__iexact=course_name).first()
                    if not course:
                        self.stdout.write(self.style.WARNING(f"Creating new course: {course_name}"))
                        course = Course.objects.create(name=course_name, price=orig_price, duration="weekend")
                
                # 3. CSR
                csr_profile = None
                if csr_name:
                    csr_profile = CSRProfile.objects.filter(full_name__iexact=csr_name).first()
                    # If fuzzy match needed, implement here. For now exact/iexact.
                
                # 4. Dates
                # Excel might allow strings or datetime objects
                def parse_date(d):
                    if not d: return None
                    if isinstance(d, datetime): return d.date()
                    try:
                        # Try parsing string "YYYY-MM-DD"
                        if isinstance(d, str):
                            # clean
                            d = d.strip()
                            # Handle "2025-07-03" or "03-07-2025" or "03/07/2025"
                            # Attempt generic parser or simple strategy?
                            # Previous sample showed "2025-07-03" (could be string or date check inspect output again?)
                            # Sample output: '2025-07-03'
                            return datetime.strptime(d, "%Y-%m-%d").date()
                    except:
                        return None
                    return None

                reg_date = parse_date(reg_date_val) or timezone.now().date()
                due_date = parse_date(due_date_val)
                
                # Make reg_date timezone aware for created_at (DateTimeField)
                created_at = timezone.make_aware(datetime.combine(reg_date, datetime.min.time()))

                # 5. Payment Status
                payment_status = 'paid' if str(status_str).lower() == 'paid' else 'pending'

                # 6. Discount calc
                # discount = ((orig - disc)/orig)*100
                discount_pct = 0
                try:
                    if orig_price and float(orig_price) > 0:
                        discount_pct = ((float(orig_price) - float(disc_price)) / float(orig_price)) * 100
                except:
                    pass

                # Create/Update Student
                # Identification by Phone or Name?
                # Phone should be unique ideally, but let's assume Name+Phone combo or just clean create.
                # User said "push this data to db", implies creating new or updating.
                # I'll check if exists by Name + Phone to avoid dupes?
                student, created = Student.objects.update_or_create(
                    name=s_name,
                    phone_number=phone,
                    defaults={
                        'batch': batch,
                        'created_by': csr_profile,
                        'created_by_name': csr_name or "",
                        'payment_status': payment_status,
                        'created_at': created_at,
                        'due_date': due_date,
                        'total_fees': int(orig_price),
                        'discounted_price': int(disc_price),
                        'discount': round(discount_pct, 2),
                        'advance_payment': int(adv_payment),
                        'second_installment': int(sec_inst),
                        'balance': int(balance),
                        'total_amount': int(total_amt),
                        # Default fields
                        'schedule': 'weekend', # Default
                        'payment_method': 'cash',
                        'guardian_name': '',
                    }
                )
                
                if course:
                    student.courses.add(course)
                    
                if created:
                    count_created += 1
                else:
                    count_updated += 1
                
                self.stdout.write(".", ending="")
                self.stdout.flush()

            except Exception as e:
                self.stdout.write(self.style.ERROR(f"\nError row {row_idx}: {e}"))
        
        self.stdout.write(f"\nDone. Created: {count_created}, Updated: {count_updated}")
