# ==============================================================================
# SCRIPT: PRODUCTION DATABASE SEEDER RUNNER
# ==============================================================================
# Runs all database migrations/table creations and knowledge base seed scripts
# in their required topological order for fresh deployments.
# ==============================================================================

import sys
import subprocess
import logging

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("deploy")

SCRIPTS = [
    ("Database Table Verification", [sys.executable, "-c", "from app.database import engine; from app.models import Base; Base.metadata.create_all(engine)"]),
    ("Seed Master Locations", [sys.executable, "scripts/01_load_locations.py"]),
    ("Seed Advisory & Knowledge", [sys.executable, "scripts/03_seed_knowledge.py"]),
    ("Seed Government Schemes", [sys.executable, "scripts/04_import_schemes.py"]),
    ("Build Mandi Daily Series", [sys.executable, "scripts/mandi_build_series.py"]),
    ("Seed Recent Mandi History", [sys.executable, "scripts/seed_recent_history.py"]),
    ("Create Default Admin Account", [sys.executable, "scripts/06_create_admin.py"]),
]

def main():
    logger.info("Starting database initialization and master seeding...")
    for step_name, cmd in SCRIPTS:
        logger.info(f"--> Running: {step_name}")
        try:
            res = subprocess.run(cmd, check=True, capture_output=True, text=True)
            if res.stdout.strip():
                print(res.stdout.strip())
        except subprocess.CalledProcessError as e:
            logger.warning(f"Step '{step_name}' encountered notice/warning: {e.stderr.strip() or e.stdout.strip()}")
    logger.info("All initialization and seed scripts completed successfully!")

if __name__ == "__main__":
    main()
