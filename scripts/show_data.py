"""Print what the assignment asks to see from each database, using whatever is stored now."""
import json

from app import mongo, pg
from app.config import ROOT


def show(title, value):
    print(f"\n=== {title} ===")
    print(value if isinstance(value, str) else json.dumps(value, indent=2, ensure_ascii=False, default=str))


show("PostgreSQL query (sql/schedule.sql)", (ROOT / "sql/schedule.sql").read_text())
show("Tomorrow's schedule by technician", pg.dispatch_list())
show("MongoDB: the latest saved extraction", mongo.db().extractions.find_one({}, {"_id": 0}, sort=[("at", -1)]))
show("MongoDB query", f"db.decision_logs.find({json.dumps(mongo.HUMAN_CASES)}).sort({{at: 1}})")
show("Cases sent to a human", mongo.human_cases())
