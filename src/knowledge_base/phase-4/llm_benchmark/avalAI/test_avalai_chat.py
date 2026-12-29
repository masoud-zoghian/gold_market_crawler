
from getpass import getpass
from openai import OpenAI
import time

# ==================================================
# AVALAI CONFIGURATION
# ==================================================

BASE_URL = "https://api.avalai.ir/v1"
MODEL_NAME = "gpt-6.3-astra"

# ==================================================
# API KEY
# ==================================================

api_key = getpass("Enter AvalAI API Key: ")

client = OpenAI(
    api_key=api_key,
    base_url=BASE_URL,
    timeout=60
)

# ==================================================
# TEST REQUEST
# ==================================================

print("\nSending test request to AvalAI Astra...")

start_time = time.perf_counter()

try:
    response = client.chat.completions.create(
        model=MODEL_NAME,
        messages=[
            {
                "role": "system",
                "content": "You are a helpful assistant."
            },
            {
                "role": "user",
                "content": "In one sentence, explain what RAG means."
            }
        ],
        max_tokens=128
    )

    latency = time.perf_counter() - start_time

    # ==================================================
    # RESULTS
    # ==================================================

    print("\n" + "=" * 65)
    print("AVALAI ASTRA TEST RESULT")
    print("=" * 65)

    print("Status: success")
    print("Model:", response.model)
    print("Latency:", round(latency, 3), "seconds")

    print("\nResponse:")
    print(response.choices[0].message.content)

    if response.usage:
        print("\nToken Usage:")
        print("Input:", response.usage.prompt_tokens)
        print("Output:", response.usage.completion_tokens)
        print("Total:", response.usage.total_tokens)

    print("\nFinish Reason:", response.choices[0].finish_reason)

except Exception as e:
    print("\nStatus: error")
    print("Error:", str(e))
