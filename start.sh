#!/bin/bash
python3 idle_killer.py &  # Background process to check idle
uvicorn app:app --host 0.0.0.0 --port 8888
