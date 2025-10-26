# A minimal Flask app that uploads files to GCS and returns a signed download URL.
import os
import time
from flask import Flask, request, jsonify, render_template_string
from google.cloud import storage
from werkzeug.utils import secure_filename

app = Flask(__name__)
BUCKET = os.environ.get("BUCKET_NAME")  # set this in Cloud Run service settings

storage_client = storage.Client()

# Simple upload page (very minimal)
INDEX_HTML = """
<!doctype html>
<html>
<head><meta charset="utf-8"><title>File Exchange Demo</title></head>
<body>
  <h2>Upload file → get download link</h2>
  <form id="f" enctype="multipart/form-data">
    <input name="file" id="file" type="file" required />
    <button type="submit">Upload</button>
  </form>
  <pre id="out"></pre>
<script>
const form = document.getElementById('f');
const out = document.getElementById('out');
form.addEventListener('submit', async (e) => {
  e.preventDefault();
  const file = document.getElementById('file').files[0];
  if (!file) return alert('Select a file');
  const data = new FormData();
  data.append('file', file);
  out.textContent = 'Uploading...';
  const res = await fetch('/upload', { method: 'POST', body: data });
  const j = await res.json();
  if (res.ok) {
    out.innerHTML = 'Upload complete\\nDownload link (expires shortly):\\n' + j.download_url;
  } else {
    out.textContent = 'Error: ' + JSON.stringify(j);
  }
});
</script>
</body>
</html>
"""

@app.route("/", methods=["GET"])
def index():
    return render_template_string(INDEX_HTML)

@app.route("/upload", methods=["POST"])
def upload():
    if BUCKET is None:
        return jsonify({"error": "BUCKET_NAME not configured"}), 500

    if "file" not in request.files:
        return jsonify({"error": "no file part"}), 400

    f = request.files["file"]
    if f.filename == "":
        return jsonify({"error": "empty filename"}), 400

    filename = secure_filename(f.filename)
    ts = int(time.time())
    object_name = f"{ts}-{filename}"

    try:
        bucket = storage_client.bucket(BUCKET)
        blob = bucket.blob(object_name)
        # Save the uploaded file bytes directly
        blob.upload_from_file(f.stream, content_type=f.content_type)
        # Generate a signed (v4) download URL valid for 15 minutes
        download_url = blob.generate_signed_url(version="v4", expiration=15*60, method="GET")
        return jsonify({"object_name": object_name, "download_url": download_url})
    except Exception as e:
        return jsonify({"error": str(e)}), 500

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 8080)))
