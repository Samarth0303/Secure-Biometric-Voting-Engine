import cv2
import face_recognition
import numpy as np

def get_face_encoding_from_bytes(image_bytes: bytes) -> list:
    """Converts uploaded image bytes into a 128-d face encoding list."""
    nparr = np.frombuffer(image_bytes, np.uint8)
    img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
    rgb_img = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
    
    encodings = face_recognition.face_encodings(rgb_img)
    if not encodings:
        return []
    return encodings[0].tolist()

def compare_encodings(stored_encoding_list: list, new_image_bytes: bytes) -> bool:
    """Compares a stored 128-d encoding list against a new image."""
    new_encoding = get_face_encoding_from_bytes(new_image_bytes)
    if not new_encoding:
        return False
        
    stored_encoding_np = np.array(stored_encoding_list)
    new_encoding_np = np.array(new_encoding)
    
    matches = face_recognition.compare_faces([stored_encoding_np], new_encoding_np, tolerance=0.6)
    return bool(matches[0])