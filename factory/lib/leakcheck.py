"""The leak check shared by gate, job, leak-push and preflight: does a text copy the private brain?

A text leaks when it holds a run of config.json `brain.leak_words` consecutive words that also
appears in a text file that `brain.rules`, `brain.index`, `brain.context` or `brain.leak_extra` matches under
`brain.path`, not in every text file there. Words are split on whitespace and compared by their letters
and digits only, so case, punctuation, markdown marks and line breaks don't hide a copy. Two words
joined by punctuation with no space count as one word. A run is let through when the base branch's
tracked files already hold it, or when it holds a phrase in `brain.leak_allow`. With no brain set,
`load` and `check` return None and the callers do nothing. Everything is read from local state.
"""

import subprocess
from pathlib import Path


class LeakCheckError(Exception):
    pass


class GitFailed(LeakCheckError):
    """A git call failed, so no text was judged. Any other LeakCheckError is a brain that can't be loaded."""


def normalize(text):
    """The words of a text: lowercased, split on whitespace, only letters and digits kept, empty words dropped."""
    words = ("".join(filter(str.isalnum, word)) for word in text.lower().split())
    return [word for word in words if word]


def read_text(data):
    """The text of file bytes, or None when they are not UTF-8 text."""
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        return None
    return None if "\0" in text else text


def runs_of(words, n):
    for i in range(len(words) - n + 1):
        yield i, " ".join(words[i:i + n])


def scan_files(root, block):
    """The scan set: regular files under root that a glob in rules, context or leak_extra, or the index path, matches.

    A match that resolves outside root (a symlink out, a `..` or absolute glob) is left out, and so is
    anything under `.git/`. A glob Path.glob rejects adds nothing.
    """
    top = root.resolve()
    found = set()
    for pattern in [*block["rules"], block["index"], *block["context"], *block.get("leak_extra", [])]:
        try:
            matches = list(root.glob(pattern))
        except (NotImplementedError, ValueError):
            continue
        for path in matches:
            if path.is_file() and path.resolve().is_relative_to(top) and ".git" not in path.relative_to(root).parts:
                found.add(path)
    return sorted(found)


class Brain:
    def __init__(self, root, n, allow, files):
        self.root, self.n = root, n
        self.allow = [p for p in (normalize(a) for a in allow) if p]
        self.file_count = len(files)
        self.runs = {}  # run -> the brain file (relative path) it first appears in
        for path in files:
            try:
                text = read_text(path.read_bytes())
            except OSError:
                continue
            if text is not None:
                rel = path.relative_to(root).as_posix()
                for _, run in runs_of(normalize(text), n):
                    self.runs.setdefault(run, rel)

    def allowed(self, run):
        words = run.split()
        return any(words[i:i + len(p)] == p for p in self.allow for i in range(len(words) - len(p) + 1))

    def matches(self, text, in_base=frozenset()):
        """(brain file, run) for the first leaking run per brain file in the text."""
        found = {}
        for _, run in runs_of(normalize(text), self.n):
            rel = self.runs.get(run)
            if rel and rel not in found and run not in in_base and not self.allowed(run):
                found[rel] = run
        return sorted(found.items())

    def base_runs(self, repo, base):
        """The brain runs that tracked files on origin/<base> already hold."""
        return {run for _, _, run in self._scan_base(repo, base, lines=False)}

    def base_findings(self, repo, base):
        """(tracked file, line number, brain file, run) for each leaking run in origin/<base>'s files."""
        return [(path, line, self.runs[run], run) for path, line, run in self._scan_base(repo, base, lines=True)
                if not self.allowed(run)]

    def _scan_base(self, repo, base, lines):
        seen = set()
        for path, text in tracked_texts(repo, base):
            numbered = [(n, w) for n, row in enumerate(text.splitlines(), 1) for w in normalize(row)]
            words = [w for _, w in numbered]
            for i, run in runs_of(words, self.n):
                key = (path, numbered[i][0], run) if lines else run
                if run in self.runs and key not in seen:
                    seen.add(key)
                    yield (path, numbered[i][0], run)


def load(config):
    """The Brain for config.json's `brain` block, or None when no brain is set. A path that isn't a directory, or a malformed rules, index, context or leak_extra, raises."""
    block = config.get("brain")
    if not isinstance(block, dict) or not isinstance(block.get("path"), str):
        return None
    root = Path(block["path"]).expanduser()
    if not root.is_dir():
        raise LeakCheckError(f"brain.path is set but {root} is not a directory, so the leak check can't run")
    for key in ("rules", "context") + (("leak_extra",) if "leak_extra" in block else ()):
        globs = block.get(key)
        if not isinstance(globs, list) or not all(isinstance(g, str) for g in globs):
            raise LeakCheckError(f"brain.{key} must be a list of globs, so the leak check can't run")
    if not isinstance(block.get("index"), str):
        raise LeakCheckError("brain.index must be a path string, so the leak check can't run")
    return Brain(root, block["leak_words"], block.get("leak_allow", []), scan_files(root, block))


def check(config, repo, base, texts):
    """(name, brain file, run) for each copy of the brain in texts, or None with no brain set.
    texts maps a name to a text, or to a function that returns it. The functions are called only once the
    brain and the base's runs are read, and every text is read before any is matched."""
    brain = load(config)
    if not brain:
        return None
    in_base = brain.base_runs(repo, base)
    read = {name: text() if callable(text) else text for name, text in texts.items()}
    return [(name, rel, run) for name, text in read.items() for rel, run in brain.matches(text, in_base)]


def git_text(repo, *args):
    res = subprocess.run(["git", *args], cwd=repo, capture_output=True, text=True, errors="replace")
    if res.returncode != 0:
        raise GitFailed(f"`git {args[0]}` failed: {res.stderr.strip()}")
    return res.stdout


def added_lines(repo, base, commit):
    """The lines commit adds against origin/<base>, joined; removed and context lines don't count."""
    added, in_hunk = [], False
    for line in git_text(repo, "diff", "--unified=0", "--no-color", "--no-ext-diff",
                         f"origin/{base}...{commit}").splitlines():
        if line.startswith("@@"):
            in_hunk = True
        elif line.startswith("diff --git "):
            in_hunk = False
        elif in_hunk and line.startswith("+"):
            added.append(line[1:])
    return "\n".join(added)


def commit_messages(repo, base, commit):
    """The messages of the commits up to commit that origin/<base> lacks."""
    return git_text(repo, "log", f"origin/{base}..{commit}", "--format=%B")


def git_bytes(repo, *args, stdin=None):
    res = subprocess.run(["git", *args], cwd=repo, input=stdin, capture_output=True)
    if res.returncode != 0:
        raise GitFailed(f"`git {' '.join(args)}` failed: {res.stderr.decode(errors='replace').strip()}")
    return res.stdout


def tracked_texts(repo, base):
    """(path, text) of each UTF-8 text file tracked on origin/<base>, read from git, not the working tree."""
    listing = git_bytes(repo, "ls-tree", "-r", "-z", f"origin/{base}")
    entries = []
    for entry in listing.split(b"\0"):
        meta, _, path = entry.partition(b"\t")
        mode, kind, sha = (meta.split() + [b"", b"", b""])[:3]
        if kind == b"blob" and mode != b"120000":
            entries.append((path.decode("utf-8", errors="replace"), sha))
    if not entries:
        return
    out = git_bytes(repo, "cat-file", "--batch", stdin=b"".join(sha + b"\n" for _, sha in entries))
    pos = 0
    for path, _ in entries:
        end = out.index(b"\n", pos)
        size = int(out[pos:end].split()[2])
        data = out[end + 1:end + 1 + size]
        pos = end + 1 + size + 1
        text = read_text(data)
        if text is not None:
            yield path, text
