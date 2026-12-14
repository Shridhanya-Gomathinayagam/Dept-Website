# Database and File Storage Architecture Plan (Revised)
## Department Digital Hub (CSE - AI & ML)

**Author:** Senior Database Architect  
**Status:** REVISED & SUBMITTED FOR FINAL APPROVAL  
**Date:** November 2026  
**Target Environment:** Local PostgreSQL (Primary Database), pgAdmin 4 (Local DB Administration), Cloudinary (Media Storage & Delivery)

---

## 1. Executive Summary & Objective

The **Department Digital Hub** is an academic and institutional web application serving the Department of Computer Science & Engineering (Artificial Intelligence & Machine Learning).

### Architecture Decisions
1. **Database**: **Local PostgreSQL** running on the host machine (Default port `5432`), managed visually via **pgAdmin 4**. Cloud databases (Supabase, Neon, Render) are explicitly excluded per institutional requirements.
2. **Media Storage**: **Cloudinary** for all image and document storage, with automatic format conversion (`f_auto`) and quality optimization (`q_auto`). Only canonical HTTPS URLs are stored in PostgreSQL.
3. **Data Preservation**: 100% preservation of all existing records across all 30 tables in `backend/dept_hub.db` and the 4 faculty photos currently on disk.
4. **Current Status**: **Planning & Documentation only**. No existing database records, application code, configurations, or media files will be altered until you grant explicit final approval.

---

## 2. Current System Audit & Discovered Inventory

### 2.1 Database Inventory (`backend/dept_hub.db`)
* **Engine**: SQLite 3.
* **Total Tables**: 30 tables (29 application modules + 1 Alembic version table).
* **ORM Architecture**: SQLAlchemy 2.0 Declarative Models extending `Base` with `IdMixin` (Primary Key `id`), `TimestampMixin` (`created_at`, `updated_at`), and `ContentMixin` (`status: DRAFT/PUBLISHED`, `created_by_id`, `updated_by_id`).

| Category | Table Name | Columns | Verified Rows | Foreign Key Dependencies | Media / Asset URL Columns |
| :--- | :--- | :---: | :---: | :--- | :--- |
| **Core Identity** | `department` | 33 | **1** | None | `college_logo_url`, `hero_image_url`, `hod_photo_url` |
| **Security & Auth** | `admins` | 9 | **1** | None | None (Bcrypt password hash) |
| **Audit & Operations**| `activity_logs` | 10 | **31** | `admins.id` (ON DELETE SET NULL) | None |
| **Audit & Operations**| `import_sessions`| 10 | 0 | `admins.id` (ON DELETE SET NULL) | None (Excel payloads) |
| **Audit & Operations**| `system_status` | 3 | 0 | None | None |
| **Migrations** | `alembic_version`| 1 | **1** | None | None (`354d1448964d`) |
| **People** | `faculty` | 28 | **4** | `admins.id` (ON DELETE SET NULL) | `photo_url` |
| **People** | `students` | 24 | **3** | `admins.id` (ON DELETE SET NULL) | `photo_url` |
| **People** | `alumni` | 17 | **1** | `admins.id` (ON DELETE SET NULL) | `photo_url` |
| **Research** | `publications` | 17 | **1** | `faculty.id` (SET NULL), `admins.id` | None (DOI, external URL) |
| **Research** | `patents` | 17 | 0 | `faculty.id` (SET NULL), `admins.id` | None |
| **Research** | `research_projects`| 19 | 0 | `faculty.id` (SET NULL), `admins.id` | None |
| **Research** | `laboratories` | 18 | **1** | `faculty.id` (SET NULL), `admins.id` | `image_url` |
| **Academics** | `programs` | 12 | **1** | `admins.id` (ON DELETE SET NULL) | None |
| **Academics** | `academic_documents`| 15 | **2** | `admins.id` (ON DELETE SET NULL) | `file_url`, `external_url` |
| **Placements** | `placement_years`| 14 | **1** | `admins.id` (ON DELETE SET NULL) | None |
| **Placements** | `placements` | 13 | **1** | `students.id` (SET NULL), `admins.id` | None |
| **Placements** | `recruiters` | 10 | **1** | `admins.id` (ON DELETE SET NULL) | `logo_url` |
| **Placements** | `internships` | 19 | 0 | `admins.id` (ON DELETE SET NULL) | None |
| **Achievements** | `faculty_achievements`| 18 | **2** | `faculty.id` (CASCADE), `admins.id` | `image_url`, `document_url` |
| **Achievements** | `student_achievements`| 22 | **2** | `students.id` (SET NULL), `admins.id` | `image_url`, `certificate_url` |
| **Events** | `events` | 20 | **2** | `admins.id` (ON DELETE SET NULL) | `poster_url` |
| **Events** | `opportunities` | 28 | **1** | `admins.id` (ON DELETE SET NULL) | `poster_url` |
| **Content** | `projects` | 18 | **1** | `faculty.id` (SET NULL), `admins.id` | `image_urls` (JSON array) |
| **Content** | `news` | 17 | **1** | `admins.id` (ON DELETE SET NULL) | `cover_image_url`, `image_urls` |
| **Content** | `gallery_albums`| 12 | **1** | `admins.id` (ON DELETE SET NULL) | `cover_image_url` |
| **Content** | `gallery_images`| 5 | 0 | `gallery_albums.id` (CASCADE) | `image_url` |
| **Content** | `videos` | 11 | **1** | `admins.id` (ON DELETE SET NULL) | `video_url` |
| **Content** | `highlights` | 11 | **1** | `admins.id` (ON DELETE SET NULL) | `image_url` |
| **Content** | `mous` | 14 | **1** | `admins.id` (ON DELETE SET NULL) | `logo_url`, `document_url` |

### 2.2 Local Media Inventory (`backend/media/faculty/`)
* **Physical Files on Local Disk**:
  1. `adc2d1cd9b9240df89b75d4ed35e5bad.jpg` (Faculty: Dr. Pandiyarajan Gurupatham, ID 1)
  2. `a5e70f14a4944de58cf3ead730affc23.jpg` (Faculty: Dr. Nandhagopal Subramani, ID 2)
  3. `3e3590d554bb40a68c008712e3d2b66a.jpg` (Faculty: Dr. Karthick Panneerselvam, ID 3)
  4. `18cf5368404347cca552a5ad8cb42d2b.jpg` (Faculty ID 4)
* **Integrity Status**: All 4 files are valid JPEG images and have active matching references in `faculty.photo_url`.

### 2.3 Existing Software Environment
* **PostgreSQL Driver**: `psycopg` (v3.3.6) and `psycopg-binary` are already installed in `backend/.venv`.
* **Cloudinary Driver**: `cloudinary` (v1.46.3) and `pillow` (v13.0.0) are already installed in `backend/.venv`.
* **Alembic**: Initialized and configured at `backend/alembic/` with support for batch rendering on SQLite and native DDL on PostgreSQL.

---

## 3. Local PostgreSQL & pgAdmin 4 Architecture

```mermaid
flowchart TB
    subgraph LocalMachine["Local Workstation (Your Computer)"]
        subgraph AdminTools["Database Administration"]
            pgAdmin["pgAdmin 4\n• Visual Schema Explorer\n• Query Tool (EXPLAIN ANALYZE)\n• Logical Backups (pg_dump)\n• Connection & Lock Monitor"]
        end

        subgraph LocalPostgres["Local PostgreSQL Service (Port 5432)"]
            PGDB[("Database: dept_hub_prod\n• 30 Relational Tables\n• Native JSONB Storage\n• Foreign Key Cascade Constraints\n• Strict ACID Transactions")]
        end

        subgraph Application["Local App Services"]
            FastAPI["FastAPI Backend (Port 8000)\n• SQLAlchemy 2.0 ORM\n• psycopg3 Connection Pool"]
            NextJS["Next.js 15 Frontend (Port 3000)\n• App Router SSR / CSR\n• Admin Dashboard"]
        end
    end

    subgraph CloudStorage["External Cloud Services"]
        CloudinaryCDN[("Cloudinary Media Cloud\n• Folder: dept-hub/\n• Auto WebP/AVIF Conversion\n• Global Content Delivery Network")]
    end

    pgAdmin -->|TCP 127.0.0.1:5432| PGDB
    FastAPI -->|psycopg3 TCP 127.0.0.1:5432| PGDB
    NextJS -->|HTTP 127.0.0.1:8000| FastAPI
    FastAPI -->|Signed HTTPS Uploads| CloudinaryCDN
    NextJS -->|Direct Image & PDF Fetch| CloudinaryCDN
```

### 3.1 Local PostgreSQL Specification
* **Host**: `localhost` / `127.0.0.1`
* **Default Port**: `5432`
* **Target Database Name**: `dept_hub_prod` (or `dept_hub`)
* **Encoding**: `UTF-8`
* **Collation / Ctype**: Default OS English (`en_US.UTF-8` or standard Windows collation)
* **SQLAlchemy URL Format**:
  ```ini
  DATABASE_URL=postgresql+psycopg://<POSTGRES_USER>:<POSTGRES_PASSWORD>@localhost:5432/dept_hub_prod
  ```

### 3.2 pgAdmin 4 Setup & Graphical Configuration
During implementation, you will create and manage `dept_hub_prod` inside pgAdmin 4:

1. **Open pgAdmin 4** on your computer.
2. In the left browser tree, expand **Servers** -> right-click **PostgreSQL** -> select **Create** -> **Database...**
3. In the dialog:
   - **Database**: `dept_hub_prod`
   - **Owner**: `postgres` (or your chosen local user)
   - **Definition Tab**: Encoding `UTF8`
4. Click **Save**.
5. Once created, you will have complete visual control to:
   - Browse all 30 tables under `Schemas` -> `public` -> `Tables`.
   - Run SQL queries using the built-in **Query Tool** (`Tools` -> `Query Tool`).
   - Create one-click verified backups (`Right-click dept_hub_prod` -> `Backup...`).
   - Monitor active connections and table sizes via the **Dashboard** tab.

---

## 4. Complete Database Schema & Entity Relationships

```mermaid
erDiagram
    ADMINS ||--o{ ACTIVITY_LOGS : "logs"
    ADMINS ||--o{ IMPORT_SESSIONS : "initiates"
    ADMINS ||--o{ FACULTY : "creates/manages"
    ADMINS ||--o{ STUDENTS : "creates/manages"
    ADMINS ||--o{ ALUMNI : "creates/manages"
    ADMINS ||--o{ EVENTS : "publishes"

    FACULTY ||--o{ PUBLICATIONS : "authors"
    FACULTY ||--o{ PATENTS : "registers"
    FACULTY ||--o{ RESEARCH_PROJECTS : "leads"
    FACULTY ||--o{ LABORATORIES : "incharges"
    FACULTY ||--o{ PROJECTS : "guides"
    FACULTY ||--o{ FACULTY_ACHIEVEMENTS : "receives (CASCADE)"

    STUDENTS ||--o{ STUDENT_ACHIEVEMENTS : "earns"
    STUDENTS ||--o{ PLACEMENTS : "receives"

    GALLERY_ALBUMS ||--o{ GALLERY_IMAGES : "contains (CASCADE)"
    PLACEMENT_YEARS ||--o{ PLACEMENTS : "summarizes"

    DEPARTMENT {
        int id PK
        string name
        string short_name
        string college_name
        string college_logo_url
        string hero_image_url
        string hod_name
        string hod_photo_url
        text vision
        json mission
        json peos
        json pos
        json psos
        timestamp created_at
        timestamp updated_at
    }

    ADMINS {
        int id PK
        string email UK
        string full_name
        string password_hash
        boolean is_active
        boolean is_superadmin
        timestamp last_login_at
        timestamp created_at
        timestamp updated_at
    }

    FACULTY {
        int id PK
        string name
        string slug UK
        string designation
        string email UK
        string photo_url
        string qualification
        string specialization
        json research_interests
        string status
        int display_order
        timestamp created_at
        timestamp updated_at
    }

    STUDENTS {
        int id PK
        string name
        string register_no UK
        string batch
        string academic_year
        string section
        string photo_url
        json skills
        json interests
        string status
        timestamp created_at
        timestamp updated_at
    }

    PUBLICATIONS {
        int id PK
        string title
        string authors
        int faculty_id FK
        string pub_type
        int year
        string doi UK
        string url
        string status
        timestamp created_at
        timestamp updated_at
    }

    EVENTS {
        int id PK
        string title
        string slug UK
        string event_type
        datetime start_at
        datetime end_at
        string venue
        string poster_url
        string registration_url
        string event_status
        timestamp created_at
        timestamp updated_at
    }
```

---

## 5. Cloudinary Media Integration & Credential Workflow

### 5.1 Required Credentials (To be requested in Phase 5)
During the implementation phase, I will guide you to find and securely provide three values from your Cloudinary Console:
1. **Cloud Name**: Identifies your Cloudinary account namespace.
2. **API Key**: 15-digit public identifier.
3. **API Secret**: Private secret key for authenticated operations.

```
Where to find them in Cloudinary:
1. Log in to https://cloudinary.com/console
2. On your Dashboard (Home tab), look at the "Product Environment Credentials" box.
3. You will see Cloud Name, API Key, and API Secret.
```

### 5.2 Secure Configuration Format
Credentials will be formatted into a single standard connection URI and saved locally in `backend/.env`:
```ini
CLOUDINARY_URL=cloudinary://<API_KEY>:<API_SECRET>@<CLOUD_NAME>
CLOUDINARY_FOLDER=dept-hub
```

### 5.3 Credential Security Protocol
* `backend/.env` is strictly ignored by Git (`.gitignore` verified).
* Credentials will never be committed, pushed to GitHub, logged to console, or embedded in frontend client bundles.
* The frontend only receives signed, public HTTPS image URLs (`https://res.cloudinary.com/...`).

### 5.4 Cloudinary Media Taxonomy
Assets will be organized into isolated directories under the `dept-hub/` namespace:
* `dept-hub/faculty/`: Headshots and faculty portraits.
* `dept-hub/events/`: Event banners and posters.
* `dept-hub/news/`: News article thumbnails and cover images.
* `dept-hub/department/`: College logo, HOD photo, hero background image.
* `dept-hub/documents/`: Academic syllabi, timetables, regulations (PDF format).
* `dept-hub/gallery/`: Campus photo albums.
* `dept-hub/recruiters/`: Corporate recruiter partner logos.

---

## 6. End-to-End Migration & Data Preservation Plan

The migration preserves 100% of your data through strict sequential verification:

```
Step 1: Immutable Offline Backup
  ├── Copy backend/dept_hub.db -> backend/dept_hub.db.backup.<timestamp>
  └── Archive backend/media/ -> backend/media_backup.<timestamp>.zip
         │
Step 2: PostgreSQL Database Creation in pgAdmin 4
  └── Verify local connection on localhost:5432 to 'dept_hub_prod'
         │
Step 3: Alembic DDL Migration
  └── Run `alembic upgrade head` against PostgreSQL to build all 30 clean tables
         │
Step 4: Topological Data Pump (SQLite -> PostgreSQL)
  └── Execute automated insertion script respecting foreign key dependencies
         │
Step 5: Sequence Resynchronization & Checksum Parity Verification
  ├── Reset PostgreSQL auto-increment sequences (setval)
  └── Assert that every table's row count in PostgreSQL exactly matches SQLite
         │
Step 6: Cloudinary Media Sync
  ├── Upload existing 4 faculty photos from local disk to Cloudinary
  └── Atomically update photo_url in PostgreSQL to Cloudinary secure URLs
         │
Step 7: Application Configuration Cutover (.env)
  └── Point backend/.env to local PostgreSQL and Cloudinary
         │
Step 8: Full End-to-End Testing (Public & Admin CMS)
```

### 6.1 Dependency-Ordered Table Migration (Topological Order)
To ensure no foreign key violation occurs during the data pump, tables are copied in this exact sequence:
1. `admins` (Root identity for `created_by_id`, `updated_by_id`)
2. `department`
3. `system_status`
4. `programs`
5. `placement_years`
6. `recruiters`
7. `faculty` (Referenced by publications, patents, projects, labs, achievements)
8. `students` (Referenced by placements, student achievements)
9. `alumni`
10. `laboratories`
11. `publications`
12. `patents`
13. `research_projects`
14. `projects`
15. `events`
16. `opportunities`
17. `news`
18. `mous`
19. `highlights`
20. `academic_documents`
21. `placements`
22. `internships`
23. `faculty_achievements`
24. `student_achievements`
25. `gallery_albums`
26. `gallery_images`
27. `videos`
28. `activity_logs`
29. `import_sessions`
30. `alembic_version`

### 6.2 PostgreSQL Sequence Resynchronization
After copying explicit primary key values (`id`) from SQLite into PostgreSQL, each sequence must be advanced so that new administrative inserts do not collide with existing IDs:
```sql
SELECT setval(pg_get_serial_sequence('faculty', 'id'), coalesce(max(id), 1)) FROM faculty;
SELECT setval(pg_get_serial_sequence('students', 'id'), coalesce(max(id), 1)) FROM students;
SELECT setval(pg_get_serial_sequence('activity_logs', 'id'), coalesce(max(id), 1)) FROM activity_logs;
-- Automated across all tables with integer primary keys
```

### 6.3 Immediate Rollback Protocol
If any error occurs at any point during testing or migration:
* The original SQLite database (`backend/dept_hub.db`) and local media files (`backend/media/`) are **never modified or deleted**.
* Reverting `DATABASE_URL` in `backend/.env` back to `sqlite:///./dept_hub.db` restores the application to its exact pre-migration state in seconds.

---

## 7. Local Backup & Disaster Recovery in pgAdmin 4

Once migrated to local PostgreSQL, you will have robust, native database backup options:

| Method | How to Execute in pgAdmin 4 | File Output | Frequency |
| :--- | :--- | :--- | :--- |
| **Custom Format Backup (Recommended)** | Right-click `dept_hub_prod` -> **Backup...** -> Filename: `dept_hub_YYYYMMDD.backup`, Format: `Custom` | Compressed binary archive | Weekly / Before major updates |
| **Plain Text SQL Dump** | Right-click `dept_hub_prod` -> **Backup...** -> Format: `Plain` | `.sql` script containing full DDL + `INSERT` statements | Monthly |
| **Restoration** | Right-click `dept_hub_prod` -> **Restore...** -> Select `.backup` file | Restores database to exact point in time | On demand |

---

## 8. Implementation Phases & Action Items

```
[Phase 1: Architecture Plan Sign-Off]  <-- WE ARE CURRENTLY HERE
  └── Your explicit review and final approval of this revised document.

[Phase 2: Local Database Preparation]
  ├── Verify local PostgreSQL service is running on port 5432.
  ├── Confirm or create the target database `dept_hub_prod` in pgAdmin 4.
  └── Provide your local PostgreSQL username and password to establish connection.

[Phase 3: Schema Initialization]
  ├── Run `alembic upgrade head` targeting local PostgreSQL.
  └── Inspect and verify that all 30 tables are created in pgAdmin 4.

[Phase 4: Zero-Loss Data Migration]
  ├── Take automated safety snapshot of `backend/dept_hub.db`.
  ├── Execute topological data pump script (SQLite -> PostgreSQL).
  ├── Resynchronize all PostgreSQL primary key sequences.
  └── Run parity verification asserting 100% row match.

[Phase 5: Cloudinary Credentials & Photo Migration]
  ├── Request Cloudinary credentials (Cloud Name, API Key, API Secret) from you.
  ├── Securely configure credentials in `backend/.env`.
  ├── Upload existing 4 faculty photos to Cloudinary.
  └── Update photo_url records in PostgreSQL with secure Cloudinary URLs.

[Phase 6: Integration Testing & Verification]
  ├── Start backend and frontend connected to local PostgreSQL + Cloudinary.
  ├── Verify all public website pages (Home, Faculty cards, Vision/Mission, Outcomes).
  ├── Verify admin dashboard login, resource editing, and new photo uploads.
  └── Verify database state via pgAdmin 4.
```

---

## 9. Final Sign-Off Request

> [!IMPORTANT]
> **No code, database records, schemas, or media files have been modified yet.**
> 
> Please review this revised architecture plan. If you are satisfied with:
> 1. The local PostgreSQL setup managed via pgAdmin 4,
> 2. The Cloudinary media storage strategy,
> 3. The zero-data-loss migration and sequence resynchronization protocol,
>
> Please confirm your **final approval** so we can begin **Phase 2 & Phase 3 (Connecting to local PostgreSQL, initializing the schema via Alembic, and verifying tables in pgAdmin 4)**.
