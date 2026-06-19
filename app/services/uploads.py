"""
app/services/uploads.py
Hardened file upload security service with MIME validation, signature check, and audit logs.
"""
import os
import uuid
from PIL import Image
from werkzeug.utils import secure_filename
from flask import current_app
from app.services.audit import log_action

# Safe signatures mapping (magic numbers)
IMAGE_SIGNATURES = {
    b"\x89PNG\r\n\x1a\n": "image/png",
    b"\xff\xd8\xff": "image/jpeg",
    b"RIFF": "image/webp",  # WEBP signature: RIFF at offset 0, WEBP at offset 8
}

ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "webp"}
BANNED_SUB_EXTENSIONS = {"php", "php3", "php4", "php5", "phtml", "asp", "aspx", "jsp", "jspx", "cgi", "pl", "py", "sh", "bat", "cmd", "exe", "msi"}

def allowed_file(filename):
    if "." not in filename:
        return False
    ext = filename.rsplit(".", 1)[1].lower()
    return ext in ALLOWED_EXTENSIONS

def validate_image_security(file_storage):
    """
    Performs comprehensive security screening on the uploaded file stream.
    Raises ValueError if any check fails.
    """
    # 1. Size Validation
    file_storage.seek(0, os.SEEK_END)
    file_size = file_storage.tell()
    file_storage.seek(0)  # Reset pointer

    max_size = current_app.config.get("MAX_CONTENT_LENGTH", 5 * 1024 * 1024)
    if file_size > max_size:
        raise ValueError(f"File size exceeds limit ({file_size} > {max_size} bytes)")
    if file_size < 100:
        raise ValueError("File is too small to be a valid image")

    # 2. Filename Security & Extension check
    filename = file_storage.filename
    if not allowed_file(filename):
        raise ValueError("File extension is not allowed.")

    # Prevent double extensions with script files
    parts = filename.lower().split(".")
    for part in parts[:-1]:
        if part in BANNED_SUB_EXTENSIONS:
            raise ValueError(f"Malicious double extension detected: containing block '.{part}'")

    # 3. Binary Signature check (MIME verification)
    header = file_storage.read(16)
    file_storage.seek(0)  # Reset pointer

    # Check WEBP specifically (starts with RIFF, WEBP at index 8)
    is_webp = header.startswith(b"RIFF") and len(header) >= 12 and header[8:12] == b"WEBP"
    
    matched_mime = None
    if is_webp:
        matched_mime = "image/webp"
    else:
        for sig, mime in IMAGE_SIGNATURES.items():
            if header.startswith(sig):
                matched_mime = mime
                break

    if not matched_mime:
        raise ValueError("File content does not match allowed image signatures (MIME mismatch).")

    # 4. Pillow Validation (Detect corrupted/fake images)
    try:
        # Load and verify the image structure
        img = Image.open(file_storage)
        img.verify()
        
        # Reload to read dimensions (verify() invalidates file descriptor)
        file_storage.seek(0)
        img = Image.open(file_storage)
        
        # Check dimensions
        width, height = img.size
        if width < 10 or height < 10:
            raise ValueError("Image dimensions are too small (must be at least 10x10)")
        if width > 8000 or height > 8000:
            raise ValueError("Image dimensions exceed the allowed limit (max 8000x8000)")
            
        file_storage.seek(0)  # Reset pointer for saving
    except Exception as e:
        file_storage.seek(0)
        raise ValueError(f"Corrupted or invalid image contents: {e}")

def save_report_image(file_storage, user_id=None):
    """
    Validates file security and saves the file under a randomized UUID filename.
    Generates security audit logs on both success and failure.
    """
    if file_storage is None or file_storage.filename == "":
        return None, None

    filename = file_storage.filename
    try:
        # Perform rigorous verification checks
        validate_image_security(file_storage)
        
        # Safe random name generation
        ext = filename.rsplit(".", 1)[1].lower()
        unique_name = f"{uuid.uuid4().hex}.{ext}"

        upload_folder = current_app.config["UPLOAD_FOLDER"]
        os.makedirs(upload_folder, exist_ok=True)

        abs_path = os.path.join(upload_folder, unique_name)
        file_storage.save(abs_path)

        # Path relative to static/
        relative_path = f"uploads/{unique_name}"
        
        # Log successful secure upload
        if user_id:
            log_action(user_id, "Secure Image Upload", "report", None, 
                       f"Successfully validated and saved: {filename} as {unique_name}")
                       
        return unique_name, relative_path
        
    except ValueError as e:
        # Security Event: Log failure
        error_msg = str(e)
        if user_id:
            log_action(user_id, "Security Upload Blocked", "report", None, 
                       f"Blocked upload: '{filename}' due to: {error_msg}")
        raise ValueError(error_msg)
