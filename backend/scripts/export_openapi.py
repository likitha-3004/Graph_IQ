"""Print the OpenAPI document without loading the dataset.

    python backend/scripts/export_openapi.py > backend/openapi.json
    npx openapi-typescript backend/openapi.json -o b2b-influencer-dashboard/app/lib/api-schema.ts
"""
import json
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from config import Settings  # noqa: E402
from main import create_app  # noqa: E402

if __name__ == "__main__":
    tmp = tempfile.mkdtemp()
    app = create_app(Settings(secret_key="openapi-export-only-" + "x" * 16,
                              user_db_path=os.path.join(tmp, "x.db"), legacy_users_file="", redis_enabled=False))
    json.dump(app.openapi(), sys.stdout, indent=2)
    sys.stdout.write("\n")
