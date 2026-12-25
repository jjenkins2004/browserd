"""Which runs go side by side: each starts once a slot is free and no run under way clashes with it. A run is any object
with domains, a Domains, and run(), which does the whole run and returns its line for the log."""
import concurrent.futures
import typing


class Domains(typing.NamedTuple):
    pages: set[str]
    seen: set[str]

    def clash(self, other):
        # Runs side by side in one Chrome share cookies and storage, which matters only for a site that one of them
        # opens in a tab.
        return bool(self.pages & other.seen or other.pages & self.seen)


def run_pass(runs, width):
    waiting, under_way = list(runs), {}
    with concurrent.futures.ThreadPoolExecutor(width) as pool:
        while waiting or under_way:
            for run in list(waiting):
                if len(under_way) < width and not any(run.domains.clash(other.domains) for other in under_way.values()):
                    waiting.remove(run)
                    under_way[pool.submit(run.run)] = run
            for done in concurrent.futures.wait(under_way, return_when=concurrent.futures.FIRST_COMPLETED).done:
                del under_way[done]
                yield done.result()
