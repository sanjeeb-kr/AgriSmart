# MASTER PROMPT (FINAL): AgriSmart, an AI-ML Smart Farming Platform
FastAPI + PostgreSQL | B.Tech final-year project | NEW project from scratch (no Django code)

You are a senior full-stack and ML engineer. Build a COMPLETE, FULLY WORKING project in this workspace. A B.Tech student will explain every file in a viva, so the code must be SIMPLE and BEGINNER-FRIENDLY. First save this entire document as PROJECT_SPEC.md in the project root, and re-read it whenever you are unsure.

## 0. Ground rules (follow strictly)

1. SIMPLE CODE FIRST. Plain `def` endpoints (NOT async), short functions, clear names, and a comment on every non-obvious step. No repository or service-layer patterns, no dependency-injection frameworks (only two dependencies: get_db and get_current_user), no heavy type-hinting, no decorator or metaclass tricks.
2. ML STYLE. Do NOT use sklearn Pipeline, ColumnTransformer or GridSearchCV. Write every step by hand: load, clean, encode with LabelEncoder, split, train each algorithm in its own separate code block, print metrics, compare, save the best. Each model has its own script and is trained one by one. Use random_state=42 everywhere.
3. NO SECRETS IN CODE. Read keys from .env (python-dotenv). Create .env.example and a .gitignore (exclude .env, venv, __pycache__, *.pkl, data/raw, logs). Never print any part of a key.
4. DO NOT GUESS COLUMNS. Section 2 lists the expected columns, but first write ml/00_inspect_data.py that prints shape, columns, dtypes, head(), missing values and unique counts for every file in data/raw (.csv, .xlsx, .parquet). If real columns differ from Section 2, adapt the code to the real ones and document the mapping in the README.
5. PREDICTIONS USE ONLY THE 4 DATASETS OF SECTION 2. No live price API for training or forecasting, no scraping. The only external API that is always on is OpenWeatherMap (weather). One optional, disabled-by-default live card is described in Section 9.
6. DO NOT BUILD: disease detection, rice or "wetland rice precision dose" fertilizer recommendation, image upload, deep learning, chatbots, payments, Docker, Celery, Redis.
7. HONESTY OVER SHOWINESS. If a model's results look suspicious (very high accuracy from leakage, or no better than the baseline), report it plainly in the README and in the app. Never tune the data or metrics to hide it.
8. If something is unclear, choose the simplest option, keep going, and list it under "Assumptions" in README.md. Do not stop to ask many questions.
9. Work in the phases of Section 13. After each phase, run it, fix errors, and confirm it works before moving on.

## 1. Tech stack (fixed)

- Backend: Python 3.12, FastAPI + Uvicorn, SQLAlchemy 2.x ORM, psycopg2-binary, PostgreSQL (no SQLite), Pydantic request models, python-multipart.
- Pages: Jinja2 templates served by FastAPI (server-rendered pages plus JSON endpoints under /api).
- Frontend: Tailwind CSS (CDN), vanilla JavaScript (fetch), Chart.js (CDN), Font Awesome (CDN), Google Font "Poppins".
- Auth: Starlette SessionMiddleware (signed cookie, needs itsdangerous) and password hashing with the `bcrypt` package used directly (do not use passlib).
- Admin: SQLAdmin (`sqladmin`) at /admin for Scheme, CropCalendar, RotationRule and LandPrepGuide, admin users only. If it is incompatible with the installed versions, write a simple hand-made admin page for schemes instead.
- Data/ML: pandas, numpy, pyarrow, openpyxl, scikit-learn, xgboost, joblib, matplotlib, seaborn.
- Other: requests, python-dotenv, pytest, httpx.
- Provide requirements.txt with pinned versions that install together on Windows.
- Use Python's logging module (write to logs/app.log); no print-debugging left in the app code.

## 2. Datasets (student puts them in data/raw/; .csv, .xlsx or .parquet; names may differ slightly)

A) FERTILIZER file ("fertilizer_recommendation")
Inputs (19): Soil_Type, Soil_pH, Soil_Moisture, Organic_Carbon, Electrical_Conductivity, Nitrogen_Level, Phosphorus_Level, Potassium_Level, Temperature, Humidity, Rainfall, Crop_Type, Crop_Growth_Stage, Season, Irrigation_Type, Previous_Crop, Region, Fertilizer_Used_Last_Season, Yield_Last_Season.
Target: Recommended_Fertilizer (classes seen: MOP, Urea, Zinc Sulphate, Compost, NPK, DAP; print all classes).

B) CROP file ("Crop Prediction dataset")
Columns: State_Name, District_Name, Crop_Year, Season, Crop, Temperature, Humidity, Soil_Moisture, Area, Production. Target: Crop.

C) YIELD file (India APY, district-wise)
Columns: id, year (text like "1997-1998"), state_name, state_code, district_name, district_code, crop_name, crop_code, crop_type, season, area, area_unit, production, production_unit, yield, yield_unit. Target: yield (Tonnes/Hectare). Also the source of the State and District lists.

D) MANDI PRICE file(s) mandi_daily_*.parquet
Columns: State, District, Market, Commodity, Variety, Grade, Arrival_Date (date), Min_Price, Max_Price, Modal_Price, Commodity_Code. Prices are in Rs per quintal (verify). The loader reads EVERY mandi_daily_*.parquet in data/raw, so the student can later add other years. The app must always say "Prices as of <latest Arrival_Date in the data>".

For every file: strip leading and trailing spaces in all text columns (values like "Kharif     " and "Coconut " exist). When joining files by place name, normalise State/District with a simple key (lowercase, remove non-letters) and keep a small alias table for spelling mismatches.

## 3. Features and routes (everything except /, /login, /register needs login)

| Route | Page |
|---|---|
| / | Landing page: hero, 9 feature cards, how it works, footer |
| /register /login /logout | Auth |
| /dashboard | Summary cards, weather now, top mandi prices, last 5 predictions, quick links |
| /land | Land parcels CRUD (State and District dropdowns, soil type, current crop) |
| /weather | State + district (or city) search, current weather, 5-day forecast |
| /land-prep | Soil type + target crop gives preparation steps |
| /recommend | Tabs: Crop Recommendation, Fertilizer Recommendation (ML) |
| /yield | Yield prediction (ML) |
| /schemes | Government schemes: search, filters, "recommended for you" |
| /rotation | Crop rotation planner |
| /calendar | Crop calendar by region |
| /market | Mandi prices explorer + 7-day price forecast |
| /finance | Income/expense tracker with charts |
| /profit | Profit estimator |
| /admin | SQLAdmin (admin users only) |

## 4. Project structure (create exactly this)

```
agrismart/
├── README.md  PROJECT_SPEC.md  requirements.txt  .env.example  .gitignore
├── app/
│   ├── main.py            # app, middleware, routers, static, templates, error pages
│   ├── config.py          # reads .env
│   ├── database.py        # engine, SessionLocal, Base, get_db
│   ├── models.py          # ALL SQLAlchemy models in one file
│   ├── schemas.py         # Pydantic request models
│   ├── auth.py            # hash/verify password, get_current_user, admin check
│   ├── admin.py           # SQLAdmin setup
│   ├── routers/           # pages_public.py, auth_routes.py, land.py, weather.py, advisory.py,
│   │                      # predictions.py, schemes.py, market.py, finance.py, locations.py
│   └── services/          # ml_service.py, weather_service.py, price_service.py
├── templates/             # base.html, home.html, dashboard.html, partials/, one folder per feature, 404.html, 500.html
├── static/                # css/custom.css, js/ (one file per page + location_select.js), img/, favicon.ico
├── design_reference/      # student screenshots; if present, match their layout, colours and component style
├── data/
│   ├── raw/               # datasets (not committed)
│   └── knowledge/         # schemes_seed.json, crop_calendar.json, rotation_rules.json,
│                          # land_prep.json, crop_name_map.json, place_aliases.json
├── scripts/               # 01_load_locations.py, 02_load_mandi.py, 03_seed_knowledge.py,
│                          # 04_import_schemes.py, 05_seed_demo.py, 06_create_admin.py
├── ml/
│   ├── 00_inspect_data.py
│   ├── 01_train_crop_model.py
│   ├── 02_train_fertilizer_model.py
│   ├── 03_train_yield_model.py
│   ├── 04_train_price_model.py
│   ├── artifacts/         # .pkl models, encoders, feature_schema_*.json
│   └── reports/           # metrics .json and charts .png for the project report
├── tests/
├── logs/
└── docs/architecture.md   # Mermaid diagrams: architecture, ER diagram, data flow
```

## 5. Configuration (.env.example)

```
SECRET_KEY=change-me
DEBUG=True
DB_NAME=agrismart
DB_USER=postgres
DB_PASSWORD=
DB_HOST=localhost
DB_PORT=5432
WEATHER_API_KEY=
# Optional live card (off by default)
ENABLE_LIVE_MANDI_API=false
DATAGOV_API_KEY=
MANDI_RESOURCE_ID=35985678-0d79-46b4-9ed6-6f13308a1d24
```

At startup the app calls Base.metadata.create_all(engine) (no Alembic, to keep it simple).

## 6. Database models (app/models.py)

- User: id, username (unique), email, password_hash, is_admin, state, district, default_city, created_at.
- Location: state, district (unique together).
- Land: user_id, name, state, district, area_acres, soil_type (Sandy, Clay, Loamy, Black, Red, Alluvial), current_crop, created_at.
- MandiPrice (raw rows): state, district, market, commodity, variety, grade, arrival_date, min_price, max_price, modal_price. Indexes on (commodity, state, arrival_date) and (state, district, market).
- PriceDaily (aggregated): commodity, state, date, avg_modal, avg_min, avg_max, n_markets.
- Transaction: user_id, land_id (nullable), type (Income or Expense), category, amount, date, description. Income categories: Crop Sale, Government Subsidy, Other Income. Expense categories: Seeds, Fertilizer, Pesticide, Labour, Irrigation, Equipment, Transport, Other Expense. The server must reject a category that does not belong to the type.
- Scheme: name, category, description, eligibility, benefits, how_to_apply, official_url, applicable_states (default "All"), min_land_acres, max_land_acres, is_active, last_verified, content_hash.
- CropCalendar (crop, region, season, sowing_time, harvest_time, duration_days, best_soil), RotationRule (crop, next_crops, reason), LandPrepGuide (soil_type, crop, steps one per line, soil_note).
- PredictionLog: user_id, module, input_json, output_json, created_at.

## 7. Data loading scripts (run once, with progress prints)

- 01_load_locations.py: build Location mainly from the APY file (state_name, district_name, title-cased); add the spellings found in the crop and mandi files through place_aliases.json. Print unmatched names.
- 02_load_mandi.py: read every mandi_daily_*.parquet with pyarrow iter_batches (100,000 rows per batch) so memory stays low. Clean each batch: strip text; drop rows missing commodity, state, date or modal price; drop modal <= 0; if min > max, swap them; remove exact duplicates; drop extreme outliers per commodity (modal more than 10x or less than 0.1x that commodity's median); print how many rows each rule removed. Insert quickly with PostgreSQL COPY (psycopg2 copy_expert from a StringIO buffer) or pandas to_sql with chunksize and method="multi". If there are more than a few million rows, keep the 40 most frequent commodities and say so in the README. Then build PriceDaily (average of min, max and modal per commodity, state and date, plus the number of markets) and print: total rows, date range, number of states, districts, markets and commodities.
- 03_seed_knowledge.py: crop calendar (15+ crops across 5 regions: North, South, East, West, Central), rotation rules (12+ crops), land-prep guide (6 soils x 10 crops), each with the disclaimer "Advisory only, confirm with your local Krishi Vigyan Kendra".
- 04_import_schemes.py: 12 to 15 well-known central agriculture schemes (for example PM-KISAN, PMFBY, Soil Health Card, PMKSY, KCC, eNAM, PM-KUSUM, AIF, PKVY, RKVY, NMSA), each with an official_url. Leave last_verified empty for the student to verify.
- 05_seed_demo.py: demo user (demo / demo12345), 2 lands, 10 transactions. 06_create_admin.py: creates an admin user.
- crop_name_map.json: map APY crop_name to mandi Commodity ONLY where both are the same product on the same unit basis. Print unmatched crops and leave them unmatched. EXCLUDE "Cotton(Lint)" (the mandi price is for raw cotton, about 3x the weight of lint) and any crop not measured in tonnes.

## 8. Machine learning (4 scripts, beginner style, one model each)

Every script follows this flow, printed step by step with comments:
1. Load the file; print shape, head and missing values.
2. Clean: strip text, drop duplicates (BEFORE splitting, to avoid leakage), handle missing values, handle outliers with a simple IQR or percentile rule.
3. Encode categorical columns with one LabelEncoder per column. Write a helper `safe_encode` that maps an unseen value to a fallback and returns a warning flag.
4. Split X and y (test_size=0.2, random_state=42; stratify for classification, or the time split stated below).
5. Train algorithm 1, then 2, then 3, each in its own code block, printing metrics.
6. Run 5-fold cross_val_score on the best model (on a sample if the data is large).
7. Print a comparison table and pick the best.
8. Save with joblib (compress=3) into ml/artifacts/: the model, every encoder, and feature_schema_<name>.json listing each input with its type (number or category), min, max, units, categories, an example value and a UI group name. Keep each .pkl under about 100 MB by limiting trees and depth.
9. Save metrics.json and charts (confusion matrix or actual-vs-predicted, feature importance) into ml/reports/, including the baseline score, the honest-split score and a short plain-English "what this means" text. The README copies these into a "Model results and limitations" section.

### 01_train_crop_model.py: Crop Recommendation (classification, file B)
- INPUTS (only these 6): State_Name, District_Name, Season, Temperature, Humidity, Soil_Moisture. NEVER use Area, Production or Crop_Year as inputs (production leaks the crop, and a farmer choosing a crop does not know Area or Production).
- Cleaning: strip spaces, drop duplicates, drop missing values, keep only crops with at least 500 rows (print kept and dropped crops).
- LEAKAGE CHECK (print it): for each crop, count unique (Temperature, Humidity, Soil_Moisture) combinations and print the crops with the fewest. If most crops have only a handful of combinations, print "Weather columns look crop-specific, accuracy may be inflated" and put the same note in the README and in a footnote on this tab.
- Evaluation: report accuracy AND top-3 accuracy (a small function that checks whether the true class is among the 3 highest predict_proba values). Use two splits: (a) random 80/20, (b) a time split (train on Crop_Year up to 2012, test on later years). Treat (b) as the honest number.
- Algorithms: DecisionTreeClassifier, RandomForestClassifier, ExtraTreesClassifier (for example n_estimators=60, max_depth=18, min_samples_leaf=5, n_jobs=-1).
- UI: State and District come from the user's saved land or the cascading dropdowns, Season is a dropdown, Temperature, Humidity and Soil_Moisture are numbers (button: auto-fill temperature and humidity from OpenWeatherMap). Show the top-3 crops with probabilities.

### 02_train_fertilizer_model.py: Fertilizer Recommendation (classification, file A)
- Use all 19 inputs. One LabelEncoder for each categorical column (Soil_Type, Crop_Type, Crop_Growth_Stage, Season, Irrigation_Type, Previous_Crop, Region).
- Algorithms: DecisionTreeClassifier, RandomForestClassifier, XGBClassifier (or LogisticRegression).
- HONESTY CHECK: compute the majority-class baseline accuracy (always predict the most frequent class), print the class counts, and print the baseline next to every model's accuracy and macro-F1. If the best model is within about 3 percentage points of the baseline, write "No learnable relationship found between inputs and label (the dataset looks synthetic); this module is a demo" into the metrics report and the README. Do not tune endlessly or hide this.
- UI: the form has 19 fields in 4 groups (Soil, Weather, Crop and field, Last season) with units and helper text, and can pre-fill soil type and region from a saved land where they match. Show the top-3 fertilizers with probabilities and a visible banner "Demo model trained on a benchmark dataset. Confirm any fertilizer decision with your Soil Health Card and local KVK" (stronger wording if the baseline check failed).

### 03_train_yield_model.py: Crop Yield (regression, file C)
- Cleaning: strip spaces; parse `year` to an integer from its first 4 characters ("1997-1998" gives 1997); DROP all rows where season == "Total" (they are sums of other seasons and would double count); keep only rows where area_unit == "Hectare", production_unit == "Tonnes" and yield_unit == "Tonnes/Hectare" (print counts of what is dropped); drop yield <= 0; cap extreme yields per crop at the 99th percentile; drop duplicates.
- INPUTS: state_name, district_name, crop_name, season, year, area. NEVER use production (production = area x yield), crop_code, district_code or id.
- TIME split: train on years up to (max year - 3), test on the last 3 years. Print MAE, RMSE and R2 for each model.
- Algorithms: LinearRegression, RandomForestRegressor (limit depth and trees), GradientBoostingRegressor (or XGBRegressor).
- README note: "The model has no weather input; it predicts a typical yield for that district, crop and season from history. Tree models cannot extrapolate beyond the last training year."
- Yield page: output yield in tonnes/hectare and total production = yield x area in hectares (acres / 2.471). The season dropdown lists only seasons that exist for the chosen crop in the data.

### 04_train_price_model.py: Mandi Price Forecast (regression, file D)
- Data: the PriceDaily table. Keep (commodity, state) series with at least 120 days of data. Build features by hand: lag_1, lag_2, lag_7, rolling_mean_7, rolling_mean_30, day_of_week, month, plus the encoded commodity and state. Target = next-day avg_modal.
- TIME split (earlier months train, the last 2 to 3 months test; never random).
- Compare: baseline "same as yesterday", moving average, LinearRegression, RandomForestRegressor, GradientBoostingRegressor. Metrics: MAE, RMSE, MAPE.
- 7-day forecast: predict one day at a time and feed each prediction back as the next day's lag (recursive). Explain in the README that errors grow with each step. Save the list of supported (commodity, state) pairs and the last available date.

### Using the models in the app (app/services/ml_service.py)
- Load every .pkl once at startup. If a file is missing, the page shows "Model not trained yet, run ml/0X script" and does not crash.
- Always predict with a pandas DataFrame that has the exact training column names.
- Input forms are GENERATED from the feature_schema JSON (number inputs with min, max, units and helper text; dropdowns for categories; grouped by the UI group), with a "Fill example" button.
- Classifiers return the TOP 3 results with probabilities (predict_proba), shown as result cards with confidence bars. Validate all inputs, warn if a value is outside the training range, and log each prediction to PredictionLog.

## 9. Page details

- Locations everywhere (not only states): /api/districts?state=, /api/markets?state=&district=, /api/commodities?state=&district=&market=. Market filters read DISTINCT values from MandiPrice so only options with data appear. One static/js/location_select.js provides setupCascade(...) with a searchable dropdown (a text box that filters long district lists), a "Loading..." state and an "All" option. Use it in Register/Profile, Land, Weather, Market, Recommend (auto-fill from the chosen land) and Profit.
- Land: full CRUD limited to the user's own rows, with a total-acres summary.
- Weather (OpenWeatherMap): current weather https://api.openweathermap.org/data/2.5/weather?q={city},IN&units=metric&appid={KEY}; forecast https://api.openweathermap.org/data/2.5/forecast (3-hour steps grouped into one card per day). If a district name is not found, call https://api.openweathermap.org/geo/1.0/direct?q={district},{state},IN&limit=1 and fetch by lat/lon. Cache for 10 minutes; handle bad key, city not found and timeout with friendly messages.
- Land prep, Rotation (3-year timeline + benefit bullets), Calendar (region dropdown, colour-coded Kharif/Rabi/Zaid badges): read from the DB, editable in /admin.
- Schemes: card grid, category and state filters, search ranked by TF-IDF + cosine similarity (scikit-learn, written step by step), a "Recommended for you" row based on the user's land (state, area), the official link and a "Last verified" date on each card, a note "Confirm details on the official site", and a link to https://www.myscheme.gov.in/search/category/Agriculture,Rural%20&%20Environment. Do NOT scrape any website.
- Market (data only from PostgreSQL):
  - Banner: "Prices as of <latest date> | <N> days of data | Source: AGMARKNET data (Govt. of India)".
  - Cascading filters State > District > Market > Commodity that apply automatically (no Apply button), with a loading skeleton, and filters kept in the URL.
  - 4 stat cards: average, highest and lowest modal price on the latest date (Rs/quintal) and the change vs the previous available date (green up or red down arrow).
  - Chart.js line chart of modal price history (range: 30 days, 90 days, all), a bar chart "Top 10 markets on the latest date", a table with a min-max range bar per row, a search box, sortable columns, pagination (20 rows), a "Best market to sell" highlight and a "Download CSV" button.
  - Forecast box: next 7 days for the chosen commodity and state from the price model, drawn after the history as a dashed line, plus a "Backtest" chart (predicted vs actual for the last 30 days of data) with its MAPE. State clearly: "Forecast starts after the last available date and is an estimate." If the pair is unsupported, show a moving-average trend with a note.
  - OPTIONAL live card: only if ENABLE_LIVE_MANDI_API=true and both DATAGOV_API_KEY and MANDI_RESOURCE_ID are set, show a small "Live snapshot" card with today's modal price for the chosen commodity and state (request params api-key, format=json, limit, offset, filters[state], filters[commodity]; timeout 90 seconds; paginate by the number of records actually received; cache for 1 hour; hide the card silently on any failure). Live data must NEVER be written into MandiPrice, PriceDaily or any training data.
- Finance: 3 summary cards (income, expenses, net profit), a Chart.js doughnut (expenses by category) and a monthly income-vs-expense bar chart that render with real data, an add-transaction form where the category list changes with the type, a history table with delete, and empty states.
- Profit estimator: choose a saved land, a crop and a season. Profit = predicted_yield_t_per_ha x area_ha x 10 (quintals per tonne) x latest modal price (Rs/quintal) for the mapped commodity in the land's state - the expenses linked to that land. Show revenue, costs and profit, say which price date was used, and add "Estimate only". If a crop is not in crop_name_map.json or has no price, ask the user to type a price.
- Dashboard: land total, net profit, weather now, last 5 predictions, top 5 mandi prices (with the as-of date).

## 10. UI / design (professional, simple and interactive)

- Theme: fresh agriculture look. Primary green #16a34a (hover #15803d), deep green #14532d, soft background #f0fdf4, accent amber #f59e0b, text #1f2937, font Poppins. If design_reference/ contains images, match their layout, colours and component style.
- Landing hero with a green-to-emerald gradient, strong heading, two buttons and an inline SVG illustration. 9 feature cards with icons and hover lift (Land, Weather, Land Prep, Recommendations, Schemes, Rotation, Calendar, Market, Finance), each linking to its page.
- Sticky navbar with the active page highlighted and a user dropdown, collapsing into a hamburger on mobile. Rounded-2xl cards, soft shadows, pill badges, gradient primary buttons, one primary action per page.
- Short plain-English labels, helper text under every input (examples and units), tooltips for N, P, K and pH ("From your Soil Health Card"), spinners and skeleton loaders, toast messages, empty states with a call-to-action, big readable result cards with confidence bars.
- Prediction forms use fetch() and show results without a page reload. Responsive from 360px wide. Favicon and friendly 404 and 500 pages. Footer with the project name and data credits (AGMARKNET data, OpenWeatherMap, the other datasets).

## 11. Auth, security and admin

Sessions with a signed cookie (SameSite=lax). Pages redirect to /login when the user is not logged in; APIs return 401 JSON. Every query on Land, Transaction and PredictionLog filters by the current user. /admin is only for is_admin users. Validate all inputs with Pydantic. Use the SQLAlchemy ORM (no string-built SQL except the COPY loader).

## 12. Tests and docs

- pytest tests: finance totals, category-vs-type validation, prediction endpoints reject bad input, a user cannot see another user's land, market endpoints return only database rows.
- README.md: overview, features, tech stack, WINDOWS setup step by step (venv, pip install, create the PostgreSQL database in pgAdmin, copy .env.example to .env, place the datasets in data/raw, run the scripts in order, train the models, `uvicorn app.main:app --reload`), the column mapping used for each dataset, Assumptions, "Model results and limitations", and "Data sources and credits" (AGMARKNET data via the Government of India open data portal and the Hugging Face copy the student downloaded, India APY, the other datasets; leave placeholders for exact names and URLs). Limitations to state: the mandi data ends at the latest date in the file; one year of history cannot show yearly seasonality; the crop dataset's weather columns may be crop-specific; the fertilizer dataset may be synthetic; advisory content must be verified with the local KVK.
- docs/architecture.md with Mermaid diagrams (architecture, ER diagram, data flow).

## 13. Build phases (do them in order, verify each)

1. Project setup: folders, config, database, models, base.html, navbar, home, register/login/logout, create_all.
2. ml/00_inspect_data.py, then scripts 01 and 02: load locations, load and clean the mandi data into PostgreSQL (print the counts).
3. Land, locations cascade, Dashboard shell, Weather.
4. Knowledge modules: land prep, rotation, calendar, schemes, SQLAdmin, seed scripts.
5. Market page (cards, charts, table, filters, CSV download).
6. ML: train scripts 01 to 04 with artifacts and reports; then ml_service, the generated forms, the Recommend and Yield pages, and the price forecast on the Market page.
7. Finance and the Profit estimator with working charts.
8. UI polish across every page (spacing, responsiveness, empty and loading states) and the optional live card.
9. Tests, README, docs, then a full run from a clean database: load, seed, train, start the server, click through every page, fix errors.

DEFINITION OF DONE: all 15 pages open without errors; every ML page returns a prediction for the example inputs; Market, Finance and Dashboard charts show real data; `pytest` passes; README setup steps work from scratch on Windows.

At the end print a checklist: what works, what needs the student (the WEATHER_API_KEY, the datasets in data/raw, the screenshots in design_reference, verifying the schemes and advisory content), the exact commands to run everything, and a short summary of each model's baseline and honest-split scores.
