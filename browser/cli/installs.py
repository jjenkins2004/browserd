"""What each installer put where, for browserd uninstall to take away. Never the records folder, a profile's Chrome
folder, or an agent's own registration of browserd."""

import os
import shutil
import subprocess
from dataclasses import dataclass, field

from .. import system


@dataclass
class Install:
    by: str  # "Homebrew", "install.sh" or "install.ps1"
    folder: str  # removed whole
    commands: list[str] = field(default_factory=list)  # symlinks to the browserd command, outside folder
    path_entry: str | None = None  # a folder on the user's PATH that holds browserd's command alone
    brew: str | None = None  # Homebrew's brew, which removes its own

    def removes(self):
        lines = ["%s (browserd's code, put there by %s)" % (self.folder, self.by)]
        lines += ["%s (the browserd command)" % command for command in self.commands]
        if self.path_entry:
            lines.append("%s from your PATH" % self.path_entry)
        return lines


def find(root):
    # As paths finds a checkout: a folder in a clone, a file in a worktree.
    if os.path.exists(os.path.join(root, ".git")):
        raise SystemExit("this browserd is a git checkout, not an install: run browserd stop, then delete %s yourself"
                         % root)
    keg = os.path.dirname(root)
    cellar = os.path.dirname(os.path.dirname(keg))
    if os.path.basename(root) == "libexec" and os.path.basename(cellar) == "Cellar":
        # <prefix>/Cellar/browserd/<version>/libexec
        brew = os.path.join(os.path.dirname(cellar), "bin", "brew")
        return Install("Homebrew", keg, brew=brew if os.path.exists(brew) else shutil.which("brew"))
    if os.path.isfile(os.path.join(keg, "bin", "browserd.cmd")):
        # %LOCALAPPDATA%\Programs\browserd\<version>, beside bin\browserd.cmd, the shim on the user's PATH
        return Install("install.ps1", keg, path_entry=os.path.join(keg, "bin"))
    if os.path.basename(root) == "app":
        # <prefix>/app, the prefix ~/.local/share/browserd unless BROWSERD_PREFIX named another. The prefix goes too
        # only when it holds nothing else: one the user named may hold their own files.
        folder = keg if os.listdir(keg) == ["app"] else root
        return Install("install.sh", folder, commands=_links_to(os.path.join(root, "browserd")))
    raise SystemExit("%s is no folder an installer makes; run browserd stop, then delete it yourself" % root)


def _links_to(target):
    # install.sh puts the link in ~/.local/bin, on the PATH or not, unless BROWSERD_BIN named another folder.
    folders = os.environ.get("PATH", "").split(os.pathsep) + [os.path.expanduser("~/.local/bin")]
    links = dict.fromkeys(os.path.abspath(os.path.join(folder, "browserd")) for folder in folders)
    return [link for link in links if os.path.islink(link) and os.path.realpath(link) == os.path.realpath(target)]


def remove(install):
    # The caller stops the server first: it runs from the folder removed here.
    if install.by == "Homebrew":
        if not install.brew or subprocess.run([install.brew, "uninstall", "browserd"]).returncode:
            raise SystemExit("brew uninstall browserd did not finish; run it yourself")
        return ["removed Homebrew's browserd"]
    said = []
    for command in install.commands:
        os.remove(command)
        said.append("removed %s" % command)
    if install.path_entry:
        try:
            if system.drop_from_user_path(install.path_entry):
                said.append("took %s off your PATH; terminals opened from now on go without it" % install.path_entry)
        except system.Unanswered as exc:
            said.append("could not take %s off your PATH (%s); remove it yourself" % (install.path_entry, exc))
    try:
        gone = system.remove_own_folder(install.folder)
    except (OSError, system.Unanswered) as exc:
        raise SystemExit("\n".join(said + ["could not remove %s (%s); delete it yourself" % (install.folder, exc)]))
    return said + ["removed %s" % install.folder if gone else "%s goes once this command has exited" % install.folder]

