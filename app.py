import sqlite3
from flask import Flask, request, jsonify, render_template
import math
import requests

app = Flask(__name__)

# Initialize SQLite database
def init_db():
    conn = sqlite3.connect('transport.db')
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS vehicles (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        plate_number TEXT UNIQUE,
        model TEXT,
        capacity INTEGER
    )''')
    c.execute('''CREATE TABLE IF NOT EXISTS drivers (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT,
        license_number TEXT UNIQUE
    )''')
    c.execute('''CREATE TABLE IF NOT EXISTS trips (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        vehicle_id INTEGER,
        driver_id INTEGER,
        destination TEXT,
        departure_time TEXT,
        status TEXT,
        FOREIGN KEY (vehicle_id) REFERENCES vehicles(id),
        FOREIGN KEY (driver_id) REFERENCES drivers(id)
    )''')
    c.execute('''CREATE TABLE IF NOT EXISTS locations (
        vehicle_id INTEGER PRIMARY KEY,
        latitude REAL,
        longitude REAL,
        FOREIGN KEY (vehicle_id) REFERENCES vehicles(id)
    )''')
    conn.commit()
    conn.close()

# Calculate distance using Haversine formula
def calculate_distance(lat1, lon1, lat2, lon2):
    R = 6371  # Earth's radius in km
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    a = math.sin(dlat/2)**2 + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(dlon/2)**2
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1-a))
    distance = R * c
    return distance

# Geocode place name to coordinates using Nominatim
def geocode_place(place_name):
    url = "https://nominatim.openstreetmap.org/search"
    params = {
        "q": place_name,
        "format": "json",
        "limit": 1
    }
    headers = {
        "User-Agent": "TransportationManagementSystem/1.0 (contact@example.com)"  # Nominatim requires a user agent
    }
    try:
        response = requests.get(url, params=params, headers=headers)
        response.raise_for_status()
        data = response.json()
        if data:
            return float(data[0]["lat"]), float(data[0]["lon"])
        return None, None
    except Exception:
        return None, None

# Routes
@app.route('/')
def index():
    init_db()
    return render_template('index.html')

# Vehicle Routes
@app.route('/api/vehicles', methods=['GET'])
def get_vehicles():
    conn = sqlite3.connect('transport.db')
    c = conn.cursor()
    c.execute('''
        SELECT v.id, v.plate_number, v.model, v.capacity, l.latitude, l.longitude
        FROM vehicles v
        LEFT JOIN locations l ON v.id = l.vehicle_id
    ''')
    vehicles = [{
        'id': row[0],
        'plate_number': row[1],
        'model': row[2],
        'capacity': row[3],
        'latitude': row[4] if row[4] is not None else 0,
        'longitude': row[5] if row[5] is not None else 0
    } for row in c.fetchall()]
    conn.close()
    return jsonify(vehicles)

@app.route('/api/vehicles', methods=['POST'])
def add_vehicle():
    data = request.json
    conn = sqlite3.connect('transport.db')
    c = conn.cursor()
    try:
        c.execute('INSERT INTO vehicles (plate_number, model, capacity) VALUES (?, ?, ?)',
                  (data['plate_number'], data['model'], data['capacity']))
        vehicle_id = c.lastrowid
        # Initialize location with default coordinates (e.g., near Bangalore)
        c.execute('INSERT INTO locations (vehicle_id, latitude, longitude) VALUES (?, ?, ?)',
                  (vehicle_id, 12.9716, 77.5946))
        conn.commit()
        return jsonify({'message': 'Vehicle added'}), 201
    except sqlite3.IntegrityError:
        return jsonify({'error': 'Plate number already exists'}), 400
    finally:
        conn.close()

@app.route('/api/vehicles/<int:id>', methods=['PUT'])
def update_vehicle(id):
    data = request.json
    conn = sqlite3.connect('transport.db')
    c = conn.cursor()
    c.execute('UPDATE vehicles SET plate_number = ?, model = ?, capacity = ? WHERE id = ?',
              (data['plate_number'], data['model'], data['capacity'], id))
    conn.commit()
    conn.close()
    return jsonify({'message': 'Vehicle updated'})

@app.route('/api/vehicles/<int:id>', methods=['DELETE'])
def delete_vehicle(id):
    conn = sqlite3.connect('transport.db')
    c = conn.cursor()
    c.execute('DELETE FROM vehicles WHERE id = ?', (id,))
    c.execute('DELETE FROM locations WHERE vehicle_id = ?', (id,))
    conn.commit()
    conn.close()
    return jsonify({'message': 'Vehicle deleted'})

# Driver Routes
@app.route('/api/drivers', methods=['GET'])
def get_drivers():
    conn = sqlite3.connect('transport.db')
    c = conn.cursor()
    c.execute('SELECT * FROM drivers')
    drivers = [{'id': row[0], 'name': row[1], 'license_number': row[2]} for row in c.fetchall()]
    conn.close()
    return jsonify(drivers)

@app.route('/api/drivers', methods=['POST'])
def add_driver():
    data = request.json
    conn = sqlite3.connect('transport.db')
    c = conn.cursor()
    try:
        c.execute('INSERT INTO drivers (name, license_number) VALUES (?, ?)',
                  (data['name'], data['license_number']))
        conn.commit()
        return jsonify({'message': 'Driver added'}), 201
    except sqlite3.IntegrityError:
        return jsonify({'error': 'License number already exists'}), 400
    finally:
        conn.close()

@app.route('/api/drivers/<int:id>', methods=['PUT'])
def update_driver(id):
    data = request.json
    conn = sqlite3.connect('transport.db')
    c = conn.cursor()
    c.execute('UPDATE drivers SET name = ?, license_number = ? WHERE id = ?',
              (data['name'], data['license_number'], id))
    conn.commit()
    conn.close()
    return jsonify({'message': 'Driver updated'})

@app.route('/api/drivers/<int:id>', methods=['DELETE'])
def delete_driver(id):
    conn = sqlite3.connect('transport.db')
    c = conn.cursor()
    c.execute('DELETE FROM drivers WHERE id = ?', (id,))
    conn.commit()
    conn.close()
    return jsonify({'message': 'Driver deleted'})

# Trip Routes
@app.route('/api/trips', methods=['GET'])
def get_trips():
    conn = sqlite3.connect('transport.db')
    c = conn.cursor()
    c.execute('''
        SELECT t.id, t.vehicle_id, t.driver_id, t.destination, t.departure_time, t.status,
               v.plate_number as vehicle_plate, d.name as driver_name
        FROM trips t
        JOIN vehicles v ON t.vehicle_id = v.id
        JOIN drivers d ON t.driver_id = d.id
    ''')
    trips = [{
        'id': row[0],
        'vehicle_id': row[1],
        'driver_id': row[2],
        'destination': row[3],
        'departure_time': row[4],
        'status': row[5],
        'vehicle_plate': row[6],
        'driver_name': row[7]
    } for row in c.fetchall()]
    conn.close()
    return jsonify(trips)

@app.route('/api/trips', methods=['POST'])
def add_trip():
    data = request.json
    conn = sqlite3.connect('transport.db')
    c = conn.cursor()
    c.execute('INSERT INTO trips (vehicle_id, driver_id, destination, departure_time, status) VALUES (?, ?, ?, ?, ?)',
              (data['vehicle_id'], data['driver_id'], data['destination'], data['departure_time'], data['status']))
    conn.commit()
    conn.close()
    return jsonify({'message': 'Trip added'}), 201

@app.route('/api/trips/<int:id>', methods=['PUT'])
def update_trip(id):
    data = request.json
    conn = sqlite3.connect('transport.db')
    c = conn.cursor()
    c.execute('UPDATE trips SET vehicle_id = ?, driver_id = ?, destination = ?, departure_time = ?, status = ? WHERE id = ?',
              (data['vehicle_id'], data['driver_id'], data['destination'], data['departure_time'], data['status'], id))
    conn.commit()
    conn.close()
    return jsonify({'message': 'Trip updated'})

@app.route('/api/trips/<int:id>', methods=['DELETE'])
def delete_trip(id):
    conn = sqlite3.connect('transport.db')
    c = conn.cursor()
    c.execute('DELETE FROM trips WHERE id = ?', (id,))
    conn.commit()
    conn.close()
    return jsonify({'message': 'Trip deleted'})

# Endpoint for Distance and Price Calculation with Place Names
@app.route('/api/calculate_trip', methods=['POST'])
def calculate_trip():
    data = request.json
    pickup_place = data['pickup_place']
    dest_place = data['dest_place']
    vehicle_id = int(data['vehicle_id'])

    # Geocode pickup and destination places
    pickup_lat, pickup_lon = geocode_place(pickup_place)
    dest_lat, dest_lon = geocode_place(dest_place)

    if pickup_lat is None or dest_lat is None:
        return jsonify({'error': 'Could not geocode one or both locations'}), 400

    # Get vehicle location and details
    conn = sqlite3.connect('transport.db')
    c = conn.cursor()
    c.execute('''
        SELECT v.plate_number, v.model, v.capacity, l.latitude, l.longitude
        FROM vehicles v
        JOIN locations l ON v.id = l.vehicle_id
        WHERE v.id = ?
    ''', (vehicle_id,))
    vehicle = c.fetchone()
    
    # Get driver details if assigned
    c.execute('''
        SELECT d.name, d.license_number
        FROM drivers d
        JOIN trips t ON d.id = t.driver_id
        WHERE t.vehicle_id = ? AND t.status IN ('Scheduled', 'In Progress')
    ''', (vehicle_id,))
    driver = c.fetchone()
    conn.close()

    if not vehicle:
        return jsonify({'error': 'Vehicle not found'}), 404

    vehicle_lat, vehicle_lon = vehicle[3], vehicle[4]
    distance = calculate_distance(pickup_lat, pickup_lon, dest_lat, dest_lon)
    travel_time = (distance / 60) * 60  # in minutes, assuming 60 km/h
    price = distance * 2  # $2 per km

    response = {
        'pickup_place': pickup_place,
        'dest_place': dest_place,
        'distance_km': round(distance, 2),
        'travel_time_minutes': round(travel_time, 2),
        'estimated_price_usd': round(price, 2),
        'vehicle': {
            'plate_number': vehicle[0],
            'model': vehicle[1],
            'capacity': vehicle[2]
        }
    }
    
    if driver:
        response['driver'] = {
            'name': driver[0],
            'license_number': driver[1]
        }
    else:
        response['driver'] = None

    return jsonify(response)

if __name__ == '__main__':
    app.run(debug=True)