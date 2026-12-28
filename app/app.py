import logging
import os
import time

from flask import Flask, Response, g, jsonify, request
from flask_sqlalchemy import SQLAlchemy
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest

logger = logging.getLogger(__name__)

app = Flask(__name__)

# Configure PostgreSQL connection from environment variables
DB_USER = os.getenv("DB_USER", "postgres")
DB_PASSWORD = os.getenv("DB_PASSWORD", "postgres")
DB_HOST = os.getenv("DB_HOST", "db")
DB_NAME = os.getenv("DB_NAME", "devops_db")

postgres_url = f"postgresql://{DB_USER}:{DB_PASSWORD}@{DB_HOST}/{DB_NAME}"
app.config['SQLALCHEMY_DATABASE_URI'] = os.getenv("DATABASE_URL", postgres_url)
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)

# Simple Model to test data persistence
class Item(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(80), nullable=False)

@app.route('/')
def home():
    return "Welcome to Flask with PostgreSQL and Docker Compose!"

@app.route('/health')
def health():
    try:
        # Check database connection
        db.session.execute(db.text('SELECT 1'))
        db_status = "connected"
    except Exception:
        logger.exception("Database health check failed")
        return jsonify(status="unhealthy", database="disconnected"), 500
    
    return jsonify(status="healthy", database=db_status), 200

@app.route('/items', methods=['POST', 'GET'])
def manage_items():
    if request.method == 'POST':
        data = request.json
        if not data.get('name'):
            return jsonify(error="name is required"), 400
        if len(data.get('name')) > 80:
            return jsonify(error="name must be 80 characters or fewer"), 400
        new_item = Item(name=data.get('name'))
        db.session.add(new_item)
        db.session.commit()
        return jsonify({"id": new_item.id, "name": new_item.name}), 201
    
    items = Item.query.all()
    return jsonify([{"id": item.id, "name": item.name} for item in items])

HTTP_REQUESTS_TOTAL = Counter(
    "http_requests_total",
    "Total number of HTTP requests",
    ["method", "status", "endpoint"],
)

http_request_duration_seconds = Histogram (
    "http_request_duration_seconds",
    "HTTP request latency in seconds",
    ["endpoint"]
)

@app.before_request
def start_timer():
    g.start_time = time.perf_counter()

@app.after_request
def record_request_duration(response):
    if hasattr(g, "start_time"):
        duration = time.perf_counter() - g.start_time
        http_request_duration_seconds.labels(endpoint=str(request.endpoint)).observe(duration)
    
    return response

@app.after_request
def record_request_metrics(response):
    HTTP_REQUESTS_TOTAL.labels(
        method=request.method,
        status=str(response.status_code),
        endpoint=str(request.endpoint),
    ).inc()
    return response

@app.route("/metrics")
def metrics():
    return Response(generate_latest(), content_type=CONTENT_TYPE_LATEST)

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000)