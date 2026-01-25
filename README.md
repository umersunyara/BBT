# BBT Management System

This is the repository for the BBT Management System, a comprehensive platform for managing educational courses, trainers, students, and billing.

## Documentation
*   [System Architecture & Diagrams](ARCHITECTURE.md) - Detailed breakdown of system flow and components.
*   [Portal Documentation](PORTAL_README.md) - Admin and user guide for the portal.

## Deployment
This project is configured for deployment on **Railway**.
- **Backend**: Django (Gunicorn)
- **Database**: PostgreSQL (Supabase/Railway)
- **Static Files**: Whitenoise

## Quick Start
1.  **Clone the repository**
2.  **Install dependencies**: `pip install -r requirements.txt`
3.  **Run migrations**: `python manage.py migrate`
4.  **Run server**: `python manage.py runserver`
