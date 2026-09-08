#!/bin/sh
set -eu

project_dir=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
classes_dir=$(mktemp -d "${TMPDIR:-/tmp}/pose-tests.XXXXXX")
trap 'rm -rf "$classes_dir"' EXIT HUP INT TERM

javac -d "$classes_dir" \
  "$project_dir/controllers/MyLab5Controller/Pose.java" \
  "$project_dir/tests/PoseTest.java"
java -cp "$classes_dir" PoseTest
