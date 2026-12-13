#!/usr/bin/env bash
# QGIS.app に同梱の Python で PyQGIS スクリプトを画面なしで動かす（macOS 用）。
# 使い方: bash scripts/qgis_python.sh script.py [引数...]
set -euo pipefail
Q="${QGIS_APP:-/Applications/QGIS-final-4_4_0.app}/Contents"
# pixi の環境から呼んだとき、pixi 側の GDAL プラグインや PROJ を QGIS に読ませない
unset GDAL_DRIVER_PATH PROJ_LIB CPL_ZIP_ENCODING || true
export PYTHONHOME="$Q/Frameworks"
export PYTHONPATH="$Q/Resources/python3.12/site-packages:$Q/Resources/python:$Q/Resources/qgis/python:$Q/Resources/python/plugins"
export GDAL_DATA="$Q/Resources/qgis/gdal" PROJ_DATA="$Q/Resources/qgis/proj"
export QGIS_PREFIX_PATH="$Q/MacOS" QT_QPA_PLATFORM="${QT_QPA_PLATFORM:-offscreen}"
exec "$Q/MacOS/python3.12" "$@"
