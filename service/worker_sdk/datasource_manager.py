"""Named database connections scoped to a single tool worker."""

from contextlib import contextmanager
from threading import Lock
from zoneinfo import ZoneInfo

from service import resources


def connect(config):
    if config["type"] == "mysql":
        from sqlalchemy import URL, create_engine

        url = URL.create(
            "mysql+pymysql",
            username=config["username"],
            password=config["password"],
            host=config["host"],
            port=config["port"],
            database=config["database"],
            query={"charset": config.get("charset") or "utf8mb4"},
        )
        options = {
            k: config[k]
            for k in ("pool_size", "max_overflow", "pool_timeout", "pool_recycle")
            if config.get(k) is not None
        }
        return create_engine(url, pool_pre_ping=True, **options)
    if config["type"] == "mongodb":
        from pymongo import MongoClient

        options = dict(
            authSource=config.get("auth_source") or "admin",
            serverSelectionTimeoutMS=5000,
            minPoolSize=config.get("min_pool_size") or 0,
            maxPoolSize=config.get("max_pool_size") or 100,
        )
        if config.get("timezone"):
            options.update(tz_aware=True, tzinfo=ZoneInfo(config["timezone"]))
        if config.get("replica_set"):
            options["replicaSet"] = config["replica_set"]
        client = MongoClient(
            config["host"],
            config["port"],
            username=config["username"],
            password=config["password"],
            **options,
        )
        return client[config["database"]]
    raise ValueError("Unsupported data source type")


class DBProxy:
    def __init__(self):
        self.clients = {}
        self.lock = Lock()

    def __getitem__(self, name):
        config = resources.get("datasources", {}).get(name)
        if not config:
            raise KeyError(f"数据源不存在或未授权: {name}")
        with self.lock:
            if name not in self.clients:
                self.clients[name] = connect(config)
            return self.clients[name]

    @contextmanager
    def get_mysql_session(self, name):
        from sqlmodel import Session

        engine = self[name]
        if resources["datasources"][name]["type"] != "mysql":
            raise ValueError("Not a MySQL data source")
        with Session(engine) as session:
            yield session
            session.commit()


db = DBProxy()
