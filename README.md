# Application Mail Sender — Quick Setup & Usage Guide

Bulk job-application mailer with SMTP (Gmail App Password) and HTTP API support, automatic resume attachment, and CSV progress tracking. Runs on **Python 3.8+ standard library only** for SMTP mode (zero `pip install` needed).

---

## 1. Fast Setup on a New Device (2 Minutes)

### Step 1: Run the setup script
From the project root:

```bash
./setup.sh
```

What `./setup.sh` does automatically:
- Verifies Python 3.8+ is installed.
- Creates `.env` from `.env.sample` (if `.env` does not exist yet).
- Creates `data/resume/`, `templates/`, `config.json`, and `suppression.txt` (without overwriting existing files).
- Checks `.env`, CSV, and resume attachment status and runs a 3-row `--dry-run` check.

### Step 2: Add your secrets in `.env`
Open `.env` and fill in your Gmail address and **16-character Gmail App Password**:

```dotenv
SMTP_USERNAME=your.email@gmail.com
SMTP_PASSWORD=abcd efgh ijkl mnop
SMTP_FROM_NAME=Your Name
```

> **How to get a Gmail App Password:**
> 1. Enable **2-Step Verification** on your Google Account (`myaccount.google.com/security`).
> 2. Open **App Passwords** (`myaccount.google.com/apppasswords`).
> 3. Create an app password (e.g., named `Mailer`) and paste the 16-character code into `SMTP_PASSWORD` in `.env`.
> 4. Never commit `.env` — it is ignored by `.gitignore`. Share `.env.sample` instead.

### Step 3: Add your resume & recipient CSV
- **Resume**: Drop your resume PDF (or `.doc`/`.docx`) inside `./data/resume/`.
  - By default, `config.json` and `.env` point `RESUME_PATH` / `template.attachments` to `./data/resume`, which automatically attaches all `.pdf`/`.doc`/`.docx` files inside it when sending via SMTP.
  - To use a specific file instead, set `RESUME_PATH=./data/resume/Your_Resume.pdf` in `.env` or pass `--attach path/to/file.pdf`.
- **CSV**: Place your recipient CSV in `./data/` and set `CSV_PATH=./data/your_file.csv` in `.env` (currently `./data/dec_02_2026.csv`).

### Step 4: Verify & Send a Test Email
```bash
./run.sh status
./run.sh preview 3
./run.sh dry-run 1 5
./run.sh test your_email@gmail.com
```

Check your inbox (`your_email@gmail.com`) to confirm the formatting and that your resume PDF is attached before sending a batch.

---

## 2. Daily Commands

### Using `./run.sh` (Recommended)
```bash
# Check .env, CSV counts, and detected resume file
./run.sh status

# Preview 10 recipients without sending or touching the CSV
./run.sh dry-run 1 10

# Generate HTML preview files in ./preview/
./run.sh preview 3

# Send a single test email (with resume attached)
./run.sh test your_email@gmail.com

# Send batch: start at Index 1, max 60 emails
./run.sh send 1 60

# Override attachment for one run or skip attachments
./run.sh send 1 20 --attach ./data/resume/Other_Resume.pdf
./run.sh send 1 20 --no-attach
```

### Using Python Directly (Works on Linux, macOS, Windows)
```bash
python3 application_mail_sender_new3yr.py --status
python3 application_mail_sender_new3yr.py --dry-run --start 1 --count 10
python3 application_mail_sender_new3yr.py --test-to your_email@gmail.com
python3 application_mail_sender_new3yr.py --mode smtp --start 1 --count 60
python3 application_mail_sender_new3yr.py --mode smtp --start 1 --count 60 --attach ./data/resume/my_resume.pdf
```

---

## 3. Configuration Reference (`.env` vs `config.json`)

Precedence order: **built-in defaults < `config.json` < `.env` / shell env vars < CLI flags**.

- **`.env`** (secrets & machine-specific overrides — **never commit**):
  - `MAIL_MODE`: `smtp` or `api`
  - `MAIL_FALLBACK_MODE`: optional fallback transport (`api` or `smtp`)
  - `SMTP_HOST`, `SMTP_PORT`, `SMTP_SECURITY` (`ssl` | `starttls` | `none`)
  - `SMTP_USERNAME`, `SMTP_PASSWORD`
  - `SMTP_FROM_NAME`, `SMTP_FROM_EMAIL`, `SMTP_REPLY_TO`
  - `CSV_PATH`: path to recipient CSV
  - `RESUME_PATH`: file or directory of resume(s) to attach in SMTP mode
  - `ATTACHMENTS`: comma-separated list of multiple files (overrides `RESUME_PATH`)
  - `API_URL`, `API_KEY` (only if using `api` mode)
- **`config.json`** (shared non-secret campaign settings — safe to commit):
  - `send.start_index`, `send.count`, `send.daily_limit` (default `450`), `send.delay`, `send.jitter`, `send.cc_enabled`
  - `ignore_emails`, `non_human_names`
  - `template.directory`, `template.default`, `template.name_mode`, `template.attachments`

---

## 4. Safety & Tracking Features

- **No silent unattached resumes**: In real send mode (`send` / `test`), if a configured attachment path or resume directory has no valid files, the run aborts before sending (unless `--no-attach` is explicitly passed).
- **Duplicate & sent protection**: Rows already marked `SENT`/`True` in any `Date_*` column are skipped unless `--include-sent` is passed. Duplicate emails in the same run are marked `DUPLICATE`.
- **Suppression list**: Add one email per line to `suppression.txt` (or `ignore_emails` in `config.json`) to never mail them.
- **Atomic CSV updates**: Every row is saved immediately after each send so `Ctrl+C` never loses progress.

---

## 5. Troubleshooting

- **`Set SMTP_PASSWORD in .env or environment`**: Replace `your-gmail-app-password` in `.env` with your 16-character Gmail App Password.
- **`SMTP auth failed`**: Make sure you are using a Gmail **App Password** (not your regular Google password) and 2FA is enabled.
- **`No resume files found in ./data/resume`**: Place your `.pdf`, `.doc`, or `.docx` resume in `./data/resume/`, set `RESUME_PATH` in `.env`, or pass `--no-attach`.
- **`Attachment not found`**: Check the path in `RESUME_PATH` (`.env`) or `template.attachments` (`config.json`).
# personal_mailer
# personal_mailer
