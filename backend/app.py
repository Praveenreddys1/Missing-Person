from flask import Flask, request, jsonify, render_template_string, redirect, url_for, make_response, session, flash
import socket
import threading
import random
from flask_sqlalchemy import SQLAlchemy
from flask_cors import CORS
from datetime import datetime
import os
from werkzeug.utils import secure_filename
from xhtml2pdf import pisa
from io import BytesIO
import math
import firebase_admin
from firebase_admin import credentials, messaging

app = Flask(__name__)
app.secret_key = 'super_secret_key_for_missing_person_app'
CORS(app)
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///alerts_v4.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['UPLOAD_FOLDER'] = 'static/uploads'
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

# Try initializing Firebase Admin (Will require the JSON file in the root directory)
try:
    if not firebase_admin._apps:
        cred = credentials.Certificate('serviceAccountKey.json')
        firebase_admin.initialize_app(cred)
        FIREBASE_ENABLED = True
except Exception as e:
    print(f"Warning: Firebase Admin failed to initialize. Push notifications will be disabled. Error: {e}")
    FIREBASE_ENABLED = False

db = SQLAlchemy(app)

# ---------------- MODEL ----------------

class Alert(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100))
    age = db.Column(db.String(10))
    location = db.Column(db.String(100))
    phone = db.Column(db.String(20))
    description = db.Column(db.String(200))
    status = db.Column(db.String(20), default='Active')
    image_file = db.Column(db.String(100))
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)
    # Latitude and Longitude for basic geofencing
    lat = db.Column(db.Float, nullable=True)
    lng = db.Column(db.Float, nullable=True)
    sightings = db.relationship('Sighting', backref='alert', lazy=True, cascade="all, delete-orphan")

class Sighting(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    alert_id = db.Column(db.Integer, db.ForeignKey('alert.id'), nullable=False)
    description = db.Column(db.String(500), nullable=False)
    location = db.Column(db.String(200), nullable=False)
    lat = db.Column(db.Float, nullable=True)
    lng = db.Column(db.Float, nullable=True)
    reporter_phone = db.Column(db.String(20), nullable=True)
    image_file = db.Column(db.String(100), nullable=True)
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)

# ---------------- HELPER FUNCTIONS ----------------

def haversine(lat1, lon1, lat2, lon2):
    """Calculate the great circle distance between two points on the earth (specified in decimal degrees)"""
    # convert decimal degrees to radians
    lon1, lat1, lon2, lat2 = map(math.radians, [lon1, lat1, lon2, lat2])
    # haversine formula
    dlon = lon2 - lon1
    dlat = lat2 - lat1
    a = math.sin(dlat/2)**2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon/2)**2
    c = 2 * math.asin(math.sqrt(a))
    r = 6371 # Radius of earth in kilometers
    return c * r

# ---------------- HOME ----------------

@app.route('/')
def home():
    # Show only active alerts for the public website
    alerts = Alert.query.filter_by(status='Active').order_by(Alert.timestamp.desc()).all()
    
    return render_template_string("""
    <!DOCTYPE html>
    <html lang="en">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>Public Alert Feed - India Missing Person System</title>
        <link href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.0/dist/css/bootstrap.min.css" rel="stylesheet">
        <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.4.0/css/all.min.css">
        <style>
            .alert-card { transition: transform 0.2s; }
            .alert-card:hover { transform: translateY(-5px); }
        </style>
    </head>
    <body class="bg-light">
        <nav class="navbar navbar-expand-lg navbar-dark bg-danger shadow-sm sticky-top">
            <div class="container">
                <a class="navbar-brand fw-bold" href="#"><i class="fas fa-bullhorn me-2"></i>Missing Person Alert</a>
                <div class="ms-auto">
                    <a href="/admin" class="btn btn-outline-light btn-sm">Admin Login</a>
                </div>
            </div>
        </nav>

        <div class="container mt-5">
            <div class="alert alert-warning text-center shadow-sm mb-5 border-warning" role="alert">
                <span class="fs-5 me-4"><i class="fas fa-female text-danger me-2"></i><strong>Women Helpline:</strong> <a href="tel:1091" class="fw-bold text-dark text-decoration-none">1091</a></span>
                <span class="d-none d-md-inline border-end border-dark mx-2"></span>
                <span class="fs-5 ms-md-4"><i class="fas fa-shield-alt text-primary me-2"></i><strong>Police Control:</strong> <a href="tel:100" class="fw-bold text-dark text-decoration-none">100</a></span>
            </div>

            <div class="text-center mb-5">
                <h1 class="display-5 fw-bold text-danger">🚨 Active Emergency Alerts</h1>
                <p class="lead text-muted">Help us locate these missing persons. If you have information, contact authorities immediately.</p>
            </div>

            <div class="row">
                {% for alert in alerts %}
                <div class="col-md-6 col-lg-4 mb-4">
                    <div class="card h-100 shadow-sm border-0 alert-card">
                        <div class="card-header bg-danger text-white d-flex justify-content-between align-items-center">
                            <span class="fw-bold"><i class="fas fa-exclamation-triangle me-2"></i>MISSING</span>
                            <small>{{ alert.timestamp.strftime('%b %d, %Y') }}</small>
                        </div>
                        <div class="card-body">
                            {% if alert.image_file %}
                            <img src="/static/uploads/{{ alert.image_file }}" class="img-fluid rounded mb-3 w-100" style="height: 200px; object-fit: cover;">
                            {% endif %}
                            <h3 class="card-title fw-bold mb-1">{{ alert.name }}</h3>
                            <div class="mb-3">
                                <span class="badge bg-secondary">{{ alert.age }} years old</span>
                            </div>
                            <p class="card-text text-muted">
                                <i class="fas fa-map-marker-alt text-danger me-2"></i>Last seen in <strong>{{ alert.location }}</strong>
                                <a href="https://www.google.com/maps/search/?api=1&query={{ alert.location }}" target="_blank" class="text-decoration-none ms-2 small fw-bold">(View Map)</a>
                            </p>
                            {% if alert.phone %}
                            <p class="card-text text-muted"><i class="fas fa-phone text-danger me-2"></i>Contact: <strong>{{ alert.phone }}</strong></p>
                            {% endif %}
                            <p class="card-text bg-light p-3 rounded border">{{ alert.description }}</p>
                        </div>
                        <div class="card-footer bg-white border-top-0 pb-3">
                            <button class="btn btn-outline-danger w-100 fw-bold"><i class="fas fa-phone-alt me-2"></i>REPORT SIGHTING</button>
                        </div>
                    </div>
                </div>
                {% else %}
                <div class="col-12 text-center py-5">
                    <i class="fas fa-check-circle fa-4x text-success mb-3"></i>
                    <h3>No active alerts at this time.</h3>
                    <p class="text-muted">The community is safe.</p>
                </div>
                {% endfor %}
            </div>
        </div>
    </body>
    </html>
    """, alerts=alerts)

# ---------------- ADMIN PANEL ----------------

@app.route('/admin', methods=['GET', 'POST'])
def admin():
    if request.method == 'POST':
        captcha_input = request.form.get('captcha')
        if not captcha_input or captcha_input != session.get('captcha_answer'):
            flash('Incorrect CAPTCHA. Please try again.', 'danger')
            return redirect('/admin')
            
        name = request.form['name']
        age = request.form['age']
        location = request.form['location']
        phone = request.form['phone']
        description = request.form['description']
        lat = request.form.get('lat', type=float)
        lng = request.form.get('lng', type=float)
        
        file = request.files.get('photo')
        filename = None
        if file and file.filename:
            filename = secure_filename(file.filename)
            file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))

        new_alert = Alert(
            name=name,
            age=age,
            location=location,
            phone=phone,
            description=description,
            image_file=filename,
            lat=lat,
            lng=lng
        )

        db.session.add(new_alert)
        db.session.commit()
        
        # Trigger Firebase Push Notification
        if FIREBASE_ENABLED:
            try:
                message = messaging.Message(
                    notification=messaging.Notification(
                        title=f"🚨 UPDATE: Missing Person",
                        body=f"{name} ({age}) was reported missing in {location}. Please help!",
                    ),
                    topic='alerts',
                )
                response = messaging.send(message)
                print('Successfully sent FCM message:', response)
            except Exception as e:
                print('Error sending FCM message:', e)

        flash('Alert broadcasted successfully!', 'success')
        return redirect('/admin')

    page = request.args.get('page', 1, type=int)
    per_page = 5
    search_query = request.args.get('search', '')
    
    query = Alert.query.order_by(Alert.timestamp.desc())
    if search_query:
        query = query.filter(Alert.name.contains(search_query))
    
    alerts = query.paginate(page=page, per_page=per_page, error_out=False)
    
    # Generate Math CAPTCHA for the form
    num1 = random.randint(1, 10)
    num2 = random.randint(1, 10)
    session['captcha_answer'] = str(num1 + num2)
    session['captcha_question'] = f"What is {num1} + {num2}?"

    return render_template_string("""
    <!DOCTYPE html>
    <html lang="en">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>Admin Dashboard - Emergency Alert System</title>
        <link href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.0/dist/css/bootstrap.min.css" rel="stylesheet">
        <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.4.0/css/all.min.css">
    </head>
    <body class="bg-light">
        <!-- Navbar -->
        <nav class="navbar navbar-dark bg-danger shadow-sm mb-4">
            <div class="container">
                <span class="navbar-brand mb-0 h1"><i class="fas fa-bullhorn me-2"></i>India Missing Person Alert System</span>
                <span class="badge bg-white text-danger">Admin Panel</span>
            </div>
        </nav>

        <div class="container">
            <!-- Stats Row -->
            <div class="row mb-4">
                <div class="col-md-12">
                    <div class="card border-0 shadow-sm border-start border-danger border-5">
                        <div class="card-body">
                            <div class="d-flex justify-content-between align-items-center">
                                <div>
                                    <h6 class="text-uppercase text-muted mb-1">Active Alerts</h6>
                                    <h2 class="mb-0">{{ alerts.total }}</h2>
                                </div>
                                <i class="fas fa-exclamation-circle fa-3x text-danger opacity-50"></i>
                            </div>
                        </div>
                    </div>
                </div>
            </div>

            <div class="row">
                <!-- Form Column -->
                <div class="col-lg-4 mb-4">
                    <div class="card shadow-sm">
                        <div class="card-header bg-white">
                            <h5 class="mb-0 text-danger"><i class="fas fa-plus-circle me-2"></i>Broadcast Alert</h5>
                        </div>
                        <div class="card-body">
                            {% with messages = get_flashed_messages(with_categories=true) %}
                              {% if messages %}
                                {% for category, message in messages %}
                                  <div class="alert alert-{{ category }} mb-3">{{ message }}</div>
                                {% endfor %}
                              {% endif %}
                            {% endwith %}
                            <form method="POST" enctype="multipart/form-data">
                                <div class="mb-3">
                                    <label class="form-label">Missing Person Name</label>
                                    <input type="text" name="name" class="form-control" placeholder="Full Name" required>
                                </div>
                                <div class="row">
                                    <div class="col-md-6 mb-3">
                                        <label class="form-label">Age</label>
                                        <input type="text" name="age" class="form-control" placeholder="Age" required>
                                    </div>
                                    <div class="col-md-6 mb-3">
                                        <label class="form-label">Location</label>
                                        <input type="text" name="location" class="form-control" placeholder="City/Area" required>
                                    </div>
                                </div>
                                <div class="mb-3">
                                    <label class="form-label">Contact Phone</label>
                                    <input type="text" name="phone" class="form-control" placeholder="Emergency Contact Number" required>
                                </div>
                                <div class="mb-3">
                                    <label class="form-label">Description</label>
                                    <textarea name="description" class="form-control" rows="3" placeholder="Clothes, height, etc."></textarea>
                                </div>
                                <div class="mb-3">
                                    <label class="form-label">Photo</label>
                                    <input type="file" name="photo" class="form-control">
                                </div>
                                <div class="row">
                                    <div class="col-md-6 mb-3">
                                        <label class="form-label">Latitude (Optional)</label>
                                        <input type="number" step="any" name="lat" class="form-control" placeholder="E.g., 28.6139">
                                    </div>
                                    <div class="col-md-6 mb-3">
                                        <label class="form-label">Longitude (Optional)</label>
                                        <input type="number" step="any" name="lng" class="form-control" placeholder="E.g., 77.2090">
                                    </div>
                                </div>
                                <div class="mb-3">
                                    <label class="form-label">Security Check: {{ session.get('captcha_question') }}</label>
                                    <input type="text" name="captcha" class="form-control" placeholder="Enter the answer here" required>
                                </div>
                                <button type="submit" class="btn btn-danger w-100 fw-bold">🚀 SEND ALERT</button>
                            </form>
                        </div>
                    </div>
                </div>

                <!-- List Column -->
                <div class="col-lg-8">
                    <div class="card shadow-sm">
                        <div class="card-header bg-white d-flex justify-content-between align-items-center">
                            <h5 class="mb-0">Live Feed</h5>
                            <span class="badge bg-success">Online</span>
                        </div>
                        <div class="card-body border-bottom bg-light p-3">
                            <form method="GET" class="d-flex">
                                <input type="text" name="search" class="form-control me-2" placeholder="Search by name..." value="{{ search_query }}">
                                <button class="btn btn-primary" type="submit"><i class="fas fa-search"></i></button>
                                {% if search_query %}
                                <a href="/admin" class="btn btn-secondary ms-2"><i class="fas fa-times"></i></a>
                                {% endif %}
                            </form>
                        </div>
                        <div class="list-group list-group-flush">
                            {% for alert in alerts.items %}
                            <div class="list-group-item p-3">
                                <div class="d-flex justify-content-between align-items-start">
                                    {% if alert.image_file %}
                                    <img src="/static/uploads/{{ alert.image_file }}" class="rounded me-3" style="width: 60px; height: 60px; object-fit: cover;">
                                    {% endif %}
                                    <div>
                                        <h5 class="mb-1 fw-bold">{{ alert.name }} <span class="badge bg-secondary text-light" style="font-size: 0.7em;">{{ alert.age }} yrs</span></h5>
                                        <p class="mb-1 text-danger">
                                            <i class="fas fa-map-marker-alt me-1"></i> {{ alert.location }}
                                            <a href="https://www.google.com/maps/search/?api=1&query={{ alert.location }}" target="_blank" class="text-decoration-none ms-1 text-secondary small"><i class="fas fa-external-link-alt"></i></a>
                                        </p>
                                        {% if alert.phone %}
                                        <p class="mb-1 text-muted small"><i class="fas fa-phone me-1"></i> {{ alert.phone }}</p>
                                        {% endif %}
                                        <small class="text-muted">{{ alert.description }}</small>
                                        <div class="mt-1"><small class="text-muted"><i class="far fa-clock me-1"></i> {{ alert.timestamp.strftime('%Y-%m-%d %H:%M') }}</small></div>
                                    </div>
                                    <div class="d-flex flex-column gap-2">
                                        <a href="/print_poster/{{ alert.id }}" class="btn btn-outline-primary btn-sm" target="_blank">
                                            <i class="fas fa-print me-1"></i> Poster
                                        </a>
                                        <a href="/delete/{{ alert.id }}" class="btn btn-outline-success btn-sm" onclick="return confirm('Confirm found?')">
                                            <i class="fas fa-check me-1"></i> Mark Found
                                        </a>
                                    </div>
                                </div>
                            </div>
                            {% else %}
                            <div class="p-4 text-center text-muted">
                                <i class="fas fa-check-circle fa-3x mb-3 text-success opacity-50"></i>
                                <p>No active missing person alerts.</p>
                            </div>
                            {% endfor %}
                        </div>
                        <div class="card-footer bg-white">
                            <nav aria-label="Page navigation">
                                <ul class="pagination justify-content-center mb-0">
                                    <li class="page-item {% if not alerts.has_prev %}disabled{% endif %}">
                                        <a class="page-link" href="{{ url_for('admin', page=alerts.prev_num, search=search_query) }}">Previous</a>
                                    </li>
                                    <li class="page-item disabled"><span class="page-link">Page {{ alerts.page }} of {{ alerts.pages }}</span></li>
                                    <li class="page-item {% if not alerts.has_next %}disabled{% endif %}">
                                        <a class="page-link" href="{{ url_for('admin', page=alerts.next_num, search=search_query) }}">Next</a>
                                    </li>
                                </ul>
                            </nav>
                        </div>
                    </div>
                </div>
            </div>
        </div>
        <script src="https://cdn.jsdelivr.net/npm/bootstrap@5.3.0/dist/js/bootstrap.bundle.min.js"></script>
    </body>
    </html>
    """, alerts=alerts, search_query=search_query)

@app.route('/delete/<int:id>')
def delete_alert(id):
    alert = Alert.query.get_or_404(id)
    db.session.delete(alert)
    db.session.commit()
    return redirect('/admin')

@app.route('/print_poster/<int:id>')
def print_poster(id):
    alert = Alert.query.get_or_404(id)
    
    # Prepare image path for PDF (needs absolute path)
    image_path = ""
    if alert.image_file:
        image_path = os.path.join(os.getcwd(), app.config['UPLOAD_FOLDER'], alert.image_file)

    html = render_template_string("""
    <!DOCTYPE html>
    <html>
    <head>
        <style>
            @page { size: A4; margin: 1cm; }
            body { font-family: Helvetica, Arial, sans-serif; text-align: center; border: 5px solid #dc3545; padding: 20px; height: 95%; }
            h1 { color: #dc3545; font-size: 50px; margin: 0; text-transform: uppercase; font-weight: bold; }
            .photo-container { margin: 20px auto; width: 300px; height: 300px; border: 2px solid #333; overflow: hidden; }
            .photo { width: 100%; height: 100%; object-fit: cover; }
            .details { font-size: 24px; margin: 30px 50px; text-align: left; }
            .label { font-weight: bold; color: #333; width: 150px; display: inline-block; }
            .contact { background-color: #dc3545; color: white; font-size: 35px; padding: 20px; margin-top: 40px; font-weight: bold; border-radius: 10px; }
            .footer { margin-top: 20px; color: #777; font-size: 12px; }
        </style>
    </head>
    <body>
        <h1>MISSING PERSON</h1>
        
        {% if image_path %}
            <div class="photo-container"><img src="{{ image_path }}" class="photo"></div>
        {% else %}
            <div class="photo-container" style="background-color: #eee; line-height: 300px;">No Photo</div>
        {% endif %}
        
        <div class="details">
            <p><span class="label">NAME:</span> {{ alert.name }}</p>
            <p><span class="label">AGE:</span> {{ alert.age }} years old</p>
            <p><span class="label">LAST SEEN:</span> {{ alert.location }}</p>
            <p><span class="label">DETAILS:</span> {{ alert.description }}</p>
        </div>
        
        <div class="contact">
            CONTACT NUMBER: {{ alert.phone if alert.phone else "100" }}
        </div>
        <div class="footer">Generated by India Missing Person Alert System</div>
    </body>
    </html>
    """, alert=alert, image_path=image_path)

    pdf = BytesIO()
    pisa_status = pisa.CreatePDF(html, dest=pdf)

    if pisa_status.err:
        return "Error generating PDF"

    response = make_response(pdf.getvalue())
    response.headers['Content-Type'] = 'application/pdf'
    response.headers['Content-Disposition'] = f'inline; filename=missing_{alert.id}.pdf'
    return response

# ---------------- ROUTES ----------------

@app.route('/upload', methods=['POST'])
def upload_file():
    if 'file' not in request.files:
        return jsonify({'error': 'No file part'}), 400
    file = request.files['file']
    if file.filename == '':
        return jsonify({'error': 'No selected file'}), 400
    if file:
        filename = secure_filename(file.filename)
        file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
        return jsonify({'message': 'File uploaded successfully'}), 200

@app.route('/alerts', methods=['GET'])
def get_alerts():
    # Example function to retrieve active alerts from the database
    alerts = Alert.query.filter_by(status='Active').order_by(Alert.timestamp.desc()).all()
    data = []

    for a in alerts:
        data.append({
            "id": a.id,
            "name": a.name,
            "age": a.age,
            "location": a.location,
            "lat": a.lat,
            "lng": a.lng,
            "phone": a.phone,
            "description": a.description,
            "status": a.status,
            "timestamp": a.timestamp.isoformat() if a.timestamp else None,
            "image_file": a.image_file
        })

    return jsonify(data)

@app.route('/alerts/nearby', methods=['GET'])
def get_nearby_alerts():
    lat = request.args.get('lat', type=float)
    lng = request.args.get('lng', type=float)
    radius_km = request.args.get('radius', default=50.0, type=float)

    if lat is None or lng is None:
        return jsonify({'error': 'Missing lat or lng parameters'}), 400

    alerts = Alert.query.filter_by(status='Active').all()
    nearby_alerts = []

    for a in alerts:
        if a.lat is not None and a.lng is not None:
            distance = haversine(lat, lng, a.lat, a.lng)
            if distance <= radius_km:
                nearby_alerts.append({
                    "id": a.id,
                    "name": a.name,
                    "age": a.age,
                    "location": a.location,
                    "lat": a.lat,
                    "lng": a.lng,
                    "phone": a.phone,
                    "description": a.description,
                    "status": a.status,
                    "distance_km": round(distance, 2),
                    "timestamp": a.timestamp.isoformat() if a.timestamp else None,
                    "image_file": a.image_file
                })

    # Sort by closest first
    nearby_alerts.sort(key=lambda x: x['distance_km'])
    return jsonify(nearby_alerts)

@app.route('/sightings', methods=['POST'])
def add_sighting():
    alert_id = request.form.get('alert_id', type=int)
    description = request.form.get('description')
    location = request.form.get('location')
    lat = request.form.get('lat', type=float)
    lng = request.form.get('lng', type=float)
    reporter_phone = request.form.get('reporter_phone')

    if not alert_id or not description or not location:
        return jsonify({'error': 'Missing required fields'}), 400

    file = request.files.get('file')
    filename = None
    if file and file.filename:
        filename = secure_filename(file.filename)
        file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))

    new_sighting = Sighting(
        alert_id=alert_id,
        description=description,
        location=location,
        lat=lat,
        lng=lng,
        reporter_phone=reporter_phone,
        image_file=filename
    )
    db.session.add(new_sighting)
    db.session.commit()

    return jsonify({'message': 'Sighting reported successfully', 'sighting_id': new_sighting.id}), 201

@app.route('/sightings/<int:alert_id>', methods=['GET'])
def get_sightings(alert_id):
    sightings = Sighting.query.filter_by(alert_id=alert_id).order_by(Sighting.timestamp.desc()).all()
    data = []
    for s in sightings:
        data.append({
            "id": s.id,
            "description": s.description,
            "location": s.location,
            "lat": s.lat,
            "lng": s.lng,
            "reporter_phone": s.reporter_phone,
            "image_file": s.image_file,
            "timestamp": s.timestamp.isoformat() if s.timestamp else None
        })
    return jsonify(data)

# ---------------- RUN ----------------

def run_udp_discovery():
    """Listens for broadcast packets from the Flutter app and replies."""
    udp = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)

    # This option allows the port to be reused immediately after the program stops
    udp.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)

    try:
        # Bind to all interfaces on a specific discovery port
        udp.bind(('0.0.0.0', 50001))
        print("UDP Discovery Server listening on port 50001")
    except OSError as e:
        if hasattr(e, 'winerror') and e.winerror in (10048, 10013):
            if e.winerror == 10048:
                print("Warning: Port 50001 is already in use. The discovery service might already be running.")
            elif e.winerror == 10013:
                print("Warning: Permission denied for port 50001. The discovery service cannot start.")
            return  # Exit the thread gracefully instead of crashing
        else:
            raise e

    while True:
        try:
            data, addr = udp.recvfrom(1024)
            if data.decode() == "DISCOVER_SERVER":
                # Reply to the sender so they know our IP
                udp.sendto(b"SERVER_FOUND", addr)
        except Exception as e:
            print(f"Discovery Error: {e}")

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    # Start the discovery listener in the background
    threading.Thread(target=run_udp_discovery, daemon=True).start()
    app.run(host='0.0.0.0', debug=True)
