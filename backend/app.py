from flask import Flask, request, jsonify
from flask_cors import CORS
from pymongo import MongoClient
from werkzeug.security import generate_password_hash, check_password_hash
from google.oauth2 import id_token
from google.auth.transport import requests as grequests
import random, os

app = Flask(__name__)
CORS(app)

# MongoDB
client = MongoClient("mongodb://localhost:27017/")
db = client['medmentor']
users_col = db['users']
chats_col = db['chats']

# Pour mock prediction
CLASSES = [
    "actinic keratosis",
    "basal cell carcinoma",
    "dermatofibroma",
    "melanoma",
    "nevus",
    "pigmented benign keratosis",
    "seborrheic keratosis",
    "squamous cell carcinoma",
    "vascular lesion"
]

GOOGLE_CLIENT_ID = "TON_CLIENT_ID_GOOGLE"  # Remplace par ton vrai ID

def mock_prediction():
    pred = random.choice(CLASSES)
    confidence = round(random.uniform(0.6, 0.95), 2)
    top3 = random.sample(CLASSES, 3)
    return {"prediction_main": pred, "confidence": confidence, "top3": top3}

# -------- Auth classique --------
@app.route("/signup", methods=["POST"])
def signup():
    data = request.get_json(force=True)
    username = data.get("username")
    password = data.get("password")
    if not username or not password:
        return jsonify({"success": False, "message": "Missing username or password"}), 400
    if users_col.find_one({"username": username}):
        return jsonify({"success": False, "message": "Username already exists"}), 400
    hash_pw = generate_password_hash(password)
    users_col.insert_one({"username": username, "password": hash_pw})
    return jsonify({"success": True})

@app.route("/login", methods=["POST"])
def login():
    data = request.get_json(force=True)
    username = data.get("username")
    password = data.get("password")
    if not username or not password:
        return jsonify({"success": False, "message": "Missing username or password"}), 400
    user = users_col.find_one({"username": username})
    if not user or not check_password_hash(user["password"], password):
        return jsonify({"success": False, "message": "Invalid credentials"}), 401
    return jsonify({"success": True, "username": username})

# -------- Google OAuth2 --------
@app.route("/google-login", methods=["POST"])
def google_login():
    try:
        token = request.json.get("token")
        idinfo = id_token.verify_oauth2_token(token, grequests.Request(), GOOGLE_CLIENT_ID)
        email = idinfo['email']
        name = idinfo.get('name', email.split("@")[0])
        user = users_col.find_one({"username": email})
        if not user:
            users_col.insert_one({"username": email, "name": name, "google": True})
        return jsonify({"success": True, "username": name})
    except ValueError:
        return jsonify({"success": False, "message": "Invalid Google token"}), 400

# -------- Chats --------
@app.route("/save-chat", methods=["POST"])
def save_chat():
    data = request.get_json(force=True)
    chats_col.update_one({"id": data['id']}, {"$set": data}, upsert=True)
    return jsonify({"success": True})

@app.route("/get-chats", methods=["GET"])
def get_chats():
    chats = list(chats_col.find({}, {"_id":0}))
    return jsonify(chats)

# -------- Predict --------
@app.route("/predict", methods=["POST"])
def predict():
    if 'image' not in request.files:
        return jsonify({"error": "No image provided"}), 400
    file = request.files['image']
    if file.filename == '':
        return jsonify({"error": "Empty filename"}), 400
    path = os.path.join("uploads", file.filename)
    os.makedirs("uploads", exist_ok=True)
    file.save(path)
    result = mock_prediction()
    return jsonify(result)

if __name__ == "__main__":
    app.run(debug=True)