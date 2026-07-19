import os
import uuid
from datetime import datetime
import pandas as pd
from database.connection import SessionLocal
from models.dataset import Dataset
from utils.logger import logger
from config import UPLOAD_DIR, MAX_UPLOAD_SIZE_MB

def validate_file_upload(file_name: str, file_size: int, db=None) -> str | None:
    """
    Validates the uploaded file.
    Returns an error message string if invalid, or None if valid.
    """
    # 1. Supported format check
    ext = os.path.splitext(file_name)[1].lower()
    if ext not in ['.csv', '.xlsx', '.xls']:
        return "Unsupported file format. Only CSV, XLSX, and XLS are supported."

    # 2. Maximum size check
    max_bytes = MAX_UPLOAD_SIZE_MB * 1024 * 1024
    if file_size > max_bytes:
        return f"File size exceeds the limit of {MAX_UPLOAD_SIZE_MB}MB."

    # 3. Empty file check
    if file_size == 0:
        return "The uploaded file is empty."

    # 4. Duplicate dataset check in catalog (check by name and size)
    close_db = False
    if db is None:
        db = SessionLocal()
        close_db = True
    try:
        duplicate = db.query(Dataset).filter(
            Dataset.original_filename == file_name,
            Dataset.file_size == file_size
        ).first()
        if duplicate:
            return f"Duplicate dataset. The file '{file_name}' with the same size has already been uploaded."
    finally:
        if close_db:
            db.close()

    return None

def detect_encoding_and_delimiter(file_path: str):
    """
    Detects encoding and delimiter of a text file (CSV) and reads it.
    For excel files, loads it directly.
    Returns (df, encoding, delimiter).
    """
    ext = os.path.splitext(file_path)[1].lower()
    if ext in ['.xlsx', '.xls']:
        try:
            df = pd.read_excel(file_path)
            return df, "excel", None
        except Exception as e:
            logger.error(f"Error reading Excel file: {str(e)}")
            raise ValueError(f"Corrupted or invalid Excel file: {str(e)}")

    encodings = ['utf-8', 'latin1', 'cp1252', 'iso-8859-1']
    for enc in encodings:
        try:
            # First, check delimiter by reading a sample
            with open(file_path, 'r', encoding=enc) as f:
                sample = f.read(4096)
            
            # Detect separator
            delimiter = ','
            for d in [',', ';', '\t']:
                if d in sample:
                    delimiter = d
                    break
            
            df = pd.read_csv(file_path, encoding=enc, sep=delimiter)
            # Check if dataframe is parsed successfully and is not empty
            if df.empty or len(df.columns) == 0:
                continue
            
            logger.info(f"Successfully read CSV with encoding={enc}, delimiter='{delimiter}'")
            return df, enc, delimiter
        except Exception as e:
            logger.debug(f"Failed decoding CSV with {enc}: {str(e)}")
            continue

    raise ValueError("Corrupted file or unrecognized encoding. File could not be parsed.")

def save_uploaded_file(uploaded_file, email: str = "system") -> dict:
    """
    Saves the uploaded file to disk and registers it in the database.
    Returns a dict with metadata and success/error status.
    """
    if uploaded_file is None:
        return {"success": False, "error": "No file uploaded"}

    # Run validation
    file_bytes = uploaded_file.getvalue()
    file_size = len(file_bytes)
    error_msg = validate_file_upload(uploaded_file.name, file_size)
    if error_msg:
        return {"success": False, "error": error_msg}

    # Generate unique stored filename
    # Structure: originalname_YYYYMMDD_HHMMSS_uuid.ext
    base, ext = os.path.splitext(uploaded_file.name)
    # Clean filename base of special characters
    clean_base = "".join(c for c in base if c.isalnum() or c in ('_', '-'))
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    unique_id = uuid.uuid4().hex[:8]
    stored_name = f"{clean_base}_{timestamp}_{unique_id}{ext}"
    
    os.makedirs(UPLOAD_DIR, exist_ok=True)
    stored_path = os.path.join(UPLOAD_DIR, stored_name)

    # Save to disk
    try:
        with open(stored_path, "wb") as f:
            f.write(file_bytes)
        logger.info(f"Saved file physically to {stored_path}")
    except Exception as e:
        logger.error(f"Failed to write file to disk: {str(e)}")
        return {"success": False, "error": f"Disk write error: {str(e)}"}

    # Attempt to read and profile
    try:
        df, encoding, delimiter = detect_encoding_and_delimiter(stored_path)
    except Exception as e:
        # Cleanup file if read fails
        if os.path.exists(stored_path):
            os.remove(stored_path)
        return {"success": False, "error": str(e)}

    rows = len(df)
    cols = len(df.columns)

    # Register in database
    db = SessionLocal()
    try:
        new_ds = Dataset(
            dataset_name=base,  # Default name is original name without extension
            original_filename=uploaded_file.name,
            stored_filename=stored_name,
            file_size=file_size,
            rows=rows,
            columns=cols,
            status="Uploaded",
            uploaded_by=email,
            file_path=stored_path,
            encoding=encoding,
            delimiter=delimiter,
            is_active=False
        )
        db.add(new_ds)
        db.commit()
        db.refresh(new_ds)
        logger.info(f"Registered dataset '{new_ds.dataset_name}' in DB with ID {new_ds.id}")
        
        # If there are no other active datasets, make this one active
        active_exists = db.query(Dataset).filter(Dataset.is_active == True).first()
        if not active_exists:
            new_ds.is_active = True
            db.commit()
            logger.info(f"Made dataset '{new_ds.dataset_name}' active automatically as it is the only one.")

        return {
            "success": True,
            "dataset_id": new_ds.id,
            "dataset_name": new_ds.dataset_name,
            "original_filename": new_ds.original_filename,
            "stored_filename": new_ds.stored_filename,
            "file_size": new_ds.file_size,
            "rows": new_ds.rows,
            "columns": new_ds.columns,
            "encoding": new_ds.encoding,
            "delimiter": new_ds.delimiter,
            "file_path": new_ds.file_path,
            "df": df
        }
    except Exception as e:
        db.rollback()
        logger.error(f"Failed to register dataset in database: {str(e)}")
        if os.path.exists(stored_path):
            os.remove(stored_path)
        return {"success": False, "error": f"Database registration failed: {str(e)}"}
    finally:
        db.close()

def set_active_dataset(dataset_id: int) -> bool:
    """
    Sets the active dataset. Marks all other datasets as inactive.
    """
    db = SessionLocal()
    try:
        target = db.query(Dataset).filter(Dataset.id == dataset_id).first()
        if not target:
            logger.warning(f"Could not find dataset with ID {dataset_id} to set active.")
            return False
        
        # Deactivate all
        db.query(Dataset).update({Dataset.is_active: False})
        # Activate target
        target.is_active = True
        db.commit()
        logger.info(f"Dataset '{target.dataset_name}' (ID {target.id}) is now active.")
        return True
    except Exception as e:
        db.rollback()
        logger.error(f"Failed to set active dataset: {str(e)}")
        return False
    finally:
        db.close()

def delete_dataset(dataset_id: int) -> bool:
    """
    Deletes the dataset from DB and deletes its physical file from disk.
    """
    db = SessionLocal()
    try:
        target = db.query(Dataset).filter(Dataset.id == dataset_id).first()
        if not target:
            logger.warning(f"Could not find dataset with ID {dataset_id} to delete.")
            return False

        # Delete file from disk
        path = target.file_path
        if os.path.exists(path):
            try:
                os.remove(path)
                logger.info(f"Deleted physical file from disk: {path}")
            except Exception as disk_err:
                logger.error(f"Error deleting file from disk: {str(disk_err)}")
        
        # Delete from DB
        db.delete(target)
        db.commit()
        logger.info(f"Deleted dataset record with ID {dataset_id} from database.")
        return True
    except Exception as e:
        db.rollback()
        logger.error(f"Failed to delete dataset: {str(e)}")
        return False
    finally:
        db.close()
