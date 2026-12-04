'''
 ------------------------------------
|              main.py               |
|                 ---                |
|    HTTP and SQLite Connection ---  |
 ------------------------------------

 The format of the app is like this:

 - Uploaded files are stored on the server's end.
 - Clients need to make requests to interact with the server through HTTP.
    - With TLS for HTTPS connection (SSL Python module).
 - Clients store downloaded files in a folder on their own device.

'''

# Download FastAPI and Uvicorn

from fastapi import FastAPI, HTTPException, UploadFile, Depends
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from fastapi.responses import FileResponse
from pydantic import BaseModel
from pathlib import Path
import tempfile
import uvicorn

# Importing local files

from database_files import get_connection, db_operations
from contextlib import asynccontextmanager
from certs import make_certificate, get_LAN_IP
import validation
import authentication

# Project folders
PROJECT_ROOT = Path(__file__).resolve().parent
DOWNLOAD_DIR = PROJECT_ROOT / "downloaded_files"
MAX_FILE_SIZE = 100 * 1024 * 1024  # 100 MiB

# ------------------------------------------------------------------ #

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Create the download directory if it doesn't exist
    DOWNLOAD_DIR.mkdir(parents=True, exist_ok=True)

    conn = get_connection()
    try:
        # Initialize the database tables if they don't exist
        db_operations.create_db(conn)
    finally:
        conn.close()

    yield

# Create the FastAPI app
app = FastAPI(lifespan=lifespan)


# Extract the bearer token from incoming requests
security = HTTPBearer()


class ShareFileRequest(BaseModel):
    target_username: str


# Verify the user's login token
def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security)
):
    token = credentials.credentials

    # Verify the token and retrieve the username
    username = authentication.verify_access_token(token)

    if username is None:
        raise HTTPException(
            status_code=401,
            detail="Invalid or expired token.",
            headers={"WWW-Authenticate": "Bearer"}
        )

    # Confirm the user account still exists
    conn = get_connection()

    try:
        user_exists = db_operations.check_user_exists(conn, username)
    finally:
        conn.close()

    if not user_exists:
        raise HTTPException(
            status_code=401,
            detail="User account no longer exists."
        )

    return username


# Upload a file to the server
@app.post("/upload/")
async def upload_file(
    file: UploadFile,
    username: str = Depends(get_current_user)
):
    if not file.filename:
        raise HTTPException(status_code=400, detail="No filename provided.")

    upload_path = None

    try:
        # Save the incoming file to a temporary location
        suffix = Path(file.filename).suffix

        with tempfile.NamedTemporaryFile(
            suffix=suffix, delete=False
        ) as temp_file:
            upload_path = Path(temp_file.name)

            # Read and save the uploaded file in chunks
            total_size = 0
            while True:
                chunk = await file.read(1024 * 1024)

                if not chunk:
                    break
               
                total_size += len(chunk)


                if total_size > MAX_FILE_SIZE:
                    raise HTTPException(status_code=413, detail="File size exceeds 100 MiB limit.")

                temp_file.write(chunk)

        # Validate the file before storing it
        valid, message = validation.validate_file(upload_path)

        if not valid:
            raise HTTPException(status_code=400, detail=message)

        # Save the file and its metadata through the database function
        conn = get_connection()

        try:
            file_uuid = db_operations.upload_file(
                conn, username, upload_path, file.filename
            )
        finally:
            conn.close()

        if not file_uuid:
            raise HTTPException(
                status_code=400,
                detail="Upload failed. Check that the username exists."
            )

        return {
            "message": "File uploaded successfully",
            "uuid": file_uuid,
            "filename": file.filename,
            "size": total_size
        }

    finally:
        # Remove the temporary file
        if upload_path is not None:
            upload_path.unlink(missing_ok=True)

        await file.close()


# Download a file from the server
@app.get("/download/{file_uuid}")
def download_file(
    file_uuid: str,
    username: str = Depends(get_current_user)
):
    conn = get_connection()

    # Use the existing database function to check access,
    # copy the file, and verify its checksum
    try:
        download_path = db_operations.download_file(
            conn, username, file_uuid
        )
    finally:
        conn.close()

    if not download_path or not Path(download_path).is_file():
        raise HTTPException(
            status_code=404,
            detail="Download failed. File not found or access denied."
    )

    # Get the original filename from the database for the HTTP response
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute(
            "SELECT name FROM File_Metadata WHERE uuid = ?",
            (file_uuid,)
        )
        file_row = cursor.fetchone()
    finally:
        conn.close()

    if file_row is None:
        raise HTTPException(
            status_code=404, detail="File metadata not found."
        )

    filename = Path(file_row["name"]).name

    # Send the file to the client
    return FileResponse(
        path=download_path,
        filename=filename,
        media_type="application/octet-stream"
    )


# Grant a registered user permission to download an owned file
@app.post("/files/{file_uuid}/shares", status_code=201)
def share_file(
    file_uuid: str,
    request: ShareFileRequest,
    username: str = Depends(get_current_user)
):
    conn = get_connection()
    try:
        if not db_operations.check_file_exists(conn, file_uuid):
            raise HTTPException(status_code=404, detail="File not found.")

        if not db_operations.check_file_owner_access(conn, file_uuid, username):
            raise HTTPException(
                status_code=403,
                detail="Only the file owner can change sharing permissions."
            )

        if db_operations.check_user_exists(conn, request.target_username) is None:
            raise HTTPException(status_code=404, detail="Target user not found.")

        if not db_operations.share_file(
            conn, username, file_uuid, request.target_username
        ):
            raise HTTPException(
                status_code=409,
                detail="File is already shared with this user."
            )

        return {
            "message": "File shared successfully",
            "file_uuid": file_uuid,
            "shared_with": request.target_username
        }
    finally:
        conn.close()


# Revoke a user's permission to download an owned file
@app.delete("/files/{file_uuid}/shares")
def unshare_file(
    file_uuid: str,
    request: ShareFileRequest,
    username: str = Depends(get_current_user)
):
    conn = get_connection()
    try:
        if not db_operations.check_file_exists(conn, file_uuid):
            raise HTTPException(status_code=404, detail="File not found.")

        if not db_operations.check_file_owner_access(conn, file_uuid, username):
            raise HTTPException(
                status_code=403,
                detail="Only the file owner can change sharing permissions."
            )

        if db_operations.check_user_exists(conn, request.target_username) is None:
            raise HTTPException(status_code=404, detail="Target user not found.")

        if not db_operations.unshare_file_user(
            conn, username, file_uuid, request.target_username
        ):
            raise HTTPException(
                status_code=404,
                detail="This user does not have access to the file."
            )

        return {
            "message": "File access revoked",
            "file_uuid": file_uuid,
            "unshared_from": request.target_username
        }
    finally:
        conn.close()


# Delete a file - shared users can download it but only the owner can delete it
@app.delete("/files/{file_uuid}")
def delete_file(
    file_uuid: str,
    username: str = Depends(get_current_user)
):
    conn = get_connection()
    try:
        if not db_operations.check_file_exists(conn, file_uuid):
            raise HTTPException(status_code=404, detail="File not found.")

        if not db_operations.check_file_owner_access(conn, file_uuid, username):
            raise HTTPException(
                status_code=403,
                detail="Only the file owner can delete this file."
            )

        if not db_operations.delete_file(conn, file_uuid, username):
            raise HTTPException(status_code=404, detail="File not found.")

        return {"message": "File deleted successfully", "file_uuid": file_uuid}
    finally:
        conn.close()


# Create a new user account
@app.post("/register/")
def register_user(username: str, password: str):

    conn = get_connection()

    try:
        # Hash the password before storing it
        hashed_password = authentication.hash_password(password)

        # Create the account in the database
        user_uid = db_operations.create_user_account(
            conn, username, hashed_password
        )

        if user_uid is None:
            raise HTTPException(
                status_code=409,
                detail="Username already exists."
            )

        return {
            "message": "Account created successfully",
            "username": username
        }

    finally:
        conn.close()


# Log in to an existing user account
@app.post("/login/")
def login_user(username: str, password: str):

    conn = get_connection()

    try:
        # Look up the user's stored password hash
        cursor = conn.cursor()
        cursor.execute(
            "SELECT password_hash FROM Users WHERE username = ?",
            (username,)
        )
        user = cursor.fetchone()

        # Check whether the username exists
        if user is None:
            raise HTTPException(
                status_code=401,
                detail="Invalid username or password."
            )

        # Verify the submitted password
        password_matches = authentication.verify_password(
            password, user["password_hash"]
        )

        if not password_matches:
            raise HTTPException(
                status_code=401,
                detail="Invalid username or password."
            )

        # Generate a JWT after successful login
        access_token = authentication.create_access_token(username)

        return {
            "message": "Login successful",
            "username": username,
            "access_token": access_token,
            "token_type": "bearer"
        }

    finally:
        conn.close()


# Delete an existing user account
@app.delete("/users/me/")
def delete_user(username: str = Depends(get_current_user)):
    conn = get_connection()

    try:
        deleted = db_operations.delete_user_account(
            conn, username
        )

        if not deleted:
            raise HTTPException(
                status_code=404,
                detail="User does not exist."
            )

        return {
            "message": "Account deleted successfully"
        }

    finally:
        conn.close()


# Change an existing user's password
@app.put("/users/me/password/")
def change_password(
    current_password: str,
    new_password: str,
    username: str = Depends(get_current_user)
):

    conn = get_connection()

    try:
        cursor = conn.cursor()

        # Retrieve the user's current password hash
        cursor.execute(
            "SELECT password_hash FROM Users WHERE username = ?",
            (username,)
        )
        user = cursor.fetchone()

        if user is None:
            raise HTTPException(
                status_code=404,
                detail="User does not exist."
            )

        # Verify the current password
        password_matches = authentication.verify_password(
            current_password, user["password_hash"]
        )

        if not password_matches:
            raise HTTPException(
                status_code=401,
                detail="Current password is incorrect."
            )

        # Hash the new password before storing it
        hashed_password = authentication.hash_password(new_password)

        # Update the password in the database
        updated = db_operations.update_user_password(
            conn, username, hashed_password
        )

        if not updated:
            raise HTTPException(
                status_code=404,
                detail="Password update failed."
            )

        return {
            "message": "Password updated successfully"
        }

    finally:
        conn.close()

# ------------------------------------------------------------------ #

if __name__ == "__main__":

    cert_path, key_path = make_certificate()
    print(f"Broker running at https://{get_LAN_IP()}:8443")

    uvicorn.run(
        app,
        host="0.0.0.0",
        port=8443,
        ssl_certfile=cert_path,
        ssl_keyfile=key_path
    )