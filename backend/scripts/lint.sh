#!/usr/bin/env bash

set -e
set -x

pyright app
ruff check app
ruff format app --check
