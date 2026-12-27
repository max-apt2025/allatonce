"""cljdetector settings supplied to the monitor for display."""
import os

SOURCE_DIR = os.getenv("SOURCEDIR", "Not configured")
CHUNK_SIZE = os.getenv("CHUNKSIZE", "Not configured")
