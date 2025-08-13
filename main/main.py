import pytesseract
from PIL import Image
import re
import os
import sys
import cv2
import fitz

def is_valid_hall_ticket_text(text):
    patterns = {
        "exam_name": r"(Foundation\s*Examination|Chartered\s*Accountants\s*Examination)",
        "srn": r"(WRO[A-Za-z0-9\-]+)",
    }
    validation_results = {}
    for key, pattern in patterns.items():
        match = re.search(pattern, text, re.IGNORECASE)
        validation_results[key] = bool(match)

    required_fields = ["exam_name", "srn"]
    if any(validation_results[field] for field in required_fields):
        return True, "Valid Hall Ticket"
    else:
        return False, "Missing Required Fields"


def preprocess_image(image_path):
    image = cv2.imread(image_path)

    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    gray = cv2.resize(gray, None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC)
    _, thresh = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)

    return thresh

def extract_text_from_image(image_path):
    preprocessed_image = preprocess_image(image_path)
    pil_image = Image.fromarray(preprocessed_image)

    text_default = pytesseract.image_to_string(pil_image, config='--psm 3')
    text_psm6 = pytesseract.image_to_string(pil_image, config='--psm 6')

    combined_text = text_default + "\n" + text_psm6 + "\n"

    return combined_text

def extract_text_from_pdf(pdf_path):
    text = ""
    try:
        doc = fitz.open(pdf_path)
        if len(doc) == 0:
            raise ValueError(f"PDF {pdf_path} is empty or cannot be read.")
        
        for page_num in range(len(doc)):
            page = doc.load_page(page_num)
            zoom_x = 2.0
            zoom_y = 2.0
            mat = fitz.Matrix(zoom_x, zoom_y)
            pix = page.get_pixmap(dpi=400, matrix=mat)

            temp_image = f"page_{page_num}.png"
            pix.save(temp_image)
            text_default = pytesseract.image_to_string(temp_image, config='--psm 3')
            text_psm6 = pytesseract.image_to_string(temp_image, config='--psm 6')

            combined_text = text_default + "\n" + text_psm6

            text += combined_text + "\n"
            os.remove(temp_image)

    except Exception as e:
        raise ValueError(f"Error extracting text from PDF {pdf_path}: {str(e)}")
    
    return text

def extract_roll_and_srn(text):
    normalized_text = re.sub(r'[\r\n]+', ' ', text)
    normalized_text = re.sub(r'\s+', ' ', normalized_text)

    roll_pattern = r"Roll\s*No[^:\d]*[:\-]?\s*(\d+)"
    srn_pattern = r"((?:WRO)[A-Za-z0-9\-]+)"

    roll_match = re.search(roll_pattern, normalized_text, re.IGNORECASE)
    srn_match = re.search(srn_pattern, normalized_text, re.IGNORECASE)

    return {
        "roll_number": roll_match.group(1) if roll_match else None,
        "srn": srn_match.group(1) if srn_match else None
    }

def process_file(file_path):
    ext = os.path.splitext(file_path)[1].lower()

    if not os.path.exists(file_path) or os.path.getsize(file_path) == 0:
        raise ValueError(f"File {file_path} is empty or inaccessible.")
    
    if ext == '.pdf':
        text = extract_text_from_pdf(file_path)
    elif ext in ['.png', '.jpg', '.jpeg']:
        text = extract_text_from_image(file_path)
    else:
        raise ValueError("Unsupported file type")
    
    is_valid, message = is_valid_hall_ticket_text(text)
    if not is_valid:
        raise ValueError(f"Hall Ticket Validation Failed: {message}")

    extracted = extract_roll_and_srn(text)
    if not extracted['roll_number'] or not extracted['srn']:
        raise ValueError("Failed to extract Roll No or SRN")
    else:
        print(f"Extraction result: {extracted}")
    return extracted

if __name__ == "__main__":
    folder_path = "/home/rpsts/pdf_extract/samples"

    if not os.path.exists(folder_path):
        sys.exit(1)

    all_files = [os.path.join(folder_path, f) for f in os.listdir(folder_path) if os.path.isfile(os.path.join(folder_path, f))]

    summary = {}

    for file_path in all_files:
        print(f"\nProcessing: {os.path.basename(file_path)}")
        try:
            result = process_file(file_path)
            summary[os.path.basename(file_path)] = result
        except Exception as e:
            summary[os.path.basename(file_path)] = {"error": str(e)}

    print("\n\n=== Extraction Summary ===")
    for filename, data in summary.items():
        if "error" in data:
            print(f"{filename}: ERROR - {data['error']}")
        else:
            print(f"{filename}: Roll Number = {data.get('roll_number')}, SRN = {data.get('srn')}")

