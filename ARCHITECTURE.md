# System Architecture and Data Flow Documentation

## 1. System Overview

This project is a comprehensive Management System designed for educational institutions or incubation centers. It manages Students, Courses, Batches, Trainers, and Corporate Social Responsibility (CSR) officers. The system handles user authentication, role-based access control, attendance tracking, revenue reporting, and invoice generation.

**Tech Stack:**
*   **Backend Framework:** Django (Python)
*   **Database:** PostgreSQL (via Supabase)
*   **Authentication:** Django Auth System + Custom Role Profiles
*   **Static Files:** Storage handled via Whitenoise
*   **Deployment Target:** Railway

## 2. Architecture Diagram

The system follows a standard Model-View-Template (MVT) architecture provided by Django, enhanced with service-layer logic for complex data processing.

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

## 3. Data Flow Diagrams

### 3.1. User Authentication Flow

This flow describes how users (Admins, CSRs, Trainers) log in and are routed to their respective dashboards.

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

### 3.2. Student Enrollment Flow (by CSR)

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

**Detailed Logic:**
1.  CSR submits Student details (Name, Contact, Selected Batch, Courses).
2.  System validates Batch availability.
3.  Fees are calculated: `Total = Course Prices - Discount`.
4.  Payment status is determined based on `Advance Payment`.
    *   If `Advance >= Total`, Status = `Paid`, `Balance` = 0.
    *   Otherwise, Status = `Pending`, `Balance` = `Total - Advance`.
5.  Student record is saved atomically with Many-to-Many course associations.

### 3.3. Attendance Marking Flow (by Trainer)

Trainers mark attendance for specific lectures. The system ensures data integrity and prevents duplicate records.

```mermaid
sequenceDiagram
    participant Trainer
    participant UI as Attendance Interface
    participant API as Ajax Endpoint
    participant DB as Database

    Trainer->>UI: Select Course & Date
    UI->>API: POST /mark_attendance/
    note right of UI: Payload: {lecture_id, students: [{id, status}]}
    API->>DB: Get or Create Lecture Record
    API->>DB: Validate Time/Slot Rules
    loop For each student
        API->>DB: Update/Create Attendance Record
    end
    DB-->>API: Success Count
    API-->>UI: Confirmation Message
```

### 3.4. Revenue Reporting Flow

System aggregates financial data for Admin reports.

```mermaid
graph TD
    Admin[Admin User]
    ReportView[Report View]
    Aggregator[Data Aggregator]
    DB[(Database)]

    Admin -->|Request Report| ReportView
    ReportView -->|Apply Filters| Aggregator
    Aggregator -->|Query| DB(Filter Students by Date/Batch)
    DB -->> Aggregator: Raw QuerySet
    Aggregator -->|Process| Aggregator(Group by Batch/Course)
    Aggregator -->|Sum| Aggregator(Calculate Total/Pending/Received)
    Aggregator -->|Format| ReportView
    ReportView -->|Render| Admin
```

## 4. Database Schema Relationships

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

## 5. Security and Roles

*   **Superuser (Admin):** Full access to all modules, including user management, sensitive financial reports, and system settings.
*   **CSR (Lead):** Access to student enrollment, batch management, and revenue reports.
*   **CSR (Regular):** Restricted to viewing and managing only the students they personally enrolled.
*   **Trainer:** Access restricted to their assigned courses and batches only. Can mark attendance and submit weekly feedback.

## 6. Deployment Data Flow

Code changes propagate to production via Git and Railway.

```mermaid
graph LR
    Dev[Developer]
    Git[GitHub Repository]
    Build[Railway Build System]
    Prod[Production Environment]

    Dev -->|git push| Git
    Git -->|Webhook| Build
    Build -->|Install| Build(pip install requirements.txt)
    Build -->|CollectStatic| Build(manage.py collectstatic)
    Build -->|Migrate| Prod(manage.py migrate)
    Build -->|Deploy| Prod(Gunicorn Service)
```
