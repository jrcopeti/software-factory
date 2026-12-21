"""The names of git's repo-location variables (GIT_DIR and the rest), and an environment without them."""

import os
import subprocess

# git rev-parse --local-env-vars with git 2.56, for when git can't be run
LOCAL_ENV_VARS = (
    "GIT_ALTERNATE_OBJECT_DIRECTORIES", "GIT_CONFIG", "GIT_CONFIG_PARAMETERS", "GIT_CONFIG_COUNT",
    "GIT_OBJECT_DIRECTORY", "GIT_DIR", "GIT_WORK_TREE", "GIT_IMPLICIT_WORK_TREE", "GIT_GRAFT_FILE",
    "GIT_INDEX_FILE", "GIT_NO_REPLACE_OBJECTS", "GIT_REPLACE_REF_BASE", "GIT_PREFIX", "GIT_SHALLOW_FILE",
    "GIT_COMMON_DIR",
)


def local_env_vars():
    """The names git itself lists, or LOCAL_ENV_VARS when git fails or lists none."""
    try:
        result = subprocess.run(["git", "rev-parse", "--local-env-vars"], capture_output=True, text=True)
    except OSError:
        return LOCAL_ENV_VARS
    names = result.stdout.split()
    return names if result.returncode == 0 and names else LOCAL_ENV_VARS


def clean_env(**extra):
    """A copy of os.environ without git's repo-location variables, updated with `extra`."""
    names = set(local_env_vars())
    env = {key: value for key, value in os.environ.items() if key not in names}
    env.update(extra)
    return env
