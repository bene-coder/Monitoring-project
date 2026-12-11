from app import app
from app import db
import logging

logger = logging.getLogger(__name__)

# Ensure database tables are initialized 
with app.app_context():
    try:
        db.create_all()
    except Exception:
        logger.exception("Database creation failed")
        raise
print("Database table created")