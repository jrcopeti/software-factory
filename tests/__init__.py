"""Clear git's repo-location variables (GIT_DIR and the rest) on import,
so no test reaches a real repository."""

import os

from tests.git_env import local_env_vars

for name in local_env_vars():
    os.environ.pop(name, None)
