import logging
import os
import azure.functions as func
from azure.cosmos import CosmosClient
import pyodbc
import time

def main(req: func.HttpRequest) -> func.HttpResponse:
    start = time.time()
    logging.info("Migration started.")

    # Read environment variables
    cosmos_conn = os.getenv("COSMOS_CONN")
    db_name = os.getenv("COSMOS_DB")
    container_name = os.getenv("COSMOS_CONTAINER")
    sql_conn_str = os.getenv("SQL_CONNECTION")

    # Cosmos DB client
    client = CosmosClient(cosmos_conn)
    database = client.get_database_client(db_name)
    container = database.get_container_client(container_name)

    # Azure SQL connection
    sql = pyodbc.connect(sql_conn_str)
    cursor = sql.cursor()

    migrated = 0
    failed = 0
    continuation = None

    while True:
        result = container.read_all_items(max_item_count=100, continuation_token=continuation)
        items = list(result)
        continuation = result.continuation_token

        for doc in items:
            try:
                # Insert into Products table
                cursor.execute("""
                    INSERT INTO Products (id, name, price, category)
                    VALUES (?, ?, ?, ?)
                """, doc["id"], doc.get("name"), doc.get("price"), doc.get("category"))
                
                # Insert tags into ProductTags table
                if "tags" in doc:
                    for tag in doc["tags"]:
                        cursor.execute("""
                            INSERT INTO ProductTags (productId, tag)
                            VALUES (?, ?)
                        """, doc["id"], tag)

                sql.commit()
                migrated += 1

            except Exception as e:
                logging.error(f"Failed for id={doc['id']}: {e}")
                failed += 1

        # Stop when no more pages
        if not continuation:
            break

    end = time.time()
    duration = round(end - start, 2)

    report = f"""
Migration Completed.
Migrated: {migrated}
Failed: {failed}
Time Taken: {duration} seconds
"""

    logging.info(report)
    return func.HttpResponse(report, status_code=200)
