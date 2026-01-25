# BBT Management System

This is the repository for the **BBT Management System**, a comprehensive platform for managing educational courses, trainers, students, and billing for incubation centers.

## Deployment
This project is configured for deployment on **Railway**.
- **Backend**: Django (Gunicorn)
- **Database**: PostgreSQL (Supabase/Railway)
- **Static Files**: Whitenoise

---

## System Architecture

### 1. High-Level Architecture
The system follows a standard Model-View-Template (MVT) architecture provided by Django.

```mermaid
graph TD
    Client[Web Client / Browser]
    LB[Load Balancer / Reverse Proxy]
    App[Django Application Server]
    DB[(PostgreSQL Database)]
    Static[Static Files / Whitenoise]

    Client -->|HTTP/HTTPS| LB
    LB -->|WSGI| App
    App -->|SQL| DB
    App -->|File Access| Static
```

### 2. User Authentication Flow
Describes how users (Admins, CSRs, Trainers) log in and are routed to dashboards.

```mermaid
sequenceDiagram
    participant User
    participant View as LoginView
    participant Auth as Auth System
    participant DB as Database
    participant Redirect as Router

    User->>View: POST /login/ (username, password)
    View->>Auth: authenticate(username, password)
    Auth->>DB: Validate Credentials
    DB-->>Auth: User Object or None
    Auth-->>View: Session Active
    View->>View: Check User Role
    alt is_staff (Super Admin)
        View->>Redirect: Redirect to Admin Dashboard
    else has csr_profile
        View->>Redirect: Redirect to CSR Dashboard
    else has trainer_profile
        View->>Redirect: Redirect to Trainer Dashboard
    else No Role
        View->>User: Error Message
    end
```

### 3. Student Enrollment Flow (CSR)
The core business process of enrolling a student, calculating fees, and assigning them to batches.

```mermaid
graph LR
    CSR[CSR Agent]
    Form[Student Registration Form]
    Logic[Enrollment Logic]
    DB[(Database)]

    CSR -->|Input Data| Form
    Form -->|POST Request| Logic
    Logic -->|Verify| DB(Check Batch Exists)
    Logic -->|Calculate| Logic(Apply Discount & Fees)
    Logic -->|Transaction| DB(Create Student Record)
    Logic -->|Transaction| DB(Link Courses M2M)
    DB -->|Success| CSR
```

### 4. Database Schema Relationships
The data model relies on relational links between users, profiles, and academic entities.

```mermaid
erDiagram
    User ||--o| CSRProfile : "has"
    User ||--o| Trainer : "has"
    Trainer ||--o{ TrainerCourse : "assignments"
    TrainerCourse }|--|| Course : "teaches"
    TrainerCourse }|--|| Batch : "in"
    Student }|--|| Batch : "belongs to"
    Student }|--|{ Course : "enrolled in"
    Student ||--o{ Attendance : "records"
    Lecture ||--o{ Attendance : "contains"
    TrainerCourse ||--o{ Lecture : "has"
    CSRProfile ||--o{ Student : "enrolled by"
```

---

## Quick Start
1.  **Clone the repository**
2.  **Install dependencies**: `pip install -r requirements.txt`
3.  **Run migrations**: `python manage.py migrate`
4.  **Run server**: `python manage.py runserver`

## Documentation
*   [Full Architecture Document](ARCHITECTURE.md)
*   [Portal Documentation](PORTAL_README.md)
