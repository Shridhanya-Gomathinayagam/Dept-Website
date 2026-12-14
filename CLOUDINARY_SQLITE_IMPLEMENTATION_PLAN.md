# Implementation Plan: SQLite Database & Cloudinary Media Storage
## Department Digital Hub (CSE - AI & ML)

**Author:** Senior Database Architect  
**Status:** PROPOSED & SUBMITTED FOR USER APPROVAL  
**Date:** November 2026  
**Final Architecture:** Local SQLite (`backend/dept_hub.db`) + Cloudinary Media CDN (`dept-hub/` namespace)

---

## 1. Executive Summary & Architecture Confirmation

Per your architectural directive:
1. **Primary Database**: **SQLite** (`backend/dept_hub.db`) is retained as the sole and permanent database for all application metadata, records, relationships, and administrative operations.
2. **PostgreSQL**: Discontinued. The `dept_hub_prod` PostgreSQL database created during Phase 2/3 is completely unused by the running application and is ready for safe decommission.
3. **Media & File Storage**: **Cloudinary** is the primary cloud asset storage for images and PDF documents. Only canonical, secure HTTPS CDN URLs are stored in the SQLite database.
4. **Zero Data Loss Guarantee**: All 30 existing SQLite tables, records, audit trails, and physical media files will be fully preserved.

---

## 2. PostgreSQL Status & Safety Assessment

During Phase 2 and 3, an empty schema was initialized in a local PostgreSQL database named `dept_hub_prod`.

### Verification Findings:
* **Current Application Configuration**: `backend/.env` is set to `DATABASE_URL=sqlite:///./dept_hub.db`.
* **FastAPI Runtime**: The running FastAPI service connects exclusively to SQLite via `app.db.session`.
* **Next.js Runtime**: The running Next.js service connects exclusively to FastAPI.
* **PostgreSQL Schema Status**: All 30 tables in `dept_hub_prod` contain **0 rows**. No application data was ever written to PostgreSQL.
* **Safety Conclusion**: **It is 100% safe to drop the `dept_hub_prod` PostgreSQL database.** The application has zero runtime dependencies on PostgreSQL.
* **Cleanup Recommendation**: Once you approve, we will run `DROP DATABASE dept_hub_prod;` to reclaim local resources.

---

## 3. Current SQLite & Media Inventory

### 3.1 SQLite Database Status (`backend/dept_hub.db`)
* **Integrity**: Verified healthy via `PRAGMA integrity_check`.
* **Total Tables**: 30 (29 content & administrative tables + `alembic_version`).
* **Active Data Records**:
  - `department`: 1 record (Department profile, vision, mission, PEOs/POs, HOD details).
  - `admins`: 1 superadmin account.
  - `faculty`: 4 faculty profiles.
  - `students`: 3 student records.
  - `activity_logs`: 31 audit log entries.
  - `academic_documents`: 2 records.
  - `publications`: 1 record.
  - `events`: 2 records.
  - `opportunities`: 1 record.
  - `laboratories`: 1 record.
  - `mous`: 1 record.
  - `highlights`: 1 record.
  - `news`: 1 record.
  - `projects`: 1 record.
  - `placement_years`: 1 record.
  - `placements`: 1 record.
  - `recruiters`: 1 record.
  - `programs`: 1 record.
  - `faculty_achievements`: 2 records.
  - `student_achievements`: 2 records.
  - `gallery_albums`: 1 record.
  - `videos`: 1 record.

### 3.2 Local Media Files (`backend/media/faculty/`)
There are currently 4 active profile headshots stored on disk:
1. `adc2d1cd9b9240df89b75d4ed35e5bad.jpg` -> Referenced by `faculty.id = 1` (`Dr. Pandiyarajan Gurupatham`)
2. `a5e70f14a4944de58cf3ead730affc23.jpg` -> Referenced by `faculty.id = 2` (`Dr. Nandhagopal Subramani`)
3. `3e3590d554bb40a68c008712e3d2b66a.jpg` -> Referenced by `faculty.id = 3` (`Dr. Karthick Panneerselvam`)
4. `18cf5368404347cca552a5ad8cb42d2b.jpg` -> Referenced by `faculty.id = 4`

All 4 files will be migrated to Cloudinary and their URLs updated in `dept_hub.db`.

---

## 4. Cloudinary Integration Architecture

```mermaid
flowchart TB
    subgraph ClientLayer["Frontend & Admin UI"]
        AdminDashboard["Admin Dashboard\n(/admin/*)\n• Media Upload Form\n• File Drag & Drop\n• Preview & Replacement"]
        PublicWebsite["Public Website\n(Next.js 15)\n• SmartImage Component\n• Responsive 1x/2x srcset\n• f_auto, q_auto Transforms"]
    end

    subgraph BackendLayer["FastAPI Application"]
        UploadEndpoint["POST /api/v1/admin/uploads\n• File Type Validation (Pillow/Magic Bytes)\n• File Size Guard (<= 5MB image, <= 10MB PDF)\n• Audit Logging"]
        StorageService["app.services.storage\n• Cloudinary SDK v1.46\n• Deterministic UUID public_id\n• Safe Delete / Unused Check"]
    end

    subgraph StorageLayer["Data & Asset Storage"]
        SQLiteDB[("SQLite Database\n(dept_hub.db)\n• Stores https://res.cloudinary.com/... URLs\n• Full Relational Integrity\n• ACID Transactions")]
        CloudinaryCDN[("Cloudinary Media CDN\n• Folder: dept-hub/\n• Automatic WebP/AVIF Delivery\n• Global Edge Caching")]
    end

    AdminDashboard -->|multipart/form-data| UploadEndpoint
    UploadEndpoint --> StorageService
    StorageService -->|Signed Upload| CloudinaryCDN
    CloudinaryCDN -->> StorageService: Returns secure_url
    StorageService -->> AdminDashboard: Returns secure_url
    AdminDashboard -->|Save Record| SQLiteDB

    PublicWebsite -->|Fetch Metadata| SQLiteDB
    PublicWebsite -->|Direct Image Request| CloudinaryCDN
```

### 4.1 Folder Taxonomy in Cloudinary
Assets will be partitioned into organized folders under the root `dept-hub/` namespace:
* `dept-hub/faculty/` — Faculty profile photographs.
* `dept-hub/students/` — Student profile photographs.
* `dept-hub/alumni/` — Alumni testimonial photos.
* `dept-hub/events/` — Event posters and symposium banners.
* `dept-hub/opportunities/` — Competition and hackathon announcements.
* `dept-hub/news/` — Article thumbnails and embedded imagery.
* `dept-hub/gallery/` — Campus life, lab photos, and achievement gallery photos.
* `dept-hub/department/` — HOD message photo, college logo, hero banner.
* `dept-hub/documents/` — Curriculum, syllabus, academic calendar PDFs.
* `dept-hub/recruiters/` — Placement company logos.
* `dept-hub/mous/` — Signed partner agreements and institutional logos.

### 4.2 Credentials & Security Configuration
Credentials will be stored exclusively in `backend/.env` using the standard format:
```ini
CLOUDINARY_URL=cloudinary://<API_KEY>:<API_SECRET>@<CLOUD_NAME>
CLOUDINARY_FOLDER=dept-hub
```
* **Security Rules**:
  - `backend/.env` is ignored by Git (`.gitignore`).
  - No Cloudinary credentials will ever be bundled into client-side JavaScript.
  - All uploads require active JWT admin authentication (`require_admin` dependency).

### 4.3 Safe Deletion & Replacement Strategy
To avoid breaking other records that might reference the same asset:
1. **Reference Counting**: Before calling `cloudinary.uploader.destroy()`, the backend will query all media columns in SQLite to ensure no other record uses the same URL.
2. **Graceful Fallback**: If an asset deletion fails or is referenced elsewhere, the database record update proceeds safely without deleting the shared asset.
3. **Soft Archive**: Deleting a record in the admin CMS archives it (`status = "ARCHIVED"`) rather than permanently deleting the media asset immediately.

---

## 5. Existing Media Migration Plan (Zero Data Loss)

The migration of the 4 existing faculty photos from `backend/media/` to Cloudinary will follow this deterministic protocol:

```
Step 1: Automated Safety Backup
   └── Create verified copy: backend/dept_hub.db.backup.<timestamp>

Step 2: Credential Verification
   └── Validate CLOUDINARY_URL connection using a ping to cloudinary.api.ping()

Step 3: Media Upload & Verification
   ├── For each local file in backend/media/faculty/:
   │     1. Read physical file bytes.
   │     2. Upload to Cloudinary under dept-hub/faculty/<uuid>.
   │     3. Verify HTTP 200 on returned secure_url.
   │     4. Update matching faculty.photo_url in SQLite inside an atomic transaction.
   └── Verify all 4 faculty records now point to secure Cloudinary URLs.

Step 4: Verification & Parity Audit
   ├── Verify that all 4 faculty photos render on the public website (/faculty).
   ├── Confirm SQLite database integrity (PRAGMA integrity_check).
   └── Retain physical files in backend/media/ as cold backup archives.
```

---

## 6. Comprehensive Testing Plan

| # | Test Scenario | Execution Method | Expected Result |
| :---: | :--- | :--- | :--- |
| **T1** | **Admin Image Upload** | Upload JPEG/PNG headshot in Faculty edit form | Image uploaded to `dept-hub/faculty/`, returns HTTPS Cloudinary URL, preview renders immediately. |
| **T2** | **Admin PDF Upload** | Upload academic regulation PDF in Academic Documents | Uploaded as raw document to `dept-hub/documents/`, download link functions. |
| **T3** | **Media Replacement** | Upload a new photo on an existing faculty member | New photo uploaded to Cloudinary, database reference updated, old image replaced without breaking UI. |
| **T4** | **Public Image Rendering** | Browse `/faculty` and Home page | `SmartImage` generates responsive `1x` and `2x` `srcset` with `f_auto,q_auto`, sub-100ms CDN delivery. |
| **T5** | **File Validation & Safety** | Attempt uploading executable (`.exe`) or file > 5MB | Server returns HTTP 400/413 error with clear error message; upload rejected before hitting Cloudinary. |
| **T6** | **SQLite Integrity** | Execute `PRAGMA integrity_check` on `dept_hub.db` | Returns `ok`; zero record loss across all 30 tables. |
| **T7** | **Cloudinary Failure Handling**| Simulate bad network / invalid API key | Backend raises clean HTTP 502 with error message; transaction rolls back; SQLite remains consistent. |

---

## 7. Phased Implementation Roadmap

```
Phase A: Plan Sign-off (Current Step)
   └── User reviews and approves this implementation plan.

Phase B: Safe PostgreSQL Cleanup (Optional / Confirmed)
   └── Drop unused empty database `dept_hub_prod` to reclaim local workstation resources.

Phase C: Cloudinary Credential Configuration
   ├── User provides Cloudinary Cloud Name, API Key, and API Secret.
   ├── Set CLOUDINARY_URL in backend/.env.
   └── Verify Cloudinary API connectivity with a live ping.

Phase D: Existing Media Migration
   ├── Take automated snapshot backup of backend/dept_hub.db.
   ├── Execute scripts/migrate_media_to_cloudinary.py.
   └── Verify all 4 faculty records updated with valid Cloudinary URLs.

Phase E: Admin Lifecycle Enhancements (Safe Asset Deletion)
   └── Add reference-safe asset deletion helper in app/services/storage.py.

Phase F: End-to-End Verification & Testing
   ├── Test uploads and public rendering across both frontend and backend.
   └── Deliver comprehensive verification report.
```

---

## 8. Approval Request

> [!IMPORTANT]
> **No changes have been made yet.**
> 
> Please review this plan. When you are ready:
> 1. Confirm your **approval of this plan**.
> 2. Confirm whether you want me to **safely drop the unused empty `dept_hub_prod` PostgreSQL database**.
> 3. Provide your Cloudinary credentials:
>    - **Cloud Name**
>    - **API Key**
>    - **API Secret**
>    *(Found in your [Cloudinary Console](https://cloudinary.com/console) under "Product Environment Credentials" on the Dashboard).*

