"""mongomock dengan penyesuaian untuk pymongo terbaru. Hanya untuk uji lokal; CI memakai MongoDB asli."""
import mongomock
from mongomock.collection import BulkOperationBuilder

_asli = BulkOperationBuilder.add_replace


def _ganti(self, selector, doc, upsert=False, collation=None, hint=None, sort=None):
    return _asli(self, selector, doc, upsert, collation=collation, hint=hint)


BulkOperationBuilder.add_replace = _ganti


def pabrik(uri, **_):
    return mongomock.MongoClient(uri, tz_aware=True)
