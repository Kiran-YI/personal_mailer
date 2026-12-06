# !/usr/bin/env python3
"""
Application Mail Sender
=======================

Bulk job-application mailer with pluggable transports.

Transports (pick with config "mode" or --mode):
    api   -> your existing HTTP endpoint (unchanged behaviour)
    smtp  -> direct SMTP from Python (Gmail app-password friendly)
    Optional "fallback_mode": if the primary transport fails, try the other.

CSV (backward compatible):
    Email,Name,Requirement,Company,Index,Date_2026-01-01
  - Column names are case-insensitive, extra columns are preserved.
  - Legacy headerless-style files (col0=email, col1=first, col2=last) still work.
  - A column "Date_<today>" is created automatically and filled per row with
    "SENT <timestamp>" / "FAILED <timestamp>: <reason>" (or True/False if
    csv.status_style == "legacy"). Optional "Template" column picks a template.
  - Extra tracking columns Last_Status / Last_Sent_At / Sent_Via are maintained.

Quick start:
    python3 application_mail_sender_new3yr.py --init       # writes config.json + templates/
    cp .env.sample .env                                  # add SMTP_USERNAME & SMTP_PASSWORD
    python3 application_mail_sender_new3yr.py --dry-run --start 1 --count 3
    python3 application_mail_sender_new3yr.py --test-to you@gmail.com --mode smtp

"""

from __future__ import annotations

import abc
import argparse
import csv
import dataclasses
import getpass
import html as html_lib
import json
import logging
import mimetypes
import os
import random
import re
import smtplib
import ssl
import sys
import tempfile
import time
from dataclasses import dataclass, field
from datetime import datetime
from email.message import EmailMessage
from email.utils import formataddr, formatdate, make_msgid
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Type

log = logging.getLogger("mailer")

# --------------------------------------------------------------------------- #
# Defaults / constants
# --------------------------------------------------------------------------- #

NON_HUMAN_NAMES = {
    "info",
    "talent",
    "cru6",
    "nextstepassociate",
    "it",
    "mail",
    "hrm",
    "ext",
    "hr",
    "exe",
    "hre",
    "jobs",
    "easemyform",
    "09117704414",
    "apply",
    "hiring",
    "career",
    "careers",
    "as00828811",
    "hr2",
    "resolentrpo",
    "recruitment",
    "recruiter",
    "team",
    "admin",
    "contact",
    "support",
    "hello",
    "work",
}

DEFAULT_IGNORE_EMAILS = [
    "careers@antino.com",
    "swapna.tambe@datamatics.com",
    "neema.pawar@vinove.com",
    "simarpreet.kaur@thewitslab.com",
    "prachi.goswami@peoplestaff.in",
    "m.furquan@sibitalent.com",
    "smk@davidadamsongroup.com",
    "info@trufflesystems.in",
]

EMAIL_RE = re.compile(r"^[A-Z0-9._%+\-']+@[A-Z0-9.\-]+\.[A-Z]{2,}$", re.I)


def parse_cc(raw_cc: str) -> List[str]:
    """Parse CSV CC values separated by |, comma, or semicolon."""
    addresses = [part.strip() for part in re.split(r"[|;,]", raw_cc or "") if part.strip()]
    unique = []
    seen = set()
    for address in addresses:
        normalized = address.lower()
        if EMAIL_RE.match(address) and normalized not in seen:
            seen.add(normalized)
            unique.append(address)
    return unique


SENT_RE = re.compile(r"^\s*(sent|true|yes|ok)\b", re.I)
PLACEHOLDER_RE = re.compile(r"\{\{\s*(\w+)\s*\}\}")

DEFAULT_SUBJECT = " Application for Full Software Stack  | 3+ YOE | Immediate Joiner "

DEFAULT_TEXT = """{{greeting}}

My name is Kiran Kuyate, and I am a Software Engineer (Full Stack) with 3+ years of experience building and delivering production applications in startups, both Indian and international. I am interested in Full-Stack, backend (Python and Node.js) software engineering roles where I can contribute to scalable systems and end-to-end product development, including backend, frontend, client interaction, and cloud technologies.

I have attached my updated resume for your reference. Below are my profile links for further details:

  - Portfolio: https://kiran-kuyate-portfolio.vercel.app
  - Resume: https://drive.google.com/file/d/1mm5Vc_YtjPn2vLuG0LKR-gop-59VKJst/view?usp=sharing
  - Cover letter: https://docs.google.com/document/d/10fxqczpEU01lfc_ElSbF1-eIIEbk_2-jQhR6HGHvQmw/edit?usp=sharing
  - Last Work Details: https://docs.google.com/document/d/1QL99oTRj8ad_5lBK_31GEeCH_8V8T-5CSKNcvRIMhsY/edit?usp=sharing (request for access will be accepted) due to privacy consent; may be private
  - GitHub: https://github.com/kirankuyate2157
  - LinkedIn: https://www.linkedin.com/in/kirankuyate
  - Email: kiranrkuyate2021@gmail.com
  - Mobile/WhatsApp: +91 7083418824

I hold a Bachelor's degree in Computer Science and Engineering - 2024 and have expertise in:

Technical Skills:
  - Full-Stack Development: MERN Stack (MongoDB, Express.js, React.js, Node.js), Next.js, Electron.js, Python frameworks
  - Backend Technologies: Node.js, FastAPI, Flask, Django, Spring Boot
  - Frontend Technologies: React.js, CSS, animation UI, Tailwind CSS, Bootstrap, Material-UI, Shadcn UI, Apache Echart, ApexChart, Figma
  - Database & Cloud: PostgreSQL, MySQL, MongoDB, Firebase, AWS (S3, EC2, EBS), Appwrite
  - DevOps & CI/CD: Docker, Git, GitHub Actions, Gitea, CICD, Terraform
  - Other Technologies: Kafka (basics), RabbitMQ, Redis, Celery, GraphQL, REST APIs
  - Programming Languages: JavaScript, Python, Java, C++, SQL
  - AI & ML: OpenAI API, LangChain, LLMs, RAG, Pinecone, Weaviate, ChromaDB
  - Other Skills: Agile Methodologies, Team Leadership, Project Management, Problem Solving, Communication, AI based Solutions

Experience & Background:
  - Current Role: Software Engineer (Full Stack) at NeoSoft (Feb 2026 - Present)
  - Last role: Associate Application Developer (Full Stack dev) at Yugaantar Innovations (Indian Startup) (July 2024 - Jan 2026)
  - Previous Internships:
      - SearchIn (Indian Startup): Full Stack Developer Intern
      - Greenie Web (International Startup): Software Developer Intern (Team Lead) - Developed Electron.js-based Green Energy Optimization Desktop platform
  - Projects: Developed/contributed to 5+ major projects live, 28+ personal, including:
      - PMS Software for Pangulf Technologies company's all-in-one software new feature, AI integrations (React, Django)
      - Prima Farmfoods Delivery Ecosystem from Scratch to Live (Playstore App: https://play.google.com/store/apps/details?id=com.primafarmindia)
      - Skill India Exam & evidence - Prima Competency Platform from Scratch to Live
      - AI Supervisor, CCTV or industrial tracking and detection report generation and monitoring platform
      - YI Mitra - RAG + LLM Knowledge base Assistant platform (https://yimitra.tailb0908.ts.net , https://yimitra.com)
      - E-commerce Dropshipping & Vendor Ecosystem with Shopify Store
      - Green Energy Resource Optimization App (Electron.js, Express.js, AI Algorithms)

Beyond my technical expertise, I have led multicultural teams, collaborated on complex projects, and architecture design and contributed to open-source and community-driven initiatives. I am passionate about delivering scalable software solutions that solve real-world problems.

I would love the opportunity to discuss how my skills and experience align with {{company_vision}}. I'm looking forward to hearing back from you.

Thank you for your time and consideration.

Thankful,
Kiran Kuyate
"""

DEFAULT_HTML = """<div dir="ltr" style="font-family:Arial,sans-serif;font-size:14px;color:#000;line-height:1.5">
<p>{{greeting}}</p>
<p>My name is Kiran Kuyate, and I am a <b>Software Engineer (Full Stack)</b> with <b>3&nbsp; years</b> of experience building and delivering production applications in startups, both Indian and international. <b><i>I am interested </i></b>in <b>Full-Stack,</b> backend (<b>Python and Node.js</b>) software engineering roles where I can contribute to scalable systems and end-to-end product development, including&nbsp;backend, frontend, client interaction, and cloud technologies.</p>
<p>I have attached my updated resume for your reference. Below are my profile links for further details:</p>
<ul>
<li><b>Portfolio</b> <a href="https://kiran-kuyate-portfolio.vercel.app" target="_blank">: Portfolio Link</a>.</li>
<li><b>Resume</b>: <a href="https://drive.google.com/file/d/1mm5Vc_YtjPn2vLuG0LKR-gop-59VKJst/view?usp=sharing" target="_blank">View Resume</a></li>
<li><b>Cover letter</b>: <a href="https://docs.google.com/document/d/10fxqczpEU01lfc_ElSbF1-eIIEbk_2-jQhR6HGHvQmw/edit?usp=sharing" target="_blank">View Cover letter</a></li>
<li><b>Last Work Details</b>: <a href="https://docs.google.com/document/d/1QL99oTRj8ad_5lBK_31GEeCH_8V8T-5CSKNcvRIMhsY/edit?usp=sharing" target="_blank">Work Details </a> (request for access will be accepted) due to privacy consent; may be private</li>
<li><b>GitHub:</b> <a href="https://github.com/kirankuyate2157" target="_blank">GitHub Profile</a></li>
<li><b>LinkedIn</b>: <a href="https://www.linkedin.com/in/kirankuyate" target="_blank">LinkedIn Profile</a></li>
<li><b>Email:</b> <a href="mailto:kiranrkuyate2021@gmail.com" target="_blank">kiranrkuyate2021@gmail.com</a></li>
<li><b>Mobile/WhatsApp</b>: +91 7083418824</li>
<li> notice period: Immediate Joiner </li>
</ul>
<p>I hold a <b>Bachelor&rsquo;s degree in Computer Science and Engineering</b> <b>- 2024 </b>and have expertise in:</p>
<h3><b>Technical Skills:</b></h3>
<ul>
<li><b>Full-Stack Development:</b> MERN Stack (MongoDB, <b>Express.js</b>, <b>React.js</b>, <b>Node.js</b>), Next.js, Electron.js, <b>Python </b>frameworks</li>
<li><b>Backend Technologies:</b> Node.js, <b>FastAPI</b>, Flask, <b>Django</b>, Spring Boot</li>
<li><b>Frontend Technologies:</b> React.js, CSS, animation UI, Tailwind CSS, Bootstrap, Material-UI, Shadcn UI, Apache Echart, ApexChart, Figma</li>
<li><b>Database &amp; Cloud:</b> PostgreSQL, MySQL, MongoDB, Firebase, AWS (S3, EC2, EBS), Appwrite</li>
<li><b>DevOps &amp; CI/CD:</b> Docker, Git, GitHub Actions, Gitea, CICD,&nbsp;Terraform</li>
<li><b>Other Technologies:</b> Kafka (basics), RabbitMQ, Redis, Celery, GraphQL, REST APIs</li>
<li><b>Programming Languages:</b> JavaScript, Python, Java, C++, SQL</li>
<li><b>AI &amp; ML:</b> OpenAI API, LangChain, LLMs, RAG, Pinecone, Weaviate, ChromaDB</li>
<li><b>Other Skills:</b> Agile Methodologies, Team Leadership, Project Management, Problem Solving, Communication, AI based Solutions </li>
</ul>
<h3><b>Experience &amp; Background:</b></h3>
<ul>
<li><b>Current Role:</b>&nbsp;Software Engineer (Full Stack) at NeoSoft&nbsp; (Feb 2026 - Present)</li>
<li><b>Last role:</b> Associate Application Developer (Full Stack dev) at <b>Yugaantar Innovations</b> (Indian Startup) (July 2024 - Jan 2026)</li>
<li><b>Previous Internships:</b>
<ul>
<li><b>SearchIn </b><b>(Indian Startup)</b><b>:</b> Full Stack Developer Intern</li>
<li><b>Greenie Web&nbsp;</b><b>(International Startup)</b><b>:</b> Software Developer Intern (Team Lead) &ndash; Developed <b>Electron.js-based Green Energy Optimization Desktop platform</b></li>
</ul>
</li>
<li><b>Projects:</b> Developed/contributed to <b>5+ major projects live</b>, <b>28+ personal</b>, including:
<ul>
<li><b>PMS Software for Pangulf Technologies company's all-in-one software new feature, AI integrations&nbsp;(React, Django)</b></li>
<li><b>Prima Farmfoods Delivery Ecosystem from Scratch to Live (<a href="https://play.google.com/store/apps/details?id=com.primafarmindia" target="_blank">Playstore App</a> )&nbsp;</b></li>
<li><b>Skill India Exam &amp; evidence&nbsp; - Prima Competency Platform </b><b>from Scratch to Live</b></li>
<li><b>AI Supervisor,&nbsp;</b>CCTV or industrial tracking and detection report generation and monitoring platform</li>
<li><b>YI Mitra &mdash; RAG + LLM Knowledge base Assistant</b><b>&nbsp;platform&nbsp;<a href="https://yimitra.tailb0908.ts.net" target="_blank">link1</a>,<a href="https://yimitra.com" target="_blank">link2</a></b></li>
<li><b>E-commerce Dropshipping &amp; Vendor Ecosystem with Shopify Store</b></li>
<li><b>Green Energy Resource Optimization App (Electron.js, Express.js, AI Algorithms)</b></li>
</ul>
</li>
</ul>
<p>Beyond my technical expertise, I have <b>led multicultural teams</b>, collaborated on complex projects, and architecture design and contributed to <b>open-source and community-driven initiatives</b>. I am passionate about delivering scalable software solutions that solve real-world problems.</p>
<p>I would love the opportunity to discuss how my skills and experience align with {{company_vision}}. I'm looking forward to hearing back from you.</p>
<p><b>Thank you for your time and consideration.</b></p>
<p>Thankful,<br><b>Kiran Kuyate</b></p>
</div>
"""


# --------------------------------------------------------------------------- #
# Environment (.env) loader
# --------------------------------------------------------------------------- #

RESUME_EXTENSIONS = {".pdf", ".doc", ".docx"}
EXTRA_MIME_TYPES = {
    ".pdf": "application/pdf",
    ".doc": "application/msword",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".txt": "text/plain",
}


def load_env_file(env_path: Optional[str] = None) -> Optional[Path]:
    """Load key=value pairs from a .env file into os.environ without external deps."""
    candidates: List[Path] = []
    if env_path:
        p = Path(env_path).expanduser()
        candidates.append(p)
        if not p.is_absolute():
            candidates.append(Path(__file__).resolve().parent / p)
    else:
        candidates.extend(
            [
                Path.cwd() / ".env",
                Path(__file__).resolve().parent / ".env",
            ]
        )

    chosen = next((c for c in candidates if c.is_file()), None)
    if not chosen:
        return None

    for raw_line in chosen.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[7:].lstrip()
        key, sep, val = line.partition("=")
        if not sep:
            continue
        key = key.strip()
        if not key:
            continue
        val = val.strip()
        if len(val) >= 2 and val[0] == val[-1] and val[0] in ('"', "'"):
            quote = val[0]
            val = val[1:-1]
            if quote == '"':
                val = val.replace("\\n", "\n").replace('\\"', '"')
        elif " #" in val:
            val = val.split(" #", 1)[0].rstrip()
        if key not in os.environ:
            os.environ[key] = val
    return chosen


# --------------------------------------------------------------------------- #
# Configuration
# --------------------------------------------------------------------------- #


@dataclass
class ApiConfig:
    url: str = "https://refine-dashboard-qxpf.onrender.com/api/v1/senttomail"
    timeout: int = 60
    headers: Dict[str, str] = field(default_factory=dict)


@dataclass
class SmtpConfig:
    host: str = "smtp.gmail.com"
    port: int = 465
    security: str = "ssl"  # ssl | starttls | none
    username: str = ""  # set SMTP_USERNAME in .env
    password_env: str = "SMTP_PASSWORD"  # env var name; password is NEVER stored in config
    from_name: str = ""  # set SMTP_FROM_NAME in .env
    from_email: str = ""  # defaults to username
    reply_to: str = ""
    timeout: int = 30


@dataclass
class CsvConfig:
    path: str = "./data/dec_02_2026.csv"
    date_column_format: str = "Date_%Y-%m-%d"
    status_style: str = (
        "detailed"  # detailed -> "SENT 2026-10-07 07:04" | legacy -> True/False
    )
    tracking_columns: bool = True  # Last_Status / Last_Sent_At / Sent_Via


@dataclass
class TemplateConfig:
    directory: str = "./templates"
    default: str = "default"  # files: <name>.subject.txt, <name>.txt, <name>.html
    name_mode: str = "full"  # full -> "John Doe" | first -> "John"
    attachments: List[str] = field(
        default_factory=lambda: ["./data/resume"]
    )  # SMTP only: file paths or directories containing resume PDF/DOCX


@dataclass
class SendConfig:
    start_index: int = 5
    count: int = 60
    cc_enabled: bool = True  # optional support for pipe-separated CC emails in the CSV
    daily_limit: int = 450  # hard cap of SENT rows per calendar day (Gmail ~500)
    delay: float = 2.0
    jitter: float = 1.5
    retries: int = 1
    retry_backoff: float = 3.0
    include_sent: bool = False  # re-send even if any Date_ column says sent


@dataclass
class AppConfig:
    mode: str = "smtp"  # api | smtp
    fallback_mode: str = ""  # "" or the other transport
    api: ApiConfig = field(default_factory=ApiConfig)
    smtp: SmtpConfig = field(default_factory=SmtpConfig)
    csv: CsvConfig = field(default_factory=CsvConfig)
    template: TemplateConfig = field(default_factory=TemplateConfig)
    send: SendConfig = field(default_factory=SendConfig)
    ignore_emails: List[str] = field(
        default_factory=lambda: list(DEFAULT_IGNORE_EMAILS)
    )
    suppression_file: str = "./suppression.txt"  # one email per line, never mailed
    non_human_names: List[str] = field(default_factory=lambda: sorted(NON_HUMAN_NAMES))
    log_file: str = "./mailer.log"

    @staticmethod
    def _build(cls, data):
        known = {f.name for f in dataclasses.fields(cls)}
        return cls(**{k: v for k, v in (data or {}).items() if k in known})

    @classmethod
    def load(cls, path: Optional[str]) -> "AppConfig":
        data = {}
        if path and Path(path).exists():
            data = json.loads(Path(path).read_text(encoding="utf-8"))
        sections = {
            "api": ApiConfig,
            "smtp": SmtpConfig,
            "csv": CsvConfig,
            "template": TemplateConfig,
            "send": SendConfig,
        }
        top = {k: v for k, v in data.items() if k not in sections}
        cfg = cls._build(cls, top)
        for key, klass in sections.items():
            setattr(cfg, key, cls._build(klass, data.get(key)))
        cfg.apply_env_overrides()
        return cfg

    def apply_env_overrides(self) -> None:
        """Apply non-empty environment / .env overrides on top of config.json."""

        def env(name: str) -> str:
            return os.environ.get(name, "").strip()

        if v := env("MAIL_MODE"):
            self.mode = v
        if "MAIL_FALLBACK_MODE" in os.environ:
            self.fallback_mode = os.environ["MAIL_FALLBACK_MODE"].strip()

        if v := env("API_URL"):
            self.api.url = v
        if v := env("API_KEY"):
            self.api.headers.setdefault("Authorization", f"Bearer {v}")
        if v := env("API_HEADERS_JSON"):
            self.api.headers.update(json.loads(v))

        if v := env("SMTP_HOST"):
            self.smtp.host = v
        if v := env("SMTP_PORT"):
            try:
                self.smtp.port = int(v)
            except ValueError as exc:
                raise ValueError(f"Invalid SMTP_PORT value {v!r}") from exc
        if v := env("SMTP_SECURITY"):
            self.smtp.security = v.lower()
        if v := env("SMTP_USERNAME"):
            self.smtp.username = v
        if v := env("SMTP_PASSWORD_ENV"):
            self.smtp.password_env = v
        if v := env("SMTP_FROM_NAME"):
            self.smtp.from_name = v
        if v := env("SMTP_FROM_EMAIL"):
            self.smtp.from_email = v
        if v := env("SMTP_REPLY_TO"):
            self.smtp.reply_to = v

        if v := env("CSV_PATH"):
            self.csv.path = v
        if v := env("ATTACHMENTS"):
            self.template.attachments = [
                part.strip() for part in v.split(",") if part.strip()
            ]
        elif v := env("RESUME_PATH"):
            self.template.attachments = [v]

        if v := env("SUPPRESSION_FILE"):
            self.suppression_file = v
        if v := env("LOG_FILE"):
            self.log_file = v

    def dump(self, path: str) -> None:
        Path(path).write_text(
            json.dumps(dataclasses.asdict(self), indent=2), encoding="utf-8"
        )


# --------------------------------------------------------------------------- #
# Domain objects
# --------------------------------------------------------------------------- #


@dataclass
class Recipient:
    email: str
    name: str  # cleaned display name ("" when generic / HR inbox)
    company: str
    cc:str
    requirement: str
    index: int
    template: str
    row: dict  # live reference to the CSV row


@dataclass
class RenderedMail:
    subject: str
    text: str
    html: str


class SendError(Exception):
    def __init__(self, msg: str, permanent: bool = False, fatal: bool = False):
        super().__init__(msg)
        self.permanent = permanent  # do not retry this recipient
        self.fatal = fatal  # abort the whole run (e.g. bad credentials)


# --------------------------------------------------------------------------- #
# Names
# --------------------------------------------------------------------------- #


class NameResolver:
    def __init__(self, non_human: set, mode: str = "full"):
        self.non_human = {n.lower() for n in non_human}
        self.mode = mode

    @staticmethod
    def _pretty(token: str) -> str:
        return token.capitalize() if token.islower() or token.isupper() else token

    def resolve(self, raw_first: str, raw_last: str = "") -> str:
        parts = (raw_first or "").split()
        if not parts:
            return ""
        first = parts[0].strip(".,").lower()
        if first in self.non_human or any(ch.isdigit() for ch in first):
            return ""
        tokens = parts if len(parts) > 1 else parts + (raw_last or "").split()[:1]
        if self.mode == "first":
            tokens = tokens[:1]
        return " ".join(self._pretty(t) for t in tokens)


# --------------------------------------------------------------------------- #
# CSV repository
# --------------------------------------------------------------------------- #


class CsvRepository:
    ALIASES = {
        "email": ("email", "e-mail", "email address", "mail"),
        "name": ("name", "full name", "first name", "firstname"),
        "last_name": ("last name", "lastname", "surname"),
        "requirement": ("requirement", "role", "position"),
        "company": ("company", "organization", "organisation"),
        "index": ("index", "id", "#"),
        "template": ("template",),
        "cc": ("cc", "carbon copy", "copy"),
    }
    TRACK = ("Last_Status", "Last_Sent_At", "Sent_Via")

    def __init__(self, cfg: CsvConfig, names: NameResolver):
        self.cfg = cfg
        self.names = names
        self.path = Path(cfg.path)
        self.fieldnames: List[str] = []
        self.rows: List[dict] = []
        self.col: Dict[str, str] = {}
        self.date_col = datetime.now().strftime(cfg.date_column_format)

    # -- loading ----------------------------------------------------------- #
    def load(self) -> None:
        with open(self.path, newline="", encoding="utf-8-sig") as fh:
            # print(f"Loading CSV from {self.path}...")
            reader = csv.DictReader(fh)
            self.fieldnames = [f for f in (reader.fieldnames or []) if f is not None]
            self.rows = [{k: v for k, v in r.items() if k is not None} for r in reader]
        self._resolve_columns()
        if "index" not in self.col:
            self.fieldnames.append("Index")
            self.col["index"] = "Index"
        if "cc" not in self.col:
            self.fieldnames.append("CC")
            self.col["cc"] = "CC"
        icol = self.col["index"]
        for pos, row in enumerate(self.rows, start=1):
            if not str(row.get(icol) or "").strip().isdigit():
                row[icol] = str(pos)
        extras = [self.date_col] + (
            list(self.TRACK) if self.cfg.tracking_columns else []
        )
        for c in extras:
            if c not in self.fieldnames:
                self.fieldnames.append(c)

    def _resolve_columns(self) -> None:
        lower = {n.strip().lower(): n for n in self.fieldnames}
        for key, names in self.ALIASES.items():
            for n in names:
                if n in lower:
                    self.col[key] = lower[n]
                    break
        if "email" not in self.col:  # legacy positional layout
            if not self.fieldnames:
                raise ValueError("CSV has no header row")
            self.col["email"] = self.fieldnames[0]
            if len(self.fieldnames) > 1:
                self.col.setdefault("name", self.fieldnames[1])
            if len(self.fieldnames) > 2:
                self.col.setdefault("last_name", self.fieldnames[2])

    # -- reading ----------------------------------------------------------- #
    def _get(self, row: dict, key: str) -> str:
        c = self.col.get(key)
        return str(row.get(c) or "").strip() if c else ""

    def recipients(self) -> List[Recipient]:
        out = []
        for row in self.rows:
            out.append(
                Recipient(
                    email=self._get(row, "email"),
                    name=self.names.resolve(
                        self._get(row, "name"), self._get(row, "last_name")
                    ),
                    cc=self._get(row, "cc"),
                    company=self._get(row, "company"),
                    requirement=self._get(row, "requirement"),
                    index=int(self._get(row, "index")),
                    template=self._get(row, "template"),
                    row=row,
                )
            )
        out.sort(key=lambda r: r.index)
        print(
            f"Resolved {len(out)} recipients, {sum(1 for r in out if r.name)} with human names"
        )
        return out

    def ever_sent(self, r: Recipient) -> bool:
        return any(
            k.lower().startswith("date_") and SENT_RE.match(str(v or ""))
            for k, v in r.row.items()
        )

    def today_status(self, r: Recipient) -> str:
        return str(r.row.get(self.date_col) or "")

    def sent_today(self) -> int:
        return sum(
            1 for row in self.rows if SENT_RE.match(str(row.get(self.date_col) or ""))
        )

    # -- writing ----------------------------------------------------------- #
    def mark(self, r: Recipient, ok: bool, via: str = "", detail: str = "") -> None:
        now = datetime.now().strftime("%Y-%m-%d %H:%M")
        if self.cfg.status_style == "legacy":
            value = str(ok)
        else:
            value = f"SENT {now}" if ok else f"FAILED {now}: {detail[:80]}".rstrip(": ")
        self._write_status(r, value, via, now, ok)

    def mark_text(self, r: Recipient, label: str) -> None:
        now = datetime.now().strftime("%Y-%m-%d %H:%M")
        self._write_status(r, f"{label} {now}", "", now, False)

    def _write_status(
        self, r: Recipient, value: str, via: str, now: str, ok: bool
    ) -> None:
        r.row[self.date_col] = value
        if self.cfg.tracking_columns:
            r.row["Last_Status"] = value.split()[0] if value else ""
            if ok:
                r.row["Last_Sent_At"] = now
                r.row["Sent_Via"] = via
        self.save()

    def save(self) -> None:
        """Atomic write: temp file in the same directory, then os.replace."""
        fd, tmp = tempfile.mkstemp(dir=str(self.path.parent or "."), suffix=".tmp")
        try:
            with os.fdopen(fd, "w", newline="", encoding="utf-8") as fh:
                w = csv.DictWriter(
                    fh, fieldnames=self.fieldnames, extrasaction="ignore"
                )
                w.writeheader()
                w.writerows(self.rows)
            os.replace(tmp, self.path)
        finally:
            if os.path.exists(tmp):
                os.remove(tmp)


# --------------------------------------------------------------------------- #
# Templates
# --------------------------------------------------------------------------- #


class TemplateEngine:
    """{{placeholder}} rendering. Files in templates/ override the built-in default."""

    def __init__(self, cfg: TemplateConfig):
        self.cfg = cfg
        self.dir = Path(cfg.directory)

    def write_defaults(self) -> None:
        self.dir.mkdir(parents=True, exist_ok=True)
        name = self.cfg.default
        for suffix, body in (
            (".subject.txt", DEFAULT_SUBJECT),
            (".txt", DEFAULT_TEXT),
            (".html", DEFAULT_HTML),
        ):
            p = self.dir / f"{name}{suffix}"
            if not p.exists():
                p.write_text(body, encoding="utf-8")

    def _load(self, name: str) -> Tuple[str, str, str]:
        def read(suffix, fallback):
            p = self.dir / f"{name}{suffix}"
            return p.read_text(encoding="utf-8").strip("\n") if p.exists() else fallback

        if name != self.cfg.default and not (self.dir / f"{name}.html").exists():
            log.warning("Template '%s' not found, using default", name)
            name = self.cfg.default
        return (
            read(".subject.txt", DEFAULT_SUBJECT),
            read(".txt", DEFAULT_TEXT),
            read(".html", DEFAULT_HTML),
        )

    @staticmethod
    def variables(r: Recipient) -> Dict[str, str]:
        first = r.name.split()[0] if r.name else ""
        return {
            "name": r.name,
            "first_name": first,
            "greeting": f"Dear {r.name}," if r.name else "Dear Hiring Team,",
            "company": r.company,
            "company_vision": (
                f"{r.company}'s vision" if r.company else "the Org's vision"
            ),
            "requirement": r.requirement,
            "email": r.email,
            "date": datetime.now().strftime("%d %b %Y"),
        }

    @staticmethod
    def _fill(tpl: str, vars_: Dict[str, str], escape: bool) -> str:
        def sub(m):
            key = m.group(1)
            if key not in vars_:
                log.warning("Unknown placeholder {{%s}}", key)
                return ""
            v = vars_[key]
            return html_lib.escape(v) if escape else v

        return PLACEHOLDER_RE.sub(sub, tpl)

    def render(self, r: Recipient) -> RenderedMail:
        subject, text, html = self._load(r.template or self.cfg.default)
        v = self.variables(r)
        return RenderedMail(
            subject=self._fill(subject, v, False).replace("\n", " ").strip(),
            text=self._fill(text, v, False),
            html=self._fill(html, v, True),
        )


# --------------------------------------------------------------------------- #
# Transports
# --------------------------------------------------------------------------- #


class MailSender(abc.ABC):
    name = "base"

    def open(self) -> None: ...
    def close(self) -> None: ...

    @abc.abstractmethod
    def send(
        self,
        to: str,
        mail: RenderedMail,
        attachments: List[Path],
        cc: Optional[List[str]] = None,
    ) -> str:
        """Send one mail. Return the transport name used; raise SendError on failure."""


SENDERS: Dict[str, Type[MailSender]] = {}


def register_sender(cls: Type[MailSender]) -> Type[MailSender]:
    SENDERS[cls.name] = cls
    return cls


@register_sender
class ApiSender(MailSender):
    name = "api"

    def __init__(self, cfg: ApiConfig):
        self.cfg = cfg

    def send(self, to, mail, attachments, cc=None):
        print(f"Sending via API to {to}...")
        import requests  # lazy so SMTP-only users do not need it

        if attachments:
            log.warning(
                "API transport ignores attachments (links in template are used)"
            )
        payload = {
            "to": to,
            "subject": mail.subject,
            "text": mail.text,
            "html": mail.html,
        }
        if cc:
            payload["cc"] = cc
        headers = {"Content-Type": "application/json", **self.cfg.headers}
        try:
            resp = requests.post(
                self.cfg.url,
                data=json.dumps(payload),
                headers=headers,
                timeout=self.cfg.timeout,
            )
        except requests.RequestException as exc:
            raise SendError(f"API request error: {exc}")
        if not resp.ok:
            raise SendError(
                f"API {resp.status_code}: {resp.text[:120]}",
                permanent=400 <= resp.status_code < 500 and resp.status_code != 429,
            )
        return self.name


@register_sender
class SmtpSender(MailSender):
    name = "smtp"

    def __init__(self, cfg: SmtpConfig):
        self.cfg = cfg
        self._conn: Optional[smtplib.SMTP] = None
        self._password: Optional[str] = None

    def _get_password(self) -> str:
        if self._password is None:
            env_name = self.cfg.password_env or "SMTP_PASSWORD"
            pw = os.environ.get(env_name, "").strip()
            if not pw and sys.stdin.isatty():
                pw = getpass.getpass(f"SMTP password for {self.cfg.username}: ")
            if not pw or pw.startswith("your-"):
                raise SendError(
                    f"Set {env_name} in .env or environment (Gmail: use a 16-char App Password)",
                    fatal=True,
                )
            self._password = pw
        return self._password

    def _connect_raw(self) -> smtplib.SMTP:
        c = self.cfg
        if c.security == "ssl":
            conn = smtplib.SMTP_SSL(
                c.host,
                c.port,
                timeout=c.timeout,
                context=ssl.create_default_context(),
            )
        else:
            conn = smtplib.SMTP(c.host, c.port, timeout=c.timeout)
            conn.ehlo()
            if c.security == "starttls":
                conn.starttls(context=ssl.create_default_context())
                conn.ehlo()
        return conn

    @staticmethod
    def _auth_error(exc: smtplib.SMTPAuthenticationError) -> SendError:
        msg = str(exc)
        if getattr(exc, "smtp_code", None) == 534 or "WebLoginRequired" in msg:
            msg += (
                " | Fix: Enable 2-Step Verification on this Google account and use a "
                "16-char Gmail App Password (https://myaccount.google.com/apppasswords), "
                "or sign in to this Gmail account in a browser on this machine."
            )
        return SendError(f"SMTP auth failed: {msg}", fatal=True)

    def open(self) -> None:
        c = self.cfg
        if not c.username and not c.from_email:
            raise SendError(
                "Set SMTP_USERNAME in .env or smtp.username in config.json",
                fatal=True,
            )
        conn: Optional[smtplib.SMTP] = None
        try:
            conn = self._connect_raw()
            if c.username:
                pw = self._get_password()
                try:
                    conn.login(c.username, pw)
                except smtplib.SMTPServerDisconnected:
                    # Gmail can close the socket after rejecting PLAIN (e.g. 534),
                    # causing smtplib.login()'s fallback to LOGIN to mask the real error.
                    try:
                        conn.close()
                    except Exception:
                        pass
                    conn = self._connect_raw()
                    conn.ehlo_or_helo_if_needed()
                    conn.user, conn.password = c.username, pw
                    conn.auth("LOGIN", conn.auth_login)
        except smtplib.SMTPAuthenticationError as exc:
            if conn:
                try:
                    conn.close()
                except Exception:
                    pass
            raise self._auth_error(exc)
        except (OSError, smtplib.SMTPException) as exc:
            if conn:
                try:
                    conn.close()
                except Exception:
                    pass
            raise SendError(f"SMTP connect failed: {exc}")
        self._conn = conn

    def close(self) -> None:
        if self._conn:
            try:
                self._conn.quit()
            except Exception:
                pass
            self._conn = None

    def _build(
        self,
        to: str,
        mail: RenderedMail,
        attachments: List[Path],
        cc: Optional[List[str]] = None,
    ) -> EmailMessage:
        c = self.cfg
        from_addr = c.from_email or c.username
        msg = EmailMessage()
        msg["Subject"] = mail.subject
        msg["From"] = formataddr((c.from_name, from_addr)) if c.from_name else from_addr
        msg["To"] = to
        if cc:
            msg["Cc"] = ", ".join(cc)
        if c.reply_to:
            msg["Reply-To"] = c.reply_to
        msg["Date"] = formatdate(localtime=True)
        msg["Message-ID"] = make_msgid(
            domain=(from_addr.split("@")[-1] if "@" in from_addr else None)
        )
        msg.set_content(mail.text)
        msg.add_alternative(mail.html, subtype="html")
        for p in attachments:
            ctype, _ = mimetypes.guess_type(str(p))
            if not ctype:
                ctype = EXTRA_MIME_TYPES.get(p.suffix.lower(), "application/octet-stream")
            main, sub = ctype.split("/", 1)
            msg.add_attachment(
                p.read_bytes(), maintype=main, subtype=sub, filename=p.name
            )
        return msg

    def send(self, to, mail, attachments, cc=None):
        print(f"Sending via SMTP to {to}...")
        msg = self._build(to, mail, attachments, cc)
        for attempt in (1, 2):
            try:
                if self._conn is None:
                    self.open()
                self._conn.send_message(msg)
                return self.name
            except smtplib.SMTPRecipientsRefused as exc:
                raise SendError(f"Recipient refused: {exc}", permanent=True)
            except smtplib.SMTPSenderRefused as exc:
                raise SendError(f"Sender refused: {exc}", fatal=True)
            except (
                smtplib.SMTPServerDisconnected,
                ConnectionError,
                TimeoutError,
                ssl.SSLError,
            ) as exc:
                self.close()  # reconnect once
                if attempt == 2:
                    raise SendError(f"SMTP connection lost: {exc}")
            except smtplib.SMTPException as exc:
                raise SendError(f"SMTP error: {exc}")
        raise SendError("SMTP failed")


class FallbackSender(MailSender):
    """Tries transports in order until one succeeds."""

    name = "fallback"

    def __init__(self, senders: List[MailSender]):
        self.senders = senders

    def open(self) -> None:
        for s in self.senders:
            try:
                s.open()
            except SendError as exc:
                if exc.fatal and s is self.senders[-1]:
                    raise
                log.warning("%s open failed: %s", s.name, exc)

    def close(self) -> None:
        for s in self.senders:
            s.close()

    def send(self, to, mail, attachments, cc=None):
        last: Optional[SendError] = None
        for s in self.senders:
            try:
                return s.send(to, mail, attachments, cc)
            except SendError as exc:
                last = exc
                log.warning(
                    "%s failed for %s (%s)%s",
                    s.name,
                    to,
                    exc,
                    " -> trying fallback" if s is not self.senders[-1] else "",
                )
                if exc.permanent:
                    break
        raise last or SendError("no transport available")


def build_sender(cfg: AppConfig) -> MailSender:
    def make(name: str) -> MailSender:
        if name not in SENDERS:
            raise ValueError(f"Unknown mode '{name}'. Available: {', '.join(SENDERS)}")
        return SENDERS[name](getattr(cfg, name))

    primary = make(cfg.mode)
    if cfg.fallback_mode and cfg.fallback_mode != cfg.mode:
        return FallbackSender([primary, make(cfg.fallback_mode)])
    return primary


# --------------------------------------------------------------------------- #
# Campaign orchestration
# --------------------------------------------------------------------------- #


@dataclass
class Stats:
    sent: int = 0
    failed: int = 0
    skipped_sent: int = 0
    invalid: int = 0
    ignored: int = 0
    duplicate: int = 0
    failures: List[Tuple[int, str, str]] = field(default_factory=list)


class Campaign:
    def __init__(self, cfg: AppConfig, dry_run: bool = False):
        self.cfg = cfg
        self.dry_run = dry_run
        self.names = NameResolver(set(cfg.non_human_names), cfg.template.name_mode)
        self.repo = CsvRepository(cfg.csv, self.names)
        self.templates = TemplateEngine(cfg.template)
        self.sender = None if dry_run else build_sender(cfg)
        self.ignore = {e.lower() for e in cfg.ignore_emails} | self._load_suppression()
        self.attachments = self._resolve_attachments()

    def _load_suppression(self) -> set:
        p = Path(self.cfg.suppression_file)
        if not p.exists():
            return set()
        return {
            ln.strip().lower()
            for ln in p.read_text(encoding="utf-8").splitlines()
            if ln.strip() and not ln.startswith("#")
        }

    def _resolve_attachments(self) -> List[Path]:
        paths: List[Path] = []
        seen = set()
        base_dir = Path(__file__).resolve().parent

        def add_file(fp: Path) -> None:
            resolved = fp.resolve()
            if resolved not in seen:
                seen.add(resolved)
                paths.append(fp)

        for raw in self.cfg.template.attachments:
            if not raw:
                continue
            p = Path(raw).expanduser()
            if not p.exists() and not p.is_absolute():
                alt = base_dir / p
                if alt.exists():
                    p = alt
            if p.is_dir():
                matches = sorted(
                    f
                    for f in p.iterdir()
                    if f.is_file() and f.suffix.lower() in RESUME_EXTENSIONS
                )
                if matches:
                    for m in matches:
                        add_file(m)
                else:
                    msg = f"No resume files ({', '.join(sorted(RESUME_EXTENSIONS))}) found in {p}"
                    if not self.dry_run:
                        raise SendError(
                            f"{msg} (use --no-attach to send without attachments)",
                            fatal=True,
                        )
                    log.warning(msg)
            elif p.is_file():
                add_file(p)
            else:
                msg = f"Attachment not found: {raw}"
                if not self.dry_run:
                    raise SendError(
                        f"{msg} (use --no-attach to send without attachments)",
                        fatal=True,
                    )
                log.warning(msg)
        return paths

    def _log_attachments(self) -> None:
        if self.attachments:
            desc = ", ".join(
                f"{p.name} ({p.stat().st_size / 1024:.1f} KB)" for p in self.attachments
            )
            log.info("Attachments (%d): %s", len(self.attachments), desc)
        elif self.cfg.mode == "smtp" or self.cfg.fallback_mode == "smtp":
            log.info("Attachments (0): none")

    # -- one recipient with retries ----------------------------------------- #
    def _deliver(self, r: Recipient, mail: RenderedMail) -> Tuple[bool, str, str]:
        s = self.cfg.send
        err = ""
        for attempt in range(1, s.retries + 2):
            try:
                cc = parse_cc(r.cc) if self.cfg.send.cc_enabled else []
                via = self.sender.send(r.email, mail, self.attachments, cc)
                return True, via, ""
            except SendError as exc:
                err = str(exc)
                log.error(
                    "[%s] attempt %d failed for %s: %s", r.index, attempt, r.email, err
                )
                if exc.fatal:
                    raise
                if exc.permanent or attempt > s.retries:
                    break
                time.sleep(s.retry_backoff * attempt)
        return False, "", err

    # -- main loop ------------------------------------------------------------ #
    def run(self, start: Optional[int] = None, count: Optional[int] = None) -> Stats:
        s = self.cfg.send
        start = s.start_index if start is None else start
        count = s.count if count is None else count
        self.repo.load()
        self._log_attachments()
        stats, seen, attempted = Stats(), set(), 0
        remaining_today = max(0, s.daily_limit - self.repo.sent_today())
        if not self.dry_run:
            log.info("Daily budget left: %d (limit %d)", remaining_today, s.daily_limit)
        if self.sender:
            self.sender.open()
        try:
            for r in self.repo.recipients():
                key = r.email.lower()
                dup = key in seen
                seen.add(key)
                if r.index < start:
                    continue
                if attempted >= count or attempted >= remaining_today:
                    break
                today = self.repo.today_status(r)
                if SENT_RE.match(today):
                    stats.skipped_sent += 1
                    continue
                if not s.include_sent and self.repo.ever_sent(r):
                    stats.skipped_sent += 1
                    continue
                if not EMAIL_RE.match(r.email):
                    stats.invalid += 1
                    log.warning("[%s] invalid email: %r", r.index, r.email)
                    if not self.dry_run:
                        self.repo.mark_text(r, "INVALID")
                    continue
                if key in self.ignore:
                    stats.ignored += 1
                    if not self.dry_run:
                        self.repo.mark_text(r, "IGNORED")
                    continue
                if dup:
                    stats.duplicate += 1
                    log.info("[%s] duplicate of earlier row: %s", r.index, r.email)
                    if not self.dry_run:
                        self.repo.mark_text(r, "DUPLICATE")
                    continue

                mail = self.templates.render(r)
                attempted += 1
                if self.dry_run:
                    cc = parse_cc(r.cc) if self.cfg.send.cc_enabled else []
                    log.info(
                        "[DRY] #%s -> %s | cc=%s | name=%r company=%r | %s",
                        r.index,
                        r.email,
                        ",".join(cc) if cc else "-",
                        r.name,
                        r.company,
                        mail.subject,
                    )
                    stats.sent += 1
                    continue

                ok, via, err = self._deliver(r, mail)
                self.repo.mark(r, ok, via, err)
                if ok:
                    stats.sent += 1
                    log.info(
                        "[%s] sent via %s -> %s (%s)",
                        r.index,
                        via,
                        r.email,
                        r.name or "HR",
                    )
                else:
                    stats.failed += 1
                    stats.failures.append((r.index, r.email, err))
                time.sleep(s.delay + random.uniform(0, s.jitter))
        except KeyboardInterrupt:
            log.warning("Interrupted. Progress is already saved to CSV.")
        except SendError as exc:
            log.critical("Aborting run: %s", exc)
        finally:
            if self.sender:
                self.sender.close()
        self._report(stats)
        return stats

    @staticmethod
    def _report(st: Stats) -> None:
        log.info("---- Summary ----")
        log.info(
            "sent=%d failed=%d already_sent=%d invalid=%d ignored=%d duplicate=%d",
            st.sent,
            st.failed,
            st.skipped_sent,
            st.invalid,
            st.ignored,
            st.duplicate,
        )
        for idx, email, err in st.failures:
            log.info("FAILED [%s] %s -> %s", idx, email, err)

    # -- helpers for CLI ------------------------------------------------------ #
    def preview(self, n: int, out_dir: str = "./preview") -> None:
        self.repo.load()
        Path(out_dir).mkdir(exist_ok=True)
        for r in self.repo.recipients()[:n]:
            mail = self.templates.render(r)
            f = (
                Path(out_dir)
                / f"{r.index}_{re.sub(r'[^a-z0-9]+', '_', r.email.lower())}.html"
            )
            f.write_text(
                f"<!-- Subject: {mail.subject} -->\n{mail.html}", encoding="utf-8"
            )
            log.info("Preview written: %s", f)

    def send_test(self, to: str) -> bool:
        if self.repo.path.exists():
            self.repo.load()
        self._log_attachments()
        recipients = self.repo.recipients() if self.repo.rows else []
        sample = next(
            (r for r in recipients if EMAIL_RE.match(r.email)),
            Recipient(
                email=to,
                name="Test User",
                company="Test Company",
                cc="",
                requirement="",
                index=0,
                template="",
                row={},
            ),
        )
        sample = dataclasses.replace(sample, email=to)
        mail = self.templates.render(sample)
        mail.subject = "[TEST] " + mail.subject
        self.sender.open()
        try:
            via = self.sender.send(to, mail, self.attachments, [])
            log.info("Test mail sent to %s via %s", to, via)
            return True
        except SendError as exc:
            log.error("Test failed: %s", exc)
            return False
        finally:
            self.sender.close()


# --------------------------------------------------------------------------- #
# CLI
# --------------------------------------------------------------------------- #


def setup_logging(log_file: str) -> None:
    fmt = logging.Formatter("%(asctime)s %(levelname)-7s %(message)s", "%H:%M:%S")
    root = logging.getLogger("mailer")
    root.setLevel(logging.INFO)
    root.handlers.clear()
    sh = logging.StreamHandler()
    sh.setFormatter(fmt)
    root.addHandler(sh)
    if log_file:
        fh = logging.FileHandler(log_file, encoding="utf-8")
        fh.setFormatter(fmt)
        root.addHandler(fh)


def parse_args(argv=None):
    p = argparse.ArgumentParser(description="Bulk application mail sender (API + SMTP)")
    p.add_argument("--config", default="config.json", help="path to config JSON")
    p.add_argument("--env-file", default=".env", help="path to .env secrets file")
    p.add_argument(
        "--init", action="store_true", help="write config.json and templates/ then exit"
    )
    p.add_argument(
        "--status", action="store_true", help="show config, .env, CSV, and resume status"
    )
    p.add_argument("--mode", choices=sorted(SENDERS), help="override transport")
    p.add_argument("--fallback", choices=sorted(SENDERS), help="fallback transport")
    p.add_argument("--csv", help="override CSV path")
    p.add_argument(
        "--attach",
        action="append",
        metavar="PATH",
        help="attach file or directory (SMTP); repeatable, overrides config/env",
    )
    p.add_argument(
        "--no-attach", action="store_true", help="send without any file attachments"
    )
    p.add_argument("--start", type=int, help="start Index (inclusive)")
    p.add_argument("--count", type=int, help="max mails this run")
    p.add_argument(
        "--dry-run", action="store_true", help="render only; no send, no CSV changes"
    )
    p.add_argument(
        "--preview", type=int, metavar="N", help="write N rendered HTML previews"
    )
    p.add_argument(
        "--test-to", metavar="EMAIL", help="send one sample mail to this address"
    )
    p.add_argument(
        "--include-sent", action="store_true", help="also mail rows already marked sent"
    )
    return p.parse_args(argv)


def print_status(cfg: AppConfig, env_loaded: Optional[Path]) -> int:
    pw_env = cfg.smtp.password_env or "SMTP_PASSWORD"
    pw_val = os.environ.get(pw_env, "").strip()
    pw_ok = bool(pw_val and not pw_val.startswith("your-"))

    print("== Mailer Status ==")
    print(f"Env file    : {env_loaded if env_loaded else 'not found (.env)'}")
    print(f"Mode        : {cfg.mode}" + (f" (fallback: {cfg.fallback_mode})" if cfg.fallback_mode else ""))
    print(f"SMTP host   : {cfg.smtp.host}:{cfg.smtp.port} ({cfg.smtp.security})")
    print(f"SMTP user   : {cfg.smtp.username or '<unset: set SMTP_USERNAME in .env>'}")
    print(f"SMTP pass   : {'set' if pw_ok else f'<unset: set {pw_env} in .env>'}")
    print(f"From        : {cfg.smtp.from_name or '-'} <{cfg.smtp.from_email or cfg.smtp.username or '-'}>")
    print(f"CSV path    : {cfg.csv.path} ({'exists' if Path(cfg.csv.path).is_file() else 'MISSING'})")

    campaign = Campaign(cfg, dry_run=True)
    if campaign.attachments:
        att_str = ", ".join(
            f"{p} ({p.stat().st_size / 1024:.1f} KB)" for p in campaign.attachments
        )
    else:
        att_str = "<none>"
    print(f"Attachments : {att_str}")

    if Path(cfg.csv.path).is_file():
        campaign.repo.load()
        recipients = campaign.repo.recipients()
        sent_today = campaign.repo.sent_today()
        ever_sent = sum(1 for r in recipients if campaign.repo.ever_sent(r))
        print(
            f"CSV stats   : total={len(recipients)} ever_sent={ever_sent} "
            f"remaining={len(recipients) - ever_sent} sent_today={sent_today}/{cfg.send.daily_limit}"
        )
    return 0


def main(argv=None) -> int:
    args = parse_args(argv)
    if args.init:
        base_cfg = AppConfig()
        if not Path(args.config).exists():
            base_cfg.dump(args.config)
        TemplateEngine(base_cfg.template).write_defaults()
        print(
            f"Wrote {args.config} and {base_cfg.template.directory}/ (existing files untouched)"
        )
        return 0

    env_loaded = load_env_file(args.env_file)
    cfg = AppConfig.load(args.config)
    if args.mode:
        cfg.mode = args.mode
    if args.fallback:
        cfg.fallback_mode = args.fallback
    if args.csv:
        cfg.csv.path = args.csv
    if args.no_attach:
        cfg.template.attachments = []
    elif args.attach:
        cfg.template.attachments = args.attach
    if args.include_sent:
        cfg.send.include_sent = True

    if args.status:
        setup_logging("")
        return print_status(cfg, env_loaded)

    setup_logging(cfg.log_file)
    if env_loaded:
        log.info("Loaded environment from %s", env_loaded)

    try:
        campaign = Campaign(cfg, dry_run=args.dry_run or bool(args.preview))
        if args.preview:
            campaign.preview(args.preview)
            return 0
        if args.test_to:
            campaign = Campaign(cfg)
            return 0 if campaign.send_test(args.test_to) else 1
        stats = campaign.run(args.start, args.count)
    except SendError as exc:
        log.critical("Aborting: %s", exc)
        return 1
    return 1 if stats.failed else 0


if __name__ == "__main__":
    sys.exit(main())
