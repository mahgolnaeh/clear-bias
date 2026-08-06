"""ExperimentConfiguration load and lock.

An ExperimentConfiguration may be edited until it is referenced by its
first AIAssessmentRun. After that it is immutable: any change to the
method, components, model, parameters, or prompt version requires a new
configuration name/version pair.
"""

import datetime
import json
import pathlib

import yaml


def load_configuration_file(path):
    return yaml.safe_load(pathlib.Path(path).read_text(encoding="utf-8"))


def get_or_create_configuration(conn, config):
    name = config["name"]
    version = config["version"]
    method_id = config["method"]

    existing = conn.execute(
        "SELECT configuration_id, configuration_json FROM experiment_configuration "
        "WHERE name = ? AND version = ?",
        (name, version),
    ).fetchone()
    if existing:
        return existing["configuration_id"], json.loads(existing["configuration_json"])

    configuration_json = json.dumps(config, sort_keys=True)
    created_at = datetime.datetime.now(datetime.timezone.utc).isoformat()
    cur = conn.execute(
        "INSERT INTO experiment_configuration (name, method_id, version, configuration_json, created_at) "
        "VALUES (?, ?, ?, ?, ?)",
        (name, method_id, version, configuration_json, created_at),
    )
    conn.commit()
    return cur.lastrowid, config
