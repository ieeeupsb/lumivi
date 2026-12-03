import csv
import json
import os
import subprocess
import tempfile
from pathlib import Path


CSV_PATH = Path("issues.csv")
PROJECT_OWNER = "ieeeupsb"
PROJECT_NUMBER = "27"


def run(args, *, env=None):
    return subprocess.run(
        args,
        check=True,
        text=True,
        capture_output=True,
        env=env,
    ).stdout.strip()


project_token = os.environ.get("PROJECTS_TOKEN", "")
if not project_token:
    raise RuntimeError("Falta configurar el secret PROJECTS_TOKEN.")

with CSV_PATH.open(newline="", encoding="utf-8-sig") as file:
    reader = csv.DictReader(file)
    required = {"title", "body", "assignees", "labels"}
    if not reader.fieldnames or not required.issubset(reader.fieldnames):
        raise ValueError(f"El CSV debe incluir estas columnas: {sorted(required)}")

    rows = list(reader)

seen_titles = set()
for line, row in enumerate(rows, start=2):
    title = (row.get("title") or "").strip()
    if not title:
        raise ValueError(f"Falta el título en la fila {line}.")
    if title in seen_titles:
        raise ValueError(f"Título repetido en el CSV: {title}")
    seen_titles.add(title)
    row["title"] = title

repo = os.environ["GITHUB_REPOSITORY"]
pages = json.loads(
    run([
        "gh", "api", "--paginate", "--slurp",
        f"repos/{repo}/issues?state=all&per_page=100",
    ])
)
existing_titles = {
    issue["title"]
    for page in pages
    for issue in page
    if "pull_request" not in issue
}

for row in rows:
    title = row["title"]
    if title in existing_titles:
        print(f"Se omite; ya existe una issue con ese título: {title}")
        continue

    command = ["gh", "issue", "create", "--title", title, "--body", row.get("body") or ""]
    for assignee in (row.get("assignees") or "").split(";"):
        if assignee.strip():
            command.extend(["--assignee", assignee.strip()])
    for label in (row.get("labels") or "").split(";"):
        if label.strip():
            command.extend(["--label", label.strip()])

    issue_url = run(command)
    print(f"Issue creada: {issue_url}")
    existing_titles.add(title)

    project_env = os.environ.copy()
    project_env["GH_TOKEN"] = project_token
    run([
        "gh", "project", "item-add", PROJECT_NUMBER,
        "--owner", PROJECT_OWNER,
        "--url", issue_url,
    ], env=project_env)
    print(f"Añadida al Project {PROJECT_NUMBER}: {issue_url}")
