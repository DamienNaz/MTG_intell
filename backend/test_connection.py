
from database import client, db

print("Testing MongoDB connection...")

try:
    client.admin.command("ping")
    print("MongoDB connection successful!")
    print(f"Database: {db.name}")

except Exception as error:
    print(f"Connection failed: {error}")

finally:
    client.close()
