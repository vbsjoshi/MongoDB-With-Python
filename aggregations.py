from db import get_database


def fraud_rate_by_merchant_category(db):
    """
    Pipeline 1: Calculates total transactions, fraud count, total fraud amount,
    and fraud rate (%) per merchant_category.
    """
    print("\n" + "=" * 65)
    print("📊 AGGREGATION 1: FRAUD RATE PER MERCHANT CATEGORY")
    print("=" * 65)

    pipeline = [
        {
            "$group": {
                "_id": "$merchant_category",
                "total_transactions": {"$sum": 1},
                "fraud_transactions": {
                    "$sum": {"$cond": [{"$eq": ["$fraud_label", 1]}, 1, 0]}
                },
                "total_volume_inr": {"$sum": "$amount"},
                "fraud_volume_inr": {
                    "$sum": {"$cond": [{"$eq": ["$fraud_label", 1]}, "$amount", 0]}
                },
            }
        },
        {
            "$project": {
                "_id": 0,
                "merchant_category": "$_id",
                "total_transactions": 1,
                "fraud_transactions": 1,
                "fraud_rate_pct": {
                    "$round": [
                        {
                            "$multiply": [
                                {"$divide": ["$fraud_transactions", "$total_transactions"]},
                                100,
                            ]
                        },
                        2,
                    ]
                },
                "fraud_volume_inr": {"$round": ["$fraud_volume_inr", 2]},
            }
        },
        {"$sort": {"fraud_rate_pct": -1, "total_transactions": -1}},
    ]

    results = list(db.transactions.aggregate(pipeline))
    print(f"{'Category':<18} | {'Total Txns':>10} | {'Frauds':>8} | {'Fraud Rate':>10} | {'Fraud Vol (INR)':>15}")
    print("-" * 72)
    for r in results:
        print(
            f"{str(r['merchant_category']):<18} | "
            f"{r['total_transactions']:>10,} | "
            f"{r['fraud_transactions']:>8,} | "
            f"{r['fraud_rate_pct']:>9.2f}% | "
            f"{r['fraud_volume_inr']:>15,.2f}"
        )
    return results


def top_10_customers_last_24h_activity(db):
    """
    Pipeline 2: Finds the top 10 customers by total spend amount within
    EACH customer's own last 24 hours of recorded activity.
    (24 hours = 86,400,000 milliseconds)
    """
    print("\n" + "=" * 65)
    print("🏆 AGGREGATION 2: TOP 10 CUSTOMERS BY AMOUNT IN THEIR LAST 24H")
    print("=" * 65)

    pipeline = [
        # Step 1: Sort transactions per customer chronologically (latest first)
        {"$sort": {"customer_id": 1, "time": -1}},
        # Step 2: Group by customer_id to find each customer's latest timestamp
        {
            "$group": {
                "_id": "$customer_id",
                "latest_tx_time": {"$first": "$time"},
                "all_txs": {
                    "$push": {
                        "transaction_id": "$transaction_id",
                        "time": "$time",
                        "amount": "$amount",
                        "fraud_label": "$fraud_label",
                    }
                },
            }
        },
        # Step 3: Filter each customer's transactions to [latest_tx_time - 24h, latest_tx_time]
        {
            "$project": {
                "customer_id": "$_id",
                "latest_tx_time": 1,
                "window_start_time": {
                    "$subtract": ["$latest_tx_time", 24 * 60 * 60 * 1000]
                },
                "last_24h_txs": {
                    "$filter": {
                        "input": "$all_txs",
                        "as": "tx",
                        "cond": {
                            "$gte": [
                                "$$tx.time",
                                {"$subtract": ["$latest_tx_time", 24 * 60 * 60 * 1000]},
                            ]
                        },
                    }
                },
            }
        },
        # Step 4: Sum total spend and transaction count in that 24h window
        {
            "$project": {
                "_id": 0,
                "customer_id": 1,
                "latest_tx_time": 1,
                "tx_count_24h": {"$size": "$last_24h_txs"},
                "total_amount_24h": {
                    "$round": [{"$sum": "$last_24h_txs.amount"}, 2]
                },
                "fraud_count_24h": {"$sum": "$last_24h_txs.fraud_label"},
            }
        },
        # Step 5: Sort by total amount descending and take Top 10
        {"$sort": {"total_amount_24h": -1}},
        {"$limit": 10},
        # Step 6: Enrich with customer profile & embedded devices from `customers` collection
        {
            "$lookup": {
                "from": "customers",
                "localField": "customer_id",
                "foreignField": "customer_id",
                "as": "customer_profile",
            }
        },
        {
            "$unwind": {
                "path": "$customer_profile",
                "preserveNullAndEmptyArrays": True,
            }
        },
        {
            "$project": {
                "customer_id": 1,
                "home_city": "$customer_profile.home_city",
                "device_count": {
                    "$size": {"$ifNull": ["$customer_profile.devices", []]}
                },
                "tx_count_24h": 1,
                "total_amount_24h": 1,
                "fraud_count_24h": 1,
                "latest_tx_time": 1,
            }
        },
    ]

    results = list(db.transactions.aggregate(pipeline))
    print(
        f"{'Rank':<4} | {'Customer ID':<12} | {'City':<12} | {'Devices':>7} | {'24h Txns':>8} | {'24h Amount (INR)':>16} | {'Frauds':>6}"
    )
    print("-" * 82)
    for idx, r in enumerate(results, start=1):
        print(
            f"{idx:<4} | "
            f"{r['customer_id']:<12} | "
            f"{str(r.get('home_city', 'N/A')):<12} | "
            f"{r.get('device_count', 0):>7} | "
            f"{r['tx_count_24h']:>8} | "
            f"{r['total_amount_24h']:>16,.2f} | "
            f"{r['fraud_count_24h']:>6}"
        )
    return results


if __name__ == "__main__":
    database = get_database()
    fraud_rate_by_merchant_category(database)
    top_10_customers_last_24h_activity(database)
