#!/bin/bash
# The Kvantum theme in real Qt 5 and Qt 6 controls (../shared/test/kvantum_shots.py), compared with
# XP's (test/kvantum_compare.py).
# usage: [SCALES="1 2 3"] [QTS="5 6"] test/kvantum.sh   (shots and logs: build/test-kvantum/)
# Needs: python3-pyqt5 qt5-style-kvantum python3-pyqt6 qt6-style-kvantum fonts-dejavu-core
cd "$(dirname "$0")/.." && exec ../shared/test/kvantum.sh build/XP-Classic-for-Mint
