from django.core.management.base import BaseCommand
from django.contrib.auth.models import User, Group
from core.models import CSRProfile
from portal.models import Trainer

class Command(BaseCommand):
    help = 'Creates default users (Super Admin, CSR, Trainer) with appropriate profiles'

    def handle(self, *args, **options):
        # 1. Super Admin
        admin_username = 'admin_user'
        if not User.objects.filter(username=admin_username).exists():
            User.objects.create_superuser(
                username=admin_username,
                email='admin@example.com',
                password='SuperPassword123!'
            )
            self.stdout.write(self.style.SUCCESS(f'Superuser "{admin_username}" created.'))
        else:
            self.stdout.write(self.style.WARNING(f'Superuser "{admin_username}" already exists.'))

        # 2. CSR User & Profile
        csr_username = 'csr_user'
        csr_password = 'CsrPassword123!'
        
        csr_group, _ = Group.objects.get_or_create(name='CSR')
        
        if not User.objects.filter(username=csr_username).exists():
            csr_user = User.objects.create_user(
                username=csr_username,
                email='csr@example.com',
                password=csr_password
            )
            csr_user.groups.add(csr_group)
            
            # Create Profile
            CSRProfile.objects.create(
                user=csr_user,
                full_name='Default CSR',
                is_active=True,
                lead_role=True  # Making default CSR a lead for convenience
            )
            self.stdout.write(self.style.SUCCESS(f'CSR user "{csr_username}" created.'))
        else:
            self.stdout.write(self.style.WARNING(f'CSR user "{csr_username}" already exists.'))

        # 3. Trainer User & Profile
        trainer_username = 'trainer_user'
        trainer_password = 'TrainerPassword123!'
        
        trainer_group, _ = Group.objects.get_or_create(name='Trainer')
        
        if not User.objects.filter(username=trainer_username).exists():
            trainer_user = User.objects.create_user(
                username=trainer_username,
                email='trainer@example.com',
                password=trainer_password
            )
            trainer_user.groups.add(trainer_group)
            
            # Create Profile
            Trainer.objects.create(
                user=trainer_user,
                name='Default Trainer',
                is_active=True
            )
            self.stdout.write(self.style.SUCCESS(f'Trainer user "{trainer_username}" created.'))
        else:
            self.stdout.write(self.style.WARNING(f'Trainer user "{trainer_username}" already exists.'))
