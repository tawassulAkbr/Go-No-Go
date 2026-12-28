from ..repositories import store


def profile(uid, body=None):
    row = store.save_profile(body) if body else store.profile(uid)
    if row:
        return {**row["profile"], "version": row["version"]}


def compare(uid, a, b, va=None, vb=None):
    def select(idea, version):
        return next((row for row in store.history(uid, idea)
                     if version is None or row["version"] == version), None)
    left, right = select(a, va), select(b, vb)
    if left and right:
        return {"a": left, "b": right}


reserve_scenario = store.reserve_scenario
add_version = store.add_version
history = store.history
save_run = store.save_run
verdict = store.verdict
approval = store.approval
decide = store.decide
get_run = store.get_run
get_approvals = store.get_approvals
get_verdict = store.get_verdict
