from flask import Flask, render_template, request, redirect, session
import random
import requests
import zipfile
import xml.etree.ElementTree as ET
import os

app = Flask(__name__)
app.secret_key = "college_project_secret_key"

# ---------------- CONFIG ----------------
UPLOAD_FOLDER = "uploads"
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

FAST2SMS_API_KEY = "PUT_YOUR_FAST2SMS_API_KEY_HERE"

otp_store = {}

# ---------------- SMS FUNCTION (RELIABLE) ----------------
def send_otp_sms(phone, otp):
    url = "https://www.fast2sms.com/dev/bulkV2"
    headers = {
        "authorization": FAST2SMS_API_KEY,
        "Content-Type": "application/json"
    }
    payload = {
        "route": "v3",   # transactional (MOST RELIABLE)
        "numbers": phone,
        "message": f"Your login OTP is {otp}"
    }

    response = requests.post(url, headers=headers, json=payload)
    print("SMS API Response:", response.text)


# ---------------- STEP 1: PHONE LOGIN ----------------
@app.route("/", methods=["GET", "POST"])
def index():
    if request.method == "POST":
        phone = request.form["phone"]

        otp = random.randint(100000, 999999)
        otp_store[phone] = otp

        # ALWAYS print OTP (backup)
        print("Generated OTP (console):", otp)

        # Try SMS (may fail on free plan)
        try:
            send_otp_sms(phone, otp)
        except:
            print("SMS failed, using console OTP")

        return render_template("otp.html", phone=phone)

    return render_template("index.html")


# ---------------- STEP 2: OTP VERIFY ----------------
@app.route("/verify-otp", methods=["POST"])
def verify_otp():
    phone = request.form["phone"]
    entered_otp = request.form["otp"]

    if phone in otp_store and otp_store[phone] == int(entered_otp):
        session["phone_verified"] = True
        return redirect("/dashboard")
    else:
        return "Invalid OTP"


# ---------------- STEP 3: DASHBOARD ----------------
@app.route("/dashboard")
def dashboard():
    if not session.get("phone_verified"):
        return redirect("/")
    return render_template("dashboard.html")


# ---------------- STEP 4: OFFLINE AADHAAR KYC ----------------
@app.route("/offline-kyc", methods=["POST"])
def offline_kyc():
    if not session.get("phone_verified"):
        return redirect("/")

    zip_file = request.files["aadhaar_zip"]
    share_code = request.form["share_code"]
    
    if not zip_file.filename.lower().endswith(".zip"):
        return "Please upload UIDAI Offline Aadhaar ZIP file only"

    zip_path = os.path.join(UPLOAD_FOLDER, zip_file.filename)
    zip_file.save(zip_path)

    try:
        with zipfile.ZipFile(zip_path) as z:
            z.extractall(UPLOAD_FOLDER, pwd=share_code.encode())

        xml_file = [f for f in os.listdir(UPLOAD_FOLDER) if f.endswith(".xml")][0]
        xml_path = os.path.join(UPLOAD_FOLDER, xml_file)

        tree = ET.parse(xml_path)
        root = tree.getroot()

        uid_data = root.find(".//UidData")
        poi = uid_data.find("Poi")
        poa = uid_data.find("Poa")

        data = {
            "name": poi.attrib.get("name"),
            "dob": poi.attrib.get("dob"),
            "gender": poi.attrib.get("gender"),
            "aadhaar": uid_data.attrib.get("uid"),
            "address": f"{poa.attrib.get('dist')}, {poa.attrib.get('state')}"
        }

        return render_template("result.html", data=data)

    except Exception as e:
        return f"Offline Aadhaar verification failed: {e}"


# ---------------- RUN ----------------
if __name__ == "__main__":
    app.run(debug=True)
