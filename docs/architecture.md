# AgriSmart System Architecture & Data Flow

This document details the system design, entity-relationship model, and data pipelines for the AgriSmart smart farming platform.

## 1. High-Level System Architecture

```mermaid
flowchart TD
    Client["Browser Client\n(Tailwind CSS, Vanilla JS, Chart.js)"]
    FastAPI["FastAPI App (Python 3.11/3.12)\nUvicorn Server"]
    Jinja["Jinja2 SSR Templates\n(/dashboard, /market, /recommend, etc.)"]
    API["JSON API Layer\n(/api/predict/*, /api/districts, etc.)"]
    Auth["SessionMiddleware\nSigned Cookies + Direct Bcrypt"]
    Admin["SQLAdmin Portal\n(/admin)"]
    PostgreSQL[("PostgreSQL 18 Database\nagrismart")]
    MLServices["ML Model Artifacts (.pkl)\nRandomForest Classifiers & Regressors"]
    WeatherAPI["OpenWeatherMap API\n(10-min Cache)"]

    Client -->|HTTP GET/POST| FastAPI
    FastAPI --> Auth
    Auth --> Jinja
    Auth --> API
    FastAPI --> Admin
    Jinja --> Client
    API --> Client
    
    API --> MLServices
    API --> WeatherAPI
    FastAPI --> PostgreSQL
    Admin --> PostgreSQL
```

## 2. Entity-Relationship (ER) Diagram

```mermaid
erDiagram
    User ||--o{ Land : owns
    User ||--o{ Transaction : logs
    User ||--o{ PredictionLog : audits
    Land ||--o{ Transaction : associates

    User {
        int id PK
        string username UK
        string email UK
        string password_hash
        boolean is_admin
        string state
        string district
        string default_city
        datetime created_at
    }

    Location {
        int id PK
        string state
        string district
    }

    Land {
        int id PK
        int user_id FK
        string name
        string state
        string district
        float area_acres
        string soil_type
        string current_crop
        datetime created_at
    }

    MandiPrice {
        int id PK
        string state
        string district
        string market
        string commodity
        string variety
        string grade
        date arrival_date
        float min_price
        float max_price
        float modal_price
    }

    PriceDaily {
        int id PK
        string commodity UK
        string state UK
        date date UK
        float avg_modal
        float avg_min
        float avg_max
        int n_markets
    }

    Transaction {
        int id PK
        int user_id FK
        int land_id FK
        string type
        string category
        float amount
        date date
        string description
    }

    Scheme {
        int id PK
        string name UK
        string category
        text description
        text eligibility
        text benefits
        text how_to_apply
        string official_url
        string applicable_states
        float min_land_acres
        float max_land_acres
        boolean is_active
        date last_verified
    }

    CropCalendar {
        int id PK
        string crop
        string region
        string season
        string sowing_time
        string harvest_time
        int duration_days
        string best_soil
    }

    RotationRule {
        int id PK
        string crop UK
        text next_crops
        text reason
    }

    LandPrepGuide {
        int id PK
        string soil_type
        string crop
        text steps
        text soil_note
    }

    PredictionLog {
        int id PK
        int user_id FK
        string module
        text input_json
        text output_json
        datetime created_at
    }
```

## 3. Data Processing & ML Training Pipeline

```mermaid
sequenceDiagram
    autonumber
    actor Dev as Developer / Student
    participant Clean as 02_load_mandi.py
    participant DB as PostgreSQL (MandiPrice & PriceDaily)
    participant Train as ml/01-04 Training Scripts
    participant Artifacts as ml/artifacts (*.pkl & *.json)
    participant Service as app/services/ml_service.py

    Dev->>Clean: Stream mandi_daily_2025.parquet
    Clean->>Clean: Drop nonpositive, swap min/max, filter outliers
    Clean->>DB: PostgreSQL COPY streaming
    Clean->>DB: INSERT into price_daily (aggregation)
    Dev->>Train: Train 01-Crop, 02-Fert, 03-Yield, 04-Price
    Train->>Artifacts: Save compress=3 .pkl models and feature schemas
    Service->>Artifacts: Load once at app startup
    Service-->>Dev: Ready for sub-second user predictions
```
