"""Compress a setup page for the firmware: compress.py <input> <output.gz>"""
import gzip
import pathlib
import sys

source, target = map(pathlib.Path, sys.argv[1:])
target.write_bytes(gzip.compress(source.read_bytes(), 9, mtime=0))
