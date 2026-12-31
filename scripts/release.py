"""Package only source files and checked evidence, independent of Git staging."""
from hashlib import sha256
from email.message import EmailMessage
from email.policy import SMTP
import html
import re
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

root = Path(__file__).resolve().parents[1]
out = root / "VoltGuardian-AI.zip"
patterns = [
    ".github/workflows/*.yml", ".gitignore", ".dockerignore", "Dockerfile",
    "Start-Local.cmd", "Start-VoltGuardian.cmd", "Stop-VoltGuardian.cmd", "VoltGuardian-Demo.html",
    "web/record-demo.cjs",
    "reports/incident-7.json", "Incident-Review.html",
    "compose*.yaml", "*.py", "README.md", "requirements.txt", "pytest.ini",
    "scripts/*.py", "migrations/*.sql", "docs/*.md", "tests/test_*.py",
    "web/package*.json", "web/Dockerfile", "web/.dockerignore",
    "web/tsconfig.json", "web/*.config.*", "web/app/*.tsx", "web/app/*.ts",
    "web/app/*.css", "web/app/*.svg", "web/e2e/*.ts",
    "reports/*.xml", "reports/*.txt", "reports/*.md", "reports/overview.png",
]
files = sorted({p for pattern in patterns for p in root.glob(pattern) if p.is_file()})
secrets = []
env = root / ".env"
if env.exists():
    for line in env.read_text(encoding="utf-8-sig").splitlines():
        key, _, value = line.partition("=")
        if key in {"JWT_SECRET","POSTGRES_PASSWORD"} and value:
            secrets.append(value.encode())
with ZipFile(out, "w", compression=ZIP_DEFLATED) as archive:
    for path in files:
        assert not path.is_symlink()
        data = path.read_bytes()
        if not data and path.parent.name == "reports":
            continue
        if data.startswith(b"\xff\xfe") and path.suffix == ".txt":
            data = data.decode("utf-16").encode()
            path.write_bytes(data)
        if any(s in data for s in secrets):
            raise ValueError(f"Private value found in {path.name}")
        archive.writestr("VoltGuardian-AI/" + path.relative_to(root).as_posix(), data)
with ZipFile(out) as archive:
    assert archive.testzip() is None
    print(len(archive.namelist()), "files verified")
digest = sha256(out.read_bytes()).hexdigest()
out.with_suffix(".zip.sha256").write_text(f"{digest}  {out.name}\n", encoding="ascii")
print(out.name, out.stat().st_size, "bytes", digest)

# Build a local, unsent RFC 5322 message outside the ZIP. No mail server is used.
subject, body = (root / "docs/SUBMISSION.md").read_text(encoding="utf8").split("\n", 1)
message = EmailMessage(policy=SMTP)
message["X-Unsent"] = "1"
message["Subject"] = subject.split("—", 1)[1].strip()
message.set_content(body.strip().replace("**", ""))
parts = ['<html><body style="font:15px/1.55 Arial;color:#132b38">']
table = False
for line in body.strip().splitlines():
    if line.startswith("|"):
        if not table:
            parts.append('<table style="border-collapse:collapse" cellpadding="8">')
        if not line.startswith("|---"):
            tag = "td" if table else "th"
            parts.append('<tr>' + ''.join(
                f'<{tag} style="border:1px solid #b9c8cc;text-align:left">{html.escape(val.strip())}</{tag}>'
                for val in line.strip("|").split("|")) + '</tr>')
        table = True
    else:
        if table:
            parts.append("</table>")
            table = False
        if line:
            parts.append("<p>" + re.sub(r"\*\*(.*?)\*\*", r"<strong>\1</strong>", html.escape(line)) + "</p>")
message.add_alternative("".join(parts) + "</body></html>", subtype="html")
message.add_attachment(out.read_bytes(), maintype="application", subtype="zip", filename=out.name)
(root / "VoltGuardian-Submission.eml").write_bytes(message.as_bytes())

