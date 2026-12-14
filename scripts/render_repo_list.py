#!/usr/bin/env python3
"""
render_repo_list.py — ecrit dans le README la liste de tous les depots :
nature du projet, lignes de code, pull requests, commits.

    python3 scripts/render_repo_list.py

Le tableau remplace ce qui se trouve entre les marqueurs
<!-- REPO-LIST:START --> et <!-- REPO-LIST:END -->. Il reste en Markdown
plutot qu'en SVG : 200 lignes y tiennent, et les liens restent cliquables.

Confidentialite : la liste ne publie rien que collect.py n'ait deja
autorise. Un depot prive garde le nom que la liste blanche lui a laisse
(vrai nom, ou private-042), et sa description n'est jamais la sienne :
elle est deduite du stack detecte (statslib.repo_kind), donc vague par
construction.
"""
import json, os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from statslib import repo_kind

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.environ.get("PROFILE_DATA") or os.path.join(HERE, "data", "github-profile.json")
README = os.environ.get("PROFILE_README") or os.path.join(HERE, "README.md")

START, END = "<!-- REPO-LIST:START -->", "<!-- REPO-LIST:END -->"
DESC_MAX = 90


def loc_of(r):
    """Lignes ecrites estimees, ou None si l'arbre n'a pas pu etre lu."""
    loc = r.get("loc")
    if not loc:
        return None
    return sum((loc.get("written") or {}).values())


def short(n):
    """1534 -> 1.5k ; 2480000 -> 2.5M ; None -> tiret."""
    if n is None:
        return "—"
    if n >= 1e6:
        return "%.1fM" % (n / 1e6)
    if n >= 1e4:
        return "%dk" % round(n / 1e3)
    if n >= 1e3:
        return "%.1fk" % (n / 1e3)
    return str(int(round(n)))


def num(n):
    return "—" if n is None else "{:,}".format(n).replace(",", " ")


def cell(s):
    """Texte sans retour a la ligne ni pipe : il casserait le tableau."""
    s = re.sub(r"\s+", " ", str(s)).strip().replace("|", "\\|")
    return s if len(s) <= DESC_MAX else s[:DESC_MAX - 1].rstrip() + "…"


def listed(repos, login):
    """Les depots qui ont leur place dans la liste.

    Un fork ou un depot d'organisation sans aucun commit de ma part ne dit
    rien de mon travail : il est ecarte.
    """
    out = []
    for r in repos:
        mine = r.get("is_mine", True)
        if (r.get("fork") or not mine) and not (r.get("my_commits") or 0):
            continue
        out.append(r)
    return sorted(out, key=lambda r: (-(r.get("my_commits") or 0),
                                      -(loc_of(r) or 0), r["id"]))


def describe(r):
    # Public : la description GitHub, deja visible de tous.
    # Prive : uniquement ce que le stack laisse deviner.
    if not r.get("private") and (r.get("description") or "").strip():
        return r["description"]
    return repo_kind(r)


def label(r, login):
    rid = r["id"]
    if rid.startswith("private-"):
        return "`%s` \U0001F512" % rid
    owner, _, name = rid.partition("/")
    shown = name if owner.lower() == login.lower() else rid
    if r.get("private"):
        return "**%s** \U0001F512" % shown
    return "[**%s**](https://github.com/%s)" % (shown, rid)


def table(d):
    login = d["account"]["login"]
    rows = listed(d["repos"], login)
    n_priv = sum(1 for r in rows if r.get("private"))
    tot_loc = sum(loc_of(r) or 0 for r in rows)
    has_pr = any("pull_requests" in r for r in rows)
    tot_pr = sum(r.get("pull_requests") or 0 for r in rows) if has_pr else None
    tot_c = sum(r.get("my_commits") or 0 for r in rows)

    out = [START,
           "<details>",
           "<summary><b>All %d repositories</b> (%d public · %d private) — "
           "what each one is, lines of code, pull requests, commits</summary>"
           % (len(rows), len(rows) - n_priv, n_priv),
           "",
           "| Repository | What it is | Lines of code | PRs | My commits |",
           "|---|---|--:|--:|--:|"]
    for r in rows:
        pr = r.get("pull_requests")
        out.append("| %s | %s | %s | %s | %s |" % (
            label(r, login), cell(describe(r)), short(loc_of(r)),
            num(pr), num(r.get("my_commits") or 0)))
    out.append("| **Total** | | **%s** | **%s** | **%s** |"
               % (short(tot_loc), num(tot_pr), num(tot_c)))
    out += ["",
            "<sub>\U0001F512 private. Private repositories are described from their "
            "detected stack only — never from their README or description — "
            "and those neither ranked nor active keep an anonymous id. Lines of code "
            "are estimated from source bytes, third-party and generated code excluded. "
            "PRs count every pull request on the repository, open or closed. "
            "Updated %s.</sub>" % d["generated_at"][:10],
            "",
            "</details>",
            END]
    return "\n".join(out)


def splice(readme, block):
    i, j = readme.find(START), readme.find(END)
    if i < 0 or j < i:
        raise SystemExit("Marqueurs %s / %s absents du README." % (START, END))
    return readme[:i] + block + readme[j + len(END):]


def main():
    if not os.path.exists(DATA):
        sys.exit("Fichier introuvable : %s\nLance d'abord scripts/collect.py" % DATA)
    with open(DATA, encoding="utf-8") as f:
        d = json.load(f)
    with open(README, "rb") as f:
        raw = f.read().decode("utf-8")
    crlf = "\r\n" in raw
    new = splice(raw.replace("\r\n", "\n"), table(d))
    if crlf:
        new = new.replace("\n", "\r\n")
    with open(README, "wb") as f:
        f.write(new.encode("utf-8"))
    print("README : liste de %d depots ecrite." % len(listed(d["repos"], d["account"]["login"])))


if __name__ == "__main__":
    main()
