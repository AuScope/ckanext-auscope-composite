"""Fail unless the guarded process can reach only the intended test services."""

from __future__ import annotations

import os
from urllib.parse import urlsplit

import redis
import requests
import sqlalchemy as sa


def main() -> None:
    database_url = os.environ["CKAN_SQLALCHEMY_URL"]
    solr_url = os.environ["CKAN_SOLR_URL"]
    redis_url = os.environ["CKAN_REDIS_URL"]

    database = urlsplit(database_url)
    solr = urlsplit(solr_url)
    redis_target = urlsplit(redis_url)

    assert database.hostname == "db"
    assert database.path == "/ckan_test"
    assert solr.hostname == "solr-test"
    assert redis_target.hostname == "redis"
    assert redis_target.path == "/2"

    with sa.create_engine(database_url).connect() as connection:
        actual_database = connection.execute(
            sa.text("select current_database()")
        ).scalar_one()
    assert actual_database == "ckan_test"

    response = requests.get(f"{solr_url}/admin/ping", params={"wt": "json"}, timeout=10)
    response.raise_for_status()
    assert response.json()["status"] == "OK"
    assert redis.Redis.from_url(redis_url).ping()

    print("database=ckan_test solr=solr-test redis_db=2 connectivity=ok")


if __name__ == "__main__":
    main()
