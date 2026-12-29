
from getpass import getpass
from openai import OpenAI

# ==================================================
# AVALAI CONFIGURATION
# ==================================================

BASE_URL = "https://api.avalai.ir/v1"

# ==================================================
# API KEY
# ==================================================

api_key = getpass("Enter AvalAI API Key: ")

# ==================================================
# CONNECT AND LIST MODELS
# ==================================================

client = OpenAI(
    api_key=api_key,
    base_url=BASE_URL
)

try:
    models = client.models.list()

    print("\n" + "=" * 65)
    print("AVALAI ACCESSIBLE MODELS")
    print("=" * 65)

    for model in sorted(models.data, key=lambda x: x.id):
        print(f"{model.id} | {model.owned_by}")

    print("\nTotal models:", len(models.data))

except Exception as e:
    print("\nAPI ERROR:")
    print(str(e))
