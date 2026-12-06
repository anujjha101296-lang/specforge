#!/bin/bash
set -u
mkdir -p /logs/verifier
cd /app
python /tests/grade.py || echo 0.0 > /logs/verifier/reward.txt
