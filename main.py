from db import get_database
from load_data import transform_and_load
from crud_and_indexes import run_crud_demo, run_index_and_explain_demo
from aggregations import (
    fraud_rate_by_merchant_category,
    top_10_customers_last_24h_activity,
)


def main():
    print("🚀 Starting Project SENTINEL — MongoDB with Python Pipeline\n")

    # Step 1: Connect & Load >= 5,000 SENTINEL transactions
    transform_and_load()

    # Step 2: Get DB connection
    db = get_database()

    # Step 3: Run CRUD operations (insert_one, insert_many, find, update_many, delete_one)
    run_crud_demo(db)

    # Step 4: Create indexes & run explain() before vs after
    run_index_and_explain_demo(db)

    # Step 5: Execute the two required aggregation pipelines
    fraud_rate_by_merchant_category(db)
    top_10_customers_last_24h_activity(db)

    print("\n✅ All MongoDB tasks completed successfully!")


if __name__ == "__main__":
    main()
