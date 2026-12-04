# Computer and Network Security Project (COMP 5370/6370)

**Project:** Secure File Sharing System

**Team Members:** Lanie Louque, Grayson Morgan, Laura Joy Simpson, and Courtney Lin

## Project Overview

The Secure File Sharing System is an academic project designed to support file transfers over a Local Area Network (LAN). It uses FastAPI to provide HTTP endpoints and SQLite to store user records, file metadata, file-sharing permissions, and audit logs.

The current implementation focuses on file uploads and downloads, file validation, SHA-256 checksum verification, and database operations.

## Deliverable 1: Implemented Features

The current implementation includes:

- **File uploads:** Accepts files through an HTTP endpoint and stores them on the server.
- **File downloads:** Allows users to download files using a unique file UUID.
- **SHA-256 checksums:** Calculates a checksum when a file is uploaded and verifies the checksum when the file is prepared for download.
- **File validation:** Checks that an uploaded file exists, has an allowed extension, and does not exceed the size limit.
- **SQLite database:** Stores user records, file metadata, checksums, sharing permissions, and audit records.
- **Audit logging:** Records successful upload and download operations.
- **File sharing and access control:** Owners can share downloads with registered users, revoke access, and delete their own files. Downloads are limited to the owner and users with an active share.

## Identity and Access Control

The API supports account registration, login, password changes, and bearer-token authentication. File-sharing permissions are stored separately from file metadata in the `File_Users_Shared_To` table. Sharing, revoking, downloading, and deleting files requires a valid bearer token; only the owner can change sharing permissions or delete a file.

## Project Structure

The repository contains the following files:

```text
Computer-and-Network-Security-Project-1/
├── database_files/
│   ├── __init__.py
│   ├── db_main.py
│   └── db_operations.py
├── main.py
├── validation.py
├── authentication.py
├── test_file_sharing.py
├── certs.py
├── .gitignore
└── README.md
```

The application creates these directories and files when initialized or run:

```text
Computer-and-Network-Security-Project-1/
├── database_files/
│   └── filesharing.db
├── cert.pem
├── key.pem
├── server_uploaded_files/
└── downloaded_files/
```

- `main.py` — Defines the FastAPI application and HTTP endpoints.
- `validation.py` — Implements file-validation rules.
- `authentication.py` — Verifies password hashes and access tokens.
- `test_file_sharing.py` — Unit testing for file sharing.
- `certs.py` — Generates self-signed SSL certificates for TLS 1.3/HTTPS connection, which are stored in 'cert.pem' and 'key.pem' when generated.
- `database_files/db_main.py` — Establishes SQLite connections and creates the required directories.
- `database_files/db_operations.py` — Implements database operations for users, files, checksums, sharing permissions, and audit logs.
- `database_files/filesharing.db` — SQLite database created during initialization.
- `server_uploaded_files/` — Stores uploaded files on the server, using generated UUIDs as filenames.
- `downloaded_files/` — Temporary server-side destination used to prepare files for download.

The database and storage files are generated at runtime and are not required to be present in a fresh clone.

## Requirements

- Python 3.11 or newer recommended
- pip
- A terminal or command prompt
- Network access for testing from another computer on the same LAN

## Setup Instructions

Follow these steps from a fresh clone of the repository.

### 1. Clone the repository

```bash
git clone https://github.com/clin052023/Computer-and-Network-Security-Project-1.git
cd Computer-and-Network-Security-Project-1
```

Alternatively, download the repository as a ZIP file, extract it, and open a terminal in the extracted project directory.

### 2. Install dependencies

Run:

```bash
python -m pip install fastapi uvicorn python-multipart "pwdlib[argon2]" PyJWT cryptography
```

If your system uses `python3` instead of `python`, use `python3` in place of `python` in the commands below.

### 3. Initialize the database

Run this command from the project root:

```bash
python -c "from database_files import get_connection, db_operations; conn = get_connection(); db_operations.create_db(conn); db_operations.create_user_account(conn, 'grader', 'demo-hash-placeholder'); conn.close()"
```

This command:

1. Creates the SQLite database and its tables.
2. Creates a demonstration user record named `grader`.
3. Closes the database connection.

**Important:** `demo-hash-placeholder` is not a real password hash and cannot be used to log in. Register an account through the API for normal use.

If you run the command again, the existing tables are retained and the account-creation function reports that `grader` already exists.

### 4. Start the server

Set a stable secret key in the shell before starting the server. Keep it private; changing it invalidates issued tokens.

On macOS or Linux:

```bash
export SECRET_KEY="$(python -c 'import secrets; print(secrets.token_urlsafe(32))')"
```

From the project root, run:

```bash
python main.py
```
This should open the connection and generate the necessary certificates for HTTPS.
Keep the terminal open while testing the application.

The API should be accessible at:

- **Local API:** `https://127.0.0.1:8443`
- **Interactive API documentation:** `https://127.0.0.1:8443/docs`

Note: When you visit the online API, it should show a warning that the website is not trusted, since your browser does not trust the generated self-signed certificate since it isn't in your OS trust store. This is normal, just click to proceed to the address.

You can use `curl -v --cacert cert.pem https://localhost:8443/docs` in your terminal to look at the TLS 1.3 handshake taking place.

## Testing the Application

Run the access-control database tests from the project root:

```bash
python -m unittest test_file_sharing
```

### Register and log in

Create two accounts to test sharing (repeat with different usernames):

```bash
curl --cacert cert.pem -X POST "https://127.0.0.1:8443/register/?username=alice&password=alice-password"
curl --cacert cert.pem -X POST "https://127.0.0.1:8443/register/?username=bob&password=bob-password"
```

Log in and copy each `access_token` from the response:

```bash
curl --cacert cert.pem -X POST "https://127.0.0.1:8443/login/?username=alice&password=alice-password"
curl --cacert cert.pem -X POST "https://127.0.0.1:8443/login/?username=bob&password=bob-password"
```

Use the corresponding token in the `Authorization: Bearer ...` header for authenticated requests. Tokens expire after 30 minutes.

### Upload a file

The application accepts the following file extensions:

- `.pdf`
- `.docx`
- `.png`
- `.jpg`
- `.jpeg`

The maximum permitted file size is 100 MB.

Place a supported test file in your current directory. For example, if the file is named `sample.pdf`, run:

```bash
curl --cacert cert.pem -H "Authorization: Bearer ALICE_TOKEN" \
  -F "file=@sample.pdf" "https://127.0.0.1:8443/upload/"
```

On Windows PowerShell, use `curl.exe` instead of `curl` if `curl` is interpreted as a PowerShell alias.

A successful upload returns a response similar to:

```json
{
  "message": "File uploaded successfully",
  "uuid": "YOUR_FILE_UUID"
}
```

The UUID above is a placeholder. Copy the actual UUID returned by the server for the next step.

### Download a file

Replace `YOUR_FILE_UUID` with the UUID returned by the upload request:

```bash
curl --cacert cert.pem -H "Authorization: Bearer ALICE_TOKEN" -L \
  "https://127.0.0.1:8443/download/YOUR_FILE_UUID" -o downloaded_sample.pdf
```

This saves the downloaded file as `downloaded_sample.pdf` in your current directory.

Use the appropriate file extension for the file you uploaded.

### Share, revoke, and delete files

Only the file owner can grant or revoke access. The target must be an existing registered user:

```bash
curl --cacert cert.pem -X POST "https://127.0.0.1:8443/files/YOUR_FILE_UUID/shares" \
  -H "Authorization: Bearer ALICE_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"target_username":"bob"}'
```

The recipient can now download it using their own token:

```bash
curl --cacert cert.pem -H "Authorization: Bearer BOB_TOKEN" -L \
  "https://127.0.0.1:8443/download/YOUR_FILE_UUID" -o shared_sample.pdf
```

Revoke Bob's access by sending the same JSON body to `DELETE /files/YOUR_FILE_UUID/shares`. Once revoked, Bob's download request is denied. Only Alice, as the owner, can delete the file:

```bash
curl --cacert cert.pem -X DELETE "https://127.0.0.1:8443/files/YOUR_FILE_UUID" \
  -H "Authorization: Bearer ALICE_TOKEN"
```

### Verify the file transfer

After downloading, compare the original and downloaded files. Their SHA-256 checksums should match if the files are identical.

On Windows PowerShell, run:

```powershell
Get-FileHash .\sample.pdf -Algorithm SHA256
Get-FileHash .\downloaded_sample.pdf -Algorithm SHA256
```

Replace the filenames with your actual filenames if they differ.

On Linux or macOS, run:

```bash
sha256sum sample.pdf downloaded_sample.pdf
```

The two checksums should be identical.

## Testing Through the API Documentation

FastAPI provides an interactive interface for testing the endpoints.

1. Start the server.
2. Open `https://127.0.0.1:8443/docs` in a browser.
3. Use `POST /register/` and `POST /login/` to create accounts and obtain bearer tokens.
4. Click **Authorize** and enter the token value.
5. Expand `POST /upload/`, select **Try it out**, choose a supported file, and execute the request.
6. Copy the returned UUID.
7. Use `POST /files/{file_uuid}/shares` with a registered target username to grant access.
8. Authenticate as the recipient and use `GET /download/{file_uuid}` to verify that shared downloads work.

## Instructions for Graders

To verify the current file-transfer functionality:

1. Clone or download the repository.
2. Install the required dependencies.
3. Initialize the database using the command provided above.
4. Start the server on port 8443.
5. Open `https://127.0.0.1:8443/docs`.
6. Register and log in as two users.
7. Upload a supported test file as the owner.
8. Share the file with the second user and confirm that user can download it.
9. Revoke the share and confirm the second user can no longer download it.
10. Confirm the shared user cannot delete the file, but the owner can.

### Testing from another computer on the LAN

To test from a second computer:

1. Start the server on the host computer using the command above.
2. Find the host computer's LAN IP address.
3. Ensure the host firewall permits inbound connections on port 8443.
4. From the second computer, replace `127.0.0.1` in the example URLs with the host computer's LAN IP address.

For example, if the host's LAN IP address is `192.168.1.100`, open:

```text
https://192.168.1.100:8443/docs
```

The address above is only an example. Use the actual LAN IP address of the server host.

## Troubleshooting

### The server does not start

- Confirm that the terminal is in the project root.
- Verify that Python is installed.
- Install the required dependencies.
- Check whether port 8443 is already in use.

### The database or tables are missing

- Run the database initialization command from the project root.
- Confirm that `database_files/__init__.py`, `database_files/db_main.py`, and `database_files/db_operations.py` exist.

### The upload fails

- Confirm that the server is running.
- Check that the file extension is supported.
- Ensure the file does not exceed 100 MB.
- Confirm that the request includes a valid bearer token for an existing account.
- Review the HTTP error response and server terminal output.

### The download fails

- Confirm that the UUID came from a successful upload.
- Authenticate as the owner or as a registered user with an active share.
- Check the server terminal for error messages.
- Confirm that the stored file still exists on the server.

### Another computer cannot connect

- Confirm that both computers are connected to the same LAN.
- Use the server host's LAN IP address instead of `127.0.0.1`.
- Check firewall settings and ensure port 8443 is permitted.

## Security Notes and Limitations

This project is an academic prototype and is not intended for production deployment.

- Authenticated API operations require a bearer token. Protect `SECRET_KEY` and use strong account passwords.
- The database initialization example creates a demonstration account with a placeholder password hash; do not use that account as a real credential.
- The development server does not provide comprehensive production security hardening.
- Do not expose this development server to the public internet.

These limitations should be addressed before using the application to store or transfer sensitive files in a real-world environment.