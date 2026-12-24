import json
import sys

from app.cito import CitoError, FighterNotFound
from app.demo import DemoClient
from app.main import make_client
from app.stats import summarize

if len(sys.argv) != 2:
    sys.exit('Usage: python -m scripts.check_fighter "Fighter Name"')

client = make_client()
if isinstance(client, DemoClient):
    sys.exit("No CITO_API_KEY found. Put your key in the .env file first.")

try:
    profile, stats = client.fighter(sys.argv[1])
except FighterNotFound:
    sys.exit("No fighter found with that name.")
except CitoError as error:
    sys.exit(str(error))

print("--- PROFILE ---")
print(json.dumps(profile, indent=2)[:6000])
print("--- CAREER STATS ---")
print(json.dumps(stats, indent=2)[:6000])
print("--- WHAT THE APP FOUND ---")
for label, number in summarize(profile, stats)["numbers"].items():
    print(f"{label:30} {'MISSING' if number is None else round(number, 2)}")
