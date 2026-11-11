"""Create local configuration without displaying or replacing existing secrets."""
import io
import re
import secrets
from pathlib import Path

from dotenv import dotenv_values

from app.config import PROJECT_ROOT


def initialize_env(project_root: Path = PROJECT_ROOT):
    path = project_root / ".env"
    if not path.exists():
        template = (project_root / ".env.example").read_text(encoding="utf-8")
        content = re.sub(r"(?m)^JWT_SECRET=.*$", lambda _: "JWT_SECRET=" + secrets.token_urlsafe(48), template)
        # Exclusive creation prevents accidentally overwriting another setup process's file.
        try:
            with path.open("x", encoding="utf-8") as handle:
                handle.write(content)
        except FileExistsError:
            return initialize_env(project_root)
        return True
    content = path.read_text(encoding="utf-8")
    values = dotenv_values(stream=io.StringIO(content))
    template = project_root / ".env.example"
    changed = False
    if template.exists():
        defaults = dotenv_values(template)
        missing = [key for key in defaults if key not in values and key != "JWT_SECRET"]
        if missing:
            content = content.rstrip("\n") + "\n\n# Added project settings (fill credentials as needed)\n"
            content += "".join(f"{key}={defaults[key] or ''}\n" for key in missing)
            changed = True
        if values.get("CORS_ORIGINS") == '["http://localhost:3000"]':
            content = re.sub(r"(?m)^CORS_ORIGINS=.*$", lambda _: "CORS_ORIGINS=" + defaults["CORS_ORIGINS"], content)
            changed = True
    if values.get("JWT_SECRET"):
        if changed:
            path.write_text(content, encoding="utf-8")
        return changed
    assignment = "JWT_SECRET=" + secrets.token_urlsafe(48)
    pattern = r"(?m)^[ \t]*(?:export[ \t]+)?JWT_SECRET(?:[ \t]*=.*)?$"
    if re.search(pattern, content):
        content = re.sub(pattern, lambda _: assignment, content)
    else:
        content = content.rstrip("\n") + "\n" + assignment + "\n"
    path.write_text(content, encoding="utf-8")
    return True


if __name__ == "__main__":
    changed = initialize_env()
    print("Local .env created or updated; existing credentials preserved, missing JWT secret generated privately." if changed else "Local .env already configured; no values changed.")
