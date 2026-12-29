from uuid import uuid4
from psycopg.types.json import Jsonb
from foundation import connect


def one(query, params=()):
    with connect() as db:
        return db.execute(query, params).fetchone()


def many(query, params):
    with connect() as db:
        return db.execute(query, params).fetchall()


def register(email, digest, onboarding=None):
    uid = str(uuid4())
    with connect() as db:
        user = db.execute("INSERT INTO users VALUES (%s,%s,%s) RETURNING id,email",
                          (uid, email, digest)).fetchone()
        if onboarding is not None:
            db.execute("INSERT INTO profiles VALUES (%s,%s,1)",
                       (uid, Jsonb({**onboarding, "user_id": uid})))
        return user


def user(email):
    return one("SELECT * FROM users WHERE email=%s", (email,))


def save_profile(profile):
    body = Jsonb(profile.model_dump())
    return one(
        """INSERT INTO profiles VALUES (%s,%s,1) ON CONFLICT(user_id) DO UPDATE SET
        version=profiles.version+(profiles.profile<>excluded.profile)::int, profile=excluded.profile
        RETURNING profile,version""",
        (profile.user_id, body),
    )


def profile(uid):
    return one("SELECT profile,version FROM profiles WHERE user_id=%s", (uid,))


def add_version(uid, body, idea_id=None):
    with connect() as db:
        if idea_id is None:
            idea_id = str(uuid4())
            db.execute("INSERT INTO ideas(id,user_id) VALUES(%s,%s)", (idea_id, uid))
        if not db.execute(
            "SELECT id FROM ideas WHERE id=%s AND user_id=%s FOR UPDATE", (idea_id, uid)
        ).fetchone():
            return None
        return db.execute(
            """INSERT INTO idea_versions SELECT %s,coalesce(max(version),0)+1,%s
            FROM idea_versions WHERE idea_id=%s RETURNING *""",
            (idea_id, Jsonb(body), idea_id),
        ).fetchone()


def history(uid, idea_id=None):
    return many(
        """SELECT v.*, i.created_at, r.updated_at AS decision_at, r.state AS run_state,
        r.state_json->'results' AS evidence, r.state_json->'cache_checks' AS cache_checks,
        coalesce((SELECT jsonb_agg(w.body ORDER BY w.run_id)
        FROM verdicts w WHERE (w.idea_id,w.version)=(v.idea_id,v.version)), '[]') AS verdicts
        FROM idea_versions v JOIN ideas i ON i.id=v.idea_id
        LEFT JOIN runs r ON r.run_id=v.body->>'run_id' AND r.idea_id=v.idea_id
            AND r.user_id=i.user_id
        WHERE i.user_id=%s
        AND (%s::text IS NULL OR i.id=%s) ORDER BY i.created_at DESC,v.version DESC""",
        (uid, idea_id, idea_id),
    )


def save_run(run_id, body):
    return one(
        """INSERT INTO runs(run_id,user_id,idea_id,mode,state,state_json,budget_json)
        SELECT %s,%s,%s,%s,%s,%s,%s WHERE %s::text IS NULL OR EXISTS
        (SELECT 1 FROM ideas WHERE id=%s AND user_id=%s)
        ON CONFLICT(run_id) DO UPDATE SET state=excluded.state,state_json=excluded.state_json,
        idea_id=coalesce(runs.idea_id,excluded.idea_id),budget_json=excluded.budget_json,updated_at=now()
        WHERE runs.user_id=excluded.user_id AND runs.mode=excluded.mode
        AND (runs.idea_id IS NULL OR runs.idea_id=excluded.idea_id) RETURNING *""",
        (
            run_id,
            body.user_id,
            body.idea_id,
            body.mode,
            body.state,
            Jsonb(body.state_json),
            Jsonb(body.budget_json),
            body.idea_id,
            body.idea_id,
            body.user_id,
        ),
    )


def verdict(v, challenged=None):
    with connect() as db:
        if challenged is not None:
            # Lock before writing the verdict so concurrent objections cannot overwrite one another.
            row = db.execute(
                "SELECT state_json FROM runs WHERE run_id=%s AND idea_id=%s AND state='done' FOR UPDATE",
                (v.run_id, v.idea_id),
            ).fetchone()
            if not row:
                return None
            state = row["state_json"]
            old = state["evaluation"].get("accepted_objections", [])
            if challenged[:-1] != old or state["version"] != v.version:
                return None
            state["evaluation"]["accepted_objections"] = challenged
            state["verdict"] = v.model_dump(mode="json")
            db.execute("UPDATE runs SET state_json=%s, updated_at=now() WHERE run_id=%s",
                       (Jsonb(state), v.run_id))
        row = db.execute(
            """INSERT INTO verdicts SELECT run_id,idea_id,%s,%s,%s,%s,%s FROM runs
            WHERE run_id=%s AND idea_id=%s ON CONFLICT(run_id) DO UPDATE SET body=excluded.body,
            version=excluded.version,versions=excluded.versions,gates=excluded.gates,
            missing_evidence=excluded.missing_evidence RETURNING run_id""",
            (
                v.version,
                Jsonb(v.model_dump()),
                Jsonb(v.versions.model_dump()),
                Jsonb(v.model_dump()["gates"]),
                Jsonb(v.missing_evidence),
                v.run_id,
                v.idea_id,
            ),
        ).fetchone()
        if row:
            for score in v.scores:
                db.execute(
                    """INSERT INTO dimension_scores VALUES (%s,%s,%s,%s,%s,%s,%s)
                    ON CONFLICT(run_id,dimension) DO UPDATE SET abstained=excluded.abstained,
                    features=excluded.features,rubric_version=excluded.rubric_version,model=excluded.model,body=excluded.body""",
                    (
                        v.run_id,
                        score.dimension,
                        score.abstained,
                        Jsonb(score.features),
                        score.rubric_version,
                        score.model,
                        Jsonb(score.model_dump()),
                    ),
                )
        return state if challenged is not None else row


def reserve_scenario(uid, idea, state):
    """Reserve the version and its resumable workflow in the same transaction."""
    with connect() as db:
        if not db.execute("SELECT id FROM ideas WHERE id=%s AND user_id=%s FOR UPDATE",
                          (idea, uid)).fetchone():
            return None
        existing = db.execute("SELECT state_json FROM runs WHERE run_id=%s AND user_id=%s AND idea_id=%s",
                              (state["run_id"], uid, idea)).fetchone()
        if existing:
            return {"created": False, "run": existing["state_json"]}
        latest = db.execute(
            "SELECT version, body FROM idea_versions WHERE idea_id=%s ORDER BY version DESC LIMIT 1",
            (idea,),
        ).fetchone()
        if not latest or latest["body"].get("run_id") != state["source_run_id"]:
            return None
        state["version"] = latest["version"] + 1
        body = {"name": state["idea"][:120], "description": state["idea"], "run_id": state["run_id"]}
        db.execute("INSERT INTO idea_versions VALUES (%s,%s,%s)",
                   (idea, state["version"], Jsonb(body)))
        db.execute("""INSERT INTO runs(run_id,user_id,idea_id,mode,state,state_json,budget_json)
                      VALUES (%s,%s,%s,'validate','running',%s,%s)""",
                   (state["run_id"], uid, idea, Jsonb(state), Jsonb(state["budget"])))
        return {"created": True, "run": state}


def approval(run_id, reason):
    return one(
        "INSERT INTO approvals(id,run_id,reason) VALUES (%s,%s,%s) RETURNING *",
        (str(uuid4()), run_id, reason),
    )


def decide(aid, decision):
    return one(
        "UPDATE approvals SET decision=%s WHERE id=%s AND (decision IS NULL OR decision=%s) RETURNING *",
        (decision, aid, decision),
    )


def get_run(run_id):
    return one("SELECT * FROM runs WHERE run_id=%s", (run_id,))


def get_approvals(run_id):
    return many("SELECT * FROM approvals WHERE run_id=%s ORDER BY id", (run_id,))


def get_verdict(run_id):
    row = one("SELECT body FROM verdicts WHERE run_id=%s", (run_id,))
    return row["body"] if row else None
