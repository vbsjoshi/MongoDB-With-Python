# Project SENTINEL — MongoDB with Python (`pymongo`)

Document-oriented data modeling, CRUD operations, B-Tree indexing (`explain()`), and analytical aggregation pipelines on **Project SENTINEL** transaction data using **MongoDB Atlas** and **Python (`pymongo`)**.

---

## 1. Data Modeling Decision: Embedding vs. Referencing

We designed two collections in MongoDB Atlas: **`customers`** and **`transactions`**.

### A. `customers` Collection (Embedded `devices`)
* **Decision:** **Embed** `devices` as an array of sub-documents inside each `customer` document.
* **Why?**
  1. **Bounded One-to-Few Relationship:** In retail payment platforms like PayVista, a typical customer uses 1 to 4 devices (mobile phone, tablet, laptop). The array size stays tiny and well within MongoDB's 16 MB BSON document limit.
  2. **Single-Read Locality:** During fraud investigation or velocity checks (`is_new_device`), fetching the customer document immediately returns their known device fingerprints in a single read without needing a `$lookup` join.

### B. `transactions` Collection (Referenced to `customers` + Denormalized Snapshot)
* **Decision:** **Reference** `customer_id` as a top-level indexed field (1-to-Many), while storing a lightweight point-in-time snapshot of `customer`, `merchant`, and `device` metadata inside each transaction.
* **Why?**
  1. **Unbounded Growth:** A single active customer can generate thousands of transactions over years. Embedding transactions inside `customers` would cause unbounded array growth, frequent document reallocation, and risk hitting the 16 MB limit.
  2. **High-Throughput Analytical Queries:** Keeping `transactions` as its own top-level collection allows fast indexing on `customer_id` and `time`, and enables direct aggregation pipelines across merchant categories and 24-hour customer activity windows.

---

## 2. MongoDB Atlas Setup Guide

1. **Create Free Cluster:** Log in to [MongoDB Atlas](https://cloud.mongodb.com/), create a free **M0 Sandbox** cluster (e.g., AWS Mumbai `ap-south-1`).
2. **Database User:** Go to **Database Access** -> **Add New Database User** -> Create a user with **Read and write to any database** permissions.
3. **Network / IP Access:** Go to **Network Access** -> **Add IP Address** -> Add your current IP (or `0.0.0.0/0` for development/testing).
4. **Connection String:** Go to **Database** -> **Connect** -> **Drivers (Python)** -> Copy the `mongodb+srv://...` connection string.

---

## 3. Project Structure

```text
sentinel-mongodb/
├── db.py                  # MongoClient connection & ping check
├── load_data.py           # Loads >= 6,000 SENTINEL transactions & customers into Atlas
├── crud_and_indexes.py    # CRUD operations + index creation & explain() comparison
├── aggregations.py        # Two required aggregation pipelines
├── main.py                # End-to-end runner executing all steps
├── requirements.txt       # Python dependencies
├── .env.example           # Environment variable template
├── .gitignore             # Excludes .env and local data artifacts
├── README.md              # Setup instructions & modeling rationale
└── Explanation.md         # Video walkthrough script
```

---

## 4. How to Run

### Step 1: Clone & Install Dependencies
```bash
python -m venv .venv
source .venv/bin/activate        # On Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

### Step 2: Configure Environment Variables
```bash
cp .env.example .env
```
Edit `.env` and paste your MongoDB Atlas URI:
```env
MONGO_URI="mongodb+srv://<username>:<password>@cluster0.xxxxx.mongodb.net/?retryWrites=true&w=majority"
MONGO_DB_NAME="sentinel_db"
# Optional: Provide SUPABASE_DB_URL or SENTINEL_DATA_DIR="./data" to load directly from your SENTINEL dataset
```

### Step 3: Run the Complete Pipeline
```bash
python main.py
```
Or run individual modules step-by-step:
```bash
python db.py                  # Test Atlas connection
python load_data.py           # Load >= 6,000 transactions & customers
python crud_and_indexes.py    # Run CRUD operations & explain() before/after
python aggregations.py        # Run both aggregation pipelines
```

---

## 5. Sample Output & Screenshots Checklist

*(Add screenshots of your terminal output and MongoDB Atlas Collections/Indexes here before pushing to GitHub)*

* **Connection & Data Load:** `Loaded 6,000 documents into 'transactions' collection.`
* **Explain Before Index:** `stage: COLLSCAN`, `totalDocsExamined: 6000`
* **Explain After Index:** `stage: IXSCAN`, `totalDocsExamined: 6`
* **Aggregation 1:** Fraud rate `%` ranked by `merchant_category` (`gaming`, `gift_cards`, `electronics`, etc.)
* **Aggregation 2:** Top 10 customers ranked by total INR spend in their personal last 24 hours of activity.
