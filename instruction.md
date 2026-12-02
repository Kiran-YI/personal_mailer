1. Python & Requirements
- SMTP mode in `application_mail_sender_new3yr.py` uses Python 3 standard library only (no `pip install` required).
- `requests` (used only for `api` mode) is optional for SMTP users.

2. Environment & Secrets (`.env`)
- Secrets (`SMTP_USERNAME`, `SMTP_PASSWORD`, etc.) are stored in `.env` (gitignored), NOT in `config.json`.
- `.env.sample` documents all supported environment variables.
- For a new device, run `./setup.sh` (or `cp .env.sample .env`), update `SMTP_USERNAME` and `SMTP_PASSWORD` in `.env`, and place your resume PDF in `./data/resume/`.

3. Resume Attachment (SMTP Mode)
- `config.json` sets `"attachments": ["./data/resume"]` and `.env` sets `RESUME_PATH=./data/resume`.
- Any `.pdf`, `.doc`, or `.docx` inside `./data/resume/` is automatically attached to every SMTP email.
- Override per run with `--attach path/to/file.pdf` or skip with `--no-attach`.

4. Quick Commands
- Status check: `./run.sh status`
- Dry run:      `./run.sh dry-run 1 10`
- Test email:   `./run.sh test your_email@gmail.com`
- Send batch:   `./run.sh send 1 60`
- Full guide:   See `README.md`
