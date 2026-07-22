import os
import uuid
from datetime import datetime
import pandas as pd
from database.connection import SessionLocal
from models.dataset import Dataset
from utils.logger import logger
from config import UPLOAD_DIR, MAX_UPLOAD_SIZE_MB

def validate_file_upload(file_name: str, file_size: int) -> str | None:
    """
    Validates file extension and size constraints.
    Returns an error string if invalid, or None if valid.
    """
    # 1. Supported format check
    ext = os.path.splitext(file_name)[1].lower()
    if ext not in ['.csv', '.xlsx', '.xls']:
        return "Unsupported file format. Only CSV, XLSX, and XLS files are supported."

    # 2. Maximum size check
    max_bytes = MAX_UPLOAD_SIZE_MB * 1024 * 1024
    if file_size > max_bytes:
        return f"File size ({file_size / (1024*1024):.1f}MB) exceeds the maximum allowed limit of {MAX_UPLOAD_SIZE_MB}MB."

    # 3. Empty file check
    if file_size == 0:
        return "The uploaded file is empty (0 bytes)."

    return None

def check_duplicate_dataset(file_name: str, db=None) -> Dataset | None:
    """
    Checks if a dataset with the same original filename or dataset_name already exists in database.
    """
    close_db = False
    if db is None:
        db = SessionLocal()
        close_db = True
    try:
        base_name = os.path.splitext(file_name)[0]
        duplicate = db.query(Dataset).filter(
            (Dataset.original_filename == file_name) | (Dataset.dataset_name == base_name)
        ).first()
        return duplicate
    finally:
        if close_db:
            db.close()

def detect_encoding_and_delimiter(file_path: str):
    """
    Detects encoding and delimiter of CSV or reads Excel files.
    Validates that data contains at least 1 row and 1 column.
    Returns (df, encoding, delimiter).
    """
    ext = os.path.splitext(file_path)[1].lower()
    if ext in ['.xlsx', '.xls']:
        try:
            df = pd.read_excel(file_path)
            if df is None or df.empty or len(df.columns) == 0:
                raise ValueError("Excel file contains no rows or valid data columns.")
            return df, "EXCEL", None
        except Exception as e:
            logger.error(f"Error reading Excel file: {str(e)}")
            raise ValueError(f"Corrupted or unreadable Excel file: {str(e)}")

    encodings = ['utf-8', 'latin1', 'cp1252', 'iso-8859-1']
    for enc in encodings:
        try:
            with open(file_path, 'r', encoding=enc) as f:
                sample = f.read(4096)
            
            import csv
            delimiters_to_try = [',', ';', '|', '\t']
            delimiter = ','
            try:
                dialect = csv.Sniffer().sniff(sample, delimiters="".join(delimiters_to_try))
                delimiter = dialect.delimiter
            except Exception:
                counts = {d: sample.count(d) for d in delimiters_to_try}
                if any(counts.values()):
                    delimiter = max(counts, key=counts.get)
            
            try:
                df = pd.read_csv(file_path, encoding=enc, sep=delimiter, on_bad_lines='skip')
            except Exception:
                df = pd.read_csv(file_path, encoding=enc, sep=delimiter, engine='python', on_bad_lines='skip')

            if df is None:
                continue
                
            # Verify and fallback
            if len(df.columns) == 1:
                first_col = str(df.columns[0])
                for d in delimiters_to_try:
                    if d in first_col and d != delimiter:
                        try:
                            test_df = pd.read_csv(file_path, encoding=enc, sep=d, on_bad_lines='skip')
                            if len(test_df.columns) > 1:
                                df = test_df
                                delimiter = d
                                break
                        except Exception:
                            pass
                
                # If still 1 column and contains commas, manually split
                if len(df.columns) == 1 and ',' in str(df.columns[0]):
                    try:
                        col_name = df.columns[0]
                        new_cols = col_name.split(',')
                        df_split = df[col_name].astype(str).str.split(',', expand=True)
                        if len(df_split.columns) == len(new_cols):
                            df_split.columns = new_cols
                            df = df_split
                            delimiter = ','
                    except Exception as split_err:
                        logger.warning(f"Manual column split failed: {split_err}")

            if len(df.columns) == 0:
                raise ValueError("File contains no valid columns.")
            if len(df) == 0:
                raise ValueError("File contains no data rows.")
            
            logger.info(f"Successfully read CSV with encoding={enc}, delimiter='{delimiter}'")
            return df, enc.upper(), delimiter
        except ValueError as ve:
            raise ve
        except Exception as e:
            logger.debug(f"Failed decoding CSV with {enc}: {str(e)}")
            continue

    raise ValueError("Unrecognized encoding or corrupted CSV file. File could not be parsed.")

def save_uploaded_file(uploaded_file, mode: str = "new", replace_dataset_id: int | None = None, email: str = "system") -> dict:
    """
    Saves uploaded file to disk and registers in database.
    Modes:
      - 'new': standard upload
      - 'replace': replaces existing dataset record (replace_dataset_id)
      - 'keep_both': appends timestamp suffix to dataset_name
    """
    if uploaded_file is None:
        return {"success": False, "error": "No file uploaded."}

    file_bytes = uploaded_file.getvalue()
    file_size = len(file_bytes)
    validation_err = validate_file_upload(uploaded_file.name, file_size)
    if validation_err:
        return {"success": False, "error": validation_err}

    db = SessionLocal()
    try:
        base_name, ext = os.path.splitext(uploaded_file.name)
        clean_base = "".join(c for c in base_name if c.isalnum() or c in ('_', '-'))
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        unique_id = uuid.uuid4().hex[:6]

        if mode == "keep_both":
            dataset_display_name = f"{base_name} ({timestamp[-6:]})"
            stored_name = f"{clean_base}_copy_{timestamp}_{unique_id}{ext}"
        else:
            dataset_display_name = base_name
            stored_name = f"{clean_base}_{timestamp}_{unique_id}{ext}"

        os.makedirs(UPLOAD_DIR, exist_ok=True)
        stored_path = os.path.join(UPLOAD_DIR, stored_name)

        # Write file to disk
        with open(stored_path, "wb") as f:
            f.write(file_bytes)
        logger.info(f"Saved physical file to {stored_path}")

        # Parse & Profile Data
        try:
            df, encoding, delimiter = detect_encoding_and_delimiter(stored_path)
        except Exception as parse_err:
            if os.path.exists(stored_path):
                os.remove(stored_path)
            return {"success": False, "error": str(parse_err)}

        rows_count = len(df)
        cols_count = len(df.columns)

        if mode == "replace" and replace_dataset_id:
            # Delete old file from disk
            old_ds = db.query(Dataset).filter(Dataset.id == replace_dataset_id).first()
            if old_ds:
                if os.path.exists(old_ds.file_path):
                    try:
                        os.remove(old_ds.file_path)
                    except Exception:
                        pass
                
                # Update existing DB record
                old_ds.dataset_name = dataset_display_name
                old_ds.original_filename = uploaded_file.name
                old_ds.stored_filename = stored_name
                old_ds.upload_time = datetime.utcnow()
                old_ds.file_size = file_size
                old_ds.rows = rows_count
                old_ds.columns = cols_count
                old_ds.status = "Updated"
                old_ds.uploaded_by = email
                old_ds.file_path = stored_path
                old_ds.encoding = encoding
                old_ds.delimiter = delimiter
                old_ds.is_active = True
                
                # Deactivate others
                db.query(Dataset).filter(Dataset.id != old_ds.id).update({Dataset.is_active: False})
                db.commit()
                db.refresh(old_ds)
                
                return {
                    "success": True,
                    "dataset_id": old_ds.id,
                    "dataset_name": old_ds.dataset_name,
                    "rows": old_ds.rows,
                    "columns": old_ds.columns,
                    "df": df,
                    "action": "replaced"
                }

        # New or Keep Both registration
        new_ds = Dataset(
            dataset_name=dataset_display_name,
            original_filename=uploaded_file.name,
            stored_filename=stored_name,
            file_size=file_size,
            rows=rows_count,
            columns=cols_count,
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

        # Check active status: if no active dataset, make this one active
        active_count = db.query(Dataset).filter(Dataset.is_active == True).count()
        if active_count == 0:
            set_active_dataset(new_ds.id)

        return {
            "success": True,
            "dataset_id": new_ds.id,
            "dataset_name": new_ds.dataset_name,
            "rows": new_ds.rows,
            "columns": new_ds.columns,
            "df": df,
            "action": "created"
        }

    except Exception as e:
        db.rollback()
        logger.error(f"Failed to process dataset upload: {str(e)}")
        if 'stored_path' in locals() and os.path.exists(stored_path):
            os.remove(stored_path)
        return {"success": False, "error": f"Upload processing error: {str(e)}"}
    finally:
        db.close()

def set_active_dataset(dataset_id: int) -> bool:
    """
    Sets dataset_id as the single active dataset. All other datasets are deactivated.
    """
    db = SessionLocal()
    try:
        target = db.query(Dataset).filter(Dataset.id == dataset_id).first()
        if not target:
            logger.warning(f"Could not find dataset with ID {dataset_id} to set active.")
            return False
        
        db.query(Dataset).update({Dataset.is_active: False})
        target.is_active = True
        db.commit()
        logger.info(f"Dataset '{target.dataset_name}' (ID {target.id}) activated.")
        return True
    except Exception as e:
        db.rollback()
        logger.error(f"Failed setting active dataset: {str(e)}")
        return False
    finally:
        db.close()

def delete_dataset(dataset_id: int) -> bool:
    """
    Deletes dataset record from DB and file from disk.
    If deleted dataset was active, automatically promotes the next available dataset to Active.
    """
    db = SessionLocal()
    try:
        target = db.query(Dataset).filter(Dataset.id == dataset_id).first()
        if not target:
            logger.warning(f"Dataset ID {dataset_id} not found for deletion.")
            return False

        was_active = target.is_active
        file_path = target.file_path

        # Delete disk file
        if os.path.exists(file_path):
            try:
                os.remove(file_path)
                logger.info(f"Removed physical file: {file_path}")
            except Exception as fe:
                logger.error(f"Error removing physical file: {str(fe)}")

        # Delete database record
        db.delete(target)
        db.commit()

        # If deleted dataset was active, auto-assign next available dataset as active
        if was_active:
            next_ds = db.query(Dataset).order_by(Dataset.upload_time.desc()).first()
            if next_ds:
                next_ds.is_active = True
                db.commit()
                logger.info(f"Auto-assigned dataset '{next_ds.dataset_name}' (ID {next_ds.id}) as active.")

        return True
    except Exception as e:
        db.rollback()
        logger.error(f"Failed deleting dataset ID {dataset_id}: {str(e)}")
        return False
    finally:
        db.close()

