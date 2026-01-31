"""
Django management command to import data from a PostgreSQL db_dump.sql file.
Parses COPY blocks and imports data while preventing duplicates.
"""
from django.core.management.base import BaseCommand, CommandError
from django.contrib.auth.models import User
from django.utils import timezone
from django.db import transaction
from datetime import datetime, date
from decimal import Decimal
import re
import os


class Command(BaseCommand):
    help = 'Import data from a PostgreSQL dump file (db_dump.sql)'

    def add_arguments(self, parser):
        parser.add_argument(
            'dump_file',
            type=str,
            help='Path to the SQL dump file'
        )
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Parse and show what would be imported without making changes'
        )

    def handle(self, *args, **options):
        dump_file = options['dump_file']
        dry_run = options.get('dry_run', False)
        
        if not os.path.exists(dump_file):
            raise CommandError(f"File not found: {dump_file}")
        
        self.stdout.write(f"Reading dump file: {dump_file}")
        
        # Read and parse the file
        try:
            with open(dump_file, 'r', encoding='utf-8') as f:
                content = f.read()
        except Exception as e:
            raise CommandError(f"Failed to read file: {e}")
        
        # Parse COPY blocks
        copy_blocks = self.parse_copy_blocks(content)
        self.stdout.write(f"Found {len(copy_blocks)} COPY blocks")
        
        for table_name in copy_blocks:
            self.stdout.write(f"  - {table_name}: {len(copy_blocks[table_name])} rows")
        
        if dry_run:
            self.stdout.write(self.style.WARNING("\n[DRY RUN] No changes made."))
            return
        
        # Import in correct order (respecting foreign keys)
        with transaction.atomic():
            self.import_users(copy_blocks.get('public.auth_user', []))
            self.import_courses(copy_blocks.get('public.example_course', []))
            self.import_csr_profiles(copy_blocks.get('public.example_csrprofile', []))
            self.import_batches(copy_blocks.get('public.example_batch', []))
            self.import_students(copy_blocks.get('public.example_student', []))
            self.import_student_courses(copy_blocks.get('public.example_student_courses', []))
            self.import_invoice_settings(copy_blocks.get('public.example_invoicesettings', []))
            self.import_student_invoices(copy_blocks.get('public.example_studentinvoice', []))
            # Portal tables
            self.import_trainers(copy_blocks.get('public.portal_trainer', []))
            self.import_trainer_courses(copy_blocks.get('public.portal_trainercourse', []))
            self.import_lectures(copy_blocks.get('public.portal_lecture', []))
            self.import_attendance(copy_blocks.get('public.portal_attendance', []))
        
        self.stdout.write(self.style.SUCCESS("\nImport completed successfully!"))

    def parse_copy_blocks(self, content):
        """Parse PostgreSQL COPY blocks from dump content."""
        blocks = {}
        
        # Pattern: COPY table_name (columns) FROM stdin;
        # followed by data lines until \. on a line by itself
        copy_pattern = r'COPY\s+([\w.]+)\s*\([^)]+\)\s*FROM\s+stdin;\s*\n(.*?)\n\\\\?\.'
        
        matches = re.findall(copy_pattern, content, re.DOTALL)
        
        for table_name, data_block in matches:
            lines = data_block.strip().split('\n')
            rows = []
            for line in lines:
                if line.strip() and line.strip() != '\\.':
                    # Tab-separated values, handle \N for NULL
                    values = line.split('\t')
                    values = [None if v == '\\N' else v for v in values]
                    rows.append(values)
            blocks[table_name] = rows
        
        return blocks

    def parse_timestamp(self, ts_str):
        """Parse PostgreSQL timestamp string."""
        if not ts_str:
            return None
        try:
            # Format: 2025-07-01 13:58:27.894235+00
            if '+' in ts_str:
                ts_str = ts_str.split('+')[0].strip()
            dt = datetime.strptime(ts_str, '%Y-%m-%d %H:%M:%S.%f')
            return timezone.make_aware(dt)
        except ValueError:
            try:
                dt = datetime.strptime(ts_str, '%Y-%m-%d %H:%M:%S')
                return timezone.make_aware(dt)
            except:
                return None

    def parse_date(self, date_str):
        """Parse date string."""
        if not date_str:
            return None
        try:
            return datetime.strptime(date_str, '%Y-%m-%d').date()
        except:
            return None

    def parse_bool(self, val):
        """Parse PostgreSQL boolean."""
        if val is None:
            return False
        return val.lower() in ('t', 'true', '1', 'yes')

    def parse_int(self, val):
        """Parse integer, return 0 for None."""
        if val is None:
            return 0
        try:
            return int(val)
        except:
            return 0

    def parse_decimal(self, val):
        """Parse decimal value."""
        if val is None:
            return Decimal('0')
        try:
            return Decimal(val)
        except:
            return Decimal('0')

    def import_users(self, rows):
        """Import auth_user records."""
        from django.contrib.auth.models import User
        
        self.stdout.write(f"\nImporting {len(rows)} users...")
        created = updated = 0
        
        # Columns: id, password, last_login, is_superuser, username, first_name, last_name, email, is_staff, is_active, date_joined
        for row in rows:
            try:
                user_id = self.parse_int(row[0])
                password = row[1] or ''
                last_login = self.parse_timestamp(row[2])
                is_superuser = self.parse_bool(row[3])
                username = row[4]
                first_name = row[5] or ''
                last_name = row[6] or ''
                email = row[7] or ''
                is_staff = self.parse_bool(row[8])
                is_active = self.parse_bool(row[9])
                date_joined = self.parse_timestamp(row[10]) or timezone.now()
                
                user, was_created = User.objects.update_or_create(
                    username=username,
                    defaults={
                        'password': password,
                        'last_login': last_login,
                        'is_superuser': is_superuser,
                        'first_name': first_name,
                        'last_name': last_name,
                        'email': email,
                        'is_staff': is_staff,
                        'is_active': is_active,
                        'date_joined': date_joined,
                    }
                )
                
                # Store old_id -> new_id mapping for FK resolution
                if not hasattr(self, 'user_id_map'):
                    self.user_id_map = {}
                self.user_id_map[user_id] = user.id
                
                if was_created:
                    created += 1
                else:
                    updated += 1
            except Exception as e:
                self.stdout.write(self.style.WARNING(f"  Error importing user: {e}"))
        
        self.stdout.write(f"  Users - Created: {created}, Updated: {updated}")

    def import_courses(self, rows):
        """Import example_course records."""
        from core.models import Course
        
        self.stdout.write(f"\nImporting {len(rows)} courses...")
        created = updated = 0
        
        # Columns: id, name, trainer_name, price, duration, created_at, updated_at
        self.course_id_map = {}
        
        for row in rows:
            try:
                old_id = self.parse_int(row[0])
                name = row[1]
                trainer_name = row[2] or ''
                price = self.parse_decimal(row[3])
                duration = row[4] or 'weekend'
                created_at = self.parse_timestamp(row[5]) or timezone.now()
                
                course, was_created = Course.objects.update_or_create(
                    name=name,
                    defaults={
                        'trainer_name': trainer_name,
                        'price': price,
                        'duration': duration,
                    }
                )
                
                self.course_id_map[old_id] = course.id
                
                if was_created:
                    created += 1
                else:
                    updated += 1
            except Exception as e:
                self.stdout.write(self.style.WARNING(f"  Error importing course: {e}"))
        
        self.stdout.write(f"  Courses - Created: {created}, Updated: {updated}")

    def import_csr_profiles(self, rows):
        """Import example_csrprofile records."""
        from core.models import CSRProfile
        
        self.stdout.write(f"\nImporting {len(rows)} CSR profiles...")
        created = updated = 0
        
        # Columns: id, full_name, is_active, lead_role, date_joined, last_login, user_id
        self.csr_id_map = {}
        
        for row in rows:
            try:
                old_id = self.parse_int(row[0])
                full_name = row[1]
                is_active = self.parse_bool(row[2])
                lead_role = self.parse_bool(row[3])
                date_joined = self.parse_timestamp(row[4]) or timezone.now()
                last_login = self.parse_timestamp(row[5])
                old_user_id = self.parse_int(row[6])
                
                # Map old user_id to new user_id
                new_user_id = getattr(self, 'user_id_map', {}).get(old_user_id, old_user_id)
                
                try:
                    user = User.objects.get(id=new_user_id)
                except User.DoesNotExist:
                    self.stdout.write(self.style.WARNING(f"  User {new_user_id} not found for CSR {full_name}"))
                    continue
                
                csr, was_created = CSRProfile.objects.update_or_create(
                    user=user,
                    defaults={
                        'full_name': full_name,
                        'is_active': is_active,
                        'lead_role': lead_role,
                        'date_joined': date_joined,
                        'last_login': last_login,
                    }
                )
                
                self.csr_id_map[old_id] = csr.id
                
                if was_created:
                    created += 1
                else:
                    updated += 1
            except Exception as e:
                self.stdout.write(self.style.WARNING(f"  Error importing CSR: {e}"))
        
        self.stdout.write(f"  CSR Profiles - Created: {created}, Updated: {updated}")

    def import_batches(self, rows):
        """Import example_batch records."""
        from core.models import Batch, CSRProfile
        
        self.stdout.write(f"\nImporting {len(rows)} batches...")
        created = updated = 0
        
        # Columns: id, batch_number, created_at, updated_at, created_by_id, status
        self.batch_id_map = {}
        
        for row in rows:
            try:
                old_id = self.parse_int(row[0])
                batch_number = row[1]
                created_at = self.parse_timestamp(row[2]) or timezone.now()
                old_csr_id = self.parse_int(row[4]) if row[4] else None
                status = row[5] if len(row) > 5 else 'active'
                
                # Map CSR ID
                new_csr_id = getattr(self, 'csr_id_map', {}).get(old_csr_id) if old_csr_id else None
                csr = CSRProfile.objects.filter(id=new_csr_id).first() if new_csr_id else None
                
                batch, was_created = Batch.objects.update_or_create(
                    batch_number=batch_number,
                    defaults={
                        'status': status or 'active',
                        'created_by': csr,
                    }
                )
                
                self.batch_id_map[old_id] = batch.id
                
                if was_created:
                    created += 1
                else:
                    updated += 1
            except Exception as e:
                self.stdout.write(self.style.WARNING(f"  Error importing batch: {e}"))
        
        self.stdout.write(f"  Batches - Created: {created}, Updated: {updated}")

    def import_students(self, rows):
        """Import example_student records."""
        from core.models import Student, Batch, CSRProfile
        
        self.stdout.write(f"\nImporting {len(rows)} students...")
        created = updated = skipped = 0
        
        # Columns (based on db_dump.sql structure):
        # id, name, guardian_name, phone_number, cnic, discount, total_fees, discounted_price,
        # advance_payment, second_installment, due_date, invoice_number, payment_status,
        # created_at, updated_at, batch_id, created_by_id, created_by_name, schedule,
        # payment_method, total_amount, balance, second_installment_due_date
        self.student_id_map = {}
        
        for row in rows:
            try:
                old_id = self.parse_int(row[0])
                name = row[1]
                guardian_name = row[2] or ''
                phone_number = row[3] or ''
                cnic = row[4] or ''
                discount = self.parse_decimal(row[5])
                total_fees = self.parse_int(row[6])
                discounted_price = self.parse_int(row[7])
                advance_payment = self.parse_int(row[8])
                second_installment = self.parse_int(row[9])
                due_date = self.parse_date(row[10])
                invoice_number = row[11]
                payment_status = row[12] or 'pending'
                created_at = self.parse_timestamp(row[13]) or timezone.now()
                old_batch_id = self.parse_int(row[15])
                old_csr_id = self.parse_int(row[16]) if row[16] else None
                created_by_name = row[17] or ''
                schedule = row[18] or 'weekend'
                payment_method = row[19] or 'cash'
                total_amount = self.parse_int(row[20])
                balance = self.parse_int(row[21])
                second_due_date = self.parse_date(row[22]) if len(row) > 22 else None
                
                # Map batch ID
                new_batch_id = getattr(self, 'batch_id_map', {}).get(old_batch_id)
                if not new_batch_id:
                    self.stdout.write(self.style.WARNING(f"  Batch {old_batch_id} not found for student {name}"))
                    skipped += 1
                    continue
                
                try:
                    batch = Batch.objects.get(id=new_batch_id)
                except Batch.DoesNotExist:
                    skipped += 1
                    continue
                
                # Map CSR ID
                new_csr_id = getattr(self, 'csr_id_map', {}).get(old_csr_id) if old_csr_id else None
                csr = CSRProfile.objects.filter(id=new_csr_id).first() if new_csr_id else None
                
                # Check for existing student by name + phone + batch
                student, was_created = Student.objects.update_or_create(
                    name=name,
                    phone_number=phone_number,
                    batch=batch,
                    defaults={
                        'guardian_name': guardian_name,
                        'cnic': cnic,
                        'discount': discount,
                        'total_fees': total_fees,
                        'discounted_price': discounted_price,
                        'advance_payment': advance_payment,
                        'second_installment': second_installment,
                        'due_date': due_date,
                        'invoice_number': invoice_number,
                        'payment_status': payment_status,
                        'created_by': csr,
                        'created_by_name': created_by_name,
                        'schedule': schedule,
                        'payment_method': payment_method,
                        'total_amount': total_amount,
                        'balance': balance,
                        'second_installment_due_date': second_due_date,
                    }
                )
                
                self.student_id_map[old_id] = student.id
                
                if was_created:
                    created += 1
                else:
                    updated += 1
                
                if (created + updated) % 50 == 0:
                    self.stdout.write(".", ending="")
                    self.stdout.flush()
                    
            except Exception as e:
                self.stdout.write(self.style.WARNING(f"\n  Error importing student {row[1]}: {e}"))
                skipped += 1
        
        self.stdout.write(f"\n  Students - Created: {created}, Updated: {updated}, Skipped: {skipped}")

    def import_student_courses(self, rows):
        """Import example_student_courses M2M relationships."""
        from core.models import Student, Course
        
        self.stdout.write(f"\nImporting {len(rows)} student-course relationships...")
        created = skipped = 0
        
        # Columns: id, student_id, course_id
        for row in rows:
            try:
                old_student_id = self.parse_int(row[1])
                old_course_id = self.parse_int(row[2])
                
                new_student_id = getattr(self, 'student_id_map', {}).get(old_student_id)
                new_course_id = getattr(self, 'course_id_map', {}).get(old_course_id)
                
                if not new_student_id or not new_course_id:
                    skipped += 1
                    continue
                
                try:
                    student = Student.objects.get(id=new_student_id)
                    course = Course.objects.get(id=new_course_id)
                    student.courses.add(course)
                    created += 1
                except (Student.DoesNotExist, Course.DoesNotExist):
                    skipped += 1
                    
            except Exception as e:
                skipped += 1
        
        self.stdout.write(f"  Student-Course links - Added: {created}, Skipped: {skipped}")

    def import_invoice_settings(self, rows):
        """Import example_invoicesettings records."""
        from core.models import InvoiceSettings, CSRProfile
        
        self.stdout.write(f"\nImporting {len(rows)} invoice settings...")
        created = updated = 0
        
        # Columns: id, current_serial_number, school_name, bank_name, account_number, iban_number, created_at, updated_at, csr_id
        for row in rows:
            try:
                current_serial = self.parse_int(row[1])
                school_name = row[2] or ''
                bank_name = row[3] or ''
                account_number = row[4] or ''
                iban_number = row[5] or ''
                old_csr_id = self.parse_int(row[8])
                
                new_csr_id = getattr(self, 'csr_id_map', {}).get(old_csr_id)
                if not new_csr_id:
                    continue
                
                try:
                    csr = CSRProfile.objects.get(id=new_csr_id)
                except CSRProfile.DoesNotExist:
                    continue
                
                settings, was_created = InvoiceSettings.objects.update_or_create(
                    csr=csr,
                    defaults={
                        'current_serial_number': current_serial,
                        'school_name': school_name,
                        'bank_name': bank_name,
                        'account_number': account_number,
                        'iban_number': iban_number,
                    }
                )
                
                if was_created:
                    created += 1
                else:
                    updated += 1
            except Exception as e:
                self.stdout.write(self.style.WARNING(f"  Error: {e}"))
        
        self.stdout.write(f"  Invoice Settings - Created: {created}, Updated: {updated}")

    def import_student_invoices(self, rows):
        """Import example_studentinvoice records."""
        from core.models import StudentInvoice, Student
        
        self.stdout.write(f"\nImporting {len(rows)} student invoices...")
        created = updated = skipped = 0
        
        # Columns: id, present_invoice_no, pending_invoice_no, created_at, updated_at, student_id
        for row in rows:
            try:
                present_no = self.parse_int(row[1])
                pending_no = self.parse_int(row[2])
                old_student_id = self.parse_int(row[5])
                
                new_student_id = getattr(self, 'student_id_map', {}).get(old_student_id)
                if not new_student_id:
                    skipped += 1
                    continue
                
                try:
                    student = Student.objects.get(id=new_student_id)
                except Student.DoesNotExist:
                    skipped += 1
                    continue
                
                invoice, was_created = StudentInvoice.objects.update_or_create(
                    student=student,
                    defaults={
                        'present_invoice_no': present_no,
                        'pending_invoice_no': pending_no,
                    }
                )
                
                if was_created:
                    created += 1
                else:
                    updated += 1
            except Exception as e:
                pass
        
        self.stdout.write(f"  Student Invoices - Created: {created}, Updated: {updated}, Skipped: {skipped}")

    def import_trainers(self, rows):
        """Import portal_trainer records."""
        try:
            from portal.models import Trainer
        except ImportError:
            self.stdout.write("  Skipping trainers (portal app not found)")
            return
        
        self.stdout.write(f"\nImporting {len(rows)} trainers...")
        created = updated = 0
        self.trainer_id_map = {}
        
        # Columns: id, name, is_active, created_at, updated_at, user_id
        for row in rows:
            try:
                old_id = self.parse_int(row[0])
                name = row[1]
                is_active = self.parse_bool(row[2])
                old_user_id = self.parse_int(row[5])
                
                new_user_id = getattr(self, 'user_id_map', {}).get(old_user_id, old_user_id)
                
                try:
                    user = User.objects.get(id=new_user_id)
                except User.DoesNotExist:
                    continue
                
                trainer, was_created = Trainer.objects.update_or_create(
                    user=user,
                    defaults={
                        'name': name,
                        'is_active': is_active,
                    }
                )
                
                self.trainer_id_map[old_id] = trainer.id
                
                if was_created:
                    created += 1
                else:
                    updated += 1
            except Exception as e:
                pass
        
        self.stdout.write(f"  Trainers - Created: {created}, Updated: {updated}")

    def import_trainer_courses(self, rows):
        """Import portal_trainercourse records."""
        try:
            from portal.models import TrainerCourse, Trainer
            from core.models import Course, Batch
        except ImportError:
            self.stdout.write("  Skipping trainer courses (portal app not found)")
            return
        
        self.stdout.write(f"\nImporting {len(rows)} trainer courses...")
        created = skipped = 0
        self.trainer_course_id_map = {}
        
        for row in rows:
            try:
                old_id = self.parse_int(row[0])
                old_course_id = self.parse_int(row[4])
                old_trainer_id = self.parse_int(row[5])
                old_batch_id = self.parse_int(row[6]) if row[6] else None
                schedule = row[7] if len(row) > 7 else None
                
                new_course_id = getattr(self, 'course_id_map', {}).get(old_course_id)
                new_trainer_id = getattr(self, 'trainer_id_map', {}).get(old_trainer_id)
                new_batch_id = getattr(self, 'batch_id_map', {}).get(old_batch_id) if old_batch_id else None
                
                if not new_course_id or not new_trainer_id:
                    skipped += 1
                    continue
                
                trainer = Trainer.objects.filter(id=new_trainer_id).first()
                course = Course.objects.filter(id=new_course_id).first()
                batch = Batch.objects.filter(id=new_batch_id).first() if new_batch_id else None
                
                if not trainer or not course:
                    skipped += 1
                    continue
                
                tc, was_created = TrainerCourse.objects.get_or_create(
                    trainer=trainer,
                    course=course,
                    batch=batch,
                    defaults={'schedule': schedule}
                )
                
                self.trainer_course_id_map[old_id] = tc.id
                if was_created:
                    created += 1
            except Exception as e:
                skipped += 1
        
        self.stdout.write(f"  Trainer Courses - Created: {created}, Skipped: {skipped}")

    def import_lectures(self, rows):
        """Import portal_lecture records."""
        try:
            from portal.models import Lecture, TrainerCourse
        except ImportError:
            return
        
        self.stdout.write(f"\nImporting {len(rows)} lectures...")
        created = skipped = 0
        self.lecture_id_map = {}
        
        for row in rows:
            try:
                old_id = self.parse_int(row[0])
                lecture_number = self.parse_int(row[1])
                date_val = self.parse_date(row[2])
                start_time = row[3]
                end_time = row[4]
                old_tc_id = self.parse_int(row[6])
                
                new_tc_id = getattr(self, 'trainer_course_id_map', {}).get(old_tc_id)
                if not new_tc_id:
                    skipped += 1
                    continue
                
                tc = TrainerCourse.objects.filter(id=new_tc_id).first()
                if not tc:
                    skipped += 1
                    continue
                
                lecture, was_created = Lecture.objects.get_or_create(
                    trainer_course=tc,
                    lecture_number=lecture_number,
                    defaults={
                        'date': date_val,
                        'start_time': start_time,
                        'end_time': end_time,
                    }
                )
                
                self.lecture_id_map[old_id] = lecture.id
                if was_created:
                    created += 1
            except Exception as e:
                skipped += 1
        
        self.stdout.write(f"  Lectures - Created: {created}, Skipped: {skipped}")

    def import_attendance(self, rows):
        """Import portal_attendance records."""
        try:
            from portal.models import Attendance, Lecture, Trainer
            from core.models import Student
        except ImportError:
            return
        
        self.stdout.write(f"\nImporting {len(rows)} attendance records...")
        created = skipped = 0
        
        for row in rows:
            try:
                status = row[1] or 'present'
                old_lecture_id = self.parse_int(row[3])
                old_trainer_id = self.parse_int(row[4])
                old_student_id = self.parse_int(row[5])
                
                new_lecture_id = getattr(self, 'lecture_id_map', {}).get(old_lecture_id)
                new_trainer_id = getattr(self, 'trainer_id_map', {}).get(old_trainer_id)
                new_student_id = getattr(self, 'student_id_map', {}).get(old_student_id)
                
                if not all([new_lecture_id, new_trainer_id, new_student_id]):
                    skipped += 1
                    continue
                
                lecture = Lecture.objects.filter(id=new_lecture_id).first()
                trainer = Trainer.objects.filter(id=new_trainer_id).first()
                student = Student.objects.filter(id=new_student_id).first()
                
                if not all([lecture, trainer, student]):
                    skipped += 1
                    continue
                
                att, was_created = Attendance.objects.get_or_create(
                    lecture=lecture,
                    student=student,
                    defaults={
                        'status': status,
                        'marked_by': trainer,
                    }
                )
                
                if was_created:
                    created += 1
            except:
                skipped += 1
        
        self.stdout.write(f"  Attendance - Created: {created}, Skipped: {skipped}")
