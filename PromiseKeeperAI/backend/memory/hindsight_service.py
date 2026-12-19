
import os
from dotenv import load_dotenv
from hindsight_client import Hindsight

# Load environment variables
load_dotenv()

API_KEY = os.getenv("HINDSIGHT_API_KEY")
BASE_URL = os.getenv(
    "HINDSIGHT_BASE_URL",
    "https://api.hindsight.ai"
)
BANK_ID = os.getenv(
    "HINDSIGHT_BANK_ID",
    "promisekeeper-memory"
)

if not API_KEY:
    raise ValueError("HINDSIGHT_API_KEY is missing in .env")

# Initialize Hindsight client
client = Hindsight(
    base_url=BASE_URL,
    api_key=API_KEY
)


def retain_memory(content, customer_id, context="Customer interaction"):
    """Store customer information with a customer-specific tag."""
    return client.retain(
        bank_id=BANK_ID,
        content=content,
        context=context,
        tags=[f"customer:{customer_id}"]
    )


def recall_memory(query, customer_id):
    """Retrieve memories belonging only to a specific customer."""
    return client.recall(
        bank_id=BANK_ID,
        query=query,
        tags=[f"customer:{customer_id}"],
        tags_match="all_strict"
    )
def reflect_memory(query, customer_id):
    """Generate insights from a specific customer's memories."""
    return client.reflect(
        bank_id=BANK_ID,
        query=query,
        budget="low",
        tags=[f"customer:{customer_id}"],
        tags_match="all_strict"
    )

if __name__ == "__main__":
    try:
        print("Connecting to Hindsight Cloud...")

        retain_memory(
            content="Customer CUST-1001 reported a delayed delivery for order ORD-501.",
            customer_id="CUST-1001",
            context="Customer interaction test"
        )

        print("Memory stored successfully!")

        results = recall_memory(
            query="Which order had a delayed delivery?",
            customer_id="CUST-1001"
        )

        print("\nRetrieved memories:")

        for memory in results.results:
            print("-", memory.text)

        print("\nHindsight connection test completed!")

    except Exception as error:
        print("Hindsight error:", error)

    finally:
        client.close()
