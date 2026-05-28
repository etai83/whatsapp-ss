"""Google Drive client for syncing ChromaDB and storing media."""
from __future__ import annotations
import io
import os
import zipfile
from pathlib import Path
from loguru import logger
from google.oauth2 import service_account
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload, MediaIoBaseDownload
from .config import get_settings

_drive_service = None


def get_drive_service():
    """Build and return a Google Drive API client using service account credentials."""
    global _drive_service
    if _drive_service is not None:
        return _drive_service

    settings = get_settings()
    sa_path = Path(settings.google_service_account_path)

    if not sa_path.exists():
        logger.warning(f"Google service account file not found at: {sa_path}. Drive features will be disabled.")
        return None

    try:
        credentials = service_account.Credentials.from_service_account_file(
            str(sa_path),
            scopes=["https://www.googleapis.com/auth/drive"],
        )
        _drive_service = build("drive", "v3", credentials=credentials)
        return _drive_service
    except Exception as e:
        logger.error(f"Failed to build Google Drive service: {e}")
        return None


def upload_file(
    local_path: Path,
    parent_folder_id: str,
    mime_type: str = "application/octet-stream",
    remote_filename: str | None = None,
) -> str | None:
    """Upload a file to Google Drive. Updates the file if it already exists in the folder."""
    service = get_drive_service()
    if not service:
        return None

    filename = remote_filename or local_path.name
    try:
        # Check if file already exists in the target folder
        query = f"name = '{filename}' and '{parent_folder_id}' in parents and trashed = false"
        response = service.files().list(q=query, spaces="drive", fields="files(id, name)").execute()
        files = response.get("files", [])

        media = MediaFileUpload(str(local_path), mimetype=mime_type, resumable=True)

        if files:
            file_id = files[0]["id"]
            logger.info(f"Updating existing file on Drive: {filename} ({file_id})")
            updated_file = service.files().update(
                fileId=file_id,
                media_body=media,
                fields="id",
            ).execute()
            return updated_file.get("id")
        else:
            logger.info(f"Uploading new file to Drive: {filename}")
            file_metadata = {
                "name": filename,
                "parents": [parent_folder_id],
            }
            new_file = service.files().create(
                body=file_metadata,
                media_body=media,
                fields="id",
            ).execute()
            return new_file.get("id")
    except Exception as e:
        logger.error(f"Failed to upload {filename} to Drive: {e}")
        return None


def download_file_by_name(
    filename: str,
    parent_folder_id: str,
    dest_path: Path,
) -> bool:
    """Find a file by name in the parent folder and download it."""
    service = get_drive_service()
    if not service:
        return False

    try:
        query = f"name = '{filename}' and '{parent_folder_id}' in parents and trashed = false"
        response = service.files().list(q=query, spaces="drive", fields="files(id, name)").execute()
        files = response.get("files", [])

        if not files:
            logger.warning(f"File {filename} not found in folder {parent_folder_id}")
            return False

        file_id = files[0]["id"]
        return download_file_by_id(file_id, dest_path)
    except Exception as e:
        logger.error(f"Failed to locate and download {filename}: {e}")
        return False


def download_file_by_id(file_id: str, dest_path: Path) -> bool:
    """Download a file from Google Drive by its file ID."""
    service = get_drive_service()
    if not service:
        return False

    try:
        logger.info(f"Downloading file ID {file_id} from Drive to {dest_path}")
        request = service.files().get_media(fileId=file_id)
        
        # Ensure parent directory exists
        dest_path.parent.mkdir(parents=True, exist_ok=True)
        
        with open(dest_path, "wb") as f:
            downloader = MediaIoBaseDownload(f, request)
            done = False
            while not done:
                status, done = downloader.next_chunk()
                if status:
                    logger.debug(f"Download progress: {int(status.progress() * 100)}%")
        return True
    except Exception as e:
        logger.error(f"Failed to download file ID {file_id}: {e}")
        return False


def sync_chroma_to_drive() -> bool:
    """Zip the ChromaDB directory and upload it to Google Drive."""
    settings = get_settings()
    folder_id = settings.google_drive_folder_id
    if not folder_id:
        logger.warning("GOOGLE_DRIVE_FOLDER_ID not set. Skipping ChromaDB sync to Drive.")
        return False

    chroma_path = Path(settings.chroma_db_path)
    if not chroma_path.exists():
        logger.warning(f"ChromaDB path {chroma_path} does not exist. Nothing to sync.")
        return False

    zip_path = Path("./chroma_db.zip")
    try:
        logger.info("Zipping ChromaDB directory for backup...")
        with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zip_file:
            for root, _, files in os.walk(chroma_path):
                for file in files:
                    file_path = Path(root) / file
                    arcname = file_path.relative_to(chroma_path)
                    zip_file.write(file_path, arcname)

        success = upload_file(
            local_path=zip_path,
            parent_folder_id=folder_id,
            mime_type="application/zip",
            remote_filename="chroma_db.zip",
        ) is not None

        # Clean up local zip file
        if zip_path.exists():
            zip_path.unlink()

        return success
    except Exception as e:
        logger.error(f"Failed to sync ChromaDB to Drive: {e}")
        if zip_path.exists():
            zip_path.unlink()
        return False


def sync_chroma_from_drive() -> bool:
    """Download the ChromaDB zip file from Google Drive and unpack it locally."""
    settings = get_settings()
    folder_id = settings.google_drive_folder_id
    if not folder_id:
        logger.warning("GOOGLE_DRIVE_FOLDER_ID not set. Skipping ChromaDB sync from Drive.")
        return False

    zip_path = Path("./chroma_db.zip")
    chroma_path = Path(settings.chroma_db_path)

    try:
        logger.info("Attempting to download ChromaDB backup from Drive...")
        success = download_file_by_name("chroma_db.zip", folder_id, zip_path)
        if not success:
            logger.info("No ChromaDB backup found on Drive or download failed.")
            return False

        logger.info("Unpacking ChromaDB database locally...")
        # Backup existing chroma directory if it exists
        if chroma_path.exists():
            import shutil
            backup_path = chroma_path.with_name(f"{chroma_path.name}_backup")
            if backup_path.exists():
                shutil.rmtree(backup_path)
            shutil.move(chroma_path, backup_path)

        chroma_path.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(zip_path, "r") as zip_file:
            zip_file.extractall(chroma_path)

        # Clean up local zip
        zip_path.unlink()
        logger.info("ChromaDB sync from Drive successful.")
        return True
    except Exception as e:
        logger.error(f"Failed to sync ChromaDB from Drive: {e}")
        if zip_path.exists():
            zip_path.unlink()
        return False
