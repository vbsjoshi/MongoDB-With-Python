import json
from datetime import datetime, timezone
from pymongo import ASCENDING, DESCENDING
from db import get_database


def run_crud_demo(db):
    print("\n" + "=" * 60)
    print("🛠️  PART 1: CRUD OPERATIONS DEMO")
    print("=" * 60)

    tx_col = db.transactions

    # 1. insert_one: Insert a suspicious test transaction
    sample_tx = {
        "transaction_id": "TX_DEMO_999999",
        "customer_id": "C_000001",
        "time": datetime(2026, 2, 15, 3, 12, tzinfo=timezone.utc),
        "amount": 55000.00,
        "amount_paise": 5500000,
        "payment_channel": "UPI",
        "merchant_category": "electronics",
        "fraud_label": 1,
        "split": "demo_test",
        "customer": {"customer_id": "C_000001", "home_city": "Pune", "age": 27},
        "merchant": {"merchant_id": "M_0001", "merchant_name": "ElectroWorld", "merchant_category": "electronics", "city": "Delhi"},
        "device": {"device_id": "D_NEW_999", "device_kind": "Android"},
    }
    # Clean up if re-running
    tx_col.delete_one({"transaction_id": "TX_DEMO_999999"})
    res_one = tx_col.insert_one(sample_tx)
    print(f"1️⃣  insert_one -> Inserted ID: {res_one.inserted_id}")

    # 2. insert_many: Insert multiple test transactions
    batch_txs = [
        {
            "transaction_id": "TX_DEMO_888881",
            "customer_id": "C_000002",
            "time": datetime(2026, 2, 15, 10, 0, tzinfo=timezone.utc),
            "amount": 450.00,
            "amount_paise": 45000,
            "payment_channel": "UPI",
            "merchant_category": "grocery",
            "fraud_label": 0,
            "split": "demo_test",
            "reviewed": False,
        },
        {
            "transaction_id": "TX_DEMO_888882",
            "customer_id": "C_000002",
            "time": datetime(2026, 2, 15, 10, 5, tzinfo=timezone.utc),
            "amount": 1200.00,
            "amount_paise": 120000,
            "payment_channel": "card",
            "merchant_category": "food",
            "fraud_label": 0,
            "split": "demo_test",
            "reviewed": False,
        },
    ]
    tx_col.delete_many({"transaction_id": {"$in": ["TX_DEMO_888881", "TX_DEMO_888882"]}})
    res_many = tx_col.insert_many(batch_txs)
    print(f"2️⃣  insert_many -> Inserted {len(res_many.inserted_ids)} documents.")

    # 3. find with filters and projection: High-value electronics transactions
    query_filter = {
        "merchant_category": "electronics",
        "amount": {"$gt": 10000},
    }
    projection = {
        "_id": 0,
        "transaction_id": 1,
        "customer_id": 1,
        "amount": 1,
        "merchant_category": 1,
        "fraud_label": 1,
    }
    matches = list(tx_col.find(query_filter, projection).limit(3))
    print(f"3️⃣  find (filter + projection) -> Top 3 matching records:")
    for doc in matches:
        print("   ", doc)

    # 4. update_many: Flag all demo_test records as audited
    update_res = tx_col.update_many(
        {"split": "demo_test"},
        {"$set": {"reviewed": True, "audit_tag": "WEEK1_VERIFIED"}},
    )
    print(
        f"4️⃣  update_many -> Matched: {update_res.matched_count}, Modified: {update_res.modified_count}"
    )

    # 5. delete_one: Remove the single synthetic high-value demo transaction
    del_res = tx_col.delete_one({"transaction_id": "TX_DEMO_999999"})
    print(f"5️⃣  delete_one -> Deleted count: {del_res.deleted_count}")

    # Clean up remaining batch demo rows so analytics stay pure
    tx_col.delete_many({"split": "demo_test"})


def run_index_and_explain_demo(db):
    print("\n" + "=" * 60)
    print("⚡ PART 2: INDEXES & EXPLAIN() BEFORE vs AFTER")
    print("=" * 60)

    tx_col = db.transactions

    # Drop custom indexes first so we get a true 'BEFORE' baseline
    for idx_name in list(tx_col.index_information().keys()):
        if idx_name != "_id_":
            tx_col.drop_index(idx_name)

    # Pick an existing customer_id from the collection
    sample_doc = tx_col.find_one({}, {"customer_id": 1, "time": 1})
    target_customer = sample_doc["customer_id"]

    # Query filtering on customer_id and sorting by time
    query = {"customer_id": target_customer}
    sort_spec = [("time", DESCENDING)]

    # BEFORE INDEX: Collection Scan (COLLSCAN)
    explain_before = tx_col.find(query).sort(sort_spec).explain()
    stats_before = explain_before["executionStats"]
    winning_before = explain_before["queryPlanner"]["winningPlan"]

    print(f"🔍 Target Query: find({{'customer_id': '{target_customer}'}}).sort('time', -1)")
    print("\n--- ❌ BEFORE CREATING INDEXES ---")
    print(f"   Winning Plan Stage : {winning_before.get('stage')} (and inputStage: {winning_before.get('inputStage', {}).get('stage')})")
    print(f"   Docs Examined      : {stats_before['totalDocsExamined']:,}")
    print(f"   Keys Examined      : {stats_before['totalKeysExamined']:,}")
    print(f"   Execution Time (ms): {stats_before['executionTimeMillis']} ms")

    # Create indexes on customer_id, time, and compound (customer_id, time)
    idx1 = tx_col.create_index([("customer_id", ASCENDING)], name="idx_customer_id")
    idx2 = tx_col.create_index([("time", DESCENDING)], name="idx_time")
    idx3 = tx_col.create_index(
        [("customer_id", ASCENDING), ("time", DESCENDING)],
        name="idx_customer_time_compound",
    )
    print(f"\n🏗️  Created Indexes: {idx1}, {idx2}, {idx3}")

    # AFTER INDEX: Index Scan (IXSCAN)
    explain_after = tx_col.find(query).sort(sort_spec).explain()
    stats_after = explain_after["executionStats"]
    winning_after = explain_after["queryPlanner"]["winningPlan"]

    print("\n--- ✅ AFTER CREATING INDEXES ---")
    print(f"   Winning Plan Stage : {winning_after.get('stage')} -> {winning_after.get('inputStage', {}).get('stage')}")
    print(f"   Docs Examined      : {stats_after['totalDocsExamined']:,}")
    print(f"   Keys Examined      : {stats_after['totalKeysExamined']:,}")
    print(f"   Execution Time (ms): {stats_after['executionTimeMillis']} ms")


if __name__ == "__main__":
    database = get_database()
    run_crud_demo(database)
    run_index_and_explain_demo(database)
