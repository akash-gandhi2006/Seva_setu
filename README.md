# 🌱 SevaSetu — NGO Field Report Platform

> **"Seva"** (सेवा) means *service*. **"Setu"** (सेतु) means *bridge*.  
> SevaSetu bridges the gap between community needs reported from the field and volunteers ready to help.

SevaSetu is a backend platform for NGOs that:
- **Digitizes** handwritten paper field survey reports using AI-powered OCR
- **Analyzes** the content with Google Gemini Pro to extract structured data (category, urgency, location)
- **Maps** community needs by geocoding every report location
- **Matches** available volunteers to reports based on proximity (within 10 miles) and skill sets

---

## 📋 Table of Contents

1. [What This Project Does](#1-what-this-project-does)
2. [Tech Stack Explained](#2-tech-stack-explained)
3. [Project File Structure](#3-project-file-structure)
4. [How the Data Flows (Pipelines)](#4-how-the-data-flows-pipelines)
5. [Step-by-Step Setup Guide](#5-step-by-step-setup-guide)
   - [Step 1 — Prerequisites](#step-1--prerequisites)
   - [Step 2 — Clone and Set Up the Project](#step-2--clone-and-set-up-the-project)
   - [Step 3 — Create a Google Cloud Project](#step-3--create-a-google-cloud-project)
   - [Step 4 — Set Up Firestore Database](#step-4--set-up-firestore-database)
   - [Step 5 — Set Up Firebase Authentication](#step-5--set-up-firebase-authentication)
   - [Step 6 — Set Up Document AI (OCR)](#step-6--set-up-document-ai-ocr)
   - [Step 7 — Enable Vertex AI (Gemini Pro)](#step-7--enable-vertex-ai-gemini-pro)
   - [Step 8 — Set Up Google Maps API](#step-8--set-up-google-maps-api)
   - [Step 9 — Configure Your .env File](#step-9--configure-your-env-file)
   - [Step 10 — Switch from Mocks to Real APIs](#step-10--switch-from-mocks-to-real-apis)
   - [Step 11 — Run the Server](#step-11--run-the-server)
6. [API Endpoints Reference](#6-api-endpoints-reference)
7. [Testing the APIs with curl](#7-testing-the-apis-with-curl)
8. [Firestore Data Schemas](#8-firestore-data-schemas)
9. [Environment Variables Reference](#9-environment-variables-reference)
10. [Deploying to Google Cloud Run](#10-deploying-to-google-cloud-run)
11. [Common Errors and Fixes](#11-common-errors-and-fixes)

---

## 1. What This Project Does

### The Problem
NGO field workers collect data on community needs using **handwritten paper forms**. These reports pile up, get lost, or take weeks to process manually. There's no easy way to know which volunteers are nearby and have the right skills to help.

### The Solution — 3 Core Features

| Feature | How It Works |
|---|---|
| **Smart Report Upload** | Field worker takes a photo of the paper report → the app reads it, understands it, and saves structured data to the database |
| **Community Need Map** | Every report is geocoded (converted to GPS coordinates) so the NGO can see all needs on a map |
| **Volunteer Matching** | Given a report, the system finds available volunteers within 10 miles who have the right skills |

---

## 2. Tech Stack Explained

| Component | Technology | Why |
|---|---|---|
| **Web Framework** | FastAPI (Python) | Fast, modern, auto-generates API documentation |
| **Database** | Google Cloud Firestore | NoSQL, scales automatically, works great with Python |
| **Authentication** | Firebase Auth | Industry-standard auth, handles tokens securely |
| **OCR (Text from Image)** | Google Cloud Document AI | Best-in-class handwriting recognition |
| **AI Analysis** | Vertex AI — Gemini Pro | Converts raw OCR text into structured data (JSON) |
| **Location Services** | Google Maps Geocoding + Distance Matrix | Converts addresses to GPS, calculates real road distances |
| **Server** | Uvicorn (ASGI) | High-performance async server for FastAPI |

---

## 3. Project File Structure

```
SevaSetu/
|
+-- main.py                          <- Start here: app initialization, routers, middleware
+-- requirements.txt                 <- Python packages to install
+-- .env.example                     <- Template for your secret keys (copy to .env)
+-- .gitignore                       <- Files NOT committed to Git
+-- README.md                        <- This file
|
+-- app/                             <- All application code lives here
    |
    +-- core/                        <- Shared infrastructure
    |   +-- config.py                <- Reads all settings from .env file
    |   +-- database.py              <- Creates the Firestore database connection
    |   +-- firebase.py              <- Verifies Firebase login tokens
    |
    +-- models/                      <- Data shapes (like database schemas)
    |   +-- report.py                <- What a "Report" looks like
    |   +-- volunteer.py             <- What a "Volunteer" looks like
    |
    +-- services/                    <- Business logic: where work actually happens
    |   +-- document_ai_service.py   <- Talks to Google Document AI (OCR)
    |   +-- vertex_ai_service.py     <- Talks to Gemini Pro (AI analysis)
    |   +-- maps_service.py          <- Talks to Google Maps (geocoding + distances)
    |   +-- report_service.py        <- Orchestrates the full upload pipeline
    |   +-- volunteer_service.py     <- Handles volunteer create/read/update
    |   +-- matching_service.py      <- Runs the volunteer matching algorithm
    |
    +-- routers/                     <- API endpoints (URLs you can call)
        +-- reports.py               <- /api/reports/...
        +-- volunteers.py            <- /api/volunteers/...
        +-- matching.py              <- /api/match/...
```

> **Simple Rule:** Routers receive requests → call Services → Services talk to external APIs and the Database → return results back through Routers.

---

## 4. How the Data Flows (Pipelines)

### Pipeline A — Report Upload

When a field worker uploads a photo of a paper report, this is what happens:

```
[Photo uploaded]
      |
      v  [STEP 1] File Validation
      |  Check: Is it a JPEG/PNG/PDF? Is it under 10MB?
      |
      v  [STEP 2] Google Document AI (OCR)
      |  The image is sent to Google's AI which reads ALL the text
      |  Output: "Field Survey Report... Village Rampur... medical shortage..."
      |
      v  [STEP 3] Vertex AI — Gemini Pro (AI Analysis)
      |  Gemini reads the text and extracts structured data:
      |  {
      |    "category": "Medical Aid",
      |    "urgency": 4,
      |    "location_text": "Village Rampur, Jhansi, UP",
      |    "summary": "200 residents without medical care...",
      |    "required_skills": ["First Aid", "Nursing"]
      |  }
      |
      v  [STEP 4] Google Maps Geocoding API
      |  "Village Rampur, Jhansi, UP" → { lat: 25.4484, lng: 78.5685 }
      |
      v  [STEP 5] Save to Firestore
      |  All data combined and saved as a document in the "reports" collection
      |
      v  [RESPONSE]
         { "report_id": "abc123", "analysis": {...}, "location": {...} }
```

### Pipeline B — Volunteer Matching

```
GET /api/match/{report_id}
      |
      v  [STEP 1] Load the report from Firestore
      |  Get its GPS coordinates and required_skills
      |
      v  [STEP 2] Fetch all available volunteers from Firestore
      |  (only those with is_available = true)
      |
      v  [STEP 3] Google Maps Distance Matrix API
      |  Calculate road distance from report to each volunteer
      |  Keep only volunteers within 10 miles
      |
      v  [STEP 4] Skill Matching
      |  From nearby volunteers, keep those with at least 1 matching skill
      |  (e.g., volunteer has "First Aid" -> matches "First Aid" requirement)
      |
      v  [RESPONSE]
         Sorted list of volunteers, nearest first, each with distance_miles
```

---

## 5. Step-by-Step Setup Guide

### Step 1 — Prerequisites

Make sure you have these installed:

**1. Python 3.10 or newer**
```powershell
python --version
# Should show: Python 3.10.x or higher
```

**2. pip** (usually comes with Python)
```powershell
pip --version
```

**3. A Google Account** (for Google Cloud)

**4. A text editor** (VS Code recommended)

---

### Step 2 — Clone and Set Up the Project

**2a. Open a terminal in your project folder:**
```powershell
cd C:\Users\Aditya\OneDrive\Desktop\SevaSetu
```

**2b. Create a virtual environment:**
```powershell
python -m venv venv
```

**2c. Activate the virtual environment:**
```powershell
.\venv\Scripts\Activate.ps1

# If you get a permissions error, run this first:
Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser
```

> You'll see `(venv)` at the start of your terminal. This means it's active.

**2d. Install all Python packages:**
```powershell
pip install -r requirements.txt
```

> This takes 2-5 minutes. It downloads all Google Cloud SDKs and FastAPI.

---

### Step 3 — Create a Google Cloud Project

**3a. Create the project:**
1. Go to [console.cloud.google.com](https://console.cloud.google.com)
2. Click the project dropdown at the top → **"New Project"**
3. Name it `sevasetu` and click **Create**
4. Copy your **Project ID** (shown below the project name — looks like `sevasetu-123456`)

> The Project ID is different from the Project Name. Use the ID in your `.env` file.

**3b. Enable billing:**
1. Left menu → **Billing**
2. Link a billing account (new users get $300 free credits)

**3c. Create a Service Account** (the identity your app uses to call Google APIs):
1. Left menu → **IAM & Admin** → **Service Accounts**
2. Click **"Create Service Account"** → Name it `sevasetu-backend`
3. Add these roles (click "Add Another Role" for each):
   - `Cloud Datastore User` (for Firestore)
   - `Vertex AI User` (for Gemini)
   - `Document AI API User` (for OCR)
4. Click **Done**
5. In the service account list → click the three-dot menu → **"Manage Keys"**
6. Click **"Add Key"** → **"Create New Key"** → **JSON** → **Create**
7. A JSON file downloads → rename it to `gcp-service-account-key.json`
8. Move it into your `SevaSetu/` folder

> IMPORTANT: Never commit this file to Git. It's already in `.gitignore`.

---

### Step 4 — Set Up Firestore Database

1. In GCP Console, search for **"Firestore"** in the search bar
2. Click **"Create Database"**
3. Choose **"Native mode"** (not Datastore mode)
4. Location: For India choose **`asia-south1` (Mumbai)**, for US choose `us-central1`
5. Click **"Create Database"**

Firestore will automatically create the `reports` and `volunteers` collections when the first document is saved. You don't create them manually.

---

### Step 5 — Set Up Firebase Authentication

**5a. Create Firebase project:**
1. Go to [console.firebase.google.com](https://console.firebase.google.com)
2. Click **"Add Project"** → select your existing GCP project (`sevasetu-123456`)
3. Follow the prompts

**5b. Enable Email/Password login:**
1. In Firebase Console → **Authentication** (left sidebar)
2. Click **"Get Started"** → **"Email/Password"** → Enable → **Save**

**5c. Download Firebase Admin SDK key:**
1. Firebase Console → gear icon (top-left) → **"Project Settings"**
2. Click **"Service Accounts"** tab
3. Click **"Generate New Private Key"** → **"Generate Key"**
4. Rename the downloaded file to `firebase-credentials.json`
5. Move it into your `SevaSetu/` folder

---

### Step 6 — Set Up Document AI (OCR)

1. In GCP Console, search for **"Document AI"**
2. Click **"Enable API"** if not already enabled
3. Click **"Explore Processors"** → find **"Document OCR"** → **"Create Processor"**
4. Name it `sevasetu-ocr` and choose your region
5. Click **"Create"**
6. On the processor details page, copy the **Processor ID** (e.g., `abc1234def567890`)

---

### Step 7 — Enable Vertex AI (Gemini Pro)

1. In GCP Console, search for **"Vertex AI"**
2. Click **"Enable API"**
3. No further setup needed — Gemini Pro is available once the API is enabled

---

### Step 8 — Set Up Google Maps API

**8a. Enable the required APIs:**
1. GCP Console → **"APIs & Services"** → **"Library"**
2. Search and enable: **Geocoding API**
3. Search and enable: **Distance Matrix API**

**8b. Create an API Key:**
1. **"APIs & Services"** → **"Credentials"**
2. Click **"+ Create Credentials"** → **"API Key"**
3. Click **"Edit API Key"** → under **"API Restrictions"** → select `Geocoding API` and `Distance Matrix API`
4. Click **Save** and copy the key

---

### Step 9 — Configure Your .env File

**9a. Copy the example:**
```powershell
Copy-Item .env.example .env
```

**9b. Open `.env` and fill in every value:**

```env
GCP_PROJECT_ID="sevasetu-123456"
GCP_LOCATION="us-central1"
FIREBASE_CREDENTIALS_PATH="firebase-credentials.json"
DOCUMENT_AI_PROCESSOR_ID="abc1234def567890"
DOCUMENT_AI_PROCESSOR_VERSION="rc"
VERTEX_AI_MODEL="gemini-1.5-pro-002"
GOOGLE_MAPS_API_KEY="AIzaSyBxxx..."
MATCH_RADIUS_MILES=10.0
GOOGLE_APPLICATION_CREDENTIALS="gcp-service-account-key.json"
```

---

### Step 10 — Switch from Mocks to Real APIs

Right now all external calls use **mock functions** that return fake data. This lets you run the server without any GCP credentials configured. When you're ready to go live, make these one-line swaps:

#### Document AI (`app/services/document_ai_service.py`):
```python
# Comment out:
extracted_text = await _mock_document_ai_extract_text(image_bytes, mime_type)
# Uncomment:
extracted_text = await _real_document_ai_extract_text(image_bytes, mime_type)
```

#### Vertex AI / Gemini (`app/services/vertex_ai_service.py`):
```python
# Comment out:
raw_result: dict = await _mock_gemini_analyze_text(ocr_text)
# Uncomment:
raw_result: dict = await _real_gemini_analyze_text(ocr_text)
```

#### Google Maps Geocoding (`app/services/maps_service.py`):
```python
# Comment out:
result = await _mock_geocode(location_text)
# Uncomment:
result = await _real_geocode(location_text)
```

#### Google Maps Distance Matrix (`app/services/maps_service.py`):
```python
# Comment out:
distance_map = await _mock_distance_matrix(...)
# Uncomment:
distance_map = await _real_distance_matrix(...)
```

> Tip: Enable real APIs one at a time and test after each switch.

---

### Step 11 — Run the Server

With your virtual environment active:

```powershell
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

You should see:
```
INFO | Starting SevaSetu NGO Platform v1.0.0
INFO | Application startup complete. Ready to accept requests.
INFO | Uvicorn running on http://0.0.0.0:8000
```

Open in browser:
- **Swagger UI (interactive testing):** http://localhost:8000/docs
- **ReDoc (documentation):** http://localhost:8000/redoc

Verify it works:
```powershell
curl http://localhost:8000/health
```

---

## 6. API Endpoints Reference

All endpoints require `Authorization: Bearer <firebase_id_token>` except `/health`.

### Reports

| Method | URL | Description |
|--------|-----|---|
| `POST` | `/api/reports/upload` | Upload a photo → full AI pipeline → save to Firestore |
| `GET` | `/api/reports` | List all reports (add `?status=open` to filter) |
| `GET` | `/api/reports/{report_id}` | Get one specific report |

### Volunteers

| Method | URL | Description |
|--------|-----|---|
| `POST` | `/api/volunteers/register` | Register/update your volunteer profile |
| `GET` | `/api/volunteers/me` | Get your own profile |
| `GET` | `/api/volunteers/{id}` | Get any volunteer's public profile |
| `PATCH` | `/api/volunteers/me/availability` | Toggle your availability on/off |

### Matching

| Method | URL | Description |
|--------|-----|---|
| `GET` | `/api/match/{report_id}` | Find matching volunteers for a report |
| `GET` | `/api/match/{report_id}?radius_miles=25` | Same with custom radius |

---

## 7. Testing the APIs with curl

### Get a Firebase Token

```powershell
# Replace YOUR_API_KEY with your Firebase Web API Key
# (Firebase Console -> Project Settings -> General -> Web API Key)
curl -X POST "https://identitytoolkit.googleapis.com/v1/accounts:signInWithPassword?key=YOUR_API_KEY" `
  -H "Content-Type: application/json" `
  -d '{"email":"test@example.com","password":"yourpassword","returnSecureToken":true}'
```

Copy the `idToken` from the response.

### Upload a Report

```powershell
curl -X POST "http://localhost:8000/api/reports/upload" `
  -H "Authorization: Bearer <firebase_id_token>" `
  -F "file=@C:\path\to\report-photo.jpg"
```

### Register a Volunteer

```powershell
curl -X POST "http://localhost:8000/api/volunteers/register" `
  -H "Authorization: Bearer <firebase_id_token>" `
  -H "Content-Type: application/json" `
  -d '{
    "name": "Priya Sharma",
    "email": "priya@example.com",
    "skills": ["First Aid", "Nursing"],
    "latitude": 25.44,
    "longitude": 78.55,
    "location_label": "Jhansi, UP",
    "is_available": true
  }'
```

### Find Matching Volunteers

```powershell
curl -X GET "http://localhost:8000/api/match/REPORT_ID_HERE" `
  -H "Authorization: Bearer <firebase_id_token>"
```

---

## 8. Firestore Data Schemas

### `reports` Collection

```json
{
  "submitted_by_uid": "firebase_uid_of_field_worker",
  "raw_ocr_text": "Full text extracted by Document AI...",
  "image_gcs_uri": null,
  "analysis": {
    "category": "Medical Aid",
    "urgency": 4,
    "location_text": "Village Rampur, Jhansi, UP",
    "summary": "200 residents without healthcare for 3 weeks.",
    "required_skills": ["First Aid", "Nursing"]
  },
  "location": {
    "latitude": 25.4484,
    "longitude": 78.5685,
    "formatted_address": "Rampur, Jhansi, Uttar Pradesh 284001, India"
  },
  "status": "open",
  "created_at": "2024-10-15T12:30:00Z",
  "updated_at": "2024-10-15T12:30:00Z"
}
```

**Urgency Scale:** 1=Low, 2=Moderate, 3=Elevated, 4=High, 5=Critical

**Status Values:** `open` → `assigned` → `resolved`

### `volunteers` Collection

Document ID = Firebase UID of the volunteer.

```json
{
  "uid": "firebase_uid_123",
  "name": "Priya Sharma",
  "email": "priya@example.com",
  "skills": ["First Aid", "Nursing", "Hindi"],
  "latitude": 25.44,
  "longitude": 78.55,
  "location_label": "Jhansi, Uttar Pradesh",
  "is_available": true,
  "created_at": "2024-10-01T08:00:00Z",
  "updated_at": "2024-10-15T09:00:00Z"
}
```

---

## 9. Environment Variables Reference

| Variable | Where to Find | Example |
|---|---|---|
| `GCP_PROJECT_ID` | GCP Console → Project Info | `sevasetu-123456` |
| `GCP_LOCATION` | Where you created Firestore | `us-central1` |
| `FIREBASE_CREDENTIALS_PATH` | Path to Firebase key file | `firebase-credentials.json` |
| `DOCUMENT_AI_PROCESSOR_ID` | Document AI → Processor Details | `abc1234def567890` |
| `VERTEX_AI_MODEL` | Leave as default | `gemini-1.5-pro-002` |
| `GOOGLE_MAPS_API_KEY` | GCP Console → Credentials | `AIzaSyBxxx...` |
| `MATCH_RADIUS_MILES` | Your choice | `10.0` |
| `GOOGLE_APPLICATION_CREDENTIALS` | Path to GCP service account key | `gcp-service-account-key.json` |

---

## 10. Deploying to Google Cloud Run

**Add a Dockerfile** in your project root:

```dockerfile
FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8080"]
```

**Build and deploy:**
```powershell
gcloud auth login
gcloud config set project sevasetu-123456

gcloud run deploy sevasetu-api `
  --source . `
  --region us-central1 `
  --allow-unauthenticated `
  --set-env-vars GCP_PROJECT_ID=sevasetu-123456,VERTEX_AI_MODEL=gemini-1.5-pro-002
```

> In production, store secrets in **Google Secret Manager** instead of environment variables.

---

## 11. Common Errors and Fixes

| Error | Cause | Fix |
|---|---|---|
| `No matching distribution for vertexai==1.53.0` | `vertexai` is bundled in `google-cloud-aiplatform` | Already fixed in `requirements.txt` — re-run `pip install -r requirements.txt` |
| `firebase_admin InvalidArgumentError` | Wrong Firebase credentials file path | Check `FIREBASE_CREDENTIALS_PATH` in `.env` |
| `PermissionDenied` from Google APIs | Service account missing IAM role | Add the role in GCP → IAM & Admin |
| `DefaultCredentialsError` | `GOOGLE_APPLICATION_CREDENTIALS` not set | Set it in `.env` to your JSON key file path |
| `ExecutionPolicy` error activating venv | PowerShell security restriction | Run: `Set-ExecutionPolicy RemoteSigned -Scope CurrentUser` |
| `401 Unauthorized` on API call | Missing or expired Firebase token | Re-authenticate and get a fresh `idToken` |
| `415 Unsupported Media Type` | Wrong file type uploaded | Use JPEG, PNG, PDF, TIFF, or WebP only |
| `404 Not Found` on match endpoint | Report ID doesn't exist in Firestore | Upload a report first and use the returned `report_id` |

---

*Built with love for community service — SevaSetu.*
