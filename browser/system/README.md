# browser/system

## Module TL;DR

Everything browserd asks of the operating system, behind one set of names, so the rest of browserd is the same on
macOS and Windows. `../README.md`'s Gotchas bind this folder too: read it first.

## Directory Layout

    system/
      __init__.py           Unanswered; picks this OS's module
      macos.py, windows.py  each gives every name listed below

## Core Abstractions & Shared Pieces

Every name the rest of browserd uses:

    NAME                the OS, as a sentence names it: "macOS" or "Windows"
    CHROME              Chrome's binary; a profile's Chrome is a process of it
    CHROME_FLAGS        switches every profile's Chrome starts with on this OS, besides launch's own, the one that
                        starts it with no window among them
    BACKGROUND_WINDOWS  whether opens.window asks for its new window in the background
    CHROME_DATA         the folder holding Chrome's own folder, and each profile's Chrome-<name> folder beside it
    DATA                where an installed browserd keeps its records; a git checkout keeps them in .run
    DESKTOP             the user's Desktop folder
    EXTRA_ROOTS         folders chrome-devtools-mcp's file tools may touch besides DESKTOP, browserd's own and the
                        temporary folder
    COMMAND_KEY         the key a shortcut is held with, as press_key names it: "Meta" or "Control"
    REUSE_ADDRESS       whether a listening server sets SO_REUSEADDR: on Windows that would let a second server bind
                        the same port beside the first

    command(pid)          the command line a process was started with, or "" once it has exited
    switches(pid)         the switches of that command line, as Chrome reads them: {name: value}
    listeners(port)       the pids listening on a TCP port, on any address, sorted
    chrome_owner(folder)  the pid of the Chrome that has a --user-data-dir open, or None
    launch_chrome(args)   start Chrome with args, off the user's focus; a Popen, or None where the OS gives none
    kill_chrome(pid)      stop a Chrome that never answered
    front()               the pid of the app the user's focus is in, or None
    bring(pid)            bring an app to the front, and return whether the OS let it
    happened(pid, since)  what an app's windows did since a time.monotonic(), oldest first: (kind, window, the pid
                          that had the focus before a "front"), kind "front" (took the focus), "restored"
                          (un-minimized) or "shown" (a new window). The first call starts the OS's record; [] where
                          the OS keeps none
    minimize(window)      minimize a window happened said was restored; nothing where the OS keeps no record
    lock(handle)          hold an exclusive lock on an open file until it is closed, waiting for it
    spawn_detached(argv, **popen)     a Popen of a process that runs on past this one, with no window of its own
    hidden()                          Popen arguments that give a helper process no window of its own
    remove_own_folder(folder)         remove the folder this browserd runs from; True once gone, False when it goes
                                      after this process exits
    drop_from_user_path(folder)       take a folder off the user's PATH, and return whether it was on it
    ansi(stream)                      whether a terminal stream shows ANSI colors, turning them on where the OS needs it
    listen_for_stop(run, on_request)  call on_request("stop" or "restart") when browserd stop or restart asks the
                                      server whose records folder is run
    request_stop(pid, run, restart)   ask the server that is pid, whose records folder is run, to stop, or restart
    quit_hint(pid)                    how the user quits a Chrome by pid, for an error message
    remote_path(path)                 whether a path names another machine (a network share), which is never opened
    python_problem()                  why this Python cannot run browserd, or None
    bind_exclusive(sock)              set up a listening socket, before its bind, so no other socket shares its port

What each OS does, for the main names:

| Name | macOS | Windows |
|---|---|---|
| `CHROME` | `/Applications/Google Chrome.app/Contents/MacOS/Google Chrome` | `BROWSERD_CHROME`, else App Paths, else Program Files or `%LOCALAPPDATA%` |
| `CHROME_DATA` | `~/Library/Application Support/Google` | `%LOCALAPPDATA%\Google` |
| `DATA` | `~/Library/Application Support/browserd` | `%LOCALAPPDATA%\browserd` |
| `chrome_owner` | `SingletonLock`'s pid, if `ps` shows it running Chrome's binary | the `Chrome_MessageWindow` titled with the folder, if its process runs Chrome's image and names no `--type` |
| `listeners` | `lsof` | the TCP table (`GetExtendedTcpTable`), IPv4 and IPv6 |
| `command`, `switches` | `ps` (words joined by spaces) | `NtQueryInformationProcess`, split by `CommandLineToArgvW` |
| `launch_chrome` | `open -gna` | the binary, detached; its windows shown minimized without the focus (`SW_SHOWMINNOACTIVE`) |
| `front`, `bring` | `lsappinfo`; AppKit through `osascript` | the foreground window; `SetForegroundWindow`, shared input, `SwitchToThisWindow` |
| `happened`, `minimize` | nothing kept | WinEvent hooks: the focus taken, a window un-minimized or shown; `ShowWindow` |
| `listen_for_stop`, `request_stop` | SIGTERM and SIGHUP | two named events, named after the server's records folder |
| `remove_own_folder` | at once | by a process of its own, once browserd has exited |
| `COMMAND_KEY` (select all) | Meta (Command) | Control |

## Agent Gotchas & Invariants (⚠️)

- **Nothing else in `browser/` runs an OS tool or calls an OS API**, but `installs.remove`, which runs `brew`, and
  the two that end a process they spawned: `browserd start` a server that never answered, `Devtools.close` a
  chrome-devtools-mcp that would not exit.
- **A new name goes in the list above, in both modules, and in each one's `__all__`**: a name missing on one OS
  fails only when it runs there.
- **A function that cannot get the OS's answer raises `Unanswered`**, with a line saying what could not run, never to be
  read as "nothing there"; `front` and `bring` answer None and False instead.
- **A profile's Chrome is whoever holds its folder, as Chrome itself tells** (`chrome_owner`), never a command line
  alone: argv[0] can be set to anything.
- **On Windows a profile's folder is always given in one spelling, long and resolved.** Chrome's message window is
  titled with the folder as it was spelled at launch, so another spelling (an 8.3 name, a link), though not another
  case, finds no owner, and a second Chrome given another spelling of a folder one holds exits 21 (`launch.IN_USE`).
  `CHROME_DATA` is resolved and every profile's folder sits in it; the checks' throwaway Chrome resolves its own.
- **A path from a user or an agent goes through `remote_path` before anything opens it**: on Windows, opening or even
  resolving `\\host\share` sends the user's credentials to that host.
- **On Windows, Chrome's `lockfile` in a profile's folder is never opened**: an open as a Chrome starts makes that
  Chrome fail.
