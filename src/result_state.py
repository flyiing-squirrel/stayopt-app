"""Session-local result identity. Never reuse results after inputs/model/inventory change."""
import hashlib
import pickle


def result_key(*parts):
    return hashlib.sha256(pickle.dumps(parts,protocol=5)).hexdigest()
