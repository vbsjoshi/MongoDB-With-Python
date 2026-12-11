import os
import random
from datetime import datetime, timedelta, timezone
from pathlib import Path
import pandas as pd
from dotenv import load_dotenv
from db import get_database

load_dotenv()

MIN_TRANSACTIONS = 6000  # Exceeds the 5,000 minimum requirement


def load_from_supabase(db_url: str, limit: int = MIN_TRANSACTIONS):
    """Loads transactions, customers, devices, merchants, and labels from Supabase Postgres."""
    import psycopg2

    print("📡 Fetching SENTINEL records from Supabase Postgres...")
    conn = psycopg2.connect(db_url)

    customers_df = pd.read_sql("SELECT * FROM customers LIMIT 3000;", conn)
    devices_df = pd.read_sql("SELECT * FROM devices LIMIT 10000;", conn)
    merchants_df = pd.read_sql("SELECT * FROM merchants;", conn)

    tx_query = f"""
        SELECT 
            t.transaction_id,
            t.customer_id,
            t.merchant_id,
            t.device_id,
            t.transaction_amount,
            t.amount_paise,
            t.payment_channel,
            t.merchant_category,
            t.transaction_time,
            t.customer_location,
            t.merchant_location,
            t.split,
            COALESCE(l.fraud_label, 0) AS fraud_label
        FROM transactions t
        LEFT JOIN labels l ON t.transaction_id = l.transaction_id
        LIMIT {limit};
    """
    tx_df = pd.read_sql(tx_query, conn)
    conn.close()
    return customers_df, devices_df, merchants_df, tx_df


def load_from_local_kit(data_dir: str, limit: int = MIN_TRANSACTIONS):
    """Loads SENTINEL records from local CSV.GZ / Parquet files (from supabase_db_kit/data)."""
    base = Path(data_dir)
    print(f"📂 Loading SENTINEL records from local kit directory: {base.resolve()}...")

    cust_files = sorted((base / "tables" / "customers").rglob("*.csv.gz"))
    dev_files = sorted((base / "tables" / "devices").rglob("*.csv.gz"))
    merch_files = sorted((base / "tables" / "merchants").rglob("*.csv.gz"))
    tx_files = sorted((base / "tables" / "transactions").rglob("*.csv.gz"))
    lbl_files = sorted((base / "tables" / "labels").rglob("*.csv.gz"))

    if not tx_files:
        return None

    customers_df = pd.concat([pd.read_csv(f) for f in cust_files], ignore_index=True)
    devices_df = pd.concat([pd.read_csv(f) for f in dev_files], ignore_index=True)
    merchants_df = pd.concat([pd.read_csv(f) for f in merch_files], ignore_index=True)

    tx_list = []
    rows_collected = 0
    for f in tx_files:
        df_part = pd.read_csv(f)
        tx_list.append(df_part)
        rows_collected += len(df_part)
        if rows_collected >= limit:
            break
    tx_df = pd.concat(tx_list, ignore_index=True).head(limit)

    if lbl_files:
        lbl_df = pd.concat([pd.read_csv(f) for f in lbl_files], ignore_index=True)
        tx_df = tx_df.merge(
            lbl_df[["transaction_id", "fraud_label"]], on="transaction_id", how="left"
        )
        tx_df["fraud_label"] = tx_df["fraud_label"].fillna(0).astype(int)
    else:
        tx_df["fraud_label"] = 0

    return customers_df, devices_df, merchants_df, tx_df


def generate_sentinel_fallback_data(num_tx: int = MIN_TRANSACTIONS):
    """
    Generates realistic SENTINEL-schema synthetic records if neither Supabase nor local CSVs are present,
    ensuring the script is 100% runnable out-of-the-box.
    """
    print("⚠️  No Supabase URL or local data files found. Generating SENTINEL-schema sample dataset...")
    random.seed(42)
    cities = ["Bengaluru", "Mumbai", "Delhi", "Pune", "Hyderabad", "Chennai", "Kolkata"]
    categories = ["electronics", "grocery", "gaming", "travel", "food", "gift_cards", "utilities"]
    channels = ["UPI", "card", "wallet", "net_banking"]
    device_kinds = ["Android", "iOS", "Web"]

    customers = []
    devices = []
    cust_to_devices = {}

    for i in range(1, 1001):
        cid = f"C_{i:06d}"
        city = random.choice(cities)
        customers.append({
            "customer_id": cid,
            "age": random.randint(20, 62),
            "home_city": city,
            "region": "South" if city in ["Bengaluru", "Hyderabad", "Chennai"] else "North/West",
            "created_at": (datetime(2024, 1, 1, tzinfo=timezone.utc) + timedelta(days=random.randint(1, 365))).isoformat()
        })
        num_devs = random.randint(1, 3)
        cust_to_devices[cid] = []
        for d in range(num_devs):
            did = f"D_{i:06d}_{d+1}"
            dev_doc = {
                "device_id": did,
                "customer_id": cid,
                "device_kind": random.choice(device_kinds),
                "os_version": f"v{random.randint(12, 16)}.0"
            }
            devices.append(dev_doc)
            cust_to_devices[cid].append(dev_doc)

    merchants = []
    for m in range(1, 201):
        mid = f"M_{m:04d}"
        merchants.append({
            "merchant_id": mid,
            "merchant_name": f"PayVista_Merchant_{m}",
            "merchant_category": random.choice(categories),
            "city": random.choice(cities)
        })

    base_time = datetime(2026, 2, 1, 0, 0, tzinfo=timezone.utc)
    transactions = []
    for t in range(1, num_tx + 1):
        cust = random.choice(customers)
        merch = random.choice(merchants)
        dev = random.choice(cust_to_devices[cust["customer_id"]])
        cat = merch["merchant_category"]

        # Higher fraud probability for gaming, gift_cards, electronics
        fraud_prob = 0.08 if cat in ["gaming", "gift_cards", "electronics"] else 0.015
        is_fraud = 1 if random.random() < fraud_prob else 0
        amount = round(random.uniform(15000, 95000), 2) if is_fraud else round(random.uniform(100, 6500), 2)
        tx_time = base_time + timedelta(minutes=random.randint(0, 40000))

        transactions.append({
            "transaction_id": f"TX_{t:07d}",
            "customer_id": cust["customer_id"],
            "merchant_id": merch["merchant_id"],
            "device_id": dev["device_id"],
            "transaction_amount": amount,
            "amount_paise": int(round(amount * 100)),
            "payment_channel": random.choice(channels),
            "merchant_category": cat,
            "transaction_time": tx_time,
            "customer_location": cust["home_city"],
            "merchant_location": merch["city"],
            "split": "train",
            "fraud_label": is_fraud,
        })

    return (
        pd.DataFrame(customers),
        pd.DataFrame(devices),
        pd.DataFrame(merchants),
        pd.DataFrame(transactions),
    )


def transform_and_load():
    db = get_database()
    supabase_url = os.getenv("SUPABASE_DB_URL", "").strip()
    data_dir = os.getenv("SENTINEL_DATA_DIR", "./data").strip()

    loaded = None
    if supabase_url:
        loaded = load_from_supabase(supabase_url, MIN_TRANSACTIONS)
    elif Path(data_dir).exists():
        loaded = load_from_local_kit(data_dir, MIN_TRANSACTIONS)

    if loaded is None:
        customers_df, devices_df, merchants_df, tx_df = generate_sentinel_fallback_data(MIN_TRANSACTIONS)
    else:
        customers_df, devices_df, merchants_df, tx_df = loaded

    # Map devices & merchants for fast lookup
    merchants_map = merchants_df.set_index("merchant_id").to_dict(orient="index")
    devices_map = devices_df.set_index("device_id").to_dict(orient="index")
    customers_map = customers_df.set_index("customer_id").to_dict(orient="index")

    # Group devices per customer based on observed transactions (or device table)
    cust_devices_grouped = {}
    if "customer_id" in devices_df.columns:
        for cid, grp in devices_df.groupby("customer_id"):
            cust_devices_grouped[cid] = grp.drop(columns=["customer_id"]).to_dict(orient="records")
    else:
        # Derive customer -> devices mapping from transactions
        pairs = tx_df[["customer_id", "device_id"]].dropna().drop_duplicates()
        for cid, grp in pairs.groupby("customer_id"):
            devs = []
            for did in grp["device_id"]:
                d_info = devices_map.get(did, {"device_kind": "unknown"})
                devs.append({
                    "device_id": did,
                    "device_kind": d_info.get("device_kind", "unknown"),
                })
            cust_devices_grouped[cid] = devs

    # 1. Build `customers` collection with EMBEDDED `devices` array
    active_customer_ids = set(tx_df["customer_id"].dropna().unique())
    customer_docs = []
    for cid in active_customer_ids:
        c_info = customers_map.get(cid, {})
        customer_docs.append({
            "customer_id": cid,
            "age": int(c_info["age"]) if pd.notna(c_info.get("age")) else None,
            "home_city": c_info.get("home_city", "unknown"),
            "region": c_info.get("region", "unknown"),
            "devices": cust_devices_grouped.get(cid, []),  # Embedded 1-to-few devices
        })

    # 2. Build `transactions` collection with denormalized customer, merchant & device context
    transaction_docs = []
    for _, row in tx_df.iterrows():
        cid = row["customer_id"]
        mid = row["merchant_id"]
        did = row["device_id"] if pd.notna(row.get("device_id")) else None

        c_info = customers_map.get(cid, {})
        m_info = merchants_map.get(mid, {})
        d_info = devices_map.get(did, {}) if did else {}

        raw_time = row["transaction_time"]
        if isinstance(raw_time, str):
            tx_dt = pd.to_datetime(raw_time, utc=True).to_pydatetime()
        elif isinstance(raw_time, pd.Timestamp):
            tx_dt = raw_time.to_pydatetime()
        else:
            tx_dt = raw_time

        amount = float(row["transaction_amount"])
        transaction_docs.append({
            "transaction_id": row["transaction_id"],
            "customer_id": cid,
            "time": tx_dt,  # BSON Date for fast range queries & indexing
            "amount": amount,
            "amount_paise": int(row["amount_paise"]) if pd.notna(row.get("amount_paise")) else int(round(amount * 100)),
            "payment_channel": row.get("payment_channel", "UPI"),
            "merchant_category": row.get("merchant_category", m_info.get("merchant_category", "other")),
            "fraud_label": int(row.get("fraud_label", 0)),
            "split": row.get("split", "train"),
            "customer": {
                "customer_id": cid,
                "home_city": c_info.get("home_city", "unknown"),
                "age": int(c_info["age"]) if pd.notna(c_info.get("age")) else None,
            },
            "merchant": {
                "merchant_id": mid,
                "merchant_name": m_info.get("merchant_name", "Unknown Merchant"),
                "merchant_category": row.get("merchant_category", m_info.get("merchant_category", "other")),
                "city": m_info.get("city", "unknown"),
            },
            "device": {
                "device_id": did,
                "device_kind": d_info.get("device_kind", "unknown") if did else None,
            } if did else None,
        })

    # Reset collections cleanly for repeatable runs
    db.customers.drop()
    db.transactions.drop()

    if customer_docs:
        db.customers.insert_many(customer_docs)
    if transaction_docs:
        db.transactions.insert_many(transaction_docs)

    print(f"🎉 Loaded {db.customers.count_documents({}):,} documents into 'customers' collection.")
    print(f"🎉 Loaded {db.transactions.count_documents({}):,} documents into 'transactions' collection.")


if __name__ == "__main__":
    transform_and_load()
